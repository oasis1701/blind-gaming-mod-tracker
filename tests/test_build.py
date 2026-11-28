import json
import pathlib
import tempfile
import unittest
import unittest.mock

from tests.fakes import NOW, FakeGitHub
from tests.test_fetch import node
from tracker.build import run_build
from tracker.github import LookupFailed

LIST = '[[mod]]\nrepo = "a/one"\ngames = ["First Game"]\n\n[[mod]]\nrepo = "b/two"\ngames = ["Second Game"]\n'
README = {"text": "## Installation\nWorks with NVDA.\n"}


def two_repos():
    return FakeGitHub({"a/one": node(nameWithOwner="a/One", readme=README),
                       "b/two": node(nameWithOwner="b/Two", readme=README)})


class Build(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = pathlib.Path(folder.name)
        self.list_path = root / "mods.toml"
        self.list_path.write_text(LIST, encoding="utf-8")
        self.data_path = root / "data" / "mods.json"
        self.out = root / "site"
        self.out2 = root / "site2"
        self.report = root / "REPORT.md"

    def build(self, out=None, offline=False, write_data=True, gh="default"):
        return run_build(self.list_path, self.data_path, out or self.out, self.report, offline=offline,
                         write_data=write_data, gh=two_repos() if gh == "default" else gh, now=NOW)

    def test_online_build_writes_site_and_data(self):
        self.assertEqual(self.build(), 0)
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn("<h2>", page)
        self.assertIn("One, by a", page)
        self.assertTrue((self.out / "style.css").exists() and (self.out / "tracker.js").exists())
        stored = json.loads(self.data_path.read_text(encoding="utf-8"))
        self.assertEqual(set(stored["mods"]), {"a/one", "b/two"})
        self.assertEqual(stored["generated"], "2026-11-27T05:17:00Z")
        self.assertNotIn("readme", stored["mods"]["a/one"]["facts"])
        self.assertNotIn("guide_texts", stored["mods"]["a/one"]["facts"])

    def test_online_build_writes_the_report(self):
        self.build()
        data = self.report.read_bytes()
        self.assertTrue(data.startswith(b"# Tracker report\n\nRun of 27 November 2026 at 05:17 UTC. 2 mods in the list."))
        self.assertNotIn(b"\r\n", data)

    def test_suggestions_that_fail_do_not_fail_the_run(self):
        fake = two_repos()
        answer = fake.graphql

        def graphql(query):
            if "repositoryOwner" in query:
                raise LookupFailed("timeout")
            return answer(query)

        fake.graphql = graphql
        self.assertEqual(self.build(gh=fake), 0)
        self.assertIn("Suggestions could not be checked this run.", self.report.read_text(encoding="utf-8"))

    def test_ignored_file_that_is_broken_stops_the_run(self):
        (self.list_path.parent / "ignored.toml").write_text('ignored = "a/b"\n', encoding="utf-8")
        self.assertEqual(self.build(), 2)
        self.assertFalse(self.out.exists())

    def test_local_build_does_not_touch_data(self):
        self.assertEqual(self.build(write_data=False), 0)
        self.assertFalse(self.data_path.exists())
        self.assertFalse(self.report.exists())

    def test_offline_build_uses_stored_facts_and_no_network(self):
        self.build()
        code = self.build(out=self.out2, offline=True, write_data=False, gh=None)
        self.assertEqual(code, 0)
        page = (self.out2 / "index.html").read_text(encoding="utf-8")
        self.assertIn("One, by a", page)
        self.assertIn("27 November 2026 at 05:17 UTC", page)

    def test_list_error_publishes_nothing(self):
        self.list_path.write_text('[[mod]]\nrepo = "a/b"\n', encoding="utf-8")
        self.assertEqual(self.build(), 2)
        self.assertFalse(self.out.exists())
        self.assertFalse(self.data_path.exists())

    def test_failed_run_publishes_nothing_and_keeps_data(self):
        self.build()
        before = self.data_path.read_bytes()
        code = self.build(out=self.out2, gh=FakeGitHub({}, broken={"a/one", "b/two"}))
        self.assertEqual(code, 3)
        self.assertFalse(self.out2.exists())
        self.assertEqual(self.data_path.read_bytes(), before)

    def test_docs_reach_the_page_but_not_mentions_or_forum_links(self):
        self.list_path.write_text(LIST.replace('games = ["First Game"]', 'games = ["First Game"]\nforum = [5]'), encoding="utf-8")
        self.build()
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn("Install steps found.", page)
        self.assertIn("Last commit message: Fix menus.", page)
        self.assertNotIn("README mentions", page)
        self.assertNotIn("forum.audiogames.net", page)
        stored = json.loads(self.data_path.read_text(encoding="utf-8"))
        self.assertEqual(stored["mods"]["a/one"]["facts"]["mentions"], ["NVDA"])

    def test_all_three_pages_and_link_entries_only_elsewhere(self):
        self.list_path.write_text(LIST + '\n[[mod]]\nlink = "https://example.org/x/"\ngames = ["G"]\nname = "Far Mod"\nauthor = "Far"\n',
                                  encoding="utf-8")
        self.assertEqual(self.build(), 0)
        for name in ("index.html", "elsewhere.html", "about.html"):
            self.assertTrue((self.out / name).exists(), name)
        self.assertNotIn("Far Mod", (self.out / "index.html").read_text(encoding="utf-8"))
        self.assertIn("Far Mod, by Far", (self.out / "elsewhere.html").read_text(encoding="utf-8"))

    def test_about_page_links_to_the_repository_issues(self):
        with unittest.mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "someone/tracker"}):
            self.build()
        self.assertIn('href="https://github.com/someone/tracker/issues"', (self.out / "about.html").read_text(encoding="utf-8"))

    def test_docs_link_counts_as_found(self):
        self.list_path.write_text(LIST.replace('games = ["First Game"]', 'games = ["First Game"]\ndocs = "https://x.org/guide"'), encoding="utf-8")
        self.build()
        stored = json.loads(self.data_path.read_text(encoding="utf-8"))
        self.assertEqual(stored["mods"]["a/one"]["facts"]["docs"]["keys"], {"found": True, "source": "list link"})


if __name__ == "__main__":
    unittest.main()
