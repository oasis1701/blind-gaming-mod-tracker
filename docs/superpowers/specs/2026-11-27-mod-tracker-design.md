# Blind Gaming Mod Tracker design

Written 27 November 2026. The owner approved this design on 27 November 2026.

"The owner" in this document is the person who runs the tracker. Both the site and its upkeep must work with a screen reader.

## Purpose

The Blind Gaming Mod Tracker is a public web page that lists accessibility mods for mainstream games and shows how active and how documented each one is.

Blind players now get many new mods, most of them written with AI help and announced on the AudioGames.net forum. Some are maintained for months, some are finished in a day and never touched again, and a player cannot tell which is which from a forum topic. The tracker answers that by showing each mod's last commit, last release and documentation, with sorting.

It starts as the owner's personal project. If it proves useful it may later be opened to the wider blind gaming community.

## Evidence gathered on 27 November 2026

The numbers below come from a trial run and are the reason for several decisions. The raw files are in `research/`.

- `research/forum-mod-topics.txt` holds 318 forum topics about mods, copied by hand from two forum sections. 210 name a mod repository on GitHub and 108 do not.
- `research/wiki-mod-links.txt` holds the 135 mod rows from the Accessible Gaming Wiki. 109 link to GitHub.
- `research/github-check.json` holds what GitHub returned for the 237 distinct repository names from both sources. 223 distinct repositories are live. 12 names had moved to a new owner or name, 7 names had stray or missing characters, and 7 no longer resolve.
- `research/readme-sections.json` holds the documentation trial described under "Documentation check".
- `research/fork-check.txt` holds the fork trial described under "Forks".
- `research/spike/` holds the four throwaway scripts used for the trials. They are reference material, not product code.

Other facts from the trial:

- New mod topics on the forum rose from about 12 a month in early 2026 to 57 in October 2026.
- 145 of the 223 repositories had a commit in the last 90 days. 49 had none for over 180 days.
- 13 of the 223 are GitHub forks. Some are forks of an earlier author's mod that the new author now maintains, and some are forks of open-source game code.
- 211 have at least one release. 8 of those have only pre-releases.
- About half of the GitHub owner names differ from the forum name of the person who posted the mod.
- The forum returned HTTP 403 to an automated request and could only be read through the owner's browser.

## Goals

1. List accessibility mods for mainstream games, each shown as "Mod name, by author" with the game it is for.
2. Show each mod's last commit date and last release date, refreshed every day with no hand work.
3. Show whether install steps and a keys list were found in the mod's documentation.
4. Let a reader sort by last commit, last release, name, game and documentation.
5. Read well with a screen reader, with one heading per mod and one line of facts under it.
6. List mods that are not on GitHub on a second page.
7. Keep upkeep small. Adding a mod means adding a few lines to one file.

## Out of scope for the first version

- Audio games and games that are accessible without a mod.
- Adding mods automatically. The job may suggest candidates, and the owner decides.
- Activity dates for mods that are not on GitHub.
- Reading the forum from the scheduled job.
- Accounts, comments, ratings or submissions through the site.
- A page per mod.
- A search box and filters. The chosen page design leaves room for them.
- Forum-only mods on the second page. They are added after the first version, once their download pages and authors have been collected.

## Outcomes that would count as failure

- The site calls a mod undocumented, abandoned or dead. It reports what was found and when, in neutral words, because a wrong label harms an author in a small community.
- The site shows a mod as gone because a lookup failed. In the trial, a first run reported 63 live repositories as missing, including the owner's own, because of server timeouts.
- Any part of the site cannot be operated with a keyboard and screen reader.
- The owner has to do something every day to keep the site correct.

## Constraints

