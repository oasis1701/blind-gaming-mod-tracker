import pathlib
import re
import tempfile
import unittest

from tests.fakes import NOW, entry, view
from tests.htmlcheck import parse, text_of
from tracker.modlist import Entry
from tracker.ordering import ORDERS
from tracker.render import full_date, mod_facts, render_about, render_elsewhere, render_index, write_site


class Facts(unittest.TestCase):
    def test_full_date(self):
        self.assertEqual(full_date("2026-11-04T10:00:00Z"), "4 November 2026")
        self.assertEqual(full_date("2026-11-20"), "20 November 2026")

    def test_facts_sentence_for_a_full_entry(self):
        v = view("o/r", games=("Example Game",), description="Speaks the map", own_commits=733,
                 last_commit="2026-11-24T10:00:00Z", commit_message="Add the map reader",
                 release_tag="1.2", release_date="2026-11-10T09:00:00Z",
                 install_found=True, keys_found=False, is_fork=True, fork_of="other-owner/other-repo",
                 docs_link="https://example.org/guide")
        self.assertEqual(text_of(mod_facts(v)),
            "For Example Game. Description: Speaks the map. Last commit 24 November 2026. Last commit message: Add the map reader. "
            "733 commits of its own. "
            "Last release 1.2, 10 November 2026. Install steps found. "
            "Keys list not found in the README or docs. Fork of other-owner/other-repo. Guide.")
        self.assertIn('<time datetime="2026-11-24T10:00:00Z">24 November 2026</time>', mod_facts(v))
        self.assertIn('href="https://example.org/guide"', mod_facts(v))

    def test_long_commit_message_is_shown_whole(self):
        items = [text_of(item) for item in re.findall(r"<li>(.*?)</li>", mod_facts(view("o/r", commit_message=" ".join(["word"] * 60))))]
        (message,) = [item[len("Last commit message: "):] for item in items if item.startswith("Last commit message: ")]
        self.assertEqual(message, " ".join(["word"] * 60) + ".")

    def test_facts_sentence_variants(self):
        cases = [(dict(games=("A", "B", "C")), "For A, B and C."),
                 (dict(games=("A", "B")), "For A and B."),
                 (dict(release_tag=None, release_date=None), "No release."),
                 (dict(release_tag="0.9", release_date="2026-11-24T00:00:00Z", prerelease=True), "Last release 0.9, 24 November 2026, pre-release."),
                 (dict(last_commit=None), "Last commit not determined."),
                 (dict(install_found=True, keys_found=True), "Install steps found. Keys list found."),
                 (dict(install_found=False), "Install steps not found in the README or docs."),
                 (dict(commit_message="Fix the menus."), "Last commit message: Fix the menus."),
                 (dict(commit_message="It works!"), "Last commit message: It works! "),
                 (dict(description="Makes the game talk!"), "Description: Makes the game talk! "),
                 (dict(description="Makes the game talk"), "Description: Makes the game talk."),
                 (dict(commit_count=1), "1 commit."),
                 (dict(commit_count=412), "412 commits."),
                 (dict(commit_count=7121), "7,121 commits."),
                 (dict(is_fork=True, own_commits=5, commit_count=999), "5 commits of its own."),
                 (dict(is_fork=True, fork_of=None), "Fork."),
                 (dict(archived=True), "Archived by its owner."),
                 (dict(stale_since="2026-11-20"), "Facts last confirmed on 20 November 2026."),
                 (dict(missing_since="2026-11-25"), "Repository not found since 25 November 2026."),
                 (dict(note="Continues an earlier mod."), "Continues an earlier mod.")]
        for fields, expected in cases:
            with self.subTest(expected):
                self.assertIn(expected, text_of(mod_facts(view("o/r", **fields))))
        plain = text_of(mod_facts(view("o/r")))
        for absent in ("message", "Description", "commit.", "commits", "Fork", "Archived", "Guide", "confirmed", "not found since"):
            self.assertNotIn(absent, plain)


