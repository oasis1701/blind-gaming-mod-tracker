"""Writing the finished HTML pages.

Every value from the list or from GitHub goes through html.escape, because names, tags and
notes are other people's text and must appear as text, never as markup.
"""

import datetime
import pathlib
import urllib.parse
from html import escape

from tracker.ordering import LINK_ORDERS, ORDERS, link_ranks, ranks

SITE_FILES = pathlib.Path(__file__).parent / "site"
TITLE = "Blind Gaming Mod Tracker"
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")
BUTTON_LABELS = {
    "commit": "Sort by last commit",
    "release": "Sort by last release",
    "name": "Sort by name",
    "game": "Sort by game",
    "docs": "Sort by documentation",
}
INTRO = ("This page lists accessibility mods for mainstream games. For each mod it gives the last commit, "
         "the last release, and whether install steps and a keys list were found in its documentation. "
         "The facts come from GitHub and are refreshed every day.")


def e(text):
    return escape(str(text), quote=True)


def full_date(iso):
    day = datetime.date.fromisoformat(iso[:10])
    return "%d %s %d" % (day.day, MONTHS[day.month - 1], day.year)


def time_tag(iso):
    return '<time datetime="%s">%s</time>' % (e(iso), e(full_date(iso)))


def join_words(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def sentence(text):
    """Other people's text as one escaped sentence, with a full stop unless it already ends a sentence."""
    text = " ".join((text or "").split())
    if not text:
        return ""
    return e(text) if text.endswith((".", "!", "?", "…")) else e(text) + "."


def commit_count_item(view):
    if view.is_fork and view.own_commits:
        return "%s of its own." % count_words(view.own_commits, "commit")
    if not view.is_fork and view.commit_count is not None:
        return "%s." % count_words(view.commit_count, "commit")
    return None


def mod_facts(view):
    """The list items under a mod's heading, one fact each."""
    parts = ["For %s." % join_words(e(g) for g in view.games)]
    if sentence(view.description):
        parts.append("Description: " + sentence(view.description))
    if view.last_commit:
        parts.append("Last commit %s." % time_tag(view.last_commit))
    else:
        parts.append("Last commit not determined.")
    if view.last_commit and sentence(view.commit_message):
        parts.append("Last commit message: " + sentence(view.commit_message))
    if commit_count_item(view):
        parts.append(commit_count_item(view))
    if view.release_tag or view.release_date:
        release = "Last release"
        if view.release_tag:
            release += " " + e(view.release_tag)
        if view.release_date:
            release += (", " if view.release_tag else " ") + time_tag(view.release_date)
        if view.prerelease:
            release += ", pre-release"
        parts.append(release + ".")
    else:
        parts.append("No release.")
    parts.append("Install steps found." if view.install_found else "Install steps not found in the README or docs.")
    if view.keys_in_mod:
        parts.append("Keys list is inside the mod.")
    else:
        parts.append("Keys list found." if view.keys_found else "Keys list not found in the README or docs.")
    if view.is_fork:
        parts.append("Fork of %s." % e(view.fork_of) if view.fork_of else "Fork.")
    if view.archived:
        parts.append("Archived by its owner.")
    if view.missing_since:
        parts.append("Repository not found since %s." % e(full_date(view.missing_since)))
    if view.stale_since:
        parts.append("Facts last confirmed on %s." % e(full_date(view.stale_since)))
    if view.docs_link:
        parts.append('<a href="%s">Guide</a>.' % e(view.docs_link))
    if view.note:
        parts.append(e(view.note))
    return "\n".join("<li>%s</li>" % part for part in parts)


def sort_buttons(orders):
    buttons = "\n".join(
        '<button type="button" data-order="%s" aria-pressed="%s">%s</button>'
        % (name, "true" if position == 0 else "false", BUTTON_LABELS[name])
        for position, name in enumerate(orders))
    return ('<fieldset id="sort-buttons" hidden>\n<legend>Sort order</legend>\n%s\n</fieldset>\n'
            '<p id="sort-status" role="status"></p>\n' % buttons)


def page(title, header_html, nav_links, main_html, skip_text="Skip to the list of mods", script=True):
    nav = "\n".join('<li><a href="%s">%s</a></li>' % (e(href), e(text)) for href, text in nav_links)
    return (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n'
        "<title>%s</title>\n"
        '<link rel="stylesheet" href="style.css">\n'
        "</head>\n<body>\n"
        '<a class="skip" href="#mods">%s</a>\n'
        "<header>\n%s</header>\n"
        "<nav>\n<ul>\n%s\n</ul>\n</nav>\n"
        '<main id="mods">\n%s</main>\n'
        "%s"
        "</body>\n</html>\n"
    ) % (e(title), e(skip_text), header_html, nav, main_html,
         '<script src="tracker.js" defer></script>\n' if script else "")


def article(key, rank_attrs, heading_html, facts_html):
    return '<article data-key="%s"%s>\n<h2>%s</h2>\n<ul class="facts">\n%s\n</ul>\n</article>\n' % (e(key), rank_attrs, heading_html, facts_html)


def rank_attributes(order_ranks, key):
    return "".join(' data-rank-%s="%d"' % (name, order_ranks[name][key]) for name in order_ranks)


def count_words(n, noun="mod"):
    return "{:,} {}".format(n, noun if n == 1 else noun + "s")


def render_index(views, generated):
    order_ranks = ranks(views)
    stamp = generated.astimezone(datetime.timezone.utc)
    refreshed = '<time datetime="%s">%s at %s UTC</time>' % (
        stamp.strftime("%Y-%m-%dT%H:%MZ"), full_date(stamp.date().isoformat()), stamp.strftime("%H:%M"))
    header = "<h1>%s</h1>\n<p>%s</p>\n<p>%s listed. Facts refreshed %s.</p>\n" % (
        e(TITLE), e(INTRO), count_words(len(views)), refreshed)
    articles = "".join(
        article(v.key, rank_attributes(order_ranks, v.key),
                '<a href="%s">%s, by %s</a>' % (e(v.url), e(v.name), e(v.author)), mod_facts(v))
        for v in views)
    main = sort_buttons(ORDERS) + '<div id="mod-list">\n%s</div>\n' % articles
    return page(TITLE, header, [("elsewhere.html", "Mods hosted elsewhere"), ("about.html", "About this tracker")], main)


ELSEWHERE_TITLE = "Mods hosted elsewhere"
ELSEWHERE_INTRO = "These mods are not on GitHub, so the tracker cannot show when they were last updated."
ABOUT_TITLE = "About the Blind Gaming Mod Tracker"
ISSUES_TEXT = "open an issue on the tracker's GitHub repository"


def host_of(link):
    host = urllib.parse.urlsplit(link).hostname or link
    return host[4:] if host.startswith("www.") else host


def link_facts(entry):
    parts = ["For %s." % join_words(e(g) for g in entry.games), "Hosted at %s." % e(host_of(entry.link))]
    if sentence(entry.note):
        parts.append(sentence(entry.note))
    return "\n".join("<li>%s</li>" % part for part in parts)


def render_elsewhere(entries):
    links = [x for x in entries if x.link]
    order_ranks = link_ranks(links)
    ordered = sorted(links, key=lambda x: order_ranks["name"][x.key])
    header = "<h1>%s</h1>\n<p>%s</p>\n<p>%s listed.</p>\n" % (e(ELSEWHERE_TITLE), e(ELSEWHERE_INTRO), count_words(len(links)))
    articles = "".join(
        article(x.key, rank_attributes(order_ranks, x.key),
                '<a href="%s">%s, by %s</a>' % (e(x.link), e(x.name), e(x.author)), link_facts(x))
        for x in ordered)
    main = sort_buttons(LINK_ORDERS) + '<div id="mod-list">\n%s</div>\n' % articles
    return page("%s, %s" % (ELSEWHERE_TITLE, TITLE), header,
                [("index.html", "Mods on GitHub"), ("about.html", "About this tracker")], main)


def render_about(repo_url):
    fragment = (SITE_FILES / "about.html").read_text(encoding="utf-8").replace("\r\n", "\n")
    if repo_url:
        issues = '<a href="%s">%s</a>' % (e(repo_url.rstrip("/") + "/issues"), ISSUES_TEXT)
    else:
        issues = ISSUES_TEXT
    body = fragment.replace("{{issues}}", issues)
    return page(ABOUT_TITLE, "<h1>%s</h1>\n" % e(ABOUT_TITLE),
                [("index.html", "Mods on GitHub"), ("elsewhere.html", "Mods hosted elsewhere")],
                body, skip_text="Skip to the main content", script=False)


def write_site(out_dir, pages):
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, text in pages.items():
        with open(out_dir / name, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    for name in ("style.css", "tracker.js"):
        source = SITE_FILES / name
        if source.exists():
            text = source.read_text(encoding="utf-8").replace("\r\n", "\n")
            with open(out_dir / name, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
