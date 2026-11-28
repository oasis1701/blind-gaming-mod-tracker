# Blind Gaming Mod Tracker implementation plan

> For agentic workers: REQUIRED SUB-SKILL. Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

Goal: Build a public, screen reader friendly site that lists accessibility mods for mainstream games with their last commit, last release and documentation facts, refreshed daily by a job on GitHub.

Architecture: A Python package reads `mods.toml`, asks the GitHub API for facts, applies the rules for forks, documentation and failed lookups, and writes finished HTML pages. A GitHub Actions workflow runs it daily, commits the data file and report, and publishes the pages to GitHub Pages. All ordering is worked out in Python and written into the page as rank numbers, so the browser script only reorders elements.

Tech stack: Python 3.12 or later with the standard library only, `unittest`, plain HTML, CSS and one script, Node's built-in test runner for the script, GitHub Actions, GitHub Pages.

Spec: `docs/superpowers/specs/2026-11-27-mod-tracker-design.md`. Read it before any task. Its section "Refinements made while planning" overrides earlier sentences where they differ.

Where the work happens: every task runs in the owner's main checkout on the `main` branch, with no worktree and no feature branch. The workflow only fires on `main`, several tasks verify against the live site, and Task 14 needs the `research/` folder that exists only there. Each task commits to `main`. Tasks 1, 10, 12 and 14 push. From Task 10 on, the job on GitHub also commits to `main`, so run `git pull --rebase` before every push.

## Tasks and owner gates at a glance

1. Walking skeleton proven on GitHub. Owner gate before the repository is created and pushed.
2. The mod list file.
3. Fork branch rule.
4. Fetching facts.
5. Documentation check.
6. Data store and failed lookup rules.
7. Sort orders.
8. Main page.
9. Sort script.
10. Build command and full workflow. Owner gate after it, which is the screen reader test of the live page.
11. Page for mods hosted elsewhere, and the about page.
12. Maintainer report.
13. Suggestions.
14. Seed list and going live. Two owner gates, the review of the least-sure entries and confirming authors of `link` entries.

The seed list comes last, after the report exists, because the report's lists of moved names and repeated repositories help with its review. The spec's build order has it one step earlier.

## Global constraints

- Python standard library only. No third-party package is imported by anything under `tracker/`.
- Every file is read and written as UTF-8 with `\n` line endings. Pass `encoding="utf-8"` and `newline="\n"` on every `open` for writing.
- `research/` is never committed. It exists only in the owner's main checkout, so no task except Task 14 may read it.
- The site loads nothing from other servers and has no analytics.
- Wording is neutral. The words undocumented, abandoned, dead and copy never appear on a page or in the report.
- Exact page strings: "Install steps found", "Install steps not found in the README or docs", "Keys list found", "Keys list not found in the README or docs", "README mentions NVDA and JAWS", "Fork of X", "Archived by its owner", "No release", "Last commit not determined", "Facts last confirmed on", "Repository not found since".
- Dates are UTC and written as `24 November 2026`.
- Each mod is a level 2 heading and no other level 2 heading appears on a page. The only ARIA is `role="status"` on the sort message and `aria-pressed` on sort buttons.
- GraphQL requests hold at most 5 repositories and never ask for commit counts.
- Thresholds: facts older than 3 days are marked, a repository missing since 2 or more days ago is marked, a run fails when more than one fifth of lookups fail, suggestions look back 90 days, the fork rule looks at 10 recent branches plus names containing `access` or `a11y`.
- Documents the owner reads (`README.md`, `REPORT.md`) use headings and plain lists, with no tables.
- Commit after every task with the message given. Never commit `_site/`.

## Review focus

These five conditions already caused trouble during the trial or follow directly from it. Each has a test in the task named.

1. Text from other people reaches the page. A game name such as `Cook, Serve, Delicious! <3 & more`, a release tag or an owner's note must appear as text and never as markup. Task 8.
2. Text that is not ASCII. `Pokémon`, a Cyrillic heading and an emoji in front of a heading must survive reading, storing and rendering on Windows and Linux. Tasks 5, 6 and 8.
3. Several runs on one UTC day. A push, a manual start and the schedule can all run on the same date, and the day counters must not advance. Task 6.
4. A reply with no data. A server error or `"data": null` for a batch must count as a failed lookup and never as a repository that does not exist. Tasks 1 and 3.
5. Two list entries that are one repository after a move. The page shows one of them and the report names both. Task 6.

---

### Task 1. Walking skeleton proven on GitHub

This task proves the three things nothing has tested yet, which are the workflow's own token reading other owners' repositories through GraphQL, the same token using the REST compare endpoint, and a Pages deploy from a workflow.

Files:
- Create: `.gitignore`, `.gitattributes`, `README.md`, `mods.toml`
- Create: `tracker/__init__.py`, `tracker/github.py`, `tracker/__main__.py`
- Create: `tests/__init__.py`, `tests/test_github.py`
- Create: `.github/workflows/update.yml`

Interfaces:
- Produces: `tracker.github.GitHub(token: str, send=None, sleep=time.sleep)`. `send(request: urllib.request.Request, timeout: float) -> tuple[int, bytes]` is injectable for tests.
- Produces: `GitHub.graphql(query: str) -> dict`, returning the reply's `data` object.
- Produces: `GitHub.rest(path: str) -> object`, a GET of `https://api.github.com/` plus `path`, returning parsed JSON.
- Produces: exceptions `LookupFailed` and `NotFound`, and `get_token() -> str`.

- [ ] Step 1. Run `git init -b main`. Make sure `.gitignore` holds the lines `research/`, `_site/`, `__pycache__/`, `*.pyc` and `HANDOFF.md`. The file may already exist. Write `.gitattributes` with the single line `* text=auto eol=lf`.

- [ ] Step 2. Write the failing tests in `tests/test_github.py`.

```python
def reply(status, body): return lambda request, timeout: (status, json.dumps(body).encode())

class GraphQL(unittest.TestCase):
    def test_returns_data(self):
        gh = GitHub("t", send=reply(200, {"data": {"r0": {"nameWithOwner": "a/b"}}}), sleep=lambda s: None)
        self.assertEqual(gh.graphql("query { x }"), {"r0": {"nameWithOwner": "a/b"}})

    def test_not_found_is_not_an_error(self):
        body = {"data": {"r0": None}, "errors": [{"type": "NOT_FOUND", "path": ["r0"]}]}
        self.assertEqual(GitHub("t", send=reply(200, body), sleep=lambda s: None).graphql("q"), {"r0": None})

    def test_null_data_is_a_failed_lookup(self):
        with self.assertRaises(LookupFailed):
            GitHub("t", send=reply(200, {"data": None, "errors": [{"message": "timeout"}]}), sleep=lambda s: None).graphql("q")

    def test_server_error_is_retried_then_fails(self):
        calls = []
        def send(request, timeout): calls.append(1); return (502, b"Bad gateway")
        with self.assertRaises(LookupFailed):
            GitHub("t", send=send, sleep=lambda s: None).graphql("q")
        self.assertEqual(len(calls), 4)

    def test_other_error_types_fail(self):
        body = {"data": {"r0": None}, "errors": [{"type": "RATE_LIMITED"}]}
        with self.assertRaises(LookupFailed):
            GitHub("t", send=reply(200, body), sleep=lambda s: None).graphql("q")

class Rest(unittest.TestCase):
    def test_404_is_not_found(self):
        with self.assertRaises(NotFound):
            GitHub("t", send=reply(404, {"message": "Not Found"}), sleep=lambda s: None).rest("repos/a/b")

    def test_sends_token_and_agent(self):
        seen = {}
        def send(request, timeout): seen.update(request.header_items()); return (200, b"{}")
        GitHub("secret", send=send, sleep=lambda s: None).rest("repos/a/b")
        self.assertEqual(seen["Authorization"], "Bearer secret")
        self.assertEqual(seen["User-agent"], "blind-gaming-mod-tracker")
```

- [ ] Step 3. Run `python -m unittest tests.test_github -v`. Expected: errors, because `tracker.github` does not exist.

- [ ] Step 4. Implement `tracker/github.py`. `graphql` POSTs to `https://api.github.com/graphql`. A call is tried 4 times in all. It fails with `LookupFailed` on a transport error, a status of 403, 429 or 500 and above, a body that is not JSON, `data` that is null, or any error whose `type` is not `NOT_FOUND`. The default `send` uses `urllib.request.urlopen` with a 30 second timeout. `get_token()` returns the first non-empty of the environment variables `TRACKER_TOKEN` and `GITHUB_TOKEN`, then the output of `gh auth token`, and exits with a one-line message if none is found.

- [ ] Step 5. Run `python -m unittest tests.test_github -v`. Expected: 7 tests pass.

- [ ] Step 6. Write `mods.toml` with this sample list. It covers a plain mod with two games, a repository with four games, a name that has moved, a fork whose work is off the default branch, and a repository with only pre-releases.

```toml
[[mod]]
repo = "oasis1701/msfs-blind-assist"
games = ["Microsoft Flight Simulator 2020", "Microsoft Flight Simulator 2024"]
forum = [59077]

[[mod]]
repo = "nuive/pokemon-access"
games = ["Pokemon Red, Blue and Yellow", "Pokemon Gold, Silver and Crystal", "Pokemon Emerald", "Pokemon FireRed and LeafGreen"]
forum = [37774]

[[mod]]
repo = "khanshoaib3/stardew-access"
games = ["Stardew Valley"]

[[mod]]
repo = "hasajaza/wesnoth"
games = ["The Battle for Wesnoth"]
forum = [61106]

[[mod]]
repo = "CG8516/PvZA11y"
games = ["Plants vs. Zombies"]
forum = [50364]
```

