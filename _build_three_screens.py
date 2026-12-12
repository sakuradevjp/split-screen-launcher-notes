# -*- coding: utf-8 -*-
"""Build the "three apps at once" how-to pages (one per language).

Sources:  _three_screens/<lang>.md   (title:/description: lines, then Markdown body)
Output:   three-screens/index.html (English), <lang>/three-screens/index.html
Also adds/refreshes the three-screens entries in sitemap.xml.

    python _build_three_screens.py
"""
import html
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).parent
SRC = ROOT / "_three_screens"
BASE = "https://sakuradevjp.github.io/split-screen-launcher-notes"
SITE_PATH = "/split-screen-launcher-notes"
PLAY = "https://play.google.com/store/apps/details?id=com.ryodev.splitscreen"
HERO = f"{SITE_PATH}/assets/three-screens/hero.webp"

# Same order and names as the language bar on the main pages.
LANGS = [("en", "English"), ("ja", "日本語"), ("ko", "한국어"), ("zh-CN", "简体中文"),
         ("zh-TW", "繁體中文"), ("es", "Español"), ("pt-BR", "Português (BR)"),
         ("fr", "Français"), ("de", "Deutsch"), ("it", "Italiano"), ("ru", "Русский"),
         ("ar", "العربية"), ("hi", "हिन्दी"), ("th", "ไทย"), ("vi", "Tiếng Việt")]
RTL = {"ar"}


def page_url(lang, abs_=True):
    p = "/three-screens/" if lang == "en" else f"/{lang}/three-screens/"
    return (BASE if abs_ else SITE_PATH) + p


def top_url(lang):
    return f"{SITE_PATH}/" if lang == "en" else f"{SITE_PATH}/{lang}/"


def main_page(lang):
    return ROOT / ("index.html" if lang == "en" else f"{lang}/index.html")


def borrowed_style():
    """The main English page's <style> block, so the look stays the same."""
    t = main_page("en").read_text(encoding="utf-8-sig")
    return re.search(r"<style>.*?</style>", t, re.S).group(0)


def disclosure(lang):
    """The first footer paragraph of that language's main page (the developer-wrote-this note)."""
    t = main_page(lang).read_text(encoding="utf-8-sig")
    return re.search(r"<footer>.*?<p>(.*?)</p>", t, re.S).group(1).strip()


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    return s


