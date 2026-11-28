import pathlib
import unittest

from tracker.docscheck import Part, check_docs, guide_candidates, headings, mentions

FIXTURES = pathlib.Path(__file__).parent / "fixtures" / "readmes"


def read_fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


EXPECTED = {"standard.md": (True, True), "caps.md": (True, True), "emoji.md": (True, True), "bold.md": (True, True),
            "setext.md": (True, True), "html.md": (True, True), "no-headings.txt": (False, False),
            "spanish.md": (False, False), "cyrillic.md": (False, True), "tiny.md": (False, False),
            "developer.md": (False, False), "install-only.md": (True, False), "developer-setup.md": (False, False)}


class Headings(unittest.TestCase):
    def test_kinds_of_heading(self):
        self.assertEqual(headings(read_fixture("bold.md")), ["Installation", "Keyboard shortcuts"])
        self.assertEqual(headings(read_fixture("setext.md")), ["Example Access", "Getting started", "Hotkeys"])
        self.assertEqual(headings(read_fixture("html.md")), ["Example Access", "Quick start", "Key bindings"])
        self.assertEqual(headings(read_fixture("cyrillic.md")), ["Example Access", "Установка", "Keys"])

    def test_closing_hashes(self):
        self.assertEqual(headings("## Keys for C#\n## Install ##\n"), ["Keys for C#", "Install"])

    def test_code_blocks_hold_no_headings(self):
        self.assertEqual(headings("# Real\n```sh\n# install the tools\n```\n"), ["Real"])

    def test_a_rule_after_a_blank_line_is_not_a_heading(self):
        self.assertEqual(headings("Some text\n\n---\n"), [])


class CheckDocs(unittest.TestCase):
    def test_fixtures(self):
        for name, (install, keys) in EXPECTED.items():
            with self.subTest(name):
                result = check_docs(read_fixture(name), [], [], {}, None)
                self.assertEqual((result.install.found, result.keys.found), (install, keys))

    def test_heading_source(self):
        self.assertEqual(check_docs(read_fixture("standard.md"), [], [], {}, None).install.source, "README heading")

    def test_no_readme(self):
        result = check_docs(None, [], [], {}, None)
        self.assertEqual((result.install, result.keys), (Part(False, ""), Part(False, "")))

    def test_keys_in_a_docs_file(self):
        result = check_docs(read_fixture("install-only.md"), [], ["docs/keys.md", "docs/game-api.md"], {}, None)
        self.assertEqual(result.keys, Part(True, "file docs/keys.md"))

    def test_install_file_at_top_level_must_be_a_document(self):
        result = check_docs(read_fixture("tiny.md"), ["install.ps1", "INSTALL.md"], [], {}, None)
        self.assertEqual(result.install, Part(True, "file INSTALL.md"))
        self.assertFalse(check_docs(read_fixture("tiny.md"), ["install.ps1"], [], {}, None).install.found)

    def test_developer_files_do_not_count(self):
        result = check_docs(read_fixture("tiny.md"), [], ["docs/setup-guide.md", "docs/installer.md", "docs/installer_plan.md", "docs/keyboard-unbuilt.md"], {}, None)
        self.assertEqual((result.install.found, result.keys.found), (False, False))

    def test_keys_file_with_a_known_ending(self):
        self.assertTrue(check_docs(None, [], ["docs/keyboard-shortcuts.md"], {}, None).keys.found)

    def test_guide_heading(self):
        result = check_docs(read_fixture("tiny.md"), [], ["docs/guide.md"], {"docs/guide.md": "## Keyboard commands\n"}, None)
        self.assertEqual(result.keys, Part(True, "guide docs/guide.md"))

    def test_developer_heading_in_a_guide_does_not_count(self):
        result = check_docs(None, [], ["docs/guide.md"], {"docs/guide.md": "## Building the installer\n"}, None)
        self.assertFalse(result.install.found)

    def test_list_link_counts_for_both(self):
        result = check_docs(None, [], [], {}, "https://example.org/guide")
        self.assertEqual((result.install, result.keys), (Part(True, "list link"), Part(True, "list link")))


class Mentions(unittest.TestCase):
    def test_mentions(self):
        text = "Works with NVDA and jaws. The narrator of the story is not Narrator. Uses SAPI."
        self.assertEqual(mentions(text), ["NVDA", "JAWS", "Narrator", "SAPI"])
        self.assertEqual(mentions("The game has an orca in it."), [])
        self.assertEqual(mentions(None), [])

    def test_each_name_once(self):
        self.assertEqual(mentions("VoiceOver, voice over, TalkBack, ZDSR, nvda, NVDA"), ["NVDA", "VoiceOver", "TalkBack", "ZDSR"])


class GuideCandidates(unittest.TestCase):
    def test_guide_candidates(self):
        files = ["docs/game-api.md", "docs/guide.md", "docs/Manual.md", "guide/readme.md", "docs/usage.md", "docs/index.md"]
        self.assertEqual(guide_candidates(files), ["docs/guide.md", "docs/Manual.md", "guide/readme.md"])


if __name__ == "__main__":
    unittest.main()
