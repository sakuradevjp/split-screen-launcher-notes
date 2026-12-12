# -*- coding: utf-8 -*-
"""Add a link to the three-screens how-to page at the end of the "what-is"
section of each main page (top + 14 languages). Idempotent (marker comment).
The link text is the H1 of that language's three-screens page.

    python _link_three_screens.py
"""
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).parent
LANGS = ["en", "ja", "ko", "zh-CN", "zh-TW", "es", "pt-BR", "fr", "de", "it", "ru", "ar", "hi", "th", "vi"]
MARK = "<!-- three-screens-link -->"

for lang in LANGS:
    page = ROOT / ("index.html" if lang == "en" else f"{lang}/index.html")
    raw = page.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    t = raw.decode("utf-8-sig")
    if MARK in t:
        print("skip", lang); continue
    src = (ROOT / "_three_screens" / f"{lang}.md").read_text(encoding="utf-8")
    h1 = re.search(r"^# (.+)$", src, re.M).group(1).strip()
    block = (f'    {MARK}\n'
             f'    <p style="margin-top: 24px; padding: 14px 18px; background: #EFF6FF; border-radius: 8px;">\n'
             f'      ▶ <a href="three-screens/" style="font-weight: 600;">{h1}</a>\n'
             f'    </p>\n')
    anchor = '  </section>\n\n  <section id="sideedge">'
    nl = "\r\n" if "\r\n" in t else "\n"
    a = anchor.replace("\n", nl)
    assert t.count(a) == 1, (lang, t.count(a))
    t = t.replace(a, block.replace("\n", nl) + a)
    page.write_bytes((b"\xef\xbb\xbf" if bom else b"") + t.encode("utf-8"))
    print("linked", lang, h1)
