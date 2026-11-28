"""Suggestions for the report: repositories from owners already in the list that the list does not hold.

The job never adds a mod. It only lists candidates, and the owner decides. A candidate is shown
when it is new or its name or description suggests an accessibility mod, and a dismissed one is
named in ignored.toml so it is not shown again.
"""

import datetime
import json
import re
import tomllib

from tracker.forks import own_work
from tracker.modlist import ListError
from tracker.render import full_date

BATCH = 5
PER_OWNER = 50
LOOK_BACK_DAYS = 90
MOST = 30
ACCESS = re.compile(r"access|a11y|blind|screen ?reader|nvda|tolk", re.I)


def load_ignored(path):
    try:
        with open(path, "rb") as handle:
            data = tomllib.load(handle)
    except FileNotFoundError:
        return set()
    except tomllib.TOMLDecodeError as error:
        raise ListError("%s is not valid TOML: %s" % (path.name, error)) from None
    names = data.get("ignored", [])
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise ListError('%s must hold one line such as ignored = ["owner/repo"]' % path.name)
    return {n.lower() for n in names}


def owners_of(records):
    owners = []
    for record in records.values():
        stored = (record or {}).get("facts")
        if stored:
            owner = stored["name_with_owner"].split("/", 1)[0].lower()
            if owner not in owners:
                owners.append(owner)
    return sorted(owners)


def ask_owners(gh, owners):
    nodes = []
    fields = "nameWithOwner description createdAt isFork isArchived isPrivate parent { nameWithOwner } releases { totalCount }"
    for start in range(0, len(owners), BATCH):
        chunk = owners[start:start + BATCH]
        query = "query { %s }" % " ".join(
            "o%d: repositoryOwner(login: %s) { repositories(first: %d, privacy: PUBLIC, ownerAffiliations: OWNER, "
            "orderBy: {field: CREATED_AT, direction: DESC}) { nodes { %s } } }" % (i, json.dumps(login), PER_OWNER, fields)
            for i, login in enumerate(chunk))
        data = gh.graphql(query)
        for i in range(len(chunk)):
            owner = data.get("o%d" % i)
            if owner:
                nodes.extend((owner.get("repositories") or {}).get("nodes") or [])
    return nodes


def plain_sentence(text):
    text = " ".join((text or "").split())
    if not text:
        return ""
    return text if text.endswith((".", "!", "?")) else text + "."


def find_suggestions(gh, records, ignored, today, fork_work=own_work):
    listed = set(records)
    for record in records.values():
        stored = (record or {}).get("facts")
        if stored:
            listed.add(stored["name_with_owner"].lower())
    since = today - datetime.timedelta(days=LOOK_BACK_DAYS)
    found = []
    for node in ask_owners(gh, owners_of(records)):
        name = node["nameWithOwner"]
        if name.lower() in listed or name.lower() in ignored or node.get("isArchived") or node.get("isPrivate"):
            continue
        created = node.get("createdAt") or ""
        is_new = bool(created) and datetime.date.fromisoformat(created[:10]) >= since
        if not (is_new or ACCESS.search(name) or ACCESS.search(node.get("description") or "")):
            continue
        parent = (node.get("parent") or {}).get("nameWithOwner")
        if node.get("isFork"):
            has_releases = ((node.get("releases") or {}).get("totalCount") or 0) > 0
            if not has_releases and not (parent and fork_work(gh, name, parent, None)):
                continue
        line = "- %s." % name
        if node.get("isFork"):
            line += " Fork of %s." % parent if parent else " Fork."
        if plain_sentence(node.get("description")):
            line += " " + plain_sentence(node.get("description"))
        if created:
            line += " Created %s." % full_date(created)
        found.append((created, name.lower(), line))
    found.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [line for _, _, line in found[:MOST]]
