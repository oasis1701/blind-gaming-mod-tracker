import pathlib
import tempfile
import unittest

from tracker.modlist import ListError, load_list

FULL = '''
[[mod]]
repo = "Example-Owner/Example-Mod"
games = ["First Game", "Pokémon Second"]
name = "Example Mod"
author = "Example Author"
docs = "https://example.org/guide"
forum = [12345, 12399]
note = "Continues an earlier mod."
branch = "accessibility"

[[mod]]
link = "https://example.org/some-mod/"
games = ["Third Game"]
name = "Some Mod"
author = "Someone"
'''

LINK = '[[mod]]\nlink = "https://example.org/x/"\ngames = ["G"]\nname = "N"\nauthor = "A"\n'


class LoadList(unittest.TestCase):
    def load(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "mods.toml"
            path.write_text(text, encoding="utf-8")
            return load_list(path)

    def assert_rejected(self, text, *words):
        with self.assertRaises(ListError) as caught:
            self.load(text)
        for word in words:
            self.assertIn(word, str(caught.exception))

    def test_reads_every_field(self):
        first, second = self.load(FULL)
        self.assertEqual(first.key, "example-owner/example-mod")
        self.assertEqual(first.repo, "Example-Owner/Example-Mod")
        self.assertEqual(first.games, ("First Game", "Pokémon Second"))
        self.assertEqual((first.name, first.author, first.docs, first.note),
                         ("Example Mod", "Example Author", "https://example.org/guide", "Continues an earlier mod."))
        self.assertEqual(first.forum, (12345, 12399))
        self.assertEqual(first.branch, "accessibility")
        self.assertEqual(second.key, "https://example.org/some-mod/")
        self.assertIsNone(second.repo)

    def test_defaults(self):
        (entry,) = self.load('[[mod]]\nrepo = "a/b"\ngames = ["G"]\n')
        self.assertEqual((entry.name, entry.author, entry.docs, entry.forum, entry.note, entry.branch),
                         (None, None, None, (), None, None))

    def test_empty_file_is_an_empty_list(self):
        self.assertEqual(self.load(""), [])

    def test_both_repo_and_link(self):
        self.assert_rejected('[[mod]]\nrepo = "a/b"\nlink = "https://x.org/"\ngames = ["G"]\n', "entry 1", "a/b")

    def test_neither_repo_nor_link(self):
        self.assert_rejected('[[mod]]\ngames = ["G"]\n', "entry 1", "repo or link")

    def test_empty_games(self):
        self.assert_rejected('[[mod]]\nrepo = "a/b"\ngames = []\n', "games")

    def test_no_games(self):
        self.assert_rejected('[[mod]]\nrepo = "a/b"\n', "games")

    def test_duplicate_ignores_case(self):
        self.assert_rejected('[[mod]]\nrepo = "a/b"\ngames = ["G"]\n\n[[mod]]\nrepo = "A/B"\ngames = ["G"]\n',
                             "entry 2", "duplicate")

    def test_link_entry_needs_author(self):
        self.assert_rejected(LINK.replace('author = "A"\n', ""), "author")

    def test_link_entry_needs_name(self):
        self.assert_rejected(LINK.replace('name = "N"\n', ""), "name")

    def test_repo_must_be_owner_slash_name(self):
        self.assert_rejected('[[mod]]\nrepo = "not a repo"\ngames = ["G"]\n', "owner/name")

    def test_forum_must_hold_numbers(self):
        self.assert_rejected('[[mod]]\nrepo = "a/b"\ngames = ["G"]\nforum = ["x"]\n', "forum")

    def test_unknown_key(self):
        self.assert_rejected('[[mod]]\nrepo = "a/b"\ngame = "G"\ngames = ["G"]\n', "game", "unknown")

    def test_branch_on_a_link_entry(self):
        self.assert_rejected(LINK + 'branch = "main"\n', "branch")

    def test_link_needs_a_scheme(self):
        self.assert_rejected(LINK.replace("https://example.org/x/", "example.org"), "http")

    def test_keys_inside_the_mod(self):
        (entry,) = self.load('[[mod]]\nrepo = "a/b"\ngames = ["G"]\nkeys = "in the mod"\n')
        self.assertEqual(entry.keys, "in the mod")
        (plain,) = self.load('[[mod]]\nrepo = "a/b"\ngames = ["G"]\n')
        self.assertIsNone(plain.keys)

    def test_keys_takes_one_value(self):
        self.assert_rejected('[[mod]]\nrepo = "a/b"\ngames = ["G"]\nkeys = "in game"\n', "keys", "in the mod")

    def test_keys_on_a_link_entry(self):
        self.assert_rejected(LINK + 'keys = "in the mod"\n', "keys")

    def test_invalid_toml(self):
        self.assert_rejected('[[mod]\nrepo = "a/b"\n', "mods.toml")


if __name__ == "__main__":
    unittest.main()