- [ ] Step 7. Implement `python -m tracker probe [--out DIR]` in `tracker/__main__.py`. It reads the `repo` values from `mods.toml` with `tomllib`, asks GraphQL for each one's `nameWithOwner` and default branch commit date in one request, prints one line per repository as `listed name -> current name, last commit DATE`, then calls `rest("repos/wesnoth/wesnoth/compare/master...hasajaza:wesnoth-access?per_page=1")` and prints `compare ok, ahead by N`. With `--out` it also writes `DIR/index.html` holding a level 1 heading "Blind Gaming Mod Tracker" and the five lines as a list.

- [ ] Step 8. Run `python -m tracker probe --out _site`. Expected: five lines, one of which reads `khanshoaib3/stardew-access -> stardew-access/stardew-access`, then `compare ok, ahead by` and a number above 0.

- [ ] Step 9. Write `.github/workflows/update.yml`. The action versions are the ones GitHub's Pages documentation showed on 27 November 2026.

```yaml
name: Update tracker
on:
  workflow_dispatch:
  push:
    branches: [main]
    paths: ["mods.toml", "ignored.toml", "tracker/**", "tests/**", ".github/workflows/update.yml"]
concurrency:
  group: update-tracker
  cancel-in-progress: false
jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@v6
      - run: python3 --version
      - run: python3 -m unittest discover -s tests -t .
      - run: python3 -m tracker probe --out _site
        env:
          GITHUB_TOKEN: ${{ github.token }}
          TRACKER_TOKEN: ${{ secrets.TRACKER_TOKEN }}
      - uses: actions/upload-pages-artifact@v4
        with:
          path: _site
  deploy:
    needs: build
    runs-on: ubuntu-latest
    permissions:
      pages: write
      id-token: write
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@v4
```

- [ ] Step 10. Write a short `README.md` that says what the tracker is and that the list lives in `mods.toml`. Commit everything with the message `Add walking skeleton`. Then run `git ls-files research HANDOFF.md docs/superpowers` and confirm that nothing under `research/` is listed and that `HANDOFF.md` is not listed.

- [ ] Step 11. OWNER GATE. Stop and ask the owner to confirm three things before anything leaves the machine. The repository `blind-gaming-mod-tracker` will be created as public under the owner's account. The commits carry the git author name and email, which become public, and the owner may prefer GitHub's no-reply address. The design and plan documents will be public.

- [ ] Step 12. After the owner agrees, run these.

```bash
gh repo create blind-gaming-mod-tracker --public --source . --remote origin --push
gh api -X POST "repos/{owner}/{repo}/pages" -f build_type=workflow
gh workflow run update.yml
gh run watch
```

If the second command is refused, the owner sets Settings, Pages, Source to "GitHub Actions" in the browser.

- [ ] Step 13. Verify on GitHub's side. `gh run view --log` must show the five probe lines and `compare ok` produced under the workflow's token. `gh api "repos/{owner}/{repo}/pages" --jq .html_url` gives the site address, and that page must show the five lines. If the run fails, first read which step failed. A failure in the probe step with an authorisation error means the workflow's token cannot do the lookups, and the fallback in the spec applies, which is a read-only token the owner creates and saves as the repository secret `TRACKER_TOKEN`. A failure in the upload or deploy step is a Pages or permissions problem and has nothing to do with that token. Stop and report either one to the owner.

### Task 2. The mod list file

Files:
- Create: `tracker/modlist.py`, `tests/test_modlist.py`

Interfaces:
- Produces: `Entry`, a frozen dataclass with `repo: str | None`, `link: str | None`, `games: tuple[str, ...]`, `name: str | None`, `author: str | None`, `docs: str | None`, `forum: tuple[int, ...]`, `note: str | None`, `branch: str | None`, and a property `key: str` that is `repo.lower()` for a `repo` entry and `link` for a `link` entry. Every field except `games` has a default of `None` or an empty tuple, so an entry can be built with keywords.
- Produces: `load_list(path: pathlib.Path) -> list[Entry]` and `ListError(Exception)`.

- [ ] Step 1. Write the failing tests. Each test writes TOML text to a temporary file and calls `load_list`.

```python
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

def test_reads_every_field(self):
    first, second = load(FULL)
    self.assertEqual(first.key, "example-owner/example-mod")
    self.assertEqual(first.games, ("First Game", "Pokémon Second"))
    self.assertEqual(first.forum, (12345, 12399))
    self.assertEqual(first.branch, "accessibility")
    self.assertEqual(second.key, "https://example.org/some-mod/")
    self.assertIsNone(second.repo)

def test_defaults(self):
    (entry,) = load('[[mod]]\nrepo = "a/b"\ngames = ["G"]\n')
    self.assertEqual((entry.name, entry.author, entry.docs, entry.forum, entry.note, entry.branch), (None, None, None, (), None, None))

def assert_rejected(self, text, *words):
    with self.assertRaises(ListError) as caught: load(text)
    for word in words: self.assertIn(word, str(caught.exception))
```

Add one test per line below, each calling `assert_rejected` with the text described and the words listed.

- An entry with both `repo` and `link`. Words: `entry 1`, `a/b`.
- An entry with neither. Words: `entry 1`, `repo or link`.
- `games = []`, and an entry with no `games`. Words: `games`.
- A second entry `repo = "A/B"` after `repo = "a/b"`. Words: `entry 2`, `duplicate`.
- A `link` entry with no `author`, and one with no `name`. Words: `author`, `name`.
- `repo = "not a repo"`. Words: `owner/name`.
- `forum = ["x"]`. Words: `forum`.
- An unknown key `game = "G"`. Words: `game`, `unknown`.
- `branch` on a `link` entry. Words: `branch`.
- `link = "example.org"` with no scheme. Words: `http`.
- Text that is not valid TOML. Words: `mods.toml`.

- [ ] Step 2. Run `python -m unittest tests.test_modlist -v`. Expected: errors, because the module does not exist.

- [ ] Step 3. Implement `tracker/modlist.py`. Read with `tomllib`. Every message starts with `mods.toml entry N (X)`, where N counts from 1 and X is the entry's `repo`, its `link`, or `no repo or link`. A `repo` must match `^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$`. Duplicates are compared by `key`.

- [ ] Step 4. Run `python -m unittest tests.test_modlist -v`. Expected: all pass.

- [ ] Step 5. Commit with the message `Add mod list parsing`.

### Task 3. Fork branch rule

Files:
- Create: `tracker/forks.py`, `tests/fakes.py`, `tests/test_forks.py`

Interfaces:
- Consumes: `GitHub.graphql`, `GitHub.rest`.
- Produces: `Candidate(name: str, own_commits: int, tip_date: str)` and `ForkWork(branch: str, own_commits: int, newest_own_commit: str, parent_last_commit: str | None)`.
- Produces: `pick_branch(candidates: list[Candidate]) -> Candidate | None`.
- Produces: `own_work(gh, fork: str, parent: str, named_branch: str | None) -> ForkWork | None`.

- [ ] Step 1. Write the failing tests.

```python
def test_picks_newest_branch_that_has_own_commits(self):
    picked = pick_branch([Candidate("master", 0, "2026-11-27T00:00:00Z"),
                          Candidate("wesnoth-access", 733, "2026-11-26T00:00:00Z"),
                          Candidate("old-try", 12, "2026-03-01T00:00:00Z")])
    self.assertEqual(picked.name, "wesnoth-access")

def test_none_when_no_branch_has_own_commits(self):
    self.assertIsNone(pick_branch([Candidate("master", 0, "2026-11-27T00:00:00Z")]))

def test_same_named_branch_is_compared_with_the_parents(self):
    # the fork's branch "1.14" also exists in the parent, so it is compared with the parent's "1.14"
    fake = ScriptedGitHub(
        graphql=[branches(default="master", recent=[("master", "2026-11-27"), ("1.14", "2024-08-10"), ("wesnoth-access", "2026-11-26")]),
                 parent_refs({"master": True, "1.14": True, "wesnoth-access": False})],
        rest={"repos/wesnoth/wesnoth/compare/master...hasajaza:master?per_page=1": {"ahead_by": 0},
              "repos/wesnoth/wesnoth/compare/1.14...hasajaza:1.14?per_page=1": {"ahead_by": 0},
              "repos/wesnoth/wesnoth/compare/master...hasajaza:wesnoth-access?per_page=1": {"ahead_by": 733}})
    work = own_work(fake, "hasajaza/wesnoth", "wesnoth/wesnoth", None)
    self.assertEqual((work.branch, work.own_commits, work.newest_own_commit[:10]), ("wesnoth-access", 733, "2026-11-26"))

def test_named_branch_is_the_only_candidate(self):
    fake = ScriptedGitHub(graphql=[branches(default="master", recent=[("master", "2026-11-27")], named=("mod", "2026-10-01")),
                                   parent_refs({"mod": False})],
                          rest={"repos/p/q/compare/master...o:mod?per_page=1": {"ahead_by": 5}})
    self.assertEqual(own_work(fake, "o/r", "p/q", "mod").branch, "mod")
    self.assertEqual(len(fake.rest_calls), 1)

def test_branches_found_by_name_are_candidates(self):
    # the branch is not among the recent ones and is found only by the "access" search
    fake = ScriptedGitHub(
        graphql=[branches(default="master", recent=[("master", "2026-11-27")], access=[("balloon-accessibility-framework", "2026-11-24")]),
                 parent_refs({"master": True, "balloon-accessibility-framework": False})],
        rest={"repos/p/q/compare/master...o:master?per_page=1": {"ahead_by": 0},
              "repos/p/q/compare/master...o:balloon-accessibility-framework?per_page=1": {"ahead_by": 289}})
    self.assertEqual(own_work(fake, "o/r", "p/q", None).branch, "balloon-accessibility-framework")
```

