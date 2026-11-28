"""Fetching the facts for every repo entry from GitHub's GraphQL API.

The work goes in three passes, each in batches of at most 5 repositories. A batch that fails is
asked again one repository at a time, so one slow repository does not fail its neighbours.

1. The repository's facts and its top-level file names.
2. The README text and the file names inside up to two docs folders.
3. The text of up to three general guide files from those folders.
"""

import dataclasses
import json

from tracker.docscheck import guide_candidates
from tracker.forks import own_work, readable_message
from tracker.github import LookupFailed, NotFound

BATCH = 5
DOCS_DIRS = ("docs", "doc", "documentation", "guide", "guides", "manual", "help", "wiki")
MAX_DOCS_DIRS = 2
COMMIT = "target { ... on Commit { committedDate messageHeadline messageBody } }"
TREE = "... on Tree { entries { name type } }"
BLOB = "... on Blob { text }"
FAILED = object()


@dataclasses.dataclass
class Facts:
    name_with_owner: str
    description: str
    is_fork: bool
    parent: str | None
    is_archived: bool
    last_commit: str | None
    last_commit_message: str | None
    commit_branch: str | None
    commit_count: int | None      # commits on commit_branch; None for a fork, which counts its own commits
    own_commits: int | None
    parent_last_commit: str | None
    release_tag: str | None
    release_date: str | None
    release_prerelease: bool
    release_count: int
    top_level: list[str]
    readme: str | None
    docs_files: list[str]
    guide_texts: dict[str, str]


@dataclasses.dataclass
class Outcome:
    status: str  # "ok", "missing" or "failed"
    facts: Facts | None


def quote(text):
    return json.dumps(text)


def repo_block(alias, repo, body):
    owner, name = repo.split("/", 1)
    return "%s: repository(owner: %s, name: %s) { %s }" % (alias, quote(owner), quote(name), body)


def run_pass(gh, jobs):
    """jobs maps a key to (repo, block body). Returns key -> node, None for not found, or FAILED."""
    results = {}
    keys = list(jobs)

    def ask(chunk):
        query = "query { %s }" % " ".join(repo_block("r%d" % i, jobs[k][0], jobs[k][1]) for i, k in enumerate(chunk))
        data = gh.graphql(query)
        return {k: data.get("r%d" % i) for i, k in enumerate(chunk)}

    for start in range(0, len(keys), BATCH):
        chunk = keys[start:start + BATCH]
        try:
            results.update(ask(chunk))
            continue
        except LookupFailed:
            if len(chunk) == 1:
                results[chunk[0]] = FAILED
                continue
        for key in chunk:
            try:
                results.update(ask([key]))
            except LookupFailed:
                results[key] = FAILED
    return results


def first_pass_body(entry):
    named = ""
    if entry.branch:
        named = "named: ref(qualifiedName: %s) { %s }" % (quote("refs/heads/" + entry.branch), COMMIT)
    return (
        "nameWithOwner description isFork isArchived parent { nameWithOwner } "
        "defaultBranchRef { name %s } %s "
        "latestRelease { tagName publishedAt } "
        "releases(first: 1, orderBy: {field: CREATED_AT, direction: DESC}) { totalCount nodes { tagName publishedAt isPrerelease } } "
        "root: object(expression: %s) { %s }"
        % (COMMIT, named, quote(revision(entry) + ":"), TREE)
    )


def revision(entry):
    return entry.branch or "HEAD"


def tip(ref):
    return ((ref or {}).get("target") or {}).get("committedDate")


def headline(ref):
    return readable_message((ref or {}).get("target"))


def entries_of(tree):
    return (tree or {}).get("entries") or []


def pick_readme(top_entries):
    names = [e["name"] for e in top_entries if e.get("type") == "blob" and e["name"].lower().startswith("readme")]
    for wanted in ("README.md",):
        if wanted in names:
            return wanted
    for name in names:
        if name.lower() == "readme.md":
            return name
    return names[0] if names else None


