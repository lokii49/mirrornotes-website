#!/usr/bin/env python3
"""Give every subpage (comparison, guide, blog, help, legal, MCP, About, What's New) the homepage's top bar,
phone-sized comparison tables and tappable footer links.

- nav: "← MirrorNotes / Page" becomes the wordmark (same home link) plus a "Get the app" button.
  The page name moves into the page's own label: "Comparison · Rosebud Alternative"; blog posts read "Blog · Engineering".
  A page name that only repeats the label or the h1 (the legal pages) is dropped.
- tables (.data-table): every cell after the first gets data-label="<its column header>" and its content wrapped
  in a <span>, so tools/subpage-chrome.css can show each row as a card below 600px. Desktop keeps the table.
- CSS: tools/subpage-chrome.css goes at the end of each page's first <style> block (apply_altpage_css.py appends
  the same block, so either script can run first).

Idempotent. Run from website/:  python3 tools/subpage_chrome.py
"""
import html
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
WEB = HERE.parent
SNIPPET = (HERE / "subpage-chrome.css").read_text().rstrip("\n")
START, END = "    /* subpage chrome:", "    /* end subpage chrome */"
STORE = "https://apps.apple.com/app/id6769007201"
APPLE = '<svg viewBox="0 0 24 24"><path d="M16.4 12.6c0-2.5 2-3.6 2.1-3.7-1.2-1.7-3-1.9-3.6-2-1.5-.2-3 .9-3.8.9-.8 0-2-.9-3.3-.9C6.1 7 4.5 8 3.6 9.5c-1.9 3.3-.5 8.2 1.4 10.9.9 1.3 2 2.8 3.4 2.7 1.4-.1 1.9-.9 3.5-.9s2.1.9 3.5.9c1.5 0 2.4-1.3 3.3-2.6 1-1.5 1.5-3 1.5-3.1-.1 0-2.8-1.1-2.8-4.8zM14 5.3c.7-.9 1.2-2.1 1.1-3.3-1 0-2.3.7-3 1.6-.7.8-1.3 2-1.1 3.2 1.1.1 2.3-.6 3-1.5z"/></svg>'
# the homepage nav button's own wording in each language (tools/build_locales.py)
GET_APP = {"en": "Get the app", "de": "App laden", "es": "Descargar la app", "fr": "Télécharger l'app", "it": "Scarica l'app",
           "pt": "Baixar o app", "ja": "アプリを入手", "ko": "앱 받기", "ru": "Скачать приложение", "zh": "获取应用"}
NAV = re.compile(r'<nav>\s*<a href="([^"]*)" class="nav-back">← MirrorNotes</a>\s*<span class="nav-sep">/</span>\s*<span class="nav-title">([^<]*)</span>\s*</nav>')


def h1_text(s):
    m = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))).strip().lower() if m else ""


def label_cells(table):
    head = re.search(r"<thead>(.*?)</thead>", table, re.S)
    assert head, "table without <thead>"
    ths = [html.unescape(re.sub(r"<[^>]+>", "", t)).strip() for t in re.findall(r"<th[^>]*>(.*?)</th>", head.group(1), re.S)]
    assert "colspan" not in table and "rowspan" not in table

    def row(m):
        cells = list(re.finditer(r"<td([^>]*)>(.*?)</td>", m.group(0), re.S))
        assert len(cells) == len(ths), (len(cells), ths, m.group(0)[:120])
        out, last = [], 0
        for i, c in enumerate(cells):
            out.append(m.group(0)[last:c.start()])
            attrs, body = c.group(1), c.group(2)
            assert "<td" not in body and "<table" not in body
            if i and "data-label=" not in attrs:
                out.append(f'<td{attrs} data-label="{html.escape(ths[i], quote=True)}"><span>{body}</span></td>')
            else:
                out.append(c.group(0))
            last = c.end()
        out.append(m.group(0)[last:])
        return "".join(out)

    body = re.search(r"<tbody>(.*?)</tbody>", table, re.S)
    assert body, "table without <tbody>"
    assert "<th" not in body.group(1)
    new_body = re.sub(r"<tr[^>]*>.*?</tr>", row, body.group(1), flags=re.S)
    return table[:body.start(1)] + new_body + table[body.end(1):]


def main():
    changed = 0
    for f in sorted(list(WEB.glob("*.html")) + list(WEB.glob("*/*.html"))):
        s = orig = f.read_text()
        if 'class="nav-back"' not in s and START not in s:
            continue
        lang = f.parent.name if f.parent.name in GET_APP else "en"
        m = NAV.search(s)
        if m:
            home, title = m.group(1), m.group(2)
            s = s[:m.start()] + (f'<nav aria-label="Main">\n    <a href="{home}" class="nav-home"><img src="/icon-192.png" alt="" width="28" height="28">MirrorNotes</a>\n'
                                 f'    <a class="nav-cta" href="{STORE}">{APPLE}{GET_APP[lang]}</a>\n  </nav>') + s[m.end():]
            lab = re.search(r'<div class="label">([^<]*)</div>', s)
            assert lab, f
            if f.parent.name == "blog" and f.name != "index.html":
                crumb = f'<a href="/blog/">{title}</a> · {lab.group(1)}'
            elif html.unescape(title).lower() in (html.unescape(lab.group(1)).lower(), h1_text(s)):
                crumb = lab.group(1)
            else:
                crumb = f"{lab.group(1)} · {title}"
            s = s[:lab.start(1)] + crumb + s[lab.end(1):]
        assert 'class="nav-back"' not in s, f
        s = re.sub(r'<table class="data-table"[^>]*>.*?</table>', lambda t: label_cells(t.group(0)), s, flags=re.S)
        # CSS: replace an earlier copy, else add at the end of the first <style> block
        if START in s:
            a = s.index(START); b = s.index(END, a) + len(END)
            s = s[:a] + SNIPPET + s[b:]
        else:
            i = s.index("\n  </style>")
            s = s[:i] + "\n\n" + SNIPPET + s[i:]
        if s != orig:
            f.write_text(s); changed += 1
    print("updated", changed, "pages")


if __name__ == "__main__":
    sys.exit(main())
