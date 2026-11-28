"""REPORT.md, rewritten on every run for the maintainer.

It uses headings and plain lists, with no tables, and the same neutral wording as the site.
Each section is left out when it is empty.
"""

import datetime

from tracker.render import full_date


def plural(n, noun):
    return "%d %s" % (n, noun if n == 1 else noun + "s")


def fork_lines(records):
    lines = []
    for key in sorted(records):
        stored = records[key].get("facts")
        if not stored or not stored.get("is_fork"):
            continue
        releases = plural(stored.get("release_count") or 0, "release")
        if not stored.get("parent"):
            lines.append("- %s, fork of a repository GitHub no longer shows. %s." % (key, releases))
            continue
        line = "- %s, fork of %s." % (key, stored["parent"])
        own = stored.get("own_commits") or 0
        if own and stored.get("last_commit"):
            line += " Branch %s. %s of its own. %s. Newest own commit %s." % (
                stored.get("commit_branch"), plural(own, "commit"), releases, full_date(stored["last_commit"]))
            if stored.get("parent_last_commit"):
                line += " Parent's newest commit %s." % full_date(stored["parent_last_commit"])
        else:
            line += " No commits of its own found. %s. Name the branch in mods.toml if the mod is on one." % releases
        lines.append(line)
    return lines


def failed_line(key, records):
    confirmed = (records.get(key) or {}).get("last_confirmed")
    if confirmed:
        return "- %s. Facts last confirmed on %s." % (key, full_date(confirmed))
    return "- %s. No facts yet, so it is not on the page." % key


def missing_line(key, records):
    since = (records.get(key) or {}).get("missing_since")
    return "- %s. Not found since %s." % (key, full_date(since)) if since else "- %s. Not found." % key


def bullet(line):
    return line if line.startswith("- ") else "- " + line


def render_report(summary, records, suggestions, generated):
    stamp = generated.astimezone(datetime.timezone.utc)
    out = ["# Tracker report", "",
           "Run of %s at %s UTC. %s in the list." % (full_date(stamp.date().isoformat()), stamp.strftime("%H:%M"), plural(summary.total, "mod")),
           ""]
    sections = [
        ("Lookups that failed", [failed_line(k, records) for k in summary.failed]),
        ("Repositories not found", [missing_line(k, records) for k in summary.missing]),
        ("Repositories that moved", ["- %s is now %s. Update mods.toml." % pair for pair in summary.moved]),
        ("Repositories newly archived", ["- %s was archived by its owner." % k for k in summary.archived]),
        ("List problems", ["- %s and %s are the same repository. The page shows the first." % pair for pair in summary.duplicates]),
        ("Forks", fork_lines(records)),
    ]
    if suggestions is None:
        sections.append(("Suggestions", ["Suggestions could not be checked this run."]))
    else:
        sections.append(("Suggestions", [bullet(line) for line in suggestions]))
    shown = [(title, lines) for title, lines in sections if lines]
    if not shown:
        out += ["Nothing needs attention."]
    for title, lines in shown:
        out += ["## " + title, ""] + lines + [""]
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out) + "\n"
