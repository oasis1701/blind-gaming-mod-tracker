"""A browser check of the sort script, run by hand with: python tests/browser_check.py

It needs the Playwright package for Python and its Chromium browser. It is not part of the
unit tests, and Playwright is never added to the repository.
"""

import pathlib
import re
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.fakes import NOW, view  # noqa: E402
from tracker.modlist import Entry  # noqa: E402
from tracker.render import render_elsewhere, render_index, write_site  # noqa: E402

VIEWS = [
    view("z/zeta", name="Zeta Mod", games=("Game C",), last_commit="2026-11-26T10:00:00Z"),
    view("a/alpha", name="alpha Mod", games=("Game B",), last_commit="2026-11-20T10:00:00Z", release_tag="1.0", release_date="2026-10-01T00:00:00Z"),
    view("m/mid", name="Mid Mod", games=("Game A",), last_commit="2026-08-01T10:00:00Z"),
]
COMMIT_ORDER = ["Zeta Mod, by z", "alpha Mod, by a", "Mid Mod, by m"]
NAME_ORDER = ["alpha Mod, by a", "Mid Mod, by m", "Zeta Mod, by z"]
GAME_ORDER = ["Mid Mod, by m", "alpha Mod, by a", "Zeta Mod, by z"]

LINKS = [
    Entry(link="https://example.org/b/", games=("Factorio",), name="Bravo Mod", author="B"),
    Entry(link="https://example.org/a/", games=("Zelda",), name="Alpha Mod", author="A"),
]

failures = []


def check(label, condition, detail=""):
    print("%s %s%s" % ("ok" if condition else "FAILED", label, "" if condition else " (%s)" % detail))
    if not condition:
        failures.append(label)


def headings(page):
    return [text.strip() for text in page.locator("h2").all_inner_texts()]


def main():
    with tempfile.TemporaryDirectory() as folder:
        site = pathlib.Path(folder)
        write_site(site, {"index.html": render_index(VIEWS, NOW), "elsewhere.html": render_elsewhere(LINKS)})
        address = (site / "index.html").as_uri()
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(address)

            check("sort buttons are visible", page.is_visible("#sort-buttons"))

            page.get_by_role("button", name="Sort by name").click()
            check("name order is A to Z", headings(page) == NAME_ORDER, headings(page))
            pressed = [b.get_attribute("aria-pressed") for b in page.locator("#sort-buttons button").all()]
            check("only the name button is pressed", pressed == ["false", "false", "true", "false", "false"], pressed)
            status = page.locator("#sort-status").inner_text()
            check("status announces the order", status.strip() == "Sorted by name, A to Z. 3 mods.", status)
            focused = page.evaluate("document.activeElement.textContent")
            check("focus stays on the button", focused == "Sort by name", focused)
            check("address records the order", page.url.endswith("?sort=name"), page.url)

            page.get_by_role("button", name="Sort by game").focus()
            page.keyboard.press("Enter")
            check("Enter on a button sorts by game", headings(page) == GAME_ORDER, headings(page))
            focused = page.evaluate("document.activeElement.textContent")
            check("focus stays on the button after Enter", focused == "Sort by game", focused)
            page.keyboard.press("Enter")
            again = page.locator("#sort-status").inner_text()
            check("pressing the same button again changes the status text", again != status and "Sorted by game" in again, repr(again))

            page.get_by_role("button", name="Sort by name").click()
            page.reload()
            check("reloaded address keeps the order", headings(page) == NAME_ORDER, headings(page))
            check("reload does not announce", page.locator("#sort-status").inner_text().strip() == "")

            page.get_by_role("button", name="Sort by last commit").click()
            check("default order clears the query", "?" not in page.url, page.url)

            first = page.locator("#mod-list article li").nth(1).inner_text()
            check("relative age follows the date", re.search(r"^Last commit .*\d{4}, (\d+ \w+ ago|today|yesterday)", first) is not None, first)

            quiet = browser.new_context(java_script_enabled=False).new_page()
            quiet.goto(address)
            check("without the script every mod is listed in commit order", headings(quiet) == COMMIT_ORDER, headings(quiet))
            check("without the script the sort buttons stay hidden", not quiet.is_visible("#sort-buttons"))

            other = browser.new_page()
            other.goto((site / "elsewhere.html").as_uri())
            check("elsewhere page starts in name order", headings(other) == ["Alpha Mod, by A", "Bravo Mod, by B"], headings(other))
            other.get_by_role("button", name="Sort by game").click()
            check("elsewhere page sorts by game", headings(other) == ["Bravo Mod, by B", "Alpha Mod, by A"], headings(other))
            check("elsewhere status announces", other.locator("#sort-status").inner_text().strip() == "Sorted by game, A to Z. 2 mods.")
            check("elsewhere address records game", other.url.endswith("?sort=game"), other.url)
            other.get_by_role("button", name="Sort by name").click()
            check("elsewhere default order clears the query", "?" not in other.url, other.url)
            browser.close()
    if failures:
        print("%d checks failed" % len(failures))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
