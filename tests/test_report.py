import re
import unittest

from tests.fakes import NOW, facts, record
from tracker.report import fork_lines, render_report
from tracker.store import RunSummary


def quiet(total=5):
    return RunSummary(total=total, failed=[], missing=[], moved=[], archived=[], duplicates=[])


class Report(unittest.TestCase):
    def test_quiet_run_has_only_the_header(self):
        text = render_report(quiet(), {}, [], NOW)
        self.assertEqual(text, "# Tracker report\n\nRun of 27 November 2026 at 05:17 UTC. 5 mods in the list.\n\nNothing needs attention.\n")

    def test_sections_appear_only_when_they_have_content(self):
        summary = RunSummary(total=9, failed=["a/b"], missing=["c/d"], moved=[("old/name", "New/Name")], archived=["e/f"],
                             duplicates=[("old/name", "new/name")])
        records = {"a/b": record(facts(), last_confirmed="2026-11-20"), "c/d": record(facts("c/d"), missing_since="2026-11-25"),
                   "k/l": record(facts("k/l", is_fork=True, parent="p/q", own_commits=3, commit_branch="main"))}
        text = render_report(summary, records, ["g/h. A new mod. Created 20 November 2026."], NOW)
        self.assertEqual(re.findall(r"^## (.+)$", text, re.M),
            ["Lookups that failed", "Repositories not found", "Repositories that moved", "Repositories newly archived",
             "List problems", "Forks", "Suggestions"])
        self.assertIn("- a/b. Facts last confirmed on 20 November 2026.", text)
        self.assertIn("- c/d. Not found since 25 November 2026.", text)
        self.assertIn("- old/name is now New/Name. Update mods.toml.", text)
        self.assertIn("- e/f was archived by its owner.", text)
        self.assertIn("- old/name and new/name are the same repository. The page shows the first.", text)
        self.assertIn("- g/h. A new mod. Created 20 November 2026.", text)
        self.assertNotIn("Nothing needs attention", text)
        self.assertNotIn("|", text)

    def test_a_failed_lookup_for_a_new_entry(self):
        summary = RunSummary(total=9, failed=["n/e"], missing=[], moved=[], archived=[], duplicates=[])
        self.assertIn("- n/e. No facts yet, so it is not on the page.", render_report(summary, {}, [], NOW))

    def test_fork_lines(self):
        records = {"o/r": record(facts("o/r", is_fork=True, parent="p/q", commit_branch="accessibility", own_commits=54,
                                       last_commit="2026-10-30T00:00:00Z", parent_last_commit="2026-11-25T00:00:00Z", release_count=5)),
                   "x/y": record(facts("x/y", is_fork=True, parent="p/z", own_commits=0, last_commit=None, release_count=0)),
                   "a/b": record(facts("a/b"))}
        self.assertEqual(fork_lines(records), [
            "- o/r, fork of p/q. Branch accessibility. 54 commits of its own. 5 releases. Newest own commit 30 October 2026. Parent's newest commit 25 November 2026.",
            "- x/y, fork of p/z. No commits of its own found. 0 releases. Name the branch in mods.toml if the mod is on one."])

    def test_fork_whose_parent_is_gone(self):
        records = {"o/r": record(facts("o/r", is_fork=True, parent=None, own_commits=None, release_count=1))}
        self.assertEqual(fork_lines(records), ["- o/r, fork of a repository GitHub no longer shows. 1 release."])

    def test_suggestions_that_could_not_be_checked(self):
        text = render_report(quiet(1), {}, None, NOW)
        self.assertIn("## Suggestions\n\nSuggestions could not be checked this run.\n", text)
        self.assertIn("1 mod in the list.", text)

    def test_wording_stays_neutral(self):
        summary = RunSummary(total=9, failed=["a/b"], missing=["c/d"], moved=[], archived=["e/f"], duplicates=[])
        records = {"x/y": record(facts("x/y", is_fork=True, parent="p/z", own_commits=0, last_commit=None))}
        text = render_report(summary, records, None, NOW).lower()
        for word in ("undocumented", "abandoned", "dead", "copy"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
