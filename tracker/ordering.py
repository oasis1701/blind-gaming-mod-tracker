"""What the page shows for each mod, and its position in each sort order.

All ordering is worked out here and written into the page as rank numbers, so the browser
script only moves elements and the order is the same with or without it.
"""

import dataclasses
import datetime
import unicodedata

from tracker.store import is_stale, shows_missing

ORDERS = ("commit", "release", "name", "game", "docs")


@dataclasses.dataclass(frozen=True)
class View:
    key: str
    name: str
    author: str
    games: tuple[str, ...]
    url: str
    description: str
    last_commit: str | None
    commit_message: str | None
    commit_count: int | None
    own_commits: int | None
    release_tag: str | None
    release_date: str | None
    prerelease: bool
    install_found: bool
    keys_found: bool
    keys_in_mod: bool
    is_fork: bool
    fork_of: str | None
    archived: bool
    note: str | None
    docs_link: str | None
    stale_since: str | None
    missing_since: str | None


def fold(text):
    """Text for comparing names: no accents, no case."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def seconds(iso):
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def newest_first(iso):
    """A sort key that puts the newest date first and a missing date last."""
    return (0, -seconds(iso)) if iso else (1, 0)


def found_count(v):
    return int(v.install_found) + int(v.keys_found)


SORT_KEYS = {
    "commit": lambda v: (newest_first(v.last_commit), v.key),
    "release": lambda v: (newest_first(v.release_date), newest_first(v.last_commit), v.key),
    "name": lambda v: (fold(v.name), v.key),
    "game": lambda v: (fold(v.games[0]), fold(v.name), v.key),
    "docs": lambda v: (-found_count(v), newest_first(v.last_commit), v.key),
}


def ranks(views):
    result = {}
    for name in ORDERS:
        ordered = sorted(views, key=SORT_KEYS[name])
        result[name] = {v.key: position for position, v in enumerate(ordered)}
    return result


LINK_ORDERS = ("name", "game")
LINK_SORT_KEYS = {
    "name": lambda x: (fold(x.name), x.key),
    "game": lambda x: (fold(x.games[0]), fold(x.name), x.key),
}


def link_ranks(entries):
    """Positions of link entries in the two orders of the page for mods hosted elsewhere."""
    result = {}
    for name in LINK_ORDERS:
        ordered = sorted(entries, key=LINK_SORT_KEYS[name])
        result[name] = {x.key: position for position, x in enumerate(ordered)}
    return result


def build_views(entries, records, today):
    views = []
    seen = set()
    for entry in entries:
        if not entry.repo:
            continue
        record = records.get(entry.key)
        facts = (record or {}).get("facts")
        if not facts:
            continue
        current = facts["name_with_owner"]
        if current.lower() in seen:
            continue
        seen.add(current.lower())
        owner, repo_name = current.split("/", 1)
        docs = facts.get("docs") or {}
        views.append(View(
            key=entry.key,
            name=entry.name or repo_name,
            author=entry.author or owner,
            games=entry.games,
            url="https://github.com/" + current,
            last_commit=facts.get("last_commit"),
            commit_message=facts.get("last_commit_message"),
            description=facts.get("description") or "",
            commit_count=facts.get("commit_count"),
            own_commits=facts.get("own_commits"),
            release_tag=facts.get("release_tag"),
            release_date=facts.get("release_date"),
            prerelease=bool(facts.get("release_prerelease")),
            install_found=bool((docs.get("install") or {}).get("found")),
            keys_found=bool(entry.keys) or bool((docs.get("keys") or {}).get("found")),
            keys_in_mod=bool(entry.keys),
            is_fork=bool(facts.get("is_fork")),
            fork_of=facts.get("parent"),
            archived=bool(facts.get("is_archived")),
            note=entry.note,
            docs_link=entry.docs,
            stale_since=record["last_confirmed"] if is_stale(record, today) else None,
            missing_since=record["missing_since"] if shows_missing(record, today) else None,
        ))
    return sorted(views, key=SORT_KEYS["commit"])
