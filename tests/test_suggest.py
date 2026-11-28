import pathlib
import re
import tempfile
import unittest

from tests.fakes import D, facts, record
from tracker.forks import ForkWork
from tracker.github import LookupFailed
from tracker.modlist import ListError
from tracker.suggest import find_suggestions, load_ignored

OWNER_BLOCK = re.compile(r'(\w+): repositoryOwner\(login: "([^"]*)"\)')


class OwnerFake:
    def __init__(self, owners, broken=False):
        self.owners = owners
        self.broken = broken
        self.owners_asked = []
        self.queries = []

    def graphql(self, query):
        self.queries.append(query)
        if self.broken:
            raise LookupFailed("timeout")
        reply = {}
        for alias, login in OWNER_BLOCK.findall(query):
            self.owners_asked.append(login)
            nodes = self.owners.get(login)
            reply[alias] = None if nodes is None else {"repositories": {"nodes": nodes}}
        return reply


def repo(name, created="2020-01-01", archived=False, fork_of=None, releases=0, description=""):
    return {"nameWithOwner": name, "description": description, "createdAt": created + "T00:00:00Z",
            "isFork": fork_of is not None, "isArchived": archived,
            "parent": {"nameWithOwner": fork_of} if fork_of else None, "releases": {"totalCount": releases}}


LISTED = {"ann/listed": record(facts("ann/listed"))}


class Suggestions(unittest.TestCase):
    def test_suggests_new_and_accessibility_named_repositories(self):
        owners = {"ann": [repo("ann/listed"), repo("ann/new-thing", created="2026-10-01"), repo("ann/old-game-access", created="2024-01-01"),
                          repo("ann/old-other", created="2024-01-01"), repo("ann/ignored-one", created="2026-11-01"),
                          repo("ann/archived-access", created="2026-11-01", archived=True)]}
        lines = find_suggestions(OwnerFake(owners), LISTED, {"ann/ignored-one"}, D(27))
        self.assertEqual([l.split(".")[0] for l in lines], ["- ann/new-thing", "- ann/old-game-access"])

    def test_description_can_match(self):
        owners = {"ann": [repo("ann/thing", description="Makes Thing work with NVDA")]}
        self.assertEqual(len(find_suggestions(OwnerFake(owners), LISTED, set(), D(27))), 1)

    def test_older_than_ninety_days_and_unrelated_is_left_out(self):
        owners = {"ann": [repo("ann/thing", created="2026-08-28")]}
        self.assertEqual(find_suggestions(OwnerFake(owners), LISTED, set(), D(27)), [])

    def test_a_fork_with_nothing_of_its_own_is_never_suggested(self):
        owners = {"ann": [repo("ann/just-a-fork", created="2026-11-01", fork_of="big/game", releases=0),
                          repo("ann/fork-with-work", created="2026-11-01", fork_of="big/game", releases=0)]}
        work = lambda gh, fork, parent, named: None if fork == "ann/just-a-fork" else ForkWork("mod", 12, "2026-11-20T00:00:00Z", None)
        lines = find_suggestions(OwnerFake(owners), LISTED, set(), D(27), fork_work=work)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("- ann/fork-with-work. Fork of big/game."))

    def test_a_fork_with_releases_needs_no_comparison(self):
        owners = {"ann": [repo("ann/fork", created="2026-11-01", fork_of="big/game", releases=3)]}

        def never(*args):
            raise AssertionError("compared")

        self.assertEqual(len(find_suggestions(OwnerFake(owners), LISTED, set(), D(27), fork_work=never)), 1)

    def test_line_wording(self):
        owners = {"ann": [repo("ann/new-thing", created="2026-10-01", description="Screen reader mod for Thing")]}
        (line,) = find_suggestions(OwnerFake(owners), LISTED, set(), D(27))
        self.assertEqual(line, "- ann/new-thing. Screen reader mod for Thing. Created 1 October 2026.")

    def test_owners_come_from_current_names_and_are_asked_once(self):
        records = {"old/a": record(facts("Ann/a")), "ann/b": record(facts("Ann/b"))}
        fake = OwnerFake({"ann": []})
        find_suggestions(fake, records, set(), D(27))
        self.assertEqual(fake.owners_asked, ["ann"])

    def test_owners_are_asked_five_at_a_time(self):
        records = {"o%d/r" % i: record(facts("o%d/r" % i)) for i in range(7)}
        fake = OwnerFake({"o%d" % i: [] for i in range(7)})
        find_suggestions(fake, records, set(), D(27))
        self.assertEqual([len(OWNER_BLOCK.findall(q)) for q in fake.queries], [5, 2])

    def test_only_public_repositories_are_asked_for(self):
        fake = OwnerFake({"ann": []})
        find_suggestions(fake, LISTED, set(), D(27))
        self.assertIn("privacy: PUBLIC", fake.queries[0])

    def test_private_repositories_are_never_suggested(self):
        node = dict(repo("ann/secret-access"), isPrivate=True)
        self.assertEqual(find_suggestions(OwnerFake({"ann": [node]}), LISTED, set(), D(27)), [])

    def test_at_most_thirty(self):
        owners = {"ann": [repo("ann/new-%02d" % i, created="2026-11-01") for i in range(40)]}
        self.assertEqual(len(find_suggestions(OwnerFake(owners), LISTED, set(), D(27))), 30)

    def test_a_failed_lookup_is_raised(self):
        with self.assertRaises(LookupFailed):
            find_suggestions(OwnerFake({}, broken=True), LISTED, set(), D(27))


class Ignored(unittest.TestCase):
    def load(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "ignored.toml"
            path.write_text(text, encoding="utf-8")
            return load_ignored(path)

    def test_names_are_lowercased(self):
        self.assertEqual(self.load('ignored = ["Ann/Thing", "b/c"]\n'), {"ann/thing", "b/c"})

    def test_absent_file_is_empty(self):
        self.assertEqual(load_ignored(pathlib.Path(tempfile.gettempdir()) / "no-such-ignored.toml"), set())

    def test_bad_file_is_a_list_error(self):
        with self.assertRaises(ListError):
            self.load('ignored = "a/b"\n')
        with self.assertRaises(ListError):
            self.load('ignored = [\n')


if __name__ == "__main__":
    unittest.main()