- Hosting and automation must be free. GitHub Pages and GitHub Actions meet that.
- The scheduled job cannot read the forum. Forum topic numbers are entered by hand.
- GitHub's documentation gives the workflow token 1,000 GraphQL points an hour for each repository, and ends any GraphQL request that takes over 10 seconds. A trial lookup of all 237 names used about 200 points on a personal login.
- GitHub's documentation says scheduled workflows in a public repository are disabled after 60 days with no repository activity. It does not say what counts as activity.
- GitHub's documentation says a scheduled run can start late or be dropped at busy times.
- Files the owner edits by hand must read well line by line. That rules out formats that depend on indentation, and tables in documents.
- The wiki's content is under CC BY-NC-SA 4.0. The tracker stores repository names and game names, credits the wiki as a source, and copies none of its notes or ratings.

## Approaches considered

Hosting on GitHub Pages and a daily job on GitHub Actions are common to both approaches below.

1. One page that reorders in place. Sort buttons at the top reorder the list without a page load, and the screen reader announces the new order. The page is delivered already built in the default order, so it reads correctly even if the script fails. A search box or filters can be added later with little work.
2. One page per sort order with no script. Links lead to a separate page for each order. Each order has its own address, and each later filter multiplies the number of pages.

The owner picked approach 1, because searching for a game is the likely next request and it is cheap to add there.

Three other approaches were dropped earlier. A page that builds itself in the browser from a data file shows nothing if the script fails. A page that asks GitHub directly from the visitor's browser would hit the limit of 60 unauthenticated requests an hour. A server with a database adds cost and upkeep that the first version does not need.

## Decisions made by the owner

- Mods only. No audio games and no standalone games.
- Each mod is shown as "Mod name, by author".
- Mods that are not on GitHub go on a separate page.
- Documentation is judged by looking inside the README and docs for the parts a player needs, which are install steps and a keys list.
- The main page is a list with one heading per mod and a single line of facts under it. It is not a table.
- Sorting happens in place on one page (approach 1).
- GitHub Pages is acceptable as the host.
- A fork is listed when it is the main repository for its mod. The owner's words were to avoid inactive forks, "or rather, if a project is a fork but is the main project repo, I want to have it".
- The repository and the site are public from the first build step.
- Mods known only from a forum topic go on the second page with the download page and author taken from the author's own page. Collecting those is deferred until after the first version.

## Calls made by Claude that the owner has not confirmed

Each item began as Claude's proposal and was not discussed one by one. The owner read the list and approved the design with these calls in it.

1. The rule for forks, set out under "Forks". The owner asked whether a main fork can be told from a copy and has not yet seen the rule. Claude reads the owner's answer as one test, which is whether the fork is the main repository for its mod. A main fork that has gone quiet stays listed like any other quiet mod, and its dates show that it is quiet.
2. The list is approved by hand. The job never adds a mod.
3. The author shown is the GitHub owner name, unless the list gives a different one.
4. The page also says which screen readers a README mentions.
5. The list can carry a documentation link for a mod whose guide lives outside the repository. A mod with that link counts as having both parts found.
6. The job lists new repositories from authors already in the tracker, as suggestions.
7. A fifth sort order, by game, so that two mods for one game sit together.
8. The job is written in Python using only the standard library, and the list is a TOML file.
9. The job commits its data file and report back to the repository every day.
10. The site makes no requests to other servers and has no analytics.
11. A visitor reports a correction or suggests a mod by opening an issue on the tracker's GitHub repository.
12. The full seed list goes live once the owner has read the least-sure entries at the top of the review file. The rest are corrected over time.
13. The repository is named `blind-gaming-mod-tracker` under the owner's own account. The owner accepted a public repository and did not comment on the name.
14. The second page opens with the wiki's entries that already have a download page, and forum-only mods join it later. This is Claude's reading of the owner's answer about deferring.
15. A list entry can name a branch, for a mod whose work is not on the default branch.
16. The `research/` folder stays on the owner's machine and is not pushed, because it holds forum usernames and a list derived from the wiki. The seed list drafted from it carries only repository names, game names and topic numbers.
17. `REPORT.md` and this design document are pushed and are public. The report uses the same neutral wording as the site, such as "no commits of its own found", and does not call a repository a copy.