def md_to_html(md):
    """Small converter for exactly what these pages use: #/##/### headings, lists
    (two levels), tables, bold, paragraphs, and two bracket lines: the first is the
    screenshot (its next paragraph is the caption), the second is the Play button."""
    lines = md.split("\n")
    out, i, n = [], 0, len(lines)
    h1 = sub = None
    brackets = 0
    while i < n:
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("# ") and h1 is None:
            h1 = s[2:].strip()
            i += 1
            continue
        if s.startswith("## ") and h1 is not None and sub is None and not out:
            sub = s[3:].strip()
            i += 1
            continue
        if s.startswith("### "):
            out.append(f"<h3>{inline(s[4:])}</h3>")
            i += 1
            continue
        if s.startswith("## "):
            out.append(f"<h2>{inline(s[3:])}</h2>")
            i += 1
            continue
        if re.fullmatch(r"\[[^\]]+\]", s):
            brackets += 1
            if brackets == 1:
                i += 1
                cap = []
                while i < n and not lines[i].strip():
                    i += 1
                while i < n and lines[i].strip() and not lines[i].lstrip().startswith(("#", "-", "|", "[")):
                    cap.append(lines[i].strip())
                    i += 1
                capt = " ".join(cap)
                out.append(
                    '<figure class="ts-shot">'
                    f'<img src="{HERO}" width="540" height="1200" alt="{html.escape(capt)}" loading="eager">'
                    f"<figcaption>{inline(capt)}</figcaption></figure>")
            else:
                out.append(f'<p class="ts-cta"><a class="cta-btn" href="{PLAY}">{inline(s[1:-1])}</a></p>')
                i += 1
            continue
        if s.startswith("|"):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            head, body = rows[0], rows[1:]
            t = ['<div class="table-wrap"><table class="ts-table"><thead><tr>']
            t += [f"<th>{inline(c)}</th>" for c in head]
            t.append("</tr></thead><tbody>")
            for r in body:
                t.append("<tr>" + "".join(f'<td data-label="{html.escape(head[k] if k < len(head) else "")}">{inline(c)}</td>'
                                          for k, c in enumerate(r)) + "</tr>")
            t.append("</tbody></table></div>")
            out.append("".join(t))
            continue
        if re.match(r"^\s*- ", line):
            items = []  # (level, text)
            while i < n and re.match(r"^\s*- ", lines[i]):
                lead = len(lines[i]) - len(lines[i].lstrip())
                items.append((1 if lead >= 2 else 0, lines[i].strip()[2:]))
                i += 1
            h = ["<ul>"]
            for k, (lvl, txt) in enumerate(items):
                if lvl == 1:
                    continue
                h.append(f"<li>{inline(txt)}")
                kids = []
                for lvl2, t2 in items[k + 1:]:
                    if lvl2 == 0:
                        break
                    kids.append(t2)
                if kids:
                    h.append("<ul>" + "".join(f"<li>{inline(t2)}</li>" for t2 in kids) + "</ul>")
                h.append("</li>")
            h.append("</ul>")
            out.append("".join(h))
            continue
        para = []
        while i < n and lines[i].strip() and not re.match(r"^(#|\s*- |\||\[[^\]]+\]\s*$)", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        # FAQ: a bold question line followed by its answer line stays one block, split by <br>
        if para:
            out.append("<p>" + "<br>".join(inline(p) for p in para) + "</p>")
    return h1, sub, "\n".join(out)


EXTRA_CSS = """<style>
  .ts-article { padding: 48px 0 72px; }
  .ts-article h1 { font-size: 34px; margin-bottom: 12px; letter-spacing: -0.02em; }
  .ts-article .sub { font-size: 18px; color: var(--text-muted); margin-bottom: 28px; }
  .ts-article h2 { margin-top: 48px; font-size: 26px; }
  .ts-article ul { padding-inline-start: 22px; margin-bottom: 16px; }
  .ts-article li { margin: 4px 0; }
  .ts-article li ul { margin: 4px 0 0; }
  .ts-shot { margin: 28px auto; max-width: 320px; text-align: center; }
  .ts-shot img { width: 100%; height: auto; border-radius: 16px; box-shadow: 0 20px 40px rgba(0,0,0,0.12); }
  .ts-shot figcaption { color: #64748b; margin-top: 10px; font-size: 13px; }
  .ts-table { width: 100%; border-collapse: collapse; font-size: 15px; }
  .ts-table th, .ts-table td { border: 1px solid var(--border); padding: 10px 12px; text-align: start; vertical-align: top; }
  .ts-table thead th { background: #EAF1FF; }
  .ts-cta { text-align: center; margin: 24px 0; }
  .ts-back { font-size: 14px; margin-bottom: 20px; }
  @media (max-width: 640px) {
    .ts-article h1 { font-size: 28px; }
    .ts-table thead { display: none; }
    .ts-table, .ts-table tbody, .ts-table tr, .ts-table td { display: block; width: 100%; }
    .ts-table tr { margin-bottom: 12px; border: 1px solid var(--border); border-radius: 8px; }
    .ts-table td { border: none; border-bottom: 1px solid var(--border); }
    .ts-table td::before { content: attr(data-label); display: block; font-weight: 600; font-size: 13px; color: var(--text-muted); }
  }
</style>"""


def build(lang, style):
    raw = (SRC / f"{lang}.md").read_text(encoding="utf-8")
    meta, _, body = raw.partition("\n\n")
    title = re.search(r"^title: (.*)$", meta, re.M).group(1).strip()
    desc = re.search(r"^description: (.*)$", meta, re.M).group(1).strip()
    h1, sub, content = md_to_html(body)
    alts = "\n".join(f'<link rel="alternate" hreflang="{l}" href="{page_url(l)}">' for l, _ in LANGS)
    alts += f'\n<link rel="alternate" hreflang="x-default" href="{page_url("en")}">'
    nav = "\n".join(
        f'    <a href="{page_url(l, False)}" style="color: {"#3A7AFE; font-weight: 700" if l == lang else "#555"};">{name}</a>'
        for l, name in LANGS)
    dir_attr = ' dir="rtl"' if lang in RTL else ""
    page = f"""<!DOCTYPE html>
<html lang="{lang}"{dir_attr}>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(title, quote=False)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{page_url(lang)}">
<link rel="icon" type="image/png" href="{BASE}/favicon.png">
{alts}
<meta property="og:type" content="article">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{page_url(lang)}">
<meta property="og:image" content="{BASE}/assets/three-screens/hero.webp">
{style}
{EXTRA_CSS}
</head>
<body>

<nav style="padding: 10px 0; background: #f8fafc; border-bottom: 1px solid #e2e8f0; font-size: 13px; text-align: center;">
  <div class="container" style="display: flex; gap: 14px; flex-wrap: wrap; justify-content: center;">
{nav}
  </div>
</nav>

<article class="ts-article">
  <div class="container">
    <p class="ts-back"><a href="{top_url(lang)}">Split Screen Launcher</a></p>
    <h1>{inline(h1)}</h1>
    <p class="sub">{inline(sub or "")}</p>
{content}
  </div>
</article>

<footer>
  <div class="container">
    <p>{disclosure(lang)}</p>
  </div>
</footer>

</body>
</html>
"""
    out = ROOT / ("three-screens" if lang == "en" else f"{lang}/three-screens") / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return out


def update_sitemap(today):
    sm = ROOT / "sitemap.xml"
    t = sm.read_text(encoding="utf-8")
    t = re.sub(r"\s*<url>\s*<loc>[^<]*/three-screens/</loc>.*?</url>", "", t, flags=re.S)
    alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{l}" href="{page_url(l)}"/>' for l, _ in LANGS)
    alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{page_url("en")}"/>'
    entries = "".join(
        f"\n  <url>\n    <loc>{page_url(l)}</loc>\n    <lastmod>{today}</lastmod>\n"
        f"    <changefreq>monthly</changefreq>\n    <priority>0.7</priority>{alts}\n  </url>"
        for l, _ in LANGS)
    t = t.rstrip().removesuffix("</urlset>").rstrip() + entries + "\n</urlset>\n"
    sm.write_text(t, encoding="utf-8")


if __name__ == "__main__":
    import datetime
    style = borrowed_style()
    for lang, _ in LANGS:
        print("wrote", build(lang, style).relative_to(ROOT))
    update_sitemap(datetime.date.today().isoformat())
    print("sitemap.xml updated")
