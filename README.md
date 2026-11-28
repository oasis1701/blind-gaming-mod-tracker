# Blind Gaming Mod Tracker

The Blind Gaming Mod Tracker lists accessibility mods for mainstream games. For each mod it shows the last commit, the last release, and whether install steps and a keys list were found in the documentation. A job on GitHub refreshes the facts every day.

The list of mods lives in `mods.toml` at the top of this repository. To add, change or remove a mod, edit that file.

The design is in `docs/superpowers/specs/2026-11-27-mod-tracker-design.md`.

## Add a mod

Run `git pull` before editing, because the daily job commits to this repository too.

Add an entry to `mods.toml`. Only `repo` and `games` are required for a mod on GitHub. This example uses every other field as well:

```toml
[[mod]]
repo = "example-owner/example-mod"
games = ["First Game", "Second Game"]
name = "Example Mod"
author = "Example Author"
docs = "https://example.org/guide"
forum = [12345]
note = "Continues an earlier mod by another author."
```

The name defaults to the repository name and the author defaults to the GitHub owner. `forum` holds AudioGames.net topic numbers. `branch` names a branch, for a mod whose work is not on the default branch. `keys = "in the mod"` says the keys list is inside the mod itself, so the page shows "Keys list is inside the mod" in place of what the check found. A mod that is not on GitHub uses `link` in place of `repo`, and then `name` and `author` are required.

Commit and push. The job runs on every push that changes the list, and stops with a message naming the entry if the list breaks a rule.

## Build the site on your own machine

This command fetches the facts from GitHub and writes the pages into `_site`:

```text
python -m tracker build
```

It signs in with the `gh` command line tool, or with a token in the `TRACKER_TOKEN` or `GITHUB_TOKEN` variable. To rebuild the pages from the stored facts with no network, add `--offline`. A build on your own machine writes only the `_site` folder.

## Files the job writes

The job on GitHub writes two files and commits them every day. `data/mods.json` holds the last good facts for every mod. `REPORT.md` lists what needs the maintainer's attention, such as failed lookups and repositories that moved. The built pages are published to GitHub Pages and are not committed.