`ScriptedGitHub` lives in `tests/fakes.py`. Its `graphql` returns the scripted replies in order and its `rest` looks the path up, recording calls in `rest_calls`. `branches(...)` and `parent_refs(...)` are test helpers that build the two replies in the shapes below.

- [ ] Step 2. Run `python -m unittest tests.test_forks -v`. Expected: errors.

- [ ] Step 3. Implement `tracker/forks.py`. `own_work` makes two GraphQL calls and then one REST call per candidate.

The first call asks, in one query, for the fork's `defaultBranchRef { name target { ... on Commit { committedDate } } }`, for `recent: refs(refPrefix: "refs/heads/", first: 10, orderBy: {field: TAG_COMMIT_DATE, direction: DESC})`, for `access: refs(refPrefix: "refs/heads/", first: 10, query: "access")` and `a11y: refs(...query: "a11y")`, each with `nodes { name target { ... on Commit { committedDate } } }`, for `named: ref(qualifiedName: "refs/heads/BRANCH")` when a branch is named, and for the parent's `defaultBranchRef` with its name and commit date. The reply has the top-level keys `fork` and `parent`.

The second call asks the parent for `b0`, `b1` and so on, each `ref(qualifiedName: "refs/heads/NAME") { name }`, one per candidate. The reply has the top-level key `parent`.

Candidates are the named branch alone when one is given. Otherwise they are the default branch, the recent branches and the branches found by name, without repeats. Each is compared with `repos/{parent}/compare/{base}...{fork_owner}:{branch}?per_page=1`, where `base` is the same branch name when the parent has it and the parent's default branch otherwise. `ahead_by` is the own commit count. A `NotFound` from one comparison drops that candidate. `LookupFailed` is not caught.

- [ ] Step 4. Run `python -m unittest tests.test_forks -v`. Expected: all pass.

- [ ] Step 5. Commit with the message `Add fork branch rule`.

### Task 4. Fetching facts

Files:
- Create: `tracker/fetch.py`, `tests/test_fetch.py`
- Modify: `tests/fakes.py`

Interfaces:
- Consumes: `Entry` from Task 2, `GitHub` and `LookupFailed` from Task 1, `own_work` and `ForkWork` from Task 3.
- Produces: the dataclass `Facts` with these fields.

```python
name_with_owner: str
description: str
is_fork: bool
parent: str | None            # None when not a fork or when the parent is not visible
is_archived: bool
last_commit: str | None       # ISO date-time, None when not determined
commit_branch: str | None
own_commits: int | None       # forks only
parent_last_commit: str | None
release_tag: str | None
release_date: str | None
release_prerelease: bool
release_count: int
top_level: list[str]          # names of files and folders at the top level
readme: str | None
docs_files: list[str]         # such as "docs/keys.md"
guide_texts: dict[str, str]   # path -> text, at most 3
```

- Produces: `Outcome(status: str, facts: Facts | None)` where status is `"ok"`, `"missing"` or `"failed"`.
- Produces: `fetch_all(gh, entries: list[Entry], fork_work=own_work) -> dict[str, Outcome]`, keyed by `entry.key`, for `repo` entries only.
- Produces: `tests/fakes.py` with `FakeGitHub(repos: dict[str, dict | None], broken=(), alone_only=(), rest_replies=None)`. Its `graphql(query)` finds every `ALIAS: repository(owner: "O", name: "N")` in the query and returns `{ALIAS: repos.get("o/n")}` with the name lowercased. It raises `LookupFailed` when the query names a repository in `broken`, or names more than one repository and any of them is in `alone_only`. It records each query in `self.queries`. Its `rest(path)` returns `rest_replies[path]` or raises `NotFound`.
- Produces: `entry(repo, **fields) -> Entry` in `tests/fakes.py`, which fills `games=("G",)` unless given.
- The query format is fixed so that the fake can read it. Each repository block starts `r{i}: repository(owner: "{owner}", name: "{name}") {`. Inside a block the aliases are `root` for the top-level tree, `named` for the branch named in the entry, `readme` for the README blob, `docs0` and `docs1` for docs folder trees, and `guide0` to `guide2` for guide blobs.

- [ ] Step 1. Write the failing tests. `node(**changes)` returns a copy of this reply with changes applied. `fetch_one(node, branch=None, fork_work=None)` is a helper in the test file that fetches one entry named `example-owner/example-mod` and returns its `Outcome`.

```python
NODE = {
    "nameWithOwner": "Example-Owner/Example-Mod", "description": "A mod",
    "isFork": False, "isArchived": False, "parent": None,
    "defaultBranchRef": {"name": "main", "target": {"committedDate": "2026-11-24T10:00:00Z"}},
    "latestRelease": {"tagName": "v1.2", "publishedAt": "2026-11-10T09:00:00Z"},
    "releases": {"totalCount": 3, "nodes": [{"tagName": "v1.3-beta", "publishedAt": "2026-11-20T09:00:00Z", "isPrerelease": True}]},
    "root": {"entries": [{"name": "readme.txt", "type": "blob"}, {"name": "README.md", "type": "blob"},
                         {"name": "docs", "type": "tree"}, {"name": "src", "type": "tree"}]},
    "named": None,
    "readme": {"text": "# Example\n## Installation\n"},
    "docs0": {"entries": [{"name": "keys.md", "type": "blob"}, {"name": "guide.md", "type": "blob"}]},
    "docs1": None, "guide0": {"text": "## Keyboard commands\n"}, "guide1": None, "guide2": None,
}

def test_ok_facts(self):
    facts = fetch_one(node()).facts
    self.assertEqual(facts.name_with_owner, "Example-Owner/Example-Mod")
    self.assertEqual((facts.last_commit, facts.commit_branch), ("2026-11-24T10:00:00Z", "main"))
    self.assertEqual(facts.top_level, ["readme.txt", "README.md", "docs", "src"])
    self.assertEqual(facts.readme, "# Example\n## Installation\n")
    self.assertEqual(facts.docs_files, ["docs/keys.md", "docs/guide.md"])
    self.assertEqual(facts.guide_texts, {"docs/guide.md": "## Keyboard commands\n"})

def test_stable_release_is_preferred(self):
    facts = fetch_one(node()).facts
    self.assertEqual((facts.release_tag, facts.release_date, facts.release_prerelease, facts.release_count),
                     ("v1.2", "2026-11-10T09:00:00Z", False, 3))

def test_prerelease_only(self):
    facts = fetch_one(node(latestRelease=None)).facts
    self.assertEqual((facts.release_tag, facts.release_prerelease), ("v1.3-beta", True))

def test_no_release(self):
    facts = fetch_one(node(latestRelease=None, releases={"totalCount": 0, "nodes": []})).facts
    self.assertEqual((facts.release_tag, facts.release_date, facts.release_count), (None, None, 0))

def test_named_branch_replaces_default(self):
    facts = fetch_one(node(named={"target": {"committedDate": "2026-11-26T08:00:00Z"}}), branch="dev").facts
    self.assertEqual((facts.last_commit, facts.commit_branch), ("2026-11-26T08:00:00Z", "dev"))

def test_no_readme(self):
    facts = fetch_one(node(root={"entries": [{"name": "src", "type": "tree"}]}, readme=None, docs0=None, guide0=None)).facts
    self.assertEqual((facts.readme, facts.docs_files, facts.guide_texts), (None, [], {}))

def test_missing_and_failed_are_different(self):
    entries = [entry("gone/gone"), entry("broken/broken")]
    out = fetch_all(FakeGitHub({"gone/gone": None}, broken={"broken/broken"}), entries)
    self.assertEqual((out["gone/gone"].status, out["broken/broken"].status), ("missing", "failed"))

def test_a_bad_batch_is_retried_one_by_one(self):
    names = ["o/r%d" % i for i in range(7)]
    fake = FakeGitHub({n: node(nameWithOwner=n) for n in names}, alone_only={"o/r3"})
    out = fetch_all(fake, [entry(n) for n in names])
    self.assertTrue(all(o.status == "ok" for o in out.values()))
    self.assertLessEqual(max(q.count("repository(owner:") for q in fake.queries), 5)

def test_fork_uses_fork_work(self):
    work = ForkWork(branch="accessibility", own_commits=54, newest_own_commit="2026-10-30T00:00:00Z", parent_last_commit="2026-11-25T00:00:00Z")
    facts = fetch_one(node(isFork=True, parent={"nameWithOwner": "p/q"}), fork_work=lambda gh, fork, parent, named: work).facts
    self.assertEqual((facts.parent, facts.last_commit, facts.commit_branch, facts.own_commits), ("p/q", "2026-10-30T00:00:00Z", "accessibility", 54))

def test_fork_with_no_own_commits(self):
    facts = fetch_one(node(isFork=True, parent={"nameWithOwner": "p/q"}), fork_work=lambda *a: None).facts
    self.assertEqual((facts.last_commit, facts.own_commits), (None, 0))

def test_fork_whose_parent_is_gone(self):
    facts = fetch_one(node(isFork=True, parent=None)).facts
    self.assertEqual((facts.is_fork, facts.parent, facts.last_commit), (True, None, "2026-11-24T10:00:00Z"))
```

- [ ] Step 2. Run `python -m unittest tests.test_fetch -v`. Expected: errors, because the modules do not exist.

