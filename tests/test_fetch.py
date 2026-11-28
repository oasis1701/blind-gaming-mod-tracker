import copy
import unittest

from tests.fakes import FakeGitHub, entry
from tracker.fetch import fetch_all
from tracker.forks import ForkWork, own_work

NODE = {
    "nameWithOwner": "Example-Owner/Example-Mod", "description": "A mod",
    "isFork": False, "isArchived": False, "parent": None,
    "defaultBranchRef": {"name": "main", "target": {"committedDate": "2026-11-24T10:00:00Z", "messageHeadline": "Fix menus"}},
    "latestRelease": {"tagName": "v1.2", "publishedAt": "2026-11-10T09:00:00Z"},
    "releases": {"totalCount": 3, "nodes": [{"tagName": "v1.3-beta", "publishedAt": "2026-11-20T09:00:00Z", "isPrerelease": True}]},
    "root": {"entries": [{"name": "readme.txt", "type": "blob"}, {"name": "README.md", "type": "blob"},
                         {"name": "docs", "type": "tree"}, {"name": "src", "type": "tree"}]},
    "named": None,
    "readme": {"text": "# Example\n## Installation\n"},
    "docs0": {"entries": [{"name": "keys.md", "type": "blob"}, {"name": "guide.md", "type": "blob"}]},
    "docs1": None, "guide0": {"text": "## Keyboard commands\n"}, "guide1": None, "guide2": None,
}


def node(**changes):
    result = copy.deepcopy(NODE)
    result.update(changes)
    return result


def fetch_one(reply, branch=None, fork_work=None):
    fake = FakeGitHub({"example-owner/example-mod": reply}, counts={"example-owner/example-mod": 412})
    out = fetch_all(fake, [entry("example-owner/example-mod", branch=branch)], fork_work=fork_work or own_work)
    return out["example-owner/example-mod"]


def fake_query(reply):
    fake = FakeGitHub({"example-owner/example-mod": reply})
    fetch_all(fake, [entry("example-owner/example-mod")])
    return fake.queries[0]


