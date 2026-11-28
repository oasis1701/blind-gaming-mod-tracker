"""The data file and the rules for failed and missing lookups.

The data file holds the last good facts for every mod. A lookup that fails keeps them. Days are
counted in UTC calendar dates, so several runs on one day do not advance any counter.
"""

import copy
import dataclasses
import datetime
import json
import os

STALE_AFTER_DAYS = 3
MISSING_SHOWN_AFTER_DAYS = 2  # the third daily run in a row


class RunFailed(Exception):
    """Too many lookups failed. Nothing is published."""


@dataclasses.dataclass
class RunSummary:
    total: int
    failed: list[str]
    missing: list[str]
    moved: list[tuple[str, str]]
    archived: list[str]
    duplicates: list[tuple[str, str]]


def load_store(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle).get("mods", {})
    except FileNotFoundError:
        return {}


def load_generated(path):
    """The time the stored facts were written, or None."""
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle).get("generated")
    except FileNotFoundError:
        return None


def save_store(path, records, generated):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"generated": generated, "mods": records}, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    os.replace(temporary, path)


def day(text):
    return datetime.date.fromisoformat(text)


def is_stale(record, today):
    confirmed = record.get("last_confirmed")
    return bool(confirmed) and (today - day(confirmed)).days > STALE_AFTER_DAYS


def shows_missing(record, today):
    since = record.get("missing_since")
    return bool(since) and (today - day(since)).days >= MISSING_SHOWN_AFTER_DAYS


def merge(previous, fresh, order, today):
    stamp = today.isoformat()
    records = {}
    summary = RunSummary(total=len(order), failed=[], missing=[], moved=[], archived=[], duplicates=[])
    for key in order:
        value = fresh.get(key, "failed")
        before = previous.get(key)
        if isinstance(value, dict):
            records[key] = {"facts": value, "last_confirmed": stamp, "missing_since": None}
            if value["name_with_owner"].lower() != key:
                summary.moved.append((key, value["name_with_owner"]))
            old_facts = (before or {}).get("facts")
            if value.get("is_archived") and old_facts and not old_facts.get("is_archived"):
                summary.archived.append(key)
        elif value == "missing":
            if before:
                kept = copy.deepcopy(before)
                kept["missing_since"] = kept.get("missing_since") or stamp
                records[key] = kept
            else:
                records[key] = {"facts": None, "last_confirmed": None, "missing_since": stamp}
            summary.missing.append(key)
        else:
            if before:
                records[key] = copy.deepcopy(before)
            summary.failed.append(key)

    if len(summary.failed) * 5 > summary.total:
        raise RunFailed("%d of %d lookups failed" % (len(summary.failed), summary.total))

    first_with_name = {}
    for key in order:
        stored = (records.get(key) or {}).get("facts")
        if not stored:
            continue
        current = stored["name_with_owner"].lower()
        if current in first_with_name:
            summary.duplicates.append((first_with_name[current], key))
        else:
            first_with_name[current] = key
    return records, summary
