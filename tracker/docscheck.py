"""The documentation check: were install steps and a keys list found?

A part counts as found when a README heading names it, when a document file is named for it,
when a general guide file in a docs folder has a heading that names it, or when the list entry
has a docs link. Body text is never read for this, so a "found" stays trustworthy.
"""

import dataclasses
import html
import re

DEV_HEADING = re.compile(r"\b(build|builds|building|built|source|develop\w*|compil\w*|contribut\w*|toolchain|sdk|command[- ]line)\b", re.I)
INSTALL_HEADING = re.compile(r"(?<!un)install|set\s?up|setting (it )?up|getting started|quick\s?start|download", re.I)
KEYS_HEADING = re.compile(r"\bkeys\b|hotkey|shortcut|\bcontrols\b|keybind|key ?bind|keyboard|\bbindings\b|\bkey (list|map|mapping|reference|commands?|layout|configuration)", re.I)
INSTALL_FILE = re.compile(r"^(install|installation|installing|setup|getting-started)\.(md|txt|html?)$", re.I)
KEYS_FILE = re.compile(r"^(keys|controls|keybindings|keybinds|key-bindings|hotkeys|shortcuts|keyboard)(-(keys|shortcuts|actions|play|list|reference|and-input))?\.(md|txt|html?)$", re.I)
GUIDE_FILE = re.compile(r"^(guide|user-guide|userguide|manual|readme|usage|how-to-play|index)\.(md|txt)$", re.I)
MENTIONS = [("NVDA", r"\bnvda\b", re.I), ("JAWS", r"\bjaws\b", re.I), ("Narrator", r"\bNarrator\b", 0),
            ("VoiceOver", r"\bvoice\s?over\b", re.I), ("Orca", r"\bOrca\b", 0), ("TalkBack", r"\btalk\s?back\b", re.I),
            ("ZDSR", r"\bzdsr\b", re.I), ("SAPI", r"\bsapi\b", re.I)]
MAX_GUIDES = 3

ATX = re.compile(r"^ {0,3}#{1,6}(?!#)\s*(.*?)(?:\s+#+)?\s*$")
BOLD = re.compile(r"^\s*(\*\*|__)(.+?)\1\s*:?\s*$")
SETEXT = re.compile(r"^ {0,3}(=+|-{3,})\s*$")
HTML_HEADING = re.compile(r"<h[1-6][^>]*>(.*?)</h[1-6]\s*>", re.I)
TAG = re.compile(r"<[^>]+>")
FENCE = re.compile(r"^ {0,3}(```|~~~)")
LIST_ITEM = re.compile(r"^\s*([-*+]|\d+[.)])\s")


@dataclasses.dataclass(frozen=True)
class Part:
    found: bool
    source: str


@dataclasses.dataclass(frozen=True)
class DocsResult:
    install: Part
    keys: Part


def headings(text):
    found = []
    in_fence = False
    pending = None  # the last plain text line, which an underline below it would make a heading
    for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if FENCE.match(line):
            in_fence = not in_fence
            pending = None
            continue
        if in_fence:
            continue
        underline = SETEXT.match(line)
        if underline and pending:
            found.append(pending)
            pending = None
            continue
        pending = None
        atx = ATX.match(line)
        if atx:
            if atx.group(1).strip():
                found.append(atx.group(1).strip())
            continue
        bold = BOLD.match(line)
        if bold:
            found.append(bold.group(2).strip().rstrip(":").strip())
            continue
        tags = HTML_HEADING.findall(line)
        if tags:
            found.extend(html.unescape(TAG.sub("", t)).strip() for t in tags if TAG.sub("", t).strip())
            continue
        if line.strip() and not LIST_ITEM.match(line) and not line.lstrip().startswith(("<", "|", ">")):
            pending = line.strip()
    return found


def heading_names(text, pattern):
    return any(pattern.search(h) and not DEV_HEADING.search(h) for h in headings(text))


def base_name(path):
    return path.rsplit("/", 1)[-1]


def check_part(readme, top_level, docs_files, guide_texts, docs_link, heading_pattern, file_pattern):
    if docs_link:
        return Part(True, "list link")
    if readme and heading_names(readme, heading_pattern):
        return Part(True, "README heading")
    for path in list(top_level) + list(docs_files):
        if file_pattern.match(base_name(path)):
            return Part(True, "file " + path)
    for path, text in guide_texts.items():
        if heading_names(text, heading_pattern):
            return Part(True, "guide " + path)
    return Part(False, "")


def check_docs(readme, top_level, docs_files, guide_texts, docs_link):
    return DocsResult(
        install=check_part(readme, top_level, docs_files, guide_texts, docs_link, INSTALL_HEADING, INSTALL_FILE),
        keys=check_part(readme, top_level, docs_files, guide_texts, docs_link, KEYS_HEADING, KEYS_FILE),
    )


def mentions(text):
    if not text:
        return []
    return [name for name, pattern, flags in MENTIONS if re.search(pattern, text, flags)]


def guide_candidates(docs_files):
    return [path for path in docs_files if GUIDE_FILE.match(base_name(path))][:MAX_GUIDES]