## The mod list file

`mods.toml` at the repository root is the only file the owner edits to add, change or remove a mod. It looks like this.

```toml
[[mod]]
repo = "example-owner/example-mod"
games = ["Example Game"]

[[mod]]
repo = "example-owner/another-mod"
games = ["First Game", "Second Game"]
name = "Another Mod"
author = "Example Author"
docs = "https://example.org/guide"
forum = [12345, 12399]
note = "Continues an earlier mod by another author."

[[mod]]
link = "https://example.org/some-mod/"
games = ["Third Game"]
name = "Some Mod"
author = "Someone"
forum = [23456]
```

Rules for an entry:

- It has exactly one of `repo` or `link`. An entry with `repo` appears on the main page. An entry with `link` appears on the page for mods hosted elsewhere.
- `games` is required and holds at least one game name.
- `name` is optional for a `repo` entry and defaults to the repository name. It is required for a `link` entry.
- `author` is optional for a `repo` entry and defaults to the GitHub owner name. It is required for a `link` entry.
- `docs` is an optional link to a guide outside the repository.
- `forum` is an optional list of AudioGames.net topic numbers.
- `note` is an optional single sentence shown on the page.
- `branch` is an optional branch name, for a repository whose mod is not on the default branch.

One repository is one entry. A repository that serves several games lists them all in `games`. When several repositories are one mod's history, the list holds the live one and the note can mention the earlier one.

If the file is malformed, has a duplicate, or breaks a rule above, the job stops with a message that names the entry, publishes nothing, and leaves the live site as it was.

## Facts fetched for each mod

For every `repo` entry the job asks GitHub's GraphQL API for these facts.

- The repository's current owner and name, which may differ from the list because repositories move.
- The description.
- Whether it is a fork, and of what.
- Whether it is archived.
- The date of the last commit on the default branch.
- The newest release of any kind, with its tag, date and whether it is a pre-release. The API's "latest release" field is empty for a repository that has only pre-releases, so the job asks for the newest release by date.
- The names of the files and folders at the top level.
- The text of the README.
- The names of files inside top-level folders named docs, doc, documentation, guide, guides, manual, help or wiki.
- For a fork, the comparison with its parent described under "Forks".

In the trial, batches of 5 repositories per request worked. Larger batches and a request for each repository's commit count caused timeouts, so the job does not ask for commit counts. When a batch fails, the job asks for its repositories one at a time.

## Forks

The owner wants a fork listed when it is the main repository for its mod, and wants forks that are only copies left out. GitHub's data shows most of what is needed to tell them apart, and the owner makes the final choice for each entry.

Trial results on the 13 forks among the 223 repositories:

- 10 have commits of their own on the default branch, from 14 to 2,890 ahead of the repository they were forked from.
- 10 have releases of their own. The 3 without are the two Hades II repositories and the Cataclysm fork.
- For Factorio Access and the two Hades II repositories, the parent's last commit is from 2023 or 2024 and the fork's is from 2025 or 2026.
- 3 show no commits of their own on the default branch and keep the mod on another branch. Those branches are named accessibility, wesnoth-access and balloon-accessibility-framework, with 54, 733 and 289 commits of their own.
- One mod is a chain of three. The Cookie Clicker mod was forked, that fork was forked again, and the newest commits are in the last one.
- A first version of the rule failed. It took the branch furthest ahead of the parent's default branch, and on the Wesnoth fork that is the game's own 1.14 release branch, 3,547 commits ahead. The rule below found a branch holding the fork's own work on all 13.

The trial output is in `research/fork-check.txt` and the script is `research/spike/fork_check.py`. It reads branch tips through GraphQL and counts commits with the REST endpoint that compares two commits. Each fork costs about a dozen requests.

Rules:

- If the list entry names a branch, the job looks only at that branch. Otherwise the candidates are the fork's default branch, its 10 most recently committed branches, and any branch with "access" or "a11y" in its name.
- Each candidate is compared with the parent's branch of the same name. If the parent has no branch of that name, it is compared with the parent's default branch. The commits by which the fork's branch is ahead are the fork's own.
- The job picks the candidate that has commits of its own and the most recent newest commit. That commit's date is the fork's last commit date. A commit that came from the parent does not count, so a fork that only pulls in the game's updates does not look active.
- If the job finds no commits of the fork's own, the entry says "Last commit not determined" in place of a date and sorts after the dated entries in the last commit order. The report asks the owner to name the branch.
- A fork with no commits of its own and no releases of its own is treated as a copy. The job never suggests one. If one is in the list, the report says "no commits of its own found" and leaves the decision to the owner.
- The page says "Fork of X" on every listed fork.
- For each listed fork the report gives the branch chosen, its own commit count, its release count, the date of its newest own commit and the date of the parent's newest commit, so the owner can judge which repository is the main one.
- GitHub's data cannot say which repository a community treats as the main one. When two related repositories are both active, the report shows the numbers for both and the owner chooses.
- A fork that is the main repository for its mod stays listed when it goes quiet, like any other mod. Its dates show that it is quiet.

## Documentation check

The check looks for two parts, install steps and a keys list, and reports each one separately.

A part counts as found in any of these cases.

- A README heading names it. For install steps the check matches headings containing words such as install, setup, getting started, quick start and download. For a keys list it matches keys, hotkeys, shortcuts, controls, keyboard and bindings. A heading about building or developing the mod never counts, and neither does one about uninstalling.
- A text or Markdown file at the top level or in a docs folder is named for it, such as `keys.md`, `controls.md`, `keybindings.md`, `install.md` or `setup.md`. `setup-guide.md` does not count, because all 9 repositories that have one took it from a shared modding template written for developers.
- A general guide file in a docs folder, such as `guide.md` or `manual.md`, has a heading that names it. The job fetches a few such files for each repository at most.
- The list entry has a `docs` link. That counts as both parts found.

The page words the result as "Install steps found" or "Install steps not found in the README or docs", and the same for the keys list. It never uses the word undocumented.

Trial results on the 213 repositories that have a README:

- README headings alone found install steps in 166 and a keys list in 129, under the final patterns. A looser first pair found 167 and 140, and the extra matches were developer sections or unrelated headings such as "Uninstall notes" and "Key components".
- Looser rules that also read the body text raised those to about 194 and 155. The first version does not use them, because a "found" must stay trustworthy.
- A "not found" is often wrong. 19 of the 58 READMEs with no keys list found are over 6 KB, and the keys may be in a wiki, a site or a guide folder.
- A docs folder alone proves little. 42 of the 76 docs folders contain developer notes, and the most common file, `game-api.md`, appears in 15.
- 7 READMEs have no headings, and about 7 are not in English by a rough word count.

The job also records which screen readers and speech systems the README mentions, from a fixed list that includes NVDA, JAWS, Narrator, VoiceOver, Orca, TalkBack, ZDSR and SAPI. The page says "README mentions NVDA and JAWS". It does not say "supports", because a mention can be a statement that something does not work.

## The main page

The page at the site root lists every `repo` entry. From top to bottom it has these parts.

1. The site title as the only level 1 heading.
2. A short introduction, the number of mods listed, and the date and time the facts were last refreshed, in UTC.
3. Links to the page for mods hosted elsewhere and to the about page.
4. A group of sort buttons labelled "Sort order".
5. The list of mods.

Each mod is a level 2 heading whose text is a link to the repository, worded "Mod name, by author". No other level 2 headings appear on the page, so the heading key moves from mod to mod.

Under each heading is one paragraph of facts. A screen reader would read an entry roughly like this.

```text
Heading level 2, link, Example Mod, by Example Author.
For Example Game. Last commit 24 November 2026, 3 days ago. Last release 1.2, 10 November 2026, 17 days ago. Install steps found. Keys list not found in the README or docs. README mentions NVDA and JAWS. Fork of other-owner/other-repo. Forum topic. Guide.
```

