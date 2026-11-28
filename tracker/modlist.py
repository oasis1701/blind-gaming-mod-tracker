"""Reading and checking mods.toml, the hand-edited list of mods."""

import dataclasses
import re
import tomllib

REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
TEXT_FIELDS = ("name", "author", "docs", "note", "branch")
KEYS_IN_MOD = "in the mod"
KNOWN = {"repo", "link", "games", "forum", "keys", *TEXT_FIELDS}


class ListError(Exception):
    """The list file breaks a rule. The message names the entry."""


@dataclasses.dataclass(frozen=True)
class Entry:
    games: tuple[str, ...]
    repo: str | None = None
    link: str | None = None
    name: str | None = None
    author: str | None = None
    docs: str | None = None
    forum: tuple[int, ...] = ()
    note: str | None = None
    branch: str | None = None
    keys: str | None = None  # "in the mod" when the keys list is inside the mod itself

    @property
    def key(self):
        return self.repo.lower() if self.repo else self.link


def is_web_address(value):
    return value.startswith(("https://", "http://")) and len(value) > len("https://")


def load_list(path):
    label = path.name
    try:
        with open(path, "rb") as handle:
            data = tomllib.load(handle)
    except tomllib.TOMLDecodeError as error:
        raise ListError("%s is not valid TOML: %s" % (label, error)) from None
    except UnicodeDecodeError:
        raise ListError("%s is not valid UTF-8 text" % label) from None
    extra = sorted(set(data) - {"mod"})
    if extra:
        raise ListError("%s has unknown top-level key %s. Every entry starts with [[mod]]." % (label, extra[0]))
    raw = data.get("mod", [])
    if not isinstance(raw, list):
        raise ListError("%s must hold [[mod]] entries" % label)
    entries = []
    seen = {}
    for number, item in enumerate(raw, start=1):
        entry = check_entry(label, number, item)
        if entry.key in seen:
            raise ListError("%s entry %d (%s): duplicate of entry %d" % (label, number, entry.key, seen[entry.key]))
        seen[entry.key] = number
        entries.append(entry)
    return entries


def check_entry(label, number, item):
    if not isinstance(item, dict):
        raise ListError("%s entry %d: is not a table" % (label, number))
    repo, link = item.get("repo"), item.get("link")
    shown = repo if isinstance(repo, str) else link if isinstance(link, str) else "no repo or link"

    def fail(problem):
        raise ListError("%s entry %d (%s): %s" % (label, number, shown, problem))

    unknown = sorted(set(item) - KNOWN)
    if unknown:
        fail("unknown key %s. Known keys are %s." % (unknown[0], ", ".join(sorted(KNOWN))))
    if repo is not None and link is not None:
        fail("has both repo and link. Give exactly one.")
    if repo is None and link is None:
        fail("needs a repo or link")
    if repo is not None and (not isinstance(repo, str) or not REPO.match(repo)):
        fail("repo must look like owner/name")
    if link is not None and (not isinstance(link, str) or not is_web_address(link)):
        fail("link must start with https:// or http://")

    games = item.get("games")
    if not isinstance(games, list) or not games:
        fail("games must be a list with at least one game name")
    if not all(isinstance(game, str) and game.strip() for game in games):
        fail("every name in games must be non-empty text")

    for field in TEXT_FIELDS:
        value = item.get(field)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            fail("%s must be non-empty text" % field)
    if item.get("docs") is not None and not is_web_address(item["docs"]):
        fail("docs must start with https:// or http://")

    forum = item.get("forum", [])
    if not isinstance(forum, list) or not all(type(topic) is int and topic > 0 for topic in forum):
        fail("forum must be a list of topic numbers, such as [12345]")

    if item.get("keys") is not None and item["keys"] != KEYS_IN_MOD:
        fail('keys can only be "%s", for a mod whose keys list is inside the mod itself' % KEYS_IN_MOD)

    if link is not None:
        if item.get("keys") is not None:
            fail("keys can only be given for a repo entry")
        if item.get("branch") is not None:
            fail("branch can only be given for a repo entry")
        if item.get("name") is None:
            fail("a link entry needs a name")
        if item.get("author") is None:
            fail("a link entry needs an author")

    return Entry(
        repo=repo,
        link=link,
        games=tuple(games),
        forum=tuple(forum),
        keys=item.get("keys"),
        **{field: item.get(field) for field in TEXT_FIELDS},
    )