- [ ] Step 3. Add `FakeGitHub` and `entry` to `tests/fakes.py` and implement `tracker/fetch.py`. The work goes in three passes, each in batches of at most 5 with a one-at-a-time retry when a batch raises `LookupFailed`. The first pass asks for the facts and the `root` tree. Its release fields are `latestRelease { tagName publishedAt }` and `releases(first: 1, orderBy: {field: CREATED_AT, direction: DESC}) { totalCount nodes { tagName publishedAt isPrerelease } }`. The second pass asks for the README blob text with `object(expression: "HEAD:NAME") { ... on Blob { text } }` and for the trees of at most two top-level folders named docs, doc, documentation, guide, guides, manual, help or wiki. The README is the top-level file whose name starts with `readme`, any case, preferring `README.md`. The third pass asks for the text of the files that `docscheck.guide_candidates` picks. Until Task 5 exists, pick files in a docs folder whose base name is `guide.md`, `manual.md` or `readme.md`. A repository that fails in any pass has the outcome `"failed"`.

- [ ] Step 4. Run `python -m unittest tests.test_fetch -v`. Expected: all pass.

- [ ] Step 5. Commit with the message `Add fact fetching`.

### Task 5. Documentation check

Files:
- Create: `tracker/docscheck.py`, `tests/test_docscheck.py`, `tests/fixtures/readmes/` with the files listed in step 1
- Modify: `tracker/fetch.py` to pick guide files with `guide_candidates`

Interfaces:
- Produces: `Part(found: bool, source: str)` and `DocsResult(install: Part, keys: Part)`.
- Produces: `headings(text: str) -> list[str]`.
- Produces: `check_docs(readme: str | None, top_level: list[str], docs_files: list[str], guide_texts: dict[str, str], docs_link: str | None) -> DocsResult`.
- Produces: `mentions(text: str | None) -> list[str]`.
- Produces: `guide_candidates(docs_files: list[str]) -> list[str]`, at most 3 paths.
- `source` is one of `"list link"`, `"README heading"`, `"file NAME"`, `"guide NAME"` or `""` when not found.

- [ ] Step 1. Write the fixtures. They are written for these tests and copy heading patterns seen in the trial. No text is taken from anyone's README. Each line gives the file, what it holds, and the expected result as install then keys.

- `standard.md`. Headings `# Example Access`, `## Installation`, `## Controls`, `## Known issues`. Found, found.
- `caps.md`. Headings `# WHAT THIS IS`, `# WHAT YOU NEED`, `# SETTING IT UP`, `# MOD KEYS`. Found, found.
- `emoji.md`. Headings `## ⬇️ Download & Install`, `## 🎮 Controls`. Found, found.
- `bold.md`. No `#` lines. The lines `**Installation**` and `**Keyboard shortcuts:**` each stand alone. Found, found.
- `setext.md`. `Getting started` underlined with `===`, `Hotkeys` underlined with `---`. Found, found.
- `html.md`. `<h2>Quick start</h2>` and `<h2>Key bindings</h2>`. Found, found.
- `no-headings.txt`. Three paragraphs of plain prose that mention installing and pressing F1, with no headings. Not found, not found.
- `spanish.md`. Headings `## Instalación` and `## Teclas`. Not found, not found.
- `cyrillic.md`. Headings `## Установка` and `## Keys`. Not found, found.
- `tiny.md`. The single line `# Example`. Not found, not found.
- `developer.md`. Headings `## Building`, `## Repository layout`, `## Contributing`. Not found, not found.
- `install-only.md`. Headings `## How to install`, `## Features`. Found, not found.
- `developer-setup.md`. Headings `## Development setup`, `## Building the installer`, `## Install (from source)`, `## Command-line options`, `## Uninstalling`, `## Key components`. Not found, not found.

- [ ] Step 2. Write the failing tests.

```python
EXPECTED = {"standard.md": (True, True), "caps.md": (True, True), "emoji.md": (True, True), "bold.md": (True, True),
            "setext.md": (True, True), "html.md": (True, True), "no-headings.txt": (False, False),
            "spanish.md": (False, False), "cyrillic.md": (False, True), "tiny.md": (False, False),
            "developer.md": (False, False), "install-only.md": (True, False), "developer-setup.md": (False, False)}

def test_fixtures(self):
    for name, (install, keys) in EXPECTED.items():
        with self.subTest(name):
            result = check_docs(read_fixture(name), [], [], {}, None)
            self.assertEqual((result.install.found, result.keys.found), (install, keys))

def test_heading_source(self):
    self.assertEqual(check_docs(read_fixture("standard.md"), [], [], {}, None).install.source, "README heading")

def test_no_readme(self):
    result = check_docs(None, [], [], {}, None)
    self.assertEqual((result.install, result.keys), (Part(False, ""), Part(False, "")))

def test_keys_in_a_docs_file(self):
    result = check_docs(read_fixture("install-only.md"), [], ["docs/keys.md", "docs/game-api.md"], {}, None)
    self.assertEqual(result.keys, Part(True, "file docs/keys.md"))

def test_install_file_at_top_level_must_be_a_document(self):
    result = check_docs(read_fixture("tiny.md"), ["install.ps1", "INSTALL.md"], [], {}, None)
    self.assertEqual(result.install, Part(True, "file INSTALL.md"))
    self.assertFalse(check_docs(read_fixture("tiny.md"), ["install.ps1"], [], {}, None).install.found)

def test_developer_files_do_not_count(self):
    result = check_docs(read_fixture("tiny.md"), [], ["docs/setup-guide.md", "docs/installer.md", "docs/installer_plan.md", "docs/keyboard-unbuilt.md"], {}, None)
    self.assertEqual((result.install.found, result.keys.found), (False, False))

def test_keys_file_with_a_known_ending(self):
    self.assertTrue(check_docs(None, [], ["docs/keyboard-shortcuts.md"], {}, None).keys.found)

def test_guide_heading(self):
    result = check_docs(read_fixture("tiny.md"), [], ["docs/guide.md"], {"docs/guide.md": "## Keyboard commands\n"}, None)
    self.assertEqual(result.keys, Part(True, "guide docs/guide.md"))

def test_list_link_counts_for_both(self):
    result = check_docs(None, [], [], {}, "https://example.org/guide")
    self.assertEqual((result.install, result.keys), (Part(True, "list link"), Part(True, "list link")))

def test_mentions(self):
    text = "Works with NVDA and jaws. The narrator of the story is not Narrator. Uses SAPI."
    self.assertEqual(mentions(text), ["NVDA", "JAWS", "Narrator", "SAPI"])
    self.assertEqual(mentions("The game has an orca in it."), [])
    self.assertEqual(mentions(None), [])

def test_guide_candidates(self):
    files = ["docs/game-api.md", "docs/guide.md", "docs/Manual.md", "guide/readme.md", "docs/usage.md", "docs/index.md"]
    self.assertEqual(guide_candidates(files), ["docs/guide.md", "docs/Manual.md", "guide/readme.md"])
```

- [ ] Step 3. Run `python -m unittest tests.test_docscheck -v`. Expected: errors.

- [ ] Step 4. Implement `tracker/docscheck.py` with these fixed word lists. A heading is a line starting with 1 to 6 `#` characters, a line that is only bold text with an optional trailing colon, a line underlined with `=` or three or more `-`, or the text of an HTML `h1` to `h6`.

```python
DEV_HEADING = re.compile(r"\b(build|builds|building|built|source|develop\w*|compil\w*|contribut\w*|toolchain|sdk|command[- ]line)\b", re.I)
INSTALL_HEADING = re.compile(r"(?<!un)install|set\s?up|setting (it )?up|getting started|quick\s?start|download", re.I)
KEYS_HEADING = re.compile(r"\bkeys\b|hotkey|shortcut|\bcontrols\b|keybind|key ?bind|keyboard|\bbindings\b|\bkey (list|map|mapping|reference|commands?|layout|configuration)", re.I)
INSTALL_FILE = re.compile(r"^(install|installation|installing|setup|getting-started)\.(md|txt|html?)$", re.I)
KEYS_FILE = re.compile(r"^(keys|controls|keybindings|keybinds|key-bindings|hotkeys|shortcuts|keyboard)(-(keys|shortcuts|actions|play|list|reference|and-input))?\.(md|txt|html?)$", re.I)
GUIDE_FILE = re.compile(r"^(guide|user-guide|userguide|manual|readme|usage|how-to-play|index)\.(md|txt)$", re.I)
MENTIONS = [("NVDA", r"\bnvda\b", re.I), ("JAWS", r"\bjaws\b", re.I), ("Narrator", r"\bNarrator\b", 0),
            ("VoiceOver", r"\bvoice\s?over\b", re.I), ("Orca", r"\bOrca\b", 0), ("TalkBack", r"\btalk\s?back\b", re.I),
            ("ZDSR", r"\bzdsr\b", re.I), ("SAPI", r"\bsapi\b", re.I)]
```

A heading that matches `DEV_HEADING` never counts for either part. The file patterns are matched against the base name. The order of checks for each part is list link, README heading, file name, guide heading.

These patterns were measured on the trial's 213 READMEs, where they find install steps in 166 and a keys list in 129. A looser first pair found 169 and 140. Every extra match was a developer section or an unrelated heading, such as "Build the installer", "Uninstall notes" and "Key components". `setup-guide.md` is left out of `INSTALL_FILE` because all 9 repositories that have one took it from a shared modding template written for developers. `mentions` reads the README only and returns names in the order of `MENTIONS`.

- [ ] Step 5. Run `python -m unittest tests.test_docscheck tests.test_fetch -v`. Expected: all pass.

- [ ] Step 6. Commit with the message `Add documentation check`.

### Task 6. Data store and failed lookup rules

Files:
- Create: `tracker/store.py`, `tests/test_store.py`