"Forum topic" and "Guide" are links and appear only when the list entry has them. "Fork of", "Archived by its owner", "Pre-release" and the note appear only when they apply. A mod with no release says "No release".

Dates are written out in full, as in 24 November 2026. The "3 days ago" part is worked out in the browser from the date, so it cannot go stale if a daily run is missed. Without the script the full date still shows.

### Sorting

There are five buttons.

- Sort by last commit, newest first. This is the order the page is delivered in.
- Sort by last release, newest first. Mods with no release go last, ordered by last commit. A pre-release counts as a release.
- Sort by name, A to Z, using the mod name as shown.
- Sort by game, A to Z, using the first game in the entry, then the mod name.
- Sort by documentation. Mods with both parts found come first, then mods with one, then mods with none. Inside each group the newest commit comes first.

The control is a set of buttons and not a menu, because on Windows a menu that sorts as its value changes would reorder the list on every arrow key press.

Pressing a button reorders the list with no page load. The pressed button is marked as pressed. A status message announces, for example, "Sorted by last release, newest first. 223 mods." Focus stays on the button, and the next press of the heading key lands on the first mod in the new order.

The address changes to record the order, such as `?sort=release`, so an order can be bookmarked or shared.

### Requirements for the page

- It is plain HTML, CSS and one small script, with no framework.
- It is fully readable with the script turned off, in the default order.
- It uses native elements, landmarks and a skip link. The only ARIA is the status message and the pressed state of the buttons.
- It has visible focus, follows the system's light or dark setting, and stays usable when text is enlarged, for readers with low vision.
- It loads nothing from other servers.

## The page for mods hosted elsewhere

This page lists every `link` entry. A sentence at the top says that these mods are not on GitHub, so the tracker cannot show their activity dates.

Each mod is a level 2 heading worded "Mod name, by author" that links to the mod's page. The line under it gives the game, the site the link goes to, the forum topic link if there is one, and the note. The page is ordered by name and has two sort buttons, by name and by game, that behave like the ones on the main page.

## The about page

The about page says what the tracker is, credits the AudioGames.net forum, the Accessible Gaming Wiki and GitHub as sources, explains the documentation check and its limits in plain words, and says how to report a correction or suggest a mod, which is by opening an issue on the tracker's GitHub repository.

## The daily job

One GitHub Actions workflow does everything. It runs once a day at an off-peak minute, when the owner starts it by hand, and when a push changes the list, the code or the page templates. Two runs never overlap.

Each run does this.

1. Reads and checks `mods.toml`.
2. Fetches the facts for every `repo` entry.
3. Runs the documentation check.
4. Applies the rules under "Failed and missing lookups".
5. Writes `data/mods.json`, which holds the last good facts for every mod, and `REPORT.md`.
6. Builds the site into a folder.
7. Commits `data/mods.json` and `REPORT.md` if they changed.
8. Publishes the folder to GitHub Pages using GitHub's own upload and deploy actions. The built pages are not committed.

The job uses the token that GitHub Actions provides to each workflow. Whether that token can read other owners' public repositories through GraphQL is not stated in the documentation that was checked, and every trial lookup ran on the owner's machine under a personal login. Proving it is the first step of the build. If it fails, the fallback is a read-only token that the owner creates and stores as a repository secret.

The same command runs on the owner's machine. It can also rebuild the pages from `data/mods.json` with no network, for work on the page.

The owner's edits and the job's commits touch different files. The owner pulls before pushing.

## Failed and missing lookups