def base_facts(entry, node):
    release_node = (node.get("releases") or {})
    newest = (release_node.get("nodes") or [None])[0]
    latest = node.get("latestRelease")
    if latest:
        tag, date, pre = latest.get("tagName"), latest.get("publishedAt"), False
    elif newest:
        tag, date, pre = newest.get("tagName"), newest.get("publishedAt"), bool(newest.get("isPrerelease"))
    else:
        tag, date, pre = None, None, False
    default = node.get("defaultBranchRef")
    if entry.branch:
        last_commit, message, branch = tip(node.get("named")), headline(node.get("named")), entry.branch
    else:
        last_commit, message, branch = tip(default), headline(default), (default or {}).get("name")
    return Facts(
        name_with_owner=node["nameWithOwner"],
        description=node.get("description") or "",
        is_fork=bool(node.get("isFork")),
        parent=(node.get("parent") or {}).get("nameWithOwner"),
        is_archived=bool(node.get("isArchived")),
        last_commit=last_commit,
        last_commit_message=message,
        commit_branch=branch,
        commit_count=None,
        own_commits=None,
        parent_last_commit=None,
        release_tag=tag,
        release_date=date,
        release_prerelease=pre,
        release_count=release_node.get("totalCount") or 0,
        top_level=[e["name"] for e in entries_of(node.get("root"))],
        readme=None,
        docs_files=[],
        guide_texts={},
    )


def fetch_all(gh, entries, fork_work=own_work):
    repo_entries = [e for e in entries if e.repo]
    by_key = {e.key: e for e in repo_entries}
    outcomes = {}
    facts = {}
    readme_names = {}
    docs_dirs = {}

    first = run_pass(gh, {e.key: (e.repo, first_pass_body(e)) for e in repo_entries})
    for key, node in first.items():
        if node is FAILED:
            outcomes[key] = Outcome("failed", None)
        elif node is None:
            outcomes[key] = Outcome("missing", None)
        else:
            facts[key] = base_facts(by_key[key], node)
            top = entries_of(node.get("root"))
            readme_names[key] = pick_readme(top)
            docs_dirs[key] = [e["name"] for e in top if e.get("type") == "tree" and e["name"].lower() in DOCS_DIRS][:MAX_DOCS_DIRS]

    def fail(key):
        facts.pop(key, None)
        outcomes[key] = Outcome("failed", None)

    for key, f in list(facts.items()):
        if f.is_fork and f.parent:
            continue
        try:
            f.commit_count = gh.commit_count(f.name_with_owner, f.commit_branch)
        except NotFound:
            f.commit_count = None
        except LookupFailed:
            fail(key)

    for key, f in list(facts.items()):
        if not (f.is_fork and f.parent):
            continue
        try:
            work = fork_work(gh, f.name_with_owner, f.parent, by_key[key].branch)
        except LookupFailed:
            del facts[key]
            outcomes[key] = Outcome("failed", None)
            continue
        if work is None:
            f.last_commit, f.last_commit_message, f.commit_branch, f.own_commits = None, None, None, 0
        else:
            f.last_commit, f.commit_branch, f.own_commits = work.newest_own_commit, work.branch, work.own_commits
            f.last_commit_message = work.newest_own_message
            f.parent_last_commit = work.parent_last_commit

    second_jobs = {}
    for key in facts:
        parts = []
        rev = revision(by_key[key])
        if readme_names[key]:
            parts.append("readme: object(expression: %s) { %s }" % (quote("%s:%s" % (rev, readme_names[key])), BLOB))
        for i, folder in enumerate(docs_dirs[key]):
            parts.append("docs%d: object(expression: %s) { %s }" % (i, quote("%s:%s" % (rev, folder)), TREE))
        if parts:
            second_jobs[key] = (by_key[key].repo, " ".join(parts))
    for key, node in run_pass(gh, second_jobs).items():
        if node is FAILED or node is None:
            fail(key)
            continue
        f = facts[key]
        if readme_names[key]:
            f.readme = (node.get("readme") or {}).get("text")
        for i, folder in enumerate(docs_dirs[key]):
            f.docs_files.extend("%s/%s" % (folder, e["name"]) for e in entries_of(node.get("docs%d" % i)) if e.get("type") == "blob")

    third_jobs = {}
    picked = {}
    for key, f in facts.items():
        picked[key] = guide_candidates(f.docs_files)
        if picked[key]:
            rev = revision(by_key[key])
            third_jobs[key] = (by_key[key].repo, " ".join(
                "guide%d: object(expression: %s) { %s }" % (i, quote("%s:%s" % (rev, path)), BLOB) for i, path in enumerate(picked[key])))
    for key, node in run_pass(gh, third_jobs).items():
        if node is FAILED or node is None:
            fail(key)
            continue
        for i, path in enumerate(picked[key]):
            text = (node.get("guide%d" % i) or {}).get("text")
            if text is not None:
                facts[key].guide_texts[path] = text

    for key, f in facts.items():
        outcomes[key] = Outcome("ok", f)
    return {e.key: outcomes[e.key] for e in repo_entries}