Interfaces:
- Consumes: nothing from the network. Facts arrive as plain dicts.
- Produces: `load_store(path) -> dict[str, dict]`, which returns `{}` when the file is absent, and `save_store(path, records: dict[str, dict], generated: str) -> None`. The file is `{"generated": "...", "mods": {key: record}}`, written with `ensure_ascii=False`, `indent=1` and sorted keys.
- A record is `{"facts": dict | None, "last_confirmed": "YYYY-MM-DD" | None, "missing_since": "YYYY-MM-DD" | None}`. `facts` is `dataclasses.asdict(Facts)` without `readme` and `guide_texts`, plus `"docs": {"install": {"found": bool, "source": str}, "keys": {...}}` and `"mentions": [str]`.
- Produces: `merge(previous: dict[str, dict], fresh: dict[str, dict | str], order: list[str], today: datetime.date) -> tuple[dict[str, dict], RunSummary]`. A `fresh` value is a facts dict, or the string `"missing"` or `"failed"`. `order` is the list keys in list order.
- Produces: `RunSummary` with `total: int`, `failed: list[str]`, `missing: list[str]`, `moved: list[tuple[str, str]]`, `archived: list[str]`, `duplicates: list[tuple[str, str]]`.
- Produces: `RunFailed(Exception)`, `is_stale(record, today) -> bool` and `shows_missing(record, today) -> bool`.
- Produces: test helpers in `tests/fakes.py`. `facts(name="a/b", **changes)` builds a stored facts dict with plain defaults, `record(facts, last_confirmed="2026-11-27", missing_since=None)` builds a record, `D(n)` is `date(2026, 11, n)` and `NOW` is `datetime(2026, 11, 27, 5, 17, tzinfo=timezone.utc)`.

- [ ] Step 1. Write the failing tests.

```python
def test_fresh_facts_are_stored(self):
    records, summary = merge({}, {"a/b": facts()}, ["a/b"], D(27))
    self.assertEqual(records["a/b"]["last_confirmed"], "2026-11-27")
    self.assertIsNone(records["a/b"]["missing_since"])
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

def test_missing_keeps_facts_and_remembers_the_first_date(self):
    old = {"a/b": {"facts": facts(), "last_confirmed": "2026-11-24", "missing_since": None}}
    first, _ = merge(old, {"a/b": "missing"}, ["a/b"], D(25))
    again, _ = merge(first, {"a/b": "missing"}, ["a/b"], D(25))     # a second run on the same day
    later, summary = merge(again, {"a/b": "missing"}, ["a/b"], D(27))
    self.assertEqual(later["a/b"]["missing_since"], "2026-11-25")
    self.assertEqual(later["a/b"]["facts"], facts())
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

def test_run_fails_when_more_than_a_fifth_fail(self):
    fresh = {"a/b": "failed", "c/d": "failed", **{k: facts(k) for k in ("e/f", "g/h", "i/j", "k/l", "m/n", "o/p", "q/r")}}
    with self.assertRaises(RunFailed):
        merge({}, fresh, list(fresh), D(27))           # 2 of 9 is more than a fifth
    fresh["s/t"] = facts("s/t")
    merge({}, fresh, list(fresh), D(27))               # 2 of 10 is exactly a fifth and is allowed

def test_moved_and_archived_are_reported(self):
    old = {"a/b": {"facts": facts("a/b"), "last_confirmed": "2026-11-26", "missing_since": None}}
    _, summary = merge(old, {"a/b": facts("New-Owner/b", is_archived=True)}, ["a/b"], D(27))
    self.assertEqual(summary.moved, [("a/b", "New-Owner/b")])
    self.assertEqual(summary.archived, ["a/b"])

def test_two_entries_that_are_one_repository(self):
    fresh = {"old/name": facts("New/Name"), "new/name": facts("New/Name")}
    _, summary = merge({}, fresh, ["old/name", "new/name"], D(27))
    self.assertEqual(summary.duplicates, [("old/name", "new/name")])

def test_entries_removed_from_the_list_are_dropped(self):
    old = {"x/y": {"facts": facts("x/y"), "last_confirmed": "2026-11-26", "missing_since": None}}
    records, _ = merge(old, {"a/b": facts()}, ["a/b"], D(27))
    self.assertNotIn("x/y", records)

def test_store_round_trip_keeps_other_alphabets(self):
    records = {"a/b": {"facts": facts(description="Pokémon мод 🎮"), "last_confirmed": "2026-11-27", "missing_since": None}}
    save_store(path, records, "2026-11-27T05:17:00Z")
    self.assertEqual(load_store(path), records)
    self.assertIn("Pokémon мод 🎮".encode("utf-8"), path.read_bytes())
    self.assertNotIn(b"\r\n", path.read_bytes())
```

- [ ] Step 2. Run `python -m unittest tests.test_store -v`. Expected: errors.

- [ ] Step 3. Implement `tracker/store.py`. A move is reported when the fresh `name_with_owner`, lowercased, differs from the key. Archived is reported when the fresh facts are archived and the previous facts were not. `is_stale` is true when today is more than 3 days after `last_confirmed`. `shows_missing` is true when `missing_since` is set and today is 2 or more days after it. `RunFailed` is raised when `failed * 5 > total`.

- [ ] Step 4. Run `python -m unittest tests.test_store -v`. Expected: all pass.

- [ ] Step 5. Commit with the message `Add data store and lookup rules`.

### Task 7. Sort orders

Files:
- Create: `tracker/ordering.py`, `tests/test_ordering.py`

Interfaces:
- Consumes: `Entry`, store records, `is_stale`, `shows_missing`.
- Produces: the dataclass `View` with `key`, `name`, `author`, `games: tuple[str, ...]`, `url`, `last_commit: str | None`, `release_tag: str | None`, `release_date: str | None`, `prerelease: bool`, `install_found: bool`, `keys_found: bool`, `mentions: list[str]`, `is_fork: bool`, `fork_of: str | None`, `archived: bool`, `note: str | None`, `forum: tuple[int, ...]`, `docs_link: str | None`, `stale_since: str | None`, `missing_since: str | None`.
- Produces: `build_views(entries: list[Entry], records: dict[str, dict], today: date) -> list[View]`. It covers `repo` entries that have facts, leaves out an entry whose current repository name an earlier entry already has, and returns them in last commit order.
- Produces: `ORDERS = ("commit", "release", "name", "game", "docs")` and `ranks(views: list[View]) -> dict[str, dict[str, int]]`, giving each mod's position in each order, counted from 0.

- [ ] Step 1. Write the failing tests. `view(key, **fields)` goes in `tests/fakes.py`. It takes `name` from the part of the key after the slash and `author` from the part before it, or the whole key when there is no slash. Its other defaults are `games=("Example Game",)`, `url="https://github.com/" + key`, `last_commit="2026-11-24T10:00:00Z"`, no release, nothing found and no mentions.

```python
def order(views, name): r = ranks(views)[name]; return sorted(r, key=r.get)

def test_commit_order_newest_first_and_undetermined_last(self):
    views = [view("a", last_commit="2026-11-01T00:00:00Z"), view("b", last_commit=None), view("c", last_commit="2026-11-20T00:00:00Z")]
    self.assertEqual(order(views, "commit"), ["c", "a", "b"])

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

def test_build_views_defaults_and_duplicates(self):
    entries = [entry("Old/Name"), entry("new/name", name="Shown Name", author="Someone")]
    records = {"old/name": record(facts("New/Name")), "new/name": record(facts("New/Name"))}
    (only,) = build_views(entries, records, D(27))
    self.assertEqual((only.key, only.name, only.author, only.url), ("old/name", "Name", "New", "https://github.com/New/Name"))

def test_build_views_marks_stale_and_missing(self):
    records = {"a/b": {"facts": facts(), "last_confirmed": "2026-11-20", "missing_since": "2026-11-25"}}
    (v,) = build_views([entry("a/b")], records, D(27))
    self.assertEqual((v.stale_since, v.missing_since), ("2026-11-20", "2026-11-25"))
```

- [ ] Step 2. Run `python -m unittest tests.test_ordering -v`. Expected: errors.

- [ ] Step 3. Implement `tracker/ordering.py`. The default name is the repository part of `name_with_owner` and the default author is its owner part. Name and game comparisons use `unicodedata.normalize("NFKD", text)` with combining marks removed, then `casefold()`. Every order breaks remaining ties by key, so the result is the same on every run. `stale_since` is `last_confirmed` when `is_stale` is true and `missing_since` is set only when `shows_missing` is true.

- [ ] Step 4. Run `python -m unittest tests.test_ordering -v`. Expected: all pass.

- [ ] Step 5. Commit with the message `Add sort orders`.

### Task 8. Main page

Files:
- Create: `tracker/render.py`, `tracker/site/style.css`, `tests/test_render.py`

Interfaces:
- Consumes: `View`, `ranks`, `ORDERS`.
- Produces: `full_date(iso: str) -> str`, giving `24 November 2026`.
- Produces: `mod_facts(view: View) -> str`, the inner HTML of the facts paragraph.
- Produces: `render_index(views: list[View], generated: datetime) -> str`.
- Produces: `write_site(out_dir: Path, pages: dict[str, str]) -> None`, which writes each page and copies `style.css` and `tracker.js` from `tracker/site/` when they exist.

- [ ] Step 1. Write the failing tests. `parse(html)` is a small `html.parser.HTMLParser` subclass in the test file. It offers `attrs(tag, **match)` for the attribute dicts of matching start tags, `all_attrs()` for every start tag's attributes, `texts(tag)` for the text inside each such element, and `all_text()`. `text_of(html)` strips tags, unescapes entities and collapses spaces.

