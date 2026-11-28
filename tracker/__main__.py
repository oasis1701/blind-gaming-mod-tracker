"""Command line for the tracker. Run with python -m tracker."""

import argparse
import html
import pathlib
import sys
import tomllib

from tracker.github import GitHub, LookupFailed, get_token


def probe(args):
    """Prove that the token can read other owners' repositories and use the compare endpoint."""
    with open(args.list, "rb") as handle:
        repos = [entry["repo"] for entry in tomllib.load(handle).get("mod", []) if "repo" in entry]
    gh = GitHub(get_token())
    blocks = []
    for i, repo in enumerate(repos):
        owner, name = repo.split("/", 1)
        blocks.append(
            'r%d: repository(owner: "%s", name: "%s") { nameWithOwner '
            "defaultBranchRef { target { ... on Commit { committedDate } } } }" % (i, owner, name)
        )
    try:
        data = gh.graphql("query { %s }" % " ".join(blocks))
    except LookupFailed as error:
        print("lookup failed: %s" % error, file=sys.stderr)
        return 1
    lines = []
    for i, repo in enumerate(repos):
        node = data.get("r%d" % i)
        if node is None:
            lines.append("%s -> not found" % repo)
            continue
        date = ((node.get("defaultBranchRef") or {}).get("target") or {}).get("committedDate")
        lines.append("%s -> %s, last commit %s" % (repo, node["nameWithOwner"], date))
    for line in lines:
        print(line)
    try:
        compare = gh.rest("repos/wesnoth/wesnoth/compare/master...hasajaza:wesnoth-access?per_page=1")
    except LookupFailed as error:
        print("compare failed: %s" % error, file=sys.stderr)
        return 1
    print("compare ok, ahead by %s" % compare.get("ahead_by"))
    if args.out:
        out = pathlib.Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        items = "\n".join("<li>%s</li>" % html.escape(line) for line in lines)
        page = (
            '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            "<title>Blind Gaming Mod Tracker</title>\n</head>\n<body>\n"
            "<h1>Blind Gaming Mod Tracker</h1>\n<ul>\n%s\n</ul>\n</body>\n</html>\n" % items
        )
        with open(out / "index.html", "w", encoding="utf-8", newline="\n") as handle:
            handle.write(page)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m tracker")
    commands = parser.add_subparsers(dest="command", required=True)
    probe_parser = commands.add_parser("probe", help="check that GitHub lookups work")
    probe_parser.add_argument("--list", default="mods.toml")
    probe_parser.add_argument("--out")
    build_parser = commands.add_parser("build", help="fetch the facts and build the site")
    build_parser.add_argument("--list", default="mods.toml")
    build_parser.add_argument("--data", default="data/mods.json")
    build_parser.add_argument("--out", default="_site")
    build_parser.add_argument("--report", default="REPORT.md")
    build_parser.add_argument("--offline", action="store_true", help="rebuild the pages from the data file with no network")
    build_parser.add_argument("--write-data", action="store_true", help="also write the data file and report (the job on GitHub does this)")
    args = parser.parse_args(argv)
    if args.command == "probe":
        return probe(args)
    if args.command == "build":
        from tracker.build import run_build
        return run_build(args.list, args.data, args.out, args.report, offline=args.offline, write_data=args.write_data)
    return 2


if __name__ == "__main__":
    sys.exit(main())
