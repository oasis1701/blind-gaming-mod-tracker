import unittest

from tests.fakes import ScriptedGitHub, branches, parent_refs
from tracker.forks import Candidate, own_work, pick_branch, readable_message


class PickBranch(unittest.TestCase):
    def test_picks_newest_branch_that_has_own_commits(self):
        picked = pick_branch([Candidate("master", 0, "2026-11-27T00:00:00Z"),
                              Candidate("wesnoth-access", 733, "2026-11-26T00:00:00Z"),
                              Candidate("old-try", 12, "2026-03-01T00:00:00Z")])
        self.assertEqual(picked.name, "wesnoth-access")

    def test_none_when_no_branch_has_own_commits(self):
        self.assertIsNone(pick_branch([Candidate("master", 0, "2026-11-27T00:00:00Z")]))

    def test_none_when_there_are_no_candidates(self):
        self.assertIsNone(pick_branch([]))


class ReadableMessage(unittest.TestCase):
    def test_plain_headline(self):
        self.assertEqual(readable_message({"messageHeadline": "Fix menus", "messageBody": "Details"}), "Fix menus")

    def test_pull_request_merge_uses_its_title(self):
        target = {"messageHeadline": "Merge pull request #372 from someone/fix/loop", "messageBody": "Fix the bridge route loop\n\nMore words"}
        self.assertEqual(readable_message(target), "Fix the bridge route loop")

    def test_merge_with_no_body_keeps_the_headline(self):
        target = {"messageHeadline": "Merge pull request #3 from a/b", "messageBody": ""}
        self.assertEqual(readable_message(target), "Merge pull request #3 from a/b")

    def test_no_target(self):
        self.assertIsNone(readable_message(None))


class OwnWork(unittest.TestCase):
    def test_same_named_branch_is_compared_with_the_parents(self):
        # the fork's branch "1.14" also exists in the parent, so it is compared with the parent's "1.14"
        fake = ScriptedGitHub(
            graphql=[branches(default="master", recent=[("master", "2026-11-27"), ("1.14", "2024-08-10"), ("wesnoth-access", "2026-11-26")]),
                     parent_refs({"master": True, "1.14": True, "wesnoth-access": False})],
            rest={"repos/wesnoth/wesnoth/compare/master...hasajaza:master?per_page=1": {"ahead_by": 0},
                  "repos/wesnoth/wesnoth/compare/1.14...hasajaza:1.14?per_page=1": {"ahead_by": 0},
                  "repos/wesnoth/wesnoth/compare/master...hasajaza:wesnoth-access?per_page=1": {"ahead_by": 733}})
        work = own_work(fake, "hasajaza/wesnoth", "wesnoth/wesnoth", None)
        self.assertEqual((work.branch, work.own_commits, work.newest_own_commit[:10]), ("wesnoth-access", 733, "2026-11-26"))
        self.assertEqual(work.parent_last_commit, "2026-11-25T00:00:00Z")
        self.assertEqual(work.newest_own_message, "msg wesnoth-access")
        self.assertEqual(len(fake.rest_calls), 3)

    def test_named_branch_is_the_only_candidate(self):
        fake = ScriptedGitHub(graphql=[branches(default="master", recent=[("master", "2026-11-27")], named=("mod", "2026-10-01")),
                                       parent_refs({"mod": False})],
                              rest={"repos/p/q/compare/master...o:mod?per_page=1": {"ahead_by": 5}})
        self.assertEqual(own_work(fake, "o/r", "p/q", "mod").branch, "mod")
        self.assertEqual(len(fake.rest_calls), 1)
        self.assertIn('qualifiedName: "refs/heads/mod"', fake.queries[0])

    def test_branches_found_by_name_are_candidates(self):
        # the branch is not among the recent ones and is found only by the "access" search
        fake = ScriptedGitHub(
            graphql=[branches(default="master", recent=[("master", "2026-11-27")], access=[("balloon-accessibility-framework", "2026-11-24")]),
                     parent_refs({"master": True, "balloon-accessibility-framework": False})],
            rest={"repos/p/q/compare/master...o:master?per_page=1": {"ahead_by": 0},
                  "repos/p/q/compare/master...o:balloon-accessibility-framework?per_page=1": {"ahead_by": 289}})
        self.assertEqual(own_work(fake, "o/r", "p/q", None).branch, "balloon-accessibility-framework")

    def test_no_own_commits_anywhere(self):
        fake = ScriptedGitHub(graphql=[branches(default="master", recent=[("master", "2026-11-27")]), parent_refs({"master": True})],
                              rest={"repos/p/q/compare/master...o:master?per_page=1": {"ahead_by": 0}})
        self.assertIsNone(own_work(fake, "o/r", "p/q", None))

    def test_a_comparison_that_is_not_found_drops_the_candidate(self):
        fake = ScriptedGitHub(graphql=[branches(default="master", recent=[("master", "2026-11-27"), ("dev", "2026-11-01")]),
                                       parent_refs({"master": True, "dev": False})],
                              rest={"repos/p/q/compare/master...o:dev?per_page=1": {"ahead_by": 4}})
        self.assertEqual(own_work(fake, "o/r", "p/q", None).branch, "dev")


if __name__ == "__main__":
    unittest.main()
