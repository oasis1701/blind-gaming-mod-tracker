import pathlib
import tempfile
import unittest

from tests.fakes import D, facts
from tracker.store import RunFailed, is_stale, load_store, merge, save_store, shows_missing


class Merge(unittest.TestCase):
    def test_fresh_facts_are_stored(self):
        records, summary = merge({}, {"a/b": facts()}, ["a/b"], D(27))
        self.assertEqual(records["a/b"]["last_confirmed"], "2026-11-27")
        self.assertIsNone(records["a/b"]["missing_since"])
        self.assertEqual(records["a/b"]["facts"], facts())
        self.assertEqual((summary.total, summary.failed, summary.missing), (1, [], []))

    def test_failed_lookup_keeps_last_good_facts(self):
        old = {"a/b": {"facts": facts(), "last_confirmed": "2026-11-20", "missing_since": None}}
        records, summary = merge(old, {"a/b": "failed", "c/d": facts("c/d"), "e/f": facts("e/f"), "g/h": facts("g/h"), "i/j": facts("i/j")},
                                 ["a/b", "c/d", "e/f", "g/h", "i/j"], D(27))
        self.assertEqual(records["a/b"], old["a/b"])
        self.assertEqual(summary.failed, ["a/b"])

    def test_stale_after_more_than_three_days(self):
        record = {"facts": facts(), "last_confirmed": "2026-11-24", "missing_since": None}
        self.assertFalse(is_stale(record, D(27)))
        self.assertTrue(is_stale(record, D(28)))
        self.assertFalse(is_stale({"facts": None, "last_confirmed": None, "missing_since": "2026-11-01"}, D(28)))

    def test_missing_keeps_facts_and_remembers_the_first_date(self):
        old = {"a/b": {"facts": facts(), "last_confirmed": "2026-11-24", "missing_since": None}}
        first, _ = merge(old, {"a/b": "missing"}, ["a/b"], D(25))
        again, _ = merge(first, {"a/b": "missing"}, ["a/b"], D(25))     # a second run on the same day
        later, summary = merge(again, {"a/b": "missing"}, ["a/b"], D(27))
        self.assertEqual(later["a/b"]["missing_since"], "2026-11-25")
        self.assertEqual(later["a/b"]["facts"], facts())
        self.assertEqual(later["a/b"]["last_confirmed"], "2026-11-24")
        self.assertFalse(shows_missing(again["a/b"], D(25)))
        self.assertFalse(shows_missing(again["a/b"], D(26)))
        self.assertTrue(shows_missing(later["a/b"], D(27)))
        self.assertEqual(summary.missing, ["a/b"])

    def test_found_again_clears_missing(self):
        old = {"a/b": {"facts": facts(), "last_confirmed": "2026-11-24", "missing_since": "2026-11-25"}}
        records, _ = merge(old, {"a/b": facts()}, ["a/b"], D(27))
        self.assertIsNone(records["a/b"]["missing_since"])

    def test_missing_with_no_history_has_no_facts(self):
        records, summary = merge({}, {"a/b": "missing"}, ["a/b"], D(27))
        self.assertEqual(records["a/b"], {"facts": None, "last_confirmed": None, "missing_since": "2026-11-27"})
        self.assertEqual(summary.missing, ["a/b"])

    def test_new_entry_whose_first_lookup_fails_has_no_record(self):
        records, summary = merge({}, {"a/b": "failed", **{k: facts(k) for k in ("c/d", "e/f", "g/h", "i/j", "k/l")}},
                                 ["a/b", "c/d", "e/f", "g/h", "i/j", "k/l"], D(27))
        self.assertNotIn("a/b", records)
        self.assertEqual(summary.failed, ["a/b"])

    def test_run_fails_when_more_than_a_fifth_fail(self):
        fresh = {"a/b": "failed", "c/d": "failed", **{k: facts(k) for k in ("e/f", "g/h", "i/j", "k/l", "m/n", "o/p", "q/r")}}
        with self.assertRaises(RunFailed) as caught:
            merge({}, fresh, list(fresh), D(27))           # 2 of 9 is more than a fifth
        self.assertIn("2 of 9", str(caught.exception))
        fresh["s/t"] = facts("s/t")
        merge({}, fresh, list(fresh), D(27))               # 2 of 10 is exactly a fifth and is allowed

    def test_moved_and_archived_are_reported(self):
        old = {"a/b": {"facts": facts("a/b"), "last_confirmed": "2026-11-26", "missing_since": None}}
        _, summary = merge(old, {"a/b": facts("New-Owner/b", is_archived=True)}, ["a/b"], D(27))
        self.assertEqual(summary.moved, [("a/b", "New-Owner/b")])
        self.assertEqual(summary.archived, ["a/b"])

    def test_already_archived_is_not_reported_again(self):
        old = {"a/b": {"facts": facts(is_archived=True), "last_confirmed": "2026-11-26", "missing_since": None}}
        _, summary = merge(old, {"a/b": facts(is_archived=True)}, ["a/b"], D(27))
        self.assertEqual(summary.archived, [])

    def test_case_change_alone_is_not_a_move(self):
        _, summary = merge({}, {"a/b": facts("A/B")}, ["a/b"], D(27))
        self.assertEqual(summary.moved, [])

    def test_two_entries_that_are_one_repository(self):
        fresh = {"old/name": facts("New/Name"), "new/name": facts("New/Name")}
        _, summary = merge({}, fresh, ["old/name", "new/name"], D(27))
        self.assertEqual(summary.duplicates, [("old/name", "new/name")])

    def test_entries_removed_from_the_list_are_dropped(self):
        old = {"x/y": {"facts": facts("x/y"), "last_confirmed": "2026-11-26", "missing_since": None}}
        records, _ = merge(old, {"a/b": facts()}, ["a/b"], D(27))
        self.assertNotIn("x/y", records)


class Files(unittest.TestCase):
    def test_store_round_trip_keeps_other_alphabets(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "data" / "mods.json"
            records = {"a/b": {"facts": facts(description="Pokémon мод 🎮"), "last_confirmed": "2026-11-27", "missing_since": None}}
            save_store(path, records, "2026-11-27T05:17:00Z")
            self.assertEqual(load_store(path), records)
            self.assertIn("Pokémon мод 🎮".encode("utf-8"), path.read_bytes())
            self.assertNotIn(b"\r\n", path.read_bytes())

    def test_absent_store_is_empty(self):
        self.assertEqual(load_store(pathlib.Path(tempfile.gettempdir()) / "no-such-tracker-store.json"), {})


if __name__ == "__main__":
    unittest.main()