class Index(unittest.TestCase):
    def test_other_peoples_text_is_escaped(self):
        v = view("o/r", name='Cook, Serve <3 & "more"', author="A<b>", games=("G <script>alert(1)</script>",),
                 release_tag="<img src=x>", release_date="2026-11-24T00:00:00Z", note="5 > 4 & so on",
                 commit_message="Merge <b>branch</b> & fix")
        page = render_index([v], NOW)
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img", page)
        self.assertNotIn("<b>branch", page)
        self.assertIn("Merge &lt;b&gt;branch&lt;/b&gt; &amp; fix", page)
        self.assertIn("Cook, Serve &lt;3 &amp; &quot;more&quot;, by A&lt;b&gt;", page)
        self.assertIn("5 &gt; 4 &amp; so on", page)

    def test_link_values_are_escaped(self):
        v = view("o/r", url='https://github.com/o/r" onclick="x', docs_link="https://x.org/?a=1&b=2")
        page = render_index([v], NOW)
        self.assertNotIn('" onclick="x', page)
        self.assertIn('href="https://x.org/?a=1&amp;b=2"', page)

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
        self.assertEqual(len([a for a in doc.all_attrs() if any(k.startswith("aria-") and k != "aria-pressed" for k in a)]), 0)
        self.assertEqual(doc.attrs("p", id="sort-status")[0]["role"], "status")
        self.assertIn("hidden", doc.attrs("fieldset", id="sort-buttons")[0])
        self.assertEqual(len(doc.attrs("main", id="mods")), 1)
        self.assertEqual(doc.attrs("a")[0]["href"], "#mods")
        self.assertTrue(all(k in doc.attrs("article")[0] for k in ("data-key", "data-rank-commit", "data-rank-release", "data-rank-name", "data-rank-game", "data-rank-docs")))
        self.assertEqual([a["data-rank-commit"] for a in doc.attrs("article")], ["0", "1"])
        self.assertIn("2 mods listed. Facts refreshed", doc.all_text())
        self.assertIn("27 November 2026 at 05:17 UTC", doc.all_text())
        self.assertEqual([a["href"] for a in doc.attrs("a") if a["href"].endswith(".html")], ["elsewhere.html", "about.html"])
        self.assertEqual([a["src"] for a in doc.attrs("script")], ["tracker.js"])
        self.assertEqual([a["href"] for a in doc.attrs("link")], ["style.css"])
        self.assertNotIn("http", " ".join(a.get("src", "") for a in doc.all_attrs()))

    def test_facts_are_a_list_with_one_item_per_fact(self):
        v = view("o/r", commit_message="Fix menus", note="A note.")
        doc = parse(render_index([v], NOW))
        self.assertEqual(len(doc.attrs("ul", **{"class": "facts"})), 1)
        nav_items = 2
        self.assertEqual(doc.texts("li")[nav_items:], [
            "For Example Game.", "Last commit 24 November 2026.", "Last commit message: Fix menus.", "No release.",
            "Install steps not found in the README or docs.", "Keys list not found in the README or docs.",
            "A note."])
        self.assertEqual(doc.texts("p")[-1:], [""])   # the status message is the last paragraph, so articles hold none

    def test_keys_inside_the_mod(self):
        text = text_of(mod_facts(view("o/r", keys_found=True, keys_in_mod=True)))
        self.assertIn("Keys list is inside the mod.", text)
        self.assertNotIn("Keys list found", text)

    def test_elsewhere_page(self):
        entries = [Entry(link="https://example.org/zeta/", games=("Zeta Game",), name="Zeta Mod", author="Zed", forum=(77,), note="A note."),
                   Entry(link="https://www.nexusmods.com/x/mods/1", games=("Alpha Game", "Beta Game"), name="alpha mod", author="Ann"),
                   entry("a/b")]
        page = render_elsewhere(entries)
        doc = parse(page)
        self.assertEqual(doc.texts("h1"), ["Mods hosted elsewhere"])
        self.assertEqual(doc.texts("h2"), ["alpha mod, by Ann", "Zeta Mod, by Zed"])
        self.assertIn("These mods are not on GitHub, so the tracker cannot show when they were last updated.", doc.all_text())
        self.assertIn("2 mods listed.", doc.all_text())
        self.assertIn("For Alpha Game and Beta Game. Hosted at nexusmods.com.", doc.all_text())
        self.assertIn("For Zeta Game. Hosted at example.org. A note.", doc.all_text())
        self.assertNotIn("forum.audiogames.net", page)
        self.assertEqual(doc.texts("button"), ["Sort by name", "Sort by game"])
        self.assertEqual([b.get("aria-pressed") for b in doc.attrs("button")], ["true", "false"])
        self.assertEqual([a["data-rank-name"] for a in doc.attrs("article")], ["0", "1"])
        self.assertEqual([a["data-rank-game"] for a in doc.attrs("article")], ["0", "1"])
        self.assertTrue(all("data-rank-commit" not in a for a in doc.attrs("article")))
        self.assertEqual([a["href"] for a in doc.attrs("a") if "rel" not in a][:3], ["#mods", "index.html", "about.html"])
        self.assertEqual(doc.attrs("p", id="sort-status")[0]["role"], "status")
        self.assertEqual([a["src"] for a in doc.attrs("script")], ["tracker.js"])

    def test_elsewhere_game_order(self):
        entries = [Entry(link="https://a.org/", games=("Zelda",), name="A", author="X"),
                   Entry(link="https://b.org/", games=("Factorio",), name="B", author="Y")]
        doc = parse(render_elsewhere(entries))
        self.assertEqual([(a["data-key"], a["data-rank-game"]) for a in doc.attrs("article")], [("https://a.org/", "1"), ("https://b.org/", "0")])

    def test_about_page(self):
        page = render_about("https://github.com/someone/blind-gaming-mod-tracker")
        doc = parse(page)
        text = doc.all_text()
        for words in ("AudioGames.net", "Accessible Gaming Wiki", "GitHub", "not found in the README or docs", "open an issue",
                      "inside the mod"):
            self.assertIn(words, text)
        self.assertIn('href="https://github.com/someone/blind-gaming-mod-tracker/issues"', page)
        self.assertNotIn("/issues", render_about(None))
        self.assertIn("open an issue", parse(render_about(None)).all_text())
        self.assertEqual(doc.texts("h1"), ["About the Blind Gaming Mod Tracker"])
        self.assertGreater(len(doc.texts("h2")), 2)
        self.assertEqual(doc.texts("h3"), [])
        self.assertEqual(doc.attrs("script"), [])
        self.assertEqual([a["href"] for a in doc.attrs("a")][:3], ["#mods", "index.html", "elsewhere.html"])

    def test_one_mod_is_singular(self):
        self.assertIn("1 mod listed.", parse(render_index([view("a/one")], NOW)).all_text())

    def test_page_bytes_are_utf8_with_unix_endings(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = pathlib.Path(folder) / "site"
            write_site(tmp, {"index.html": render_index([view("o/r", name="Pokémon Access", games=("Покемон 🎮",))], NOW)})
            data = (tmp / "index.html").read_bytes()
            self.assertIn("Pokémon Access".encode("utf-8"), data)
            self.assertIn("Покемон 🎮".encode("utf-8"), data)
            self.assertNotIn(b"\r\n", data)
            self.assertTrue((tmp / "style.css").exists())
            self.assertNotIn(b"\r\n", (tmp / "style.css").read_bytes())


if __name__ == "__main__":
    unittest.main()