- A lookup that fails with an error keeps the mod's last good facts. If the facts have not been confirmed for more than 3 days, the entry adds "Facts last confirmed on" and the date.
- A repository that GitHub says does not exist keeps its last good facts. After 3 daily runs in a row, the entry adds "Repository not found since" and the date. The job never removes an entry.
- A repository that has moved is shown under its current name with its current link.
- A new entry whose first lookup fails is left off the page until a lookup succeeds.
- If more than a fifth of the lookups in a run fail, the run counts as failed. It publishes nothing, leaves the live site as it was, and ends with an error so that GitHub notifies the owner.

Every one of these cases is listed in the report from the first run in which it happens.

## Maintainer report and suggestions

`REPORT.md` is rewritten on every run and uses headings and plain lists, with no tables. It has these sections, each left out when empty.

- Lookups that failed.
- Repositories not found.
- Repositories that moved, with the old and new names, so the owner can update the list.
- Repositories newly archived.
- Suggestions.

Suggestions are public repositories that belong to an owner already in the list and are not in the list themselves. The section must stay short and relevant. It shows only repositories created in the last 90 days or whose name or description suggests an accessibility mod, and it never shows a repository named in `ignored.toml`, a plain list the owner adds to when dismissing a suggestion. In the trial, two authors had at least seven such repositories that neither source listed.

## Seed list

Claude drafts the first `mods.toml` from the research files.

- `repo` entries come from the 223 live repositories in `research/github-check.json`, under their current names. Repositories that are only tools a mod depends on are left out.
- Game names come from the wiki for the repositories it covers, and from forum topic titles and READMEs for the rest.
- Forum topic numbers come from `research/forum-mod-topics.txt`.
- `link` entries in the first version come from the wiki's 26 rows that are not on GitHub. 5 of those mods turned out to have a repository in the forum research and go on the main page. 2 point only to an AudioGames.net forum topic and are deferred. That leaves 19 that point to a download page. A few of the 19 are sites hosted on github.io, and the draft checks whether a repository sits behind each.
- The wiki rows give a game and a link, with no mod name or author. For each `link` entry the name and author are read from the linked page during the draft, and every author is marked for the owner to confirm.
- Mods known only from a forum topic are deferred. The owner wants each one's download page and author taken from the author's own page, which means reopening the topics in the owner's browser. The forum research file cannot supply them, because it kept only the host name of each outside link and its titles are cut at 58 characters. There are 101 such rows and 7 more that name only a tool the mod depends on. Many are test threads for mods that later reached GitHub.
- The 7 names that no longer resolve are checked by hand. Five are old Final Fantasy repository names whose author now has a repository named FFPRCore-Screen-Reader. One Skyrim mod is on Nexus and belongs on the other page.

Claude also writes a plain review file with one line per entry, with the entries it is least sure of first. For a `repo` entry the line gives the repository, the game and where the game name came from. For a `link` entry it gives the name, the link, the game and where each came from. The owner corrects from that file.

## Testing and acceptance

Automated tests cover these.

- Reading and checking the list, including each way an entry can be wrong.
- The documentation check, against a dozen saved READMEs that include one with no headings, one not in English, one very short, and one whose keys are in a docs file.
- Each sort order, including mods with no release.
- Each rule under "Failed and missing lookups".
- The structure of the built pages, including one level 2 heading per mod, the sort buttons, the status message and machine-readable dates.

The owner accepts the page by using it with a screen reader. The heading key must move from mod to mod. Each sort button must announce the new order. After a sort, the heading key must land on the first mod of the new order. With the script turned off, the page must still list every mod.

## Build order

1. Create the public repository and a minimal job that fetches a sample list of five mods on GitHub's side and publishes a bare page. This proves the token, the schedule and the Pages deploy. The sample list stays in place until step 6.
2. The full fetch, the data file and the rules for failed lookups.
3. The main page and sorting, followed by the owner's screen reader test.
4. The documentation check.
5. The page for mods hosted elsewhere and the about page.
6. The seed list draft and the owner's review.
7. The report and suggestions.

After the first version, forum-only mods are collected in a session in the owner's browser and added to the second page.

## Known limits