class Fetch(unittest.TestCase):
    def test_ok_facts(self):
        outcome = fetch_one(node())
        self.assertEqual(outcome.status, "ok")
        facts = outcome.facts
        self.assertEqual(facts.name_with_owner, "Example-Owner/Example-Mod")
        self.assertEqual(facts.description, "A mod")
        self.assertEqual((facts.is_fork, facts.parent, facts.is_archived, facts.own_commits), (False, None, False, None))
        self.assertEqual((facts.last_commit, facts.commit_branch), ("2026-11-24T10:00:00Z", "main"))
        self.assertEqual(facts.last_commit_message, "Fix menus")
        self.assertEqual(facts.commit_count, 412)
        self.assertIn("messageHeadline", fake_query(node()))
        self.assertEqual(facts.top_level, ["readme.txt", "README.md", "docs", "src"])
        self.assertEqual(facts.readme, "# Example\n## Installation\n")
        self.assertEqual(facts.docs_files, ["docs/keys.md", "docs/guide.md"])
        self.assertEqual(facts.guide_texts, {"docs/guide.md": "## Keyboard commands\n"})

    def test_readme_md_is_preferred(self):
        fake = FakeGitHub({"example-owner/example-mod": node()})
        fetch_all(fake, [entry("example-owner/example-mod")])
        self.assertTrue(any('readme: object(expression: "HEAD:README.md")' in q for q in fake.queries))

    def test_merge_commit_shows_the_pull_request_title(self):
        target = {"committedDate": "2026-11-24T10:00:00Z", "messageHeadline": "Merge pull request #9 from a/b", "messageBody": "Add the map\n"}
        facts = fetch_one(node(defaultBranchRef={"name": "main", "target": target})).facts
        self.assertEqual(facts.last_commit_message, "Add the map")

    def test_null_description_is_empty_text(self):
        self.assertEqual(fetch_one(node(description=None)).facts.description, "")

    def test_stable_release_is_preferred(self):
        facts = fetch_one(node()).facts
        self.assertEqual((facts.release_tag, facts.release_date, facts.release_prerelease, facts.release_count),
                         ("v1.2", "2026-11-10T09:00:00Z", False, 3))

    def test_prerelease_only(self):
        facts = fetch_one(node(latestRelease=None)).facts
        self.assertEqual((facts.release_tag, facts.release_prerelease), ("v1.3-beta", True))

    def test_no_release(self):
        facts = fetch_one(node(latestRelease=None, releases={"totalCount": 0, "nodes": []})).facts
        self.assertEqual((facts.release_tag, facts.release_date, facts.release_count), (None, None, 0))

    def test_named_branch_replaces_default(self):
        facts = fetch_one(node(named={"target": {"committedDate": "2026-11-26T08:00:00Z", "messageHeadline": "Dev work"}}), branch="dev").facts
        self.assertEqual((facts.last_commit, facts.commit_branch, facts.last_commit_message), ("2026-11-26T08:00:00Z", "dev", "Dev work"))

    def test_commits_are_counted_on_the_shown_branch(self):
        fake = FakeGitHub({"o/r": node(nameWithOwner="O/R", named={"target": {"committedDate": "2026-11-26T08:00:00Z"}})})
        fetch_all(fake, [entry("o/r", branch="dev")])
        self.assertEqual(fake.count_calls, [("O/R", "dev")])

    def test_a_count_that_fails_is_a_failed_lookup(self):
        out = fetch_all(FakeGitHub({"o/r": node(nameWithOwner="o/r")}, broken_counts={"o/r"}), [entry("o/r")])
        self.assertEqual(out["o/r"].status, "failed")

    def test_named_branch_is_used_for_files(self):
        fake = FakeGitHub({"example-owner/example-mod": node(named={"target": {"committedDate": "2026-11-26T08:00:00Z"}})})
        fetch_all(fake, [entry("example-owner/example-mod", branch="dev")])
        self.assertTrue(any('object(expression: "dev:README.md")' in q for q in fake.queries))

    def test_no_readme(self):
        facts = fetch_one(node(root={"entries": [{"name": "src", "type": "tree"}]}, readme=None, docs0=None, guide0=None)).facts
        self.assertEqual((facts.readme, facts.docs_files, facts.guide_texts), (None, [], {}))

    def test_empty_repository(self):
        facts = fetch_one(node(defaultBranchRef=None, root=None, readme=None, docs0=None, guide0=None)).facts
        self.assertEqual((facts.last_commit, facts.top_level, facts.readme), (None, [], None))

    def test_missing_and_failed_are_different(self):
        entries = [entry("gone/gone"), entry("broken/broken")]
        out = fetch_all(FakeGitHub({"gone/gone": None}, broken={"broken/broken"}), entries)
        self.assertEqual((out["gone/gone"].status, out["broken/broken"].status), ("missing", "failed"))
        self.assertIsNone(out["broken/broken"].facts)

    def test_a_bad_batch_is_retried_one_by_one(self):
        names = ["o/r%d" % i for i in range(7)]
        fake = FakeGitHub({n: node(nameWithOwner=n) for n in names}, alone_only={"o/r3"})
        out = fetch_all(fake, [entry(n) for n in names])
        self.assertTrue(all(o.status == "ok" for o in out.values()))
        self.assertEqual(set(out), set(names))
        self.assertLessEqual(max(q.count("repository(owner:") for q in fake.queries), 5)

    def test_link_entries_are_skipped(self):
        from tracker.modlist import Entry
        out = fetch_all(FakeGitHub({}), [Entry(link="https://x.org/", games=("G",), name="N", author="A")])
        self.assertEqual(out, {})

    def test_fork_uses_fork_work(self):
        work = ForkWork(branch="accessibility", own_commits=54, newest_own_commit="2026-10-30T00:00:00Z", parent_last_commit="2026-11-25T00:00:00Z",
                        newest_own_message="Own work")
        facts = fetch_one(node(isFork=True, parent={"nameWithOwner": "p/q"}), fork_work=lambda gh, fork, parent, named: work).facts
        self.assertEqual((facts.parent, facts.last_commit, facts.commit_branch, facts.own_commits), ("p/q", "2026-10-30T00:00:00Z", "accessibility", 54))
        self.assertEqual(facts.parent_last_commit, "2026-11-25T00:00:00Z")
        self.assertEqual(facts.last_commit_message, "Own work")
        self.assertIsNone(facts.commit_count)

    def test_fork_with_no_own_commits(self):
        facts = fetch_one(node(isFork=True, parent={"nameWithOwner": "p/q"}), fork_work=lambda *a: None).facts
        self.assertEqual((facts.last_commit, facts.own_commits, facts.last_commit_message), (None, 0, None))

    def test_fork_lookup_that_fails_is_a_failed_outcome(self):
        from tracker.github import LookupFailed

        def broken(*args):
            raise LookupFailed("compare timed out")

        self.assertEqual(fetch_one(node(isFork=True, parent={"nameWithOwner": "p/q"}), fork_work=broken).status, "failed")

    def test_fork_whose_parent_is_gone(self):
        facts = fetch_one(node(isFork=True, parent=None)).facts
        self.assertEqual((facts.is_fork, facts.parent, facts.last_commit, facts.commit_count), (True, None, "2026-11-24T10:00:00Z", 412))


if __name__ == "__main__":
    unittest.main()
