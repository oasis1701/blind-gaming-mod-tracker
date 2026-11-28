"""One full run: read the list, fetch, apply the lookup rules, and write the pages and data."""

import dataclasses
import datetime
import os
import sys
from pathlib import Path

from tracker.docscheck import check_docs, mentions
from tracker.fetch import fetch_all
from tracker.github import GitHub, LookupFailed, get_token
from tracker.modlist import ListError, load_list
from tracker.ordering import build_views
from tracker.report import render_report
from tracker.render import render_about, render_elsewhere, render_index, write_site
from tracker.suggest import find_suggestions, load_ignored
from tracker.store import RunFailed, load_generated, load_store, merge, save_store

LEFT_OUT = ("readme", "guide_texts")


def to_record_facts(facts, entry):
    stored = {k: v for k, v in dataclasses.asdict(facts).items() if k not in LEFT_OUT}
    result = check_docs(facts.readme, facts.top_level, facts.docs_files, facts.guide_texts, entry.docs)
    stored["docs"] = {"install": dataclasses.asdict(result.install), "keys": dataclasses.asdict(result.keys)}
    stored["mentions"] = mentions(facts.readme)
    return stored


def iso_minute(moment):
    return moment.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))


def run_build(list_path, data_path, out_dir, report_path, offline, write_data, gh=None, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    today = now.astimezone(datetime.timezone.utc).date()
    try:
        entries = load_list(Path(list_path))
        ignored = load_ignored(Path(list_path).parent / "ignored.toml")
    except ListError as error:
        print(error, file=sys.stderr)
        return 2
    previous = load_store(Path(data_path))

    summary = None
    if offline:
        records = previous
        stored_time = load_generated(Path(data_path))
        generated = parse_time(stored_time) if stored_time else now
    else:
        gh = gh or GitHub(get_token())
        repo_entries = [e for e in entries if e.repo]
        outcomes = fetch_all(gh, repo_entries)
        fresh = {}
        for e in repo_entries:
            outcome = outcomes[e.key]
            fresh[e.key] = to_record_facts(outcome.facts, e) if outcome.status == "ok" else outcome.status
        try:
            records, summary = merge(previous, fresh, [e.key for e in repo_entries], today)
        except RunFailed as error:
            print("Run failed, nothing published: %s." % error, file=sys.stderr)
            return 3
        print("%d mods looked up. %d failed, %d not found." % (summary.total, len(summary.failed), len(summary.missing)))
        generated = now
        suggestions = []
        if write_data:
            try:
                suggestions = find_suggestions(gh, records, ignored, today)
            except LookupFailed:
                suggestions = None

    # Every page is rendered in memory before anything is written.
    views = build_views(entries, records, today)
    repository = os.environ.get("GITHUB_REPOSITORY")
    pages = {
        "index.html": render_index(views, generated),
        "elsewhere.html": render_elsewhere(entries),
        "about.html": render_about("https://github.com/" + repository if repository else None),
    }
    write_site(Path(out_dir), pages)
    if write_data and not offline:
        save_store(Path(data_path), records, iso_minute(generated))
        with open(report_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(render_report(summary, records, suggestions, generated))
    return 0
