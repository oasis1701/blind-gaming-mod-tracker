import unittest

from tests.fakes import D, entry, facts, record, view
from tracker.ordering import ORDERS, build_views, ranks


def order(views, name):
    r = ranks(views)[name]
    return sorted(r, key=r.get)


class Orders(unittest.TestCase):
    def test_every_order_ranks_every_mod(self):
        views = [view("a/x"), view("b/y")]
        result = ranks(views)
        self.assertEqual(tuple(result), ORDERS)
        for name in ORDERS:
            self.assertEqual(sorted(result[name].values()), [0, 1])

    def test_commit_order_newest_first_and_undetermined_last(self):
        views = [view("a", last_commit="2026-11-01T00:00:00Z"), view("b", last_commit=None), view("c", last_commit="2026-11-20T00:00:00Z")]
        self.assertEqual(order(views, "commit"), ["c", "a", "b"])

    def test_ties_are_broken_by_key(self):
        views = [view("z/same"), view("a/same")]
        self.assertEqual(order(views, "commit"), ["a/same", "z/same"])
        self.assertEqual(order(views, "name"), ["a/same", "z/same"])

    def test_release_order_puts_no_release_last_by_commit(self):
        views = [view("a", release_date=None, last_commit="2026-11-01T00:00:00Z"),
                 view("b", release_date="2026-10-01T00:00:00Z"),
                 view("c", release_date=None, last_commit="2026-11-20T00:00:00Z"),
                 view("d", release_date="2026-11-10T00:00:00Z", prerelease=True)]
        self.assertEqual(order(views, "release"), ["d", "b", "c", "a"])

    def test_name_order_ignores_case_and_accents(self):
        views = [view("a", name="pokémon Access"), view("b", name="Zelda Access"), view("c", name="Pokemon Blue"), view("d", name="arcana")]
        self.assertEqual(order(views, "name"), ["d", "a", "c", "b"])

    def test_game_order_uses_first_game_then_name(self):
        views = [view("a", games=("Zelda",), name="B"), view("b", games=("Factorio", "Zelda"), name="Z"), view("c", games=("factorio",), name="A")]
        self.assertEqual(order(views, "game"), ["c", "b", "a"])

    def test_docs_order_both_then_one_then_none_by_commit(self):
        views = [view("a", install_found=True, keys_found=False, last_commit="2026-11-20T00:00:00Z"),
                 view("b", install_found=True, keys_found=True, last_commit="2026-01-01T00:00:00Z"),
                 view("c", last_commit="2026-11-25T00:00:00Z"),
                 view("d", install_found=False, keys_found=True, last_commit="2026-11-22T00:00:00Z")]
        self.assertEqual(order(views, "docs"), ["b", "d", "a", "c"])


class BuildViews(unittest.TestCase):
    def test_build_views_defaults_and_duplicates(self):
        entries = [entry("Old/Name"), entry("new/name", name="Shown Name", author="Someone")]
        records = {"old/name": record(facts("New/Name")), "new/name": record(facts("New/Name"))}
        (only,) = build_views(entries, records, D(27))
        self.assertEqual((only.key, only.name, only.author, only.url), ("old/name", "Name", "New", "https://github.com/New/Name"))

    def test_list_fields_reach_the_view(self):
        stored = facts("o/r", is_fork=True, parent="p/q", is_archived=True, release_tag="v1", release_date="2026-11-01T00:00:00Z",
                       release_prerelease=True, mentions=["NVDA"], last_commit_message="Fix menus",
                       description="Speaks menus", commit_count=None, own_commits=54,
                       docs={"install": {"found": True, "source": "README heading"}, "keys": {"found": False, "source": ""}})
        e = entry("o/r", games=("A", "B"), name="Mod", author="Me", forum=(5,), note="A note.", docs="https://x.org/")
        (v,) = build_views([e], {"o/r": record(stored)}, D(27))
        self.assertEqual((v.name, v.author, v.games, v.note, v.docs_link), ("Mod", "Me", ("A", "B"), "A note.", "https://x.org/"))
        self.assertEqual((v.commit_message, v.description, v.commit_count, v.own_commits), ("Fix menus", "Speaks menus", None, 54))
        self.assertEqual((v.is_fork, v.fork_of, v.archived, v.release_tag, v.prerelease), (True, "p/q", True, "v1", True))
        self.assertEqual((v.install_found, v.keys_found), (True, False))

    def test_keys_inside_the_mod_count_as_found(self):
        (v,) = build_views([entry("o/r", keys="in the mod")], {"o/r": record(facts("o/r"))}, D(27))
        self.assertEqual((v.keys_found, v.keys_in_mod), (True, True))
        (plain,) = build_views([entry("o/r")], {"o/r": record(facts("o/r"))}, D(27))
        self.assertEqual((plain.keys_found, plain.keys_in_mod), (False, False))

    def test_entries_without_facts_are_left_out(self):
        entries = [entry("a/b"), entry("c/d"), entry("e/f")]
        records = {"a/b": record(facts()), "c/d": {"facts": None, "last_confirmed": None, "missing_since": "2026-11-27"}}
        self.assertEqual([v.key for v in build_views(entries, records, D(27))], ["a/b"])

    def test_views_come_in_commit_order(self):
        entries = [entry("a/b"), entry("c/d")]
        records = {"a/b": record(facts("a/b", last_commit="2026-01-01T00:00:00Z")), "c/d": record(facts("c/d"))}
        self.assertEqual([v.key for v in build_views(entries, records, D(27))], ["c/d", "a/b"])

    def test_build_views_marks_stale_and_missing(self):
        records = {"a/b": {"facts": facts(), "last_confirmed": "2026-11-20", "missing_since": "2026-11-25"}}
        (v,) = build_views([entry("a/b")], records, D(27))
        self.assertEqual((v.stale_since, v.missing_since), ("2026-11-20", "2026-11-25"))

    def test_fresh_records_are_not_marked(self):
        records = {"a/b": {"facts": facts(), "last_confirmed": "2026-11-26", "missing_since": "2026-11-26"}}
        (v,) = build_views([entry("a/b")], records, D(27))
        self.assertEqual((v.stale_since, v.missing_since), (None, None))


if __name__ == "__main__":
    unittest.main()