- For a fork that carries many branches copied from its parent, the job may pick the wrong branch. The list entry can name the right one. The seed draft names the branch for the three forks whose mod is not on the default branch.
- For a repository that is not a fork, last commit means the default branch unless the entry names another. Work on other branches does not show.
- The documentation check misses keys and install steps kept in a wiki or on a site, unless the list entry has a `docs` link.
- Mods announced only on the forum are found by reading the forum through the owner's browser. The method is described at the top of `research/forum-mod-topics.txt`.
- GitHub may start a scheduled run late or skip it. If the workflow is disabled after 60 days without activity, the owner turns it back on in the repository's Actions settings.

## Refinements made while planning

These were settled after the owner approved the design, from tests run while writing the plan. Where one differs from a sentence above, this section is the one to follow.

- Release shown. The page shows the newest stable release when a repository has one, and the newest pre-release only when it has no stable release. A test showed that one mod publishes a rolling preview build that is always newer than its stable release.
- Test READMEs. The documentation check is tested against READMEs written for the tests, which copy the heading patterns seen in the trial. Other people's READMEs are not committed to the public repository.
- Counting days. "More than 3 days" and "3 daily runs in a row" are counted in UTC calendar dates, because a push or a manual start also runs the job and several runs can fall on one day.
- Local builds. A build on the owner's machine writes only the site folder. Only the job on GitHub writes `data/mods.json` and `REPORT.md`.
- Two entries, one repository. When two list entries turn out to be the same repository after a move, the page shows the first and the report names both.
- A fork whose parent is gone. When GitHub no longer shows what a fork was forked from, the page says "Fork" with no name and the last commit comes from the default or named branch.
- Text files. Every file the tracker writes is UTF-8 with Unix line endings, on Windows and on GitHub's Linux machines alike.
- Documentation patterns. The heading and file name patterns were tightened after listing everything they matched in the trial data. The plan holds the exact patterns.
- Build order. The seed list is done last, after the report exists, because the report helps with its review.

## Changes after the first screen reader test

The owner tested the live page with NVDA on 28 November 2026. These changes follow from that test and override earlier sentences where they differ.

- Facts as a list. Under each mod's heading the facts are a list with one item per fact, in place of one paragraph. The owner found the single paragraph hard to read. The items keep the order and wording given under "The main page".
- Keys list inside the mod. A `repo` entry can carry `keys = "in the mod"` for a mod whose keys list is inside the mod itself, as with the owner's MSFS Blind Assist. The page then says "Keys list is inside the mod", and the documentation sort counts the keys list as found. The about page says that the check cannot see a guide inside a mod.
- No forum links. The pages show no AudioGames.net forum topic links. The `forum` numbers stay in `mods.toml` for the owner's own use.
- No screen reader mentions. The page no longer says which screen readers a README mentions. The data file still records them.
- Last commit message. Under the last commit date, the page shows the whole first line of that commit's message. For a pull request merge it shows the pull request's title, which GitHub stores on the next line of the message. For a fork it is the message of the newest commit of the fork's own.
- Description. The page shows the repository's description as its owner wrote it on GitHub, right after the games. A fork often keeps its parent's description, and the entry's `note` can say more.
- Commit count. The page shows the number of commits on the branch it reports, such as "7,121 commits". For a fork it shows the commits of its own, such as "733 commits of its own", and nothing when none were found. The count comes from one small REST request per repository, which lists commits one per page and reads the number of the last page. GraphQL is still never asked for commit counts, because that caused timeouts in the trial. A count that fails makes the whole lookup count as failed, so the last good facts are kept.

## Left to the builder

- Module and file layout for the Python code and templates.
- The exact word lists for the documentation check, starting from `research/spike/readme_analyze.py`.
- Batch sizes, retry timing and the time of day the job runs.
- Markup details, class names and the stylesheet.
- The test framework.
- The exact wording of the introduction and the about page, for the owner to edit.

## Open points for the owner

One point is open, and it does not block the plan.

1. The licence for the tracker's own code and list.