```python
def test_facts_sentence_for_a_full_entry(self):
    v = view("o/r", games=("Example Game",), last_commit="2026-11-24T10:00:00Z", release_tag="1.2", release_date="2026-11-10T09:00:00Z",
             install_found=True, keys_found=False, mentions=["NVDA", "JAWS"], is_fork=True, fork_of="other-owner/other-repo",
             forum=(12345,), docs_link="https://example.org/guide")
    self.assertEqual(text_of(mod_facts(v)),
        "For Example Game. Last commit 24 November 2026. Last release 1.2, 10 November 2026. Install steps found. "
        "Keys list not found in the README or docs. README mentions NVDA and JAWS. Fork of other-owner/other-repo. Forum topic. Guide.")
    self.assertIn('<time datetime="2026-11-24T10:00:00Z">24 November 2026</time>', mod_facts(v))
    self.assertIn('href="https://forum.audiogames.net/topic/12345/"', mod_facts(v))

def test_facts_sentence_variants(self):
    cases = [(dict(games=("A", "B", "C")), "For A, B and C."),
             (dict(release_tag=None, release_date=None), "No release."),
             (dict(release_tag="0.9", release_date="2026-11-24T00:00:00Z", prerelease=True), "Last release 0.9, 24 November 2026, pre-release."),
             (dict(last_commit=None), "Last commit not determined."),
             (dict(install_found=True, keys_found=True), "Install steps found. Keys list found."),
             (dict(mentions=["NVDA"]), "README mentions NVDA."),
             (dict(mentions=["NVDA", "JAWS", "SAPI"]), "README mentions NVDA, JAWS and SAPI."),
             (dict(is_fork=True, fork_of=None), "Fork."),
             (dict(archived=True), "Archived by its owner."),
             (dict(stale_since="2026-11-20"), "Facts last confirmed on 20 November 2026."),
             (dict(missing_since="2026-11-25"), "Repository not found since 25 November 2026."),
             (dict(forum=(1, 2)), "Forum topic 1. Forum topic 2."),
             (dict(note="Continues an earlier mod."), "Continues an earlier mod.")]
    for fields, expected in cases:
        with self.subTest(expected): self.assertIn(expected, text_of(mod_facts(view("o/r", **fields))))
    self.assertNotIn("README mentions", text_of(mod_facts(view("o/r", mentions=[]))))

def test_other_peoples_text_is_escaped(self):
    v = view("o/r", name='Cook, Serve <3 & "more"', author="A<b>", games=("G <script>alert(1)</script>",),
             release_tag="<img src=x>", release_date="2026-11-24T00:00:00Z", note="5 > 4 & so on")
    page = render_index([v], NOW)
    self.assertNotIn("<script>alert", page)
    self.assertNotIn("<img", page)
    self.assertIn("Cook, Serve &lt;3 &amp; &quot;more&quot;, by A&lt;b&gt;", page)

def test_page_structure(self):
    views = [view("a/one", name="One"), view("b/two", name="Two", last_commit="2026-11-01T00:00:00Z")]
    doc = parse(render_index(views, NOW))
    self.assertEqual(doc.attrs("html")[0]["lang"], "en")
    self.assertEqual(doc.texts("h1"), ["Blind Gaming Mod Tracker"])
    self.assertEqual(doc.texts("h2"), ["One, by a", "Two, by b"])
    self.assertEqual(doc.texts("legend"), ["Sort order"])
    self.assertEqual(doc.texts("button"), ["Sort by last commit", "Sort by last release", "Sort by name", "Sort by game", "Sort by documentation"])
    self.assertEqual([b.get("data-order") for b in doc.attrs("button")], list(ORDERS))
    self.assertEqual([b.get("aria-pressed") for b in doc.attrs("button")], ["true", "false", "false", "false", "false"])
    self.assertEqual(len([a for a in doc.all_attrs() if "role" in a]), 1)
    self.assertEqual(doc.attrs("p", id="sort-status")[0]["role"], "status")
    self.assertTrue(all(k in doc.attrs("article")[0] for k in ("data-rank-commit", "data-rank-release", "data-rank-name", "data-rank-game", "data-rank-docs")))
    self.assertIn("2 mods listed. Facts refreshed", doc.all_text())
    self.assertIn("27 November 2026 at 05:17 UTC", doc.all_text())
    self.assertEqual([a["href"] for a in doc.attrs("a") if a["href"].endswith(".html")], ["elsewhere.html", "about.html"])
    self.assertEqual([a["src"] for a in doc.attrs("script")], ["tracker.js"])
    self.assertEqual([a["href"] for a in doc.attrs("link")], ["style.css"])

def test_page_bytes_are_utf8_with_unix_endings(self):
    write_site(tmp, {"index.html": render_index([view("o/r", name="Pokémon Access", games=("Покемон 🎮",))], NOW)})
    data = (tmp / "index.html").read_bytes()
    self.assertIn("Pokémon Access".encode("utf-8"), data)
    self.assertNotIn(b"\r\n", data)
```

- [ ] Step 2. Run `python -m unittest tests.test_render -v`. Expected: errors.

- [ ] Step 3. Implement `tracker/render.py` and `tracker/site/style.css`. The page layout is fixed as follows. The body starts with a skip link "Skip to the list of mods" to `#mods`. A `header` holds the `h1`, an introduction paragraph, and a paragraph "N mods listed. Facts refreshed" with a `time` element. A `nav` holds a list with the links "Mods hosted elsewhere" to `elsewhere.html` and "About this tracker" to `about.html`. `main id="mods"` holds a `fieldset id="sort-buttons"` with the attribute `hidden`, the legend "Sort order" and the five buttons, then `<p id="sort-status" role="status"></p>`, then `div id="mod-list"` with one `article` per mod. Each `article` has `data-key` and the five `data-rank-` attributes, an `h2` holding a link to the repository with the text "Name, by Author", and one `p` from `mod_facts`. The page ends with `<script src="tracker.js" defer></script>`. Every value goes through `html.escape`. The stylesheet gives a visible focus outline, follows `prefers-color-scheme`, sets no fixed font sizes in pixels and uses no web fonts.

- [ ] Step 4. Run `python -m unittest tests.test_render -v`. Expected: all pass.

- [ ] Step 5. Commit with the message `Add main page`.

### Task 9. Sort script

Files:
- Create: `tracker/site/tracker.js`, `tests/js/tracker.test.js`, `tests/browser_check.py`

Interfaces:
- Consumes: the markup from Task 8.
- Produces: `relativeAge(isoDate, now)` and `statusText(order, count)`, exported with `module.exports` when `module` exists.
- In a page it does the following. On load it removes `hidden` from `#sort-buttons`, appends the relative age after each `time` inside `#mod-list`, and applies the order named by `?sort=` without announcing it. A press on a sort button reorders the `article` elements by that order's rank, sets `aria-pressed`, writes `statusText` into `#sort-status`, keeps focus on the button, and replaces the address with `?sort=ORDER` (or no query for `commit`).

- [ ] Step 1. Write the failing tests in `tests/js/tracker.test.js` with `node:test` and `node:assert`.

```js
const { relativeAge, statusText } = require("../../tracker/site/tracker.js");
const now = new Date("2026-11-27T12:00:00Z");
test("relative age", () => {
  assert.equal(relativeAge("2026-11-27T01:00:00Z", now), "today");
  assert.equal(relativeAge("2026-11-26T23:00:00Z", now), "yesterday");
  assert.equal(relativeAge("2026-11-24T10:00:00Z", now), "3 days ago");
  assert.equal(relativeAge("2026-11-13T12:00:00Z", now), "2 weeks ago");
  assert.equal(relativeAge("2026-09-01T00:00:00Z", now), "2 months ago");
  assert.equal(relativeAge("2024-11-01T00:00:00Z", now), "2 years ago");
  assert.equal(relativeAge("2026-11-28T09:00:00Z", now), "today");   // a clock that runs ahead
});
test("status text", () => {
  assert.equal(statusText("release", 223), "Sorted by last release, newest first. 223 mods.");
  assert.equal(statusText("commit", 1), "Sorted by last commit, newest first. 1 mod.");
  assert.equal(statusText("name", 5), "Sorted by name, A to Z. 5 mods.");
  assert.equal(statusText("game", 5), "Sorted by game, A to Z. 5 mods.");
  assert.equal(statusText("docs", 5), "Sorted by documentation, most complete first. 5 mods.");
});
```

- [ ] Step 2. Run `node --test tests/js/`. Expected: failure, because the file does not exist.

- [ ] Step 3. Implement `tracker/site/tracker.js`. Age is counted in whole UTC calendar days. 0 or less is "today", 1 is "yesterday", 2 to 13 is "N days ago", 14 to 59 is "N weeks ago" using whole weeks, 60 to 729 is "N months ago" using days divided by 30, and 730 or more is "N years ago" using days divided by 365. The relative age is added as a text node `, 3 days ago` straight after the `time` element. The page code runs only when `document` exists.

- [ ] Step 4. Run `node --test tests/js/`. Expected: 2 tests pass.

- [ ] Step 5. Write `tests/browser_check.py`, a script that is run by hand and is not part of `unittest` discovery. It builds a page from three made-up views into a temporary folder, opens it with Playwright's sync API from a `file://` address, and asserts each of these, printing one line per check.

- The sort fieldset is visible.
- After a click on "Sort by name", the `h2` texts are in A to Z order, that button has `aria-pressed="true"`, the others have `"false"`, `#sort-status` reads "Sorted by name, A to Z. 3 mods.", the focused element is that button, and the address ends with `?sort=name`.
- After a reload of that address, the order is still A to Z and `#sort-status` is empty.
- A paragraph contains ", " followed by "ago" or "today" or "yesterday" after its date.
- With JavaScript disabled in a new browser context, all three `h2` elements are present in last commit order.

