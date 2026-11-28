"""A small HTML reader for checking the structure of built pages."""

import html
import html.parser
import re

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def collapse(text):
    return re.sub(r"\s+", " ", text).strip()


class Page(html.parser.HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.starts = []      # (tag, attrs dict)
        self.captures = []    # (tag, list of text pieces), one per element in document order
        self.open = []        # indexes into captures for elements still open
        self.text = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.starts.append((tag, {k: ("" if v is None else v) for k, v in attrs}))
        if tag not in VOID:
            self.captures.append((tag, []))
            self.open.append(len(self.captures) - 1)

    def handle_startendtag(self, tag, attrs):
        self.starts.append((tag, {k: ("" if v is None else v) for k, v in attrs}))

    def handle_endtag(self, tag):
        for position in range(len(self.open) - 1, -1, -1):
            if self.captures[self.open[position]][0] == tag:
                del self.open[position:]
                break

    def handle_data(self, data):
        self.text.append(data)
        for index in self.open:
            self.captures[index][1].append(data)

    def attrs(self, tag, **match):
        return [a for t, a in self.starts if t == tag and all(a.get(k) == v for k, v in match.items())]

    def all_attrs(self):
        return [a for _, a in self.starts]

    def texts(self, tag):
        return [collapse("".join(pieces)) for t, pieces in self.captures if t == tag]

    def all_text(self):
        return collapse("".join(self.text))


def parse(text):
    return Page(text)


def text_of(fragment):
    return collapse(html.unescape(re.sub(r"<[^>]+>", "", fragment)))
