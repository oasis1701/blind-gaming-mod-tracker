"""Finding the branch that holds a fork's own work.

A fork's default branch often only follows its parent, and the mod lives on another branch.
Each candidate branch is compared with the parent's branch of the same name, or with the
parent's default branch when the parent has no branch of that name. The commits by which the
fork's branch is ahead are the fork's own.
"""

import dataclasses
import json
import re
import urllib.parse

from tracker.github import LookupFailed, NotFound

RECENT = 10
COMMIT = "target { ... on Commit { committedDate messageHeadline messageBody } }"
PULL_REQUEST_MERGE = re.compile(r"^Merge pull request #\d+ from ")


@dataclasses.dataclass(frozen=True)
class Candidate:
    name: str
    own_commits: int
    tip_date: str
    message: str | None = None


@dataclasses.dataclass(frozen=True)
class ForkWork:
    branch: str
    own_commits: int
    newest_own_commit: str
    parent_last_commit: str | None
    newest_own_message: str | None = None


def pick_branch(candidates):
    """The branch that has commits of its own and the most recent newest commit."""
    own = [c for c in candidates if c.own_commits > 0]
    if not own:
        return None
    return max(own, key=lambda c: (c.tip_date, c.own_commits, c.name))


def quote(text):
    return json.dumps(text)


def split(name_with_owner):
    owner, name = name_with_owner.split("/", 1)
    return owner, name


def tip(ref):
    return ((ref or {}).get("target") or {}).get("committedDate")


def readable_message(target):
    """A commit's first line. For a pull request merge, the pull request's title, which GitHub puts in the body."""
    if not target:
        return None
    first = target.get("messageHeadline")
    if first and PULL_REQUEST_MERGE.match(first):
        body = (target.get("messageBody") or "").strip()
        if body:
            return body.splitlines()[0].strip()
    return first


def headline(ref):
    return readable_message((ref or {}).get("target"))


def own_work(gh, fork, parent, named_branch):
    fork_owner, fork_name = split(fork)
    parent_owner, parent_name = split(parent)
    refs = "nodes { name %s }" % COMMIT
    named = ""
    if named_branch:
        named = "named: ref(qualifiedName: %s) { name %s }" % (quote("refs/heads/" + named_branch), COMMIT)
    first = gh.graphql(
        "query { fork: repository(owner: %s, name: %s) { "
        "defaultBranchRef { name %s } "
        'recent: refs(refPrefix: "refs/heads/", first: %d, orderBy: {field: TAG_COMMIT_DATE, direction: DESC}) { %s } '
        'access: refs(refPrefix: "refs/heads/", first: 10, query: "access") { %s } '
        'a11y: refs(refPrefix: "refs/heads/", first: 10, query: "a11y") { %s } '
        "%s } "
        "parent: repository(owner: %s, name: %s) { defaultBranchRef { name %s } } }"
        % (quote(fork_owner), quote(fork_name), COMMIT, RECENT, refs, refs, refs, named,
           quote(parent_owner), quote(parent_name), COMMIT)
    )
    fork_node, parent_node = first.get("fork"), first.get("parent")
    if fork_node is None or parent_node is None or not parent_node.get("defaultBranchRef"):
        raise LookupFailed("fork %s or its parent %s gave no data" % (fork, parent))
    parent_default = parent_node["defaultBranchRef"]["name"]
    parent_last_commit = tip(parent_node["defaultBranchRef"])

    tips = {}
    if named_branch:
        if fork_node.get("named"):
            tips[named_branch] = (tip(fork_node["named"]), headline(fork_node["named"]))
    else:
        found = [fork_node.get("defaultBranchRef")]
        for group in ("recent", "access", "a11y"):
            found.extend((fork_node.get(group) or {}).get("nodes") or [])
        for ref in found:
            if ref and ref.get("name") and ref["name"] not in tips:
                tips[ref["name"]] = (tip(ref), headline(ref))
    if not tips:
        return None

    names = list(tips)
    second = gh.graphql(
        "query { parent: repository(owner: %s, name: %s) { %s } }"
        % (quote(parent_owner), quote(parent_name),
           " ".join("b%d: ref(qualifiedName: %s) { name }" % (i, quote("refs/heads/" + n)) for i, n in enumerate(names)))
    )
    in_parent = second.get("parent")
    if in_parent is None:
        raise LookupFailed("parent %s gave no data" % parent)

    candidates = []
    for i, branch in enumerate(names):
        base = branch if in_parent.get("b%d" % i) else parent_default
        path = "repos/%s/compare/%s...%s:%s?per_page=1" % (
            parent, urllib.parse.quote(base, safe="/"), fork_owner, urllib.parse.quote(branch, safe="/"))
        try:
            ahead = gh.rest(path).get("ahead_by", 0)
        except NotFound:
            continue
        date, message = tips[branch]
        if date:
            candidates.append(Candidate(branch, ahead, date, message))

    picked = pick_branch(candidates)
    if picked is None:
        return None
    return ForkWork(picked.name, picked.own_commits, picked.tip_date, parent_last_commit, picked.message)