- [ ] Step 6. Run `python tests/browser_check.py`. Expected: every check prints `ok`. If Playwright or its browser is missing, installing it is a download, so ask the owner first. The alternative needs no download, which is to serve the built folder with `python -m http.server` and run the same checks through the owner's Chrome extension. Playwright is never added to the repository.

- [ ] Step 7. Commit with the message `Add sort script`.

### Task 10. Build command and full workflow

Files:
- Modify: `tracker/__main__.py`, `.github/workflows/update.yml`, `README.md`
- Create: `tracker/build.py`, `tests/test_build.py`, `data/.gitkeep`

Interfaces:
- Consumes: everything from Tasks 1 to 9.
- Produces: `to_record_facts(facts: Facts, entry: Entry) -> dict`, which builds the stored facts dict with `docs` and `mentions`.
- Produces: `run_build(list_path, data_path, out_dir, report_path, offline: bool, write_data: bool, gh=None, now=None) -> int`, the exit code.
- Command: `python -m tracker build [--list mods.toml] [--data data/mods.json] [--out _site] [--report REPORT.md] [--offline] [--write-data]`.
- Exit codes: 0 for success, 2 for a list error, 3 for a failed run.

- [ ] Step 1. Write the failing tests. They use temporary folders. The list holds two `repo` entries, `a/one` and `b/two`. `fake_with_two_repos` is a `FakeGitHub` whose replies are the `NODE` from Task 4 with `nameWithOwner` set to `a/One` and `b/Two` and the README text `## Installation\nWorks with NVDA.\n`.

```python
def test_online_build_writes_site_and_data(self):
    code = run_build(list_path, data_path, out, report, offline=False, write_data=True, gh=fake_with_two_repos, now=NOW)
    self.assertEqual(code, 0)
    self.assertIn("<h2>", (out / "index.html").read_text(encoding="utf-8"))
    self.assertTrue((out / "style.css").exists() and (out / "tracker.js").exists())
    self.assertEqual(set(json.loads(data_path.read_text(encoding="utf-8"))["mods"]), {"a/one", "b/two"})

def test_local_build_does_not_touch_data(self):
    run_build(list_path, data_path, out, report, offline=False, write_data=False, gh=fake_with_two_repos, now=NOW)
    self.assertFalse(data_path.exists())
    self.assertFalse(report.exists())

def test_offline_build_uses_stored_facts_and_no_network(self):
    run_build(list_path, data_path, out, report, offline=False, write_data=True, gh=fake_with_two_repos, now=NOW)
    code = run_build(list_path, data_path, out2, report, offline=True, write_data=False, gh=None, now=NOW)
    self.assertEqual(code, 0)
    self.assertIn("One, by a", (out2 / "index.html").read_text(encoding="utf-8"))

def test_list_error_publishes_nothing(self):
    list_path.write_text('[[mod]]\nrepo = "a/b"\n', encoding="utf-8")
    self.assertEqual(run_build(list_path, data_path, out, report, False, True, gh=fake_with_two_repos, now=NOW), 2)
    self.assertFalse(out.exists())

def test_failed_run_publishes_nothing_and_keeps_data(self):
    run_build(list_path, data_path, out, report, False, True, gh=fake_with_two_repos, now=NOW)
    before = data_path.read_bytes()
    code = run_build(list_path, data_path, out2, report, False, True, gh=FakeGitHub({}, broken={"a/one", "b/two"}), now=NOW)
    self.assertEqual(code, 3)
    self.assertFalse(out2.exists())
    self.assertEqual(data_path.read_bytes(), before)

def test_docs_and_mentions_reach_the_page(self):
    run_build(list_path, data_path, out, report, False, True, gh=fake_with_two_repos, now=NOW)
    page = (out / "index.html").read_text(encoding="utf-8")
    self.assertIn("Install steps found.", page)
    self.assertIn("README mentions NVDA.", page)
```

- [ ] Step 2. Run `python -m unittest tests.test_build -v`. Expected: errors.

- [ ] Step 3. Implement `tracker/build.py` and the `build` command. The order is load list, fetch, build stored facts, merge with the previous store, then render. A list error prints its message to standard error. `RunFailed` prints how many lookups failed. Until Tasks 11 and 12 exist, the build writes only `index.html` and, with `--write-data`, the data file. The `probe` command stays as a diagnostic.

- [ ] Step 4. Run `python -m unittest discover -s tests -t .` and `node --test tests/js/`. Expected: all pass.

- [ ] Step 5. Change the workflow. Add `schedule` with `- cron: "17 5 * * *"` under `on`. Add the step `- run: node --test tests/js/` after the unit tests. Replace the probe step's command with `python3 -m tracker build --write-data --out _site`, keeping its `env`. Add this step after it.

```yaml
      - name: Commit data and report
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add data/mods.json
          if [ -f REPORT.md ]; then git add REPORT.md; fi
          if git diff --cached --quiet; then exit 0; fi
          git commit -m "Update mod facts"
          git push || (git pull --rebase && git push) || echo "Data commit skipped this run"
```

- [ ] Step 6. Extend `README.md` with three short sections under plain headings, which are adding a mod to `mods.toml` with one example entry, running `python -m tracker build` on the owner's machine, and where the job writes `data/mods.json` and `REPORT.md`. It says to run `git pull` before editing. It uses no tables.

- [ ] Step 7. Run `python -m tracker build --out _site` on the machine. Expected: exit code 0, `_site/index.html` lists the five sample mods, and `git status` shows no change to `data/` or `REPORT.md`.

- [ ] Step 8. Commit with the message `Add build command and daily workflow`, push, and run `gh run watch`. Expected: the run succeeds, a commit "Update mod facts" by the bot appears on `main`, and the live page shows five mods with sort buttons.

- [ ] Step 9. OWNER GATE. Ask the owner to test the live page with their screen reader and report on each point. The heading key moves from mod to mod. Each sort button announces the new order. After a sort, the next press of the heading key lands on the first mod of the new order. With scripts turned off in the browser, the page still lists every mod. If reordering in place misbehaves with the owner's screen reader and cannot be fixed, the fallback is approach 2 from the spec, one prebuilt page per order made from the same ranks, and the plan stops here for the owner's decision.

### Task 11. Page for mods hosted elsewhere, and the about page

Files:
- Modify: `tracker/render.py`, `tracker/build.py`, `tracker/site/tracker.js`, `tests/test_render.py`, `tests/test_build.py`
- Create: `tracker/site/about.html`

Interfaces:
- Produces: `render_elsewhere(entries: list[Entry]) -> str` and `render_about(repo_url: str | None) -> str`.
- `run_build` now also writes `elsewhere.html` and `about.html`. The repository address comes from the environment variable `GITHUB_REPOSITORY`, as `https://github.com/` plus its value, and is `None` when the variable is not set.

- [ ] Step 1. Write the failing tests.

```python
def test_elsewhere_page(self):
    entries = [Entry(link="https://example.org/zeta/", games=("Zeta Game",), name="Zeta Mod", author="Zed", forum=(77,), note="A note."),
               Entry(link="https://www.nexusmods.com/x/mods/1", games=("Alpha Game", "Beta Game"), name="alpha mod", author="Ann"),
               entry("a/b")]
    page = render_elsewhere(entries)
    doc = parse(page)
    self.assertEqual(doc.texts("h1"), ["Mods hosted elsewhere"])
    self.assertEqual(doc.texts("h2"), ["alpha mod, by Ann", "Zeta Mod, by Zed"])
    self.assertIn("These mods are not on GitHub, so the tracker cannot show when they were last updated.", doc.all_text())
    self.assertIn("For Alpha Game and Beta Game. Hosted at nexusmods.com.", doc.all_text())
    self.assertIn("For Zeta Game. Hosted at example.org. Forum topic. A note.", doc.all_text())
    self.assertEqual(doc.texts("button"), ["Sort by name", "Sort by game"])
    self.assertIn("index.html", [a["href"] for a in doc.attrs("a")])

def test_about_page(self):
    page = render_about("https://github.com/someone/blind-gaming-mod-tracker")
    text = parse(page).all_text()
    for words in ("AudioGames.net", "Accessible Gaming Wiki", "GitHub", "not found in the README or docs", "open an issue"):
        self.assertIn(words, text)
    self.assertIn('href="https://github.com/someone/blind-gaming-mod-tracker/issues"', page)
    self.assertNotIn("/issues", render_about(None))
    self.assertEqual(len(parse(page).texts("h2")), 0)
```

Add to `tests/test_build.py` a check that a build with one `link` entry writes all three pages and that the `link` entry is not on `index.html`.

- [ ] Step 2. Run `python -m unittest tests.test_render tests.test_build -v`. Expected: the new tests fail.

- [ ] Step 3. Implement both pages. The elsewhere page reuses the skip link, header, nav and sort markup of the main page, with ranks for `name` and `game` only, delivered in name order. "Hosted at" shows the link's host without a leading `www.`. The about page text lives in `tracker/site/about.html` as a fragment with level 3 headings only, covers the five subjects the spec lists, and is plain enough for the owner to edit. The script's existing code must work unchanged on the elsewhere page. Extend `statusText` only if a new label is needed.

- [ ] Step 4. Run `python -m unittest discover -s tests -t .` and `node --test tests/js/`. Expected: all pass.

- [ ] Step 5. Commit with the message `Add elsewhere and about pages`.

### Task 12. Maintainer report

Files:
- Create: `tracker/report.py`, `tests/test_report.py`
- Modify: `tracker/build.py`

Interfaces:
- Consumes: `RunSummary`, store records.
- Produces: `fork_lines(records: dict[str, dict]) -> list[str]`.
- Produces: `render_report(summary: RunSummary, records: dict[str, dict], suggestions: list[str] | None, generated: datetime) -> str`. `suggestions` is `None` when they could not be checked.
- With `--write-data`, `run_build` writes the report to `report_path`.

- [ ] Step 1. Write the failing tests.

```python
def test_quiet_run_has_only_the_header(self):
    text = render_report(RunSummary(total=5, failed=[], missing=[], moved=[], archived=[], duplicates=[]), {}, [], NOW)
    self.assertEqual(text, "# Tracker report\n\nRun of 27 November 2026 at 05:17 UTC. 5 mods in the list.\n\nNothing needs attention.\n")

def test_sections_appear_only_when_they_have_content(self):
    summary = RunSummary(total=9, failed=["a/b"], missing=["c/d"], moved=[("old/name", "New/Name")], archived=["e/f"], duplicates=[("old/name", "new/name")])
    text = render_report(summary, {}, ["g/h. A new mod. Created 20 November 2026."], NOW)
    self.assertEqual(re.findall(r"^## (.+)$", text, re.M),
        ["Lookups that failed", "Repositories not found", "Repositories that moved", "Repositories newly archived", "List problems", "Suggestions"])
    self.assertIn("- old/name is now New/Name. Update mods.toml.", text)
    self.assertIn("- old/name and new/name are the same repository. The page shows the first.", text)
    self.assertNotIn("|", text)

def test_fork_lines(self):
    records = {"o/r": record(facts("o/r", is_fork=True, parent="p/q", commit_branch="accessibility", own_commits=54,
                                   last_commit="2026-10-30T00:00:00Z", parent_last_commit="2026-11-25T00:00:00Z", release_count=5)),
               "x/y": record(facts("x/y", is_fork=True, parent="p/z", own_commits=0, last_commit=None, release_count=0))}
    self.assertEqual(fork_lines(records), [
        "- o/r, fork of p/q. Branch accessibility. 54 commits of its own. 5 releases. Newest own commit 30 October 2026. Parent's newest commit 25 November 2026.",
        "- x/y, fork of p/z. No commits of its own found. 0 releases. Name the branch in mods.toml if the mod is on one."])

def test_suggestions_that_could_not_be_checked(self):
    self.assertIn("Suggestions could not be checked this run.", render_report(RunSummary(total=1, failed=[], missing=[], moved=[], archived=[], duplicates=[]), {}, None, NOW))
```

- [ ] Step 2. Run `python -m unittest tests.test_report -v`. Expected: errors.

- [ ] Step 3. Implement `tracker/report.py` and wire it into `run_build`. The section order is the one in the test, with "Forks" between "List problems" and "Suggestions" whenever a listed mod is a fork. "Nothing needs attention." appears only when every section is empty.

- [ ] Step 4. Run `python -m unittest discover -s tests -t .`. Expected: all pass.

- [ ] Step 5. Commit with the message `Add maintainer report`, push, and check after the run that `REPORT.md` exists on `main` and has a "Forks" section naming `hasajaza/wesnoth` and a "Repositories that moved" section naming `khanshoaib3/stardew-access`.

### Task 13. Suggestions

Files:
- Create: `tracker/suggest.py`, `tests/test_suggest.py`, `ignored.toml`
- Modify: `tracker/build.py`

Interfaces:
- Consumes: `GitHub`, `own_work`, store records.
- Produces: `load_ignored(path) -> set[str]`, lowercased names from `ignored = ["owner/repo"]`, empty when the file is absent.
- Produces: `find_suggestions(gh, records: dict[str, dict], ignored: set[str], today: date, fork_work=own_work) -> list[str]`, report lines, at most 30.
- `run_build` calls it only when online and `write_data` is true. Any `LookupFailed` inside it makes the report say that suggestions could not be checked, and the run still succeeds.

- [ ] Step 1. Write the failing tests. The fake answers a query for `repositoryOwner(login: "X")` blocks, aliased `o0` to `o4`, from a dict of owner to repository nodes with `nameWithOwner`, `description`, `createdAt`, `isFork`, `isArchived`, `parent { nameWithOwner }` and `releases { totalCount }`.

```python
def test_suggests_new_and_accessibility_named_repositories(self):
    owners = {"ann": [repo("ann/listed"), repo("ann/new-thing", created="2026-10-01"), repo("ann/old-game-access", created="2024-01-01"),
                      repo("ann/old-other", created="2024-01-01"), repo("ann/ignored-one", created="2026-11-01"),
                      repo("ann/archived-access", created="2026-11-01", archived=True)]}
    lines = find_suggestions(OwnerFake(owners), {"ann/listed": record(facts("ann/listed"))}, {"ann/ignored-one"}, D(27))
    self.assertEqual([l.split(".")[0] for l in lines], ["- ann/new-thing", "- ann/old-game-access"])

def test_a_fork_with_nothing_of_its_own_is_never_suggested(self):
    owners = {"ann": [repo("ann/just-a-fork", created="2026-11-01", fork_of="big/game", releases=0),
                      repo("ann/fork-with-work", created="2026-11-01", fork_of="big/game", releases=0)]}
    work = lambda gh, fork, parent, named: None if fork == "ann/just-a-fork" else ForkWork("mod", 12, "2026-11-20T00:00:00Z", None)
    lines = find_suggestions(OwnerFake(owners), {"ann/listed": record(facts("ann/listed"))}, set(), D(27), fork_work=work)
    self.assertEqual(len(lines), 1)
    self.assertTrue(lines[0].startswith("- ann/fork-with-work. Fork of big/game."))

def test_line_wording(self):
    owners = {"ann": [repo("ann/new-thing", created="2026-10-01", description="Screen reader mod for Thing")]}
    (line,) = find_suggestions(OwnerFake(owners), {"ann/listed": record(facts("ann/listed"))}, set(), D(27))
    self.assertEqual(line, "- ann/new-thing. Screen reader mod for Thing. Created 1 October 2026.")

def test_owners_come_from_current_names_and_are_asked_once(self):
    records = {"old/a": record(facts("Ann/a")), "ann/b": record(facts("Ann/b"))}
    fake = OwnerFake({"ann": []}); find_suggestions(fake, records, set(), D(27))
    self.assertEqual(fake.owners_asked, ["ann"])
```

- [ ] Step 2. Run `python -m unittest tests.test_suggest -v`. Expected: errors.

- [ ] Step 3. Implement `tracker/suggest.py`. Owners are asked 5 to a query, each for `repositories(first: 50, ownerAffiliations: OWNER, orderBy: {field: CREATED_AT, direction: DESC})`. A repository is suggested when it is not in the list under its current name, not ignored, not archived, and either created in the last 90 days or matching `access|a11y|blind|screen ?reader|nvda|tolk` in its name or description. A fork is suggested only when it has releases of its own or `fork_work` finds commits of its own. Lines are ordered newest first. Create `ignored.toml` with the single line `ignored = []`.

- [ ] Step 4. Run `python -m unittest discover -s tests -t .`. Expected: all pass.

- [ ] Step 5. Commit with the message `Add suggestions`.

### Task 14. Seed list and going live

This task runs only in the owner's main checkout, because it reads `research/`. It is data work with the owner, so it has checks in place of unit tests.

Files:
- Modify: `mods.toml`
- Create (not committed): `research/seed-review.txt`, `research/draft_seed.py`

- [ ] Step 1. Write `research/draft_seed.py`, a one-off script. It reads `research/github-check.json`, `research/wiki-mod-links.txt` and `research/forum-mod-topics.txt`. For each distinct live repository, under its current name, it writes a `[[mod]]` entry with `repo`, `games` and `forum`. Game names come from the wiki row when the repository has one. Otherwise the script leaves `games = ["CHECK"]` and puts the forum topic title in the review file. It skips repositories whose owner is one of the tool owners listed in `research/spike/gh_check.py`.

- [ ] Step 2. Fill in every `CHECK` by hand from the topic title and the repository's README, and record in the review file where each game name came from.

- [ ] Step 3. Handle the special cases the spec names. Set `branch` for the three forks whose mod is off the default branch, using `research/fork-check.txt`. Look at `bladestorm360/FFPRCore-Screen-Reader` and decide with the owner how it replaces the five old Final Fantasy names. Keep one entry where two list names are the same repository after a move.

- [ ] Step 4. Draft the `link` entries from the 19 wiki rows that point to a download page. Read each linked page for the mod's name and author. Where a row's site is on github.io, check for a repository behind it and make it a `repo` entry if there is one.

- [ ] Step 5. Write `research/seed-review.txt`, one line per entry, least sure first. A `repo` line gives the repository, the game and where the game name came from. A `link` line gives the name, the link, the game, the author and where each came from.

- [ ] Step 6. Run `python -m tracker build --out _site`. Expected: exit code 0 with no list error. Open `_site/index.html` and `_site/elsewhere.html` and check the counts against the review file.

- [ ] Step 7. OWNER GATE. The owner reads the least-sure entries at the top of the review file and corrects them, and confirms the author of every `link` entry. An author the owner cannot confirm keeps the entry out of the list for now.

- [ ] Step 8. Commit `mods.toml` with the message `Add seed list`, push, and run `gh run watch`. Expected: the run succeeds and the live page count matches the number of `repo` entries, less any the report lists as not found or as the same repository.

- [ ] Step 9. Read `REPORT.md` from the run with the owner. Fix moved names in `mods.toml`, and add any dismissed suggestions to `ignored.toml`.
