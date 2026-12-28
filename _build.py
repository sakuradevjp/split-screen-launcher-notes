# -*- coding: utf-8 -*-
"""Build per-locale store landing pages from _play_listings.json.

Layout produced:
  store/index.html         — English (en-US)
  store/ja/index.html      — Japanese
  store/zh-CN/index.html   — and so on for all 13 Play locales

Inputs:
  _template.html         — page template with {{PLACEHOLDERS}}
  _play_listings.json    — fetched by _fetch_from_play.py
  _strings.py            — locale list + small UI strings (CTA labels)

Also writes store/sitemap.xml.

Usage:
  python _fetch_from_play.py    # refresh listings cache
  python _build.py              # generate pages
"""
import io
import json
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).parent
STORE_ROOT = ROOT / "store"
TEMPLATE = (ROOT / "_template.html").read_text(encoding="utf-8")
PLAY_DATA = json.loads((ROOT / "_play_listings.json").read_text(encoding="utf-8"))

from _strings import LOCALES, UI
from _reviews import REVIEWS, LANG_NAMES

BASE_URL = "https://sakuradevjp.github.io/split-screen-launcher-notes"


def store_url(slug: str) -> str:
    return f"{BASE_URL}/store/" if slug == "" else f"{BASE_URL}/store/{slug}/"


def notes_url(slug: str) -> str:
    """URL of the dev-notes article for this locale (existing pages)."""
    return f"{BASE_URL}/" if slug == "" else f"{BASE_URL}/{slug}/"


def legal_link(hreflang: str) -> str:
    """Footer link to the Japanese commerce-law notice (ja/legal/). Japanese page only."""
    if hreflang != "ja":
        return ""
    return ('\n      &nbsp;·&nbsp;\n'
            f'      <a href="{BASE_URL}/ja/legal/">特定商取引法に基づく表記</a>')


def html_escape(s: str) -> str:
    return (s.replace("&", "&amp;")
             .replace("<", "&lt;")
             .replace(">", "&gt;")
             .replace('"', "&quot;"))


# PV per page language. For v3.0 we embed the SideEdge PV — the SAME unlisted
# video used on the Play listing (unlisted is still embeddable in an iframe).
# ja gets the Japanese cut; every other locale gets the English cut, matching
# the Play listing's video locale split.
# (pre-v3.0 public copies were en=8-yhbEk3TAU / ja=qp4EX2daJbQ.)
PUBLIC_VIDEO_DEFAULT = "gN123gjWkak"           # en migration PV (public, embeddable) — channel/web SEO copy (edge-panel ASO). Play listing uses the CLEAN 9KyfJArJ0XQ
PUBLIC_VIDEO_BY_LANG = {"ja": "hWImFjdmnZU"}  # ja migration PV (public, embeddable) — channel/web SEO copy (edge-panel ASO). Play listing uses the CLEAN blexZNPHCpA

# Vertical 9:16 Shorts (public, embeddable). Shown only on phones; wider screens
# keep the 16:9 PV above. The small script at the end of _template.html picks one
# per .video-embed from these data-* attrs (single iframe, no double load).
SHORT_VIDEO_DEFAULT = "GuJ56KoiRc0"            # en Short
SHORT_VIDEO_BY_LANG = {"ja": "BzKV5RAJO4U"}    # ja Short

# Second PV: the v3 new-features "What's New" cut (SideEdge / Drag-to-Split /
# Shortcuts). Shown next to the edge-panel PV in a slider. Same locale split.
WHATSNEW_LAND_DEFAULT = "vSVu4GqaoTY"          # en What's New (16:9, public, embeddable)
WHATSNEW_LAND_BY_LANG = {"ja": "V7UBNXILufg"}  # ja What's New
WHATSNEW_SHORT_DEFAULT = "cianSGaK95I"         # en What's New Short (9:16)
WHATSNEW_SHORT_BY_LANG = {"ja": "NLHcULDJHJk"} # ja What's New Short


def _embed_box(land: str, port: str, label: str, allow: str) -> str:
    return (
        f'        <div class="video-embed" data-land="{land}" data-port="{port}" data-title="{label}">\n'
        '          <noscript>\n'
        f'            <iframe src="https://www.youtube.com/embed/{land}?rel=0"\n'
        f'                    title="{label}"\n'
        f'                    allow="{allow}"\n'
        '                    allowfullscreen></iframe>\n'
        '          </noscript>\n'
        '        </div>\n'
    )


def video_html(hreflang: str, title: str) -> str:
    vid = PUBLIC_VIDEO_BY_LANG.get(hreflang, PUBLIC_VIDEO_DEFAULT)
    short = SHORT_VIDEO_BY_LANG.get(hreflang, SHORT_VIDEO_DEFAULT)
    wland = WHATSNEW_LAND_BY_LANG.get(hreflang, WHATSNEW_LAND_DEFAULT)
    wshort = WHATSNEW_SHORT_BY_LANG.get(hreflang, WHATSNEW_SHORT_DEFAULT)
    heading = html_escape(UI.get(hreflang, UI["en"])["VIDEO_HEADING"])
    label = html_escape(title)
    allow = ("accelerometer; autoplay; clipboard-write; encrypted-media; "
             "gyroscope; picture-in-picture; web-share")
    return (
        f'    <section class="video" aria-label="{heading}">\n'
        f'      <h2>{heading}</h2>\n'
        '      <div class="pv-slider">\n'
        + _embed_box(vid, short, label, allow)
        + _embed_box(wland, wshort, label, allow)
        + '      </div>\n'
        '    </section>'
    )


# Bullet markers seen in localized Play descriptions.
BULLET_RE = re.compile(r"^[\*\-•・·]\s*")

import unicodedata


def _is_bullet(line: str) -> bool:
    return bool(BULLET_RE.match(line.strip()))


def _strip_bullet(line: str) -> str:
    return BULLET_RE.sub("", line.strip())


def _looks_like_heading(first_line: str, has_following_content: bool) -> bool:
    """Heuristic: a leading line is a section heading when it's short,
    has body content following it, and ends without trailing punctuation
    (colon excepted). Works across en / ja / zh / ar / hi / th / etc.
    because Play Store section labels ("Common Uses", "主な機能",
    "استخدامات شائعة") are label-style with no trailing punctuation,
    while prose lines end in `.` `。` `।` `،` `、` etc."""
    if not has_following_content:
        return False
    s = first_line.strip()
    if not s or len(s) > 80:
        return False
    last = s[-1]
    if last in (":", "："):
        return True
    # Any other punctuation (Unicode category starts with "P") → prose.
    return not unicodedata.category(last).startswith("P")


def fulldesc_to_html(full_desc: str) -> str:
    """Convert Play Store fullDescription text → semantic HTML.

    Rules:
    - Blank line ⇒ block separator.
    - A block whose every non-empty line starts with a bullet marker
      becomes a <ul>. The very first such block (the "* maintained /
      * no ads" pair) gets a `lead-bullets` callout class.
    - A block where SOME lines are bullets and others aren't: the
      first non-bullet line (if it leads the block) is treated as a
      section heading <h2>; the remainder is parsed bullet-by-bullet,
      with indented continuation lines folded into the previous bullet.
    - A block with NO bullets is a single <p> (with <br> for line breaks).
      Even if the first line is short, we don't promote it to <h2>:
      Play descriptions reliably pair section headings with bulleted
      content underneath, so a no-bullet block is prose.
    """
    # Keep original raw lines (with leading whitespace) so we can detect
    # indented bullet continuations like "  EN, JA, KO, ..." under a
    # bullet point.
    raw_blocks = re.split(r"\n\s*\n", full_desc.strip("\n"))
    out_parts = []

    for i, block in enumerate(raw_blocks):
        raw_lines = [ln for ln in block.split("\n") if ln.strip()]
        if not raw_lines:
            continue

        bullet_flags = [_is_bullet(ln) for ln in raw_lines]
        any_bullet = any(bullet_flags)
        all_bullet = all(bullet_flags)

        if all_bullet:
            items = [html_escape(_strip_bullet(ln)) for ln in raw_lines]
            li_html = "\n".join(f"      <li>{x}</li>" for x in items)
            cls = ' class="lead-bullets"' if i == 0 else ""
            out_parts.append(f"    <ul{cls}>\n{li_html}\n    </ul>")
            continue

        if not any_bullet:
            # No-bullet block: still might lead with a section heading
            # ("Common Uses\n<5 use case lines>") that just happens to use
            # plain newlines instead of bullets. Promote the first line to
            # <h2> only if it looks like a label, not a sentence.
            if _looks_like_heading(raw_lines[0], has_following_content=len(raw_lines) > 1):
                heading = html_escape(raw_lines[0].strip())
                out_parts.append(f"    <h2>{heading}</h2>")
                rest_text = "<br>".join(html_escape(ln.strip()) for ln in raw_lines[1:])
                out_parts.append(f"    <p>{rest_text}</p>")
            else:
                text = "<br>".join(html_escape(ln.strip()) for ln in raw_lines)
                out_parts.append(f"    <p>{text}</p>")
            continue

        # Mixed block: first non-bullet line at the top is a section heading.
        idx = 0
        if not bullet_flags[0] and _looks_like_heading(
            raw_lines[0], has_following_content=len(raw_lines) > 1
        ):
            heading = html_escape(raw_lines[0].strip())
            out_parts.append(f"    <h2>{heading}</h2>")
            idx = 1

        # Walk the rest, folding indented non-bullet lines into the previous bullet.
        buf_bullets = []   # list[str] — pending bullet item texts
        buf_para = []      # list[str] — pending paragraph lines

        def flush_bullets():
            if buf_bullets:
                li_html = "\n".join(f"      <li>{html_escape(b)}</li>" for b in buf_bullets)
                out_parts.append(f"    <ul>\n{li_html}\n    </ul>")
                buf_bullets.clear()

        def flush_para():
            if buf_para:
                text = "<br>".join(html_escape(p) for p in buf_para)
                out_parts.append(f"    <p>{text}</p>")
                buf_para.clear()

        for ln in raw_lines[idx:]:
            if _is_bullet(ln):
                flush_para()
                buf_bullets.append(_strip_bullet(ln))
            elif ln.startswith((" ", "\t")) and buf_bullets:
                # Indented continuation of the previous bullet.
                buf_bullets[-1] += " " + ln.strip()
            else:
                flush_bullets()
                buf_para.append(ln.strip())
        flush_bullets()
        flush_para()

    return "\n".join(out_parts)


# Per-locale date format strings (strftime-style). Hreflang → format.
# These render dates like "Apr 3, 2026" / "2026年4月3日" / "3 abr 2026".
DATE_FORMATS = {
    "en":    "%b %-d, %Y",
    "ja":    "%Y年%-m月%-d日",
    "ko":    "%Y년 %-m월 %-d일",
    "zh-CN": "%Y年%-m月%-d日",
    "zh-TW": "%Y年%-m月%-d日",
    "es":    "%-d %b %Y",
    "pt-BR": "%-d %b %Y",
    "fr":    "%-d %b %Y",
    "de":    "%-d. %b %Y",
    "it":    "%-d %b %Y",
    "ru":    "%-d %b %Y",
    "ar":    "%-d %b %Y",
    "hi":    "%-d %b %Y",
    "th":    "%-d %b %Y",
    "vi":    "%-d %b %Y",
    "id":    "%-d %b %Y",
}

# Localized short month names (3-letter style). Python's strftime("%b")
# uses the system locale, which is brittle on Windows — easier to ship
# our own table. English is the fallback. Order: Jan..Dec.
MONTH_NAMES_SHORT = {
    "en":    ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "es":    ["ene", "feb", "mar", "abr", "may", "jun",
              "jul", "ago", "sep", "oct", "nov", "dic"],
    "pt-BR": ["jan", "fev", "mar", "abr", "mai", "jun",
              "jul", "ago", "set", "out", "nov", "dez"],
    "fr":    ["janv.", "févr.", "mars", "avr.", "mai", "juin",
              "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    "de":    ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni",
              "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez."],
    "it":    ["gen", "feb", "mar", "apr", "mag", "giu",
              "lug", "ago", "set", "ott", "nov", "dic"],
    "ru":    ["янв.", "февр.", "марта", "апр.", "мая", "июня",
              "июля", "авг.", "сент.", "окт.", "нояб.", "дек."],
    "ar":    ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
              "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"],
    "hi":    ["जन", "फ़र", "मार्च", "अप्रैल", "मई", "जून",
              "जुलाई", "अग", "सित", "अक्तू", "नव", "दिस"],
    "th":    ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
              "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."],
    "vi":    ["thg 1", "thg 2", "thg 3", "thg 4", "thg 5", "thg 6",
              "thg 7", "thg 8", "thg 9", "thg 10", "thg 11", "thg 12"],
    "id":    ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
              "Jul", "Agu", "Sep", "Okt", "Nov", "Des"],
}


def format_date(d, hreflang: str) -> str:
    """Format a datetime.date into a short, locale-appropriate string."""
    fmt = DATE_FORMATS.get(hreflang, DATE_FORMATS["en"])
    months = MONTH_NAMES_SHORT.get(hreflang, MONTH_NAMES_SHORT["en"])
    month = months[d.month - 1]

    # CJK locales use numeric months in their format string — fall through
    # to standard substitution. Non-CJK locales substitute the localized
    # short month name for %b ourselves (more reliable cross-platform than
    # depending on system locale).
    if hreflang in ("ja", "ko", "zh-CN", "zh-TW"):
        return (fmt.replace("%Y", str(d.year))
                   .replace("%-m", str(d.month))
                   .replace("%-d", str(d.day)))

    return (fmt.replace("%Y", str(d.year))
               .replace("%b", month)
               .replace("%-d", str(d.day)))


# Cards 0..ALWAYS_SHOWN-1 are the substantive cluster and never fold.
ALWAYS_SHOWN = 8


def render_testimonials(hreflang: str) -> str:
    """Build the testimonials section for a given page locale.

    Card layout (top → bottom):
      1. Header line — stars + reviewer + device + date
      2. Quote block — up to 3 variants (original / English / page-lang),
         each prefixed by a small autoglottonym label when there's more
         than one variant.

    The English variant is skipped when the page itself is in the
    review's original language (the reader has it natively already).
    """
    ui = UI.get(hreflang, UI["en"])
    heading = html_escape(ui["REVIEWS_HEADING"])
    source_label = html_escape(ui["REVIEWS_SOURCE"])

    cards = []  # list of (index, original_lang, html)
    for idx, r in enumerate(REVIEWS):
        orig_lang = r["original_lang"]

        # Build ordered variant list, deduped.
        seen = set()
        variants = []  # list of (lang_code, text)

        variants.append((orig_lang, r["original_text"]))
        seen.add(orig_lang)

        if "en" not in seen and hreflang != orig_lang:
            en = r["translations"].get("en")
            if en:
                variants.append(("en", en))
                seen.add("en")

        if hreflang not in seen:
            page = r["translations"].get(hreflang)
            if page:
                variants.append((hreflang, page))
                seen.add(hreflang)

        show_labels = len(variants) > 1

        quote_parts = []
        for lang, text in variants:
            label_html = ""
            if show_labels:
                label_name = html_escape(LANG_NAMES.get(lang, lang))
                label_html = (
                    f'          <div class="quote-lang" lang="{lang}">'
                    f'{label_name}</div>\n'
                )
            text_dir = ' dir="rtl"' if lang in ("ar", "fa") else ""
            quote_parts.append(
                f'{label_html}'
                f'          <p lang="{lang}"{text_dir}>'
                f'{html_escape(text)}</p>'
            )
        quote_html = "\n".join(quote_parts)

        # Header: stars + name + device + android version + date.
        rating = r.get("rating", 5)
        stars = "★" * rating + "☆" * (5 - rating)
        attribution_bits = [html_escape(r["reviewer"])]
        if r.get("device"):
            attribution_bits.append(html_escape(r["device"]))
        if r.get("android"):
            attribution_bits.append(html_escape(r["android"]))
        attribution_bits.append(html_escape(format_date(r["date"], hreflang)))
        meta = " · ".join(attribution_bits)

        cards.append((idx, orig_lang,
            '    <figure class="review">\n'
            '      <header class="review-head">\n'
            f'        <span class="stars" aria-label="{rating} / 5">'
            f'{stars}</span>\n'
            f'        <span class="meta">{meta}</span>\n'
            '      </header>\n'
            '      <blockquote>\n'
            f'{quote_html}\n'
            '      </blockquote>\n'
            '    </figure>'
        ))

    # The substantive cluster always shows. Everything under it is a one-liner, and a run
    # of "perfect" / "op" / "Very good" below the strong cards reads as padding rather than
    # as evidence, so it folds away. One exception: a one-liner written in THIS page's own
    # language is promoted above the fold, so every locale keeps one native voice visible.
    # Promote a native one-liner only for a locale that would otherwise have no voice of its
    # own above the fold, and promote just one. Without both guards the English page pulls up
    # every English one-liner it has, which is the padding the fold exists to hide.
    covered = any(lang == hreflang for idx, lang, _ in cards if idx < ALWAYS_SHOWN)
    promoted = False
    shown, folded = [], []
    for idx, orig_lang, html in cards:
        if idx < ALWAYS_SHOWN:
            shown.append(html)
        elif not covered and not promoted and orig_lang == hreflang:
            shown.append(html)
            promoted = True
        else:
            folded.append(html)

    body = "\n".join(shown)
    if folded:
        more_label = html_escape(ui["REVIEWS_MORE"])
        inner = "\n".join(folded)
        body += (
            '\n    <details class="reviews-more">\n'
            f'      <summary>{more_label}</summary>\n'
            f'{inner}\n'
            '    </details>'
        )
    return (
        '  <section class="reviews" aria-labelledby="reviews-heading">\n'
        f'    <h2 id="reviews-heading">{heading}</h2>\n'
        f'{body}\n'
        f'    <p class="reviews-source">{source_label}</p>\n'
        '  </section>'
    )


def hreflang_block() -> str:
    lines = []
    for _, slug, hreflang, _, _, _ in LOCALES:
        lines.append(f'<link rel="alternate" hreflang="{hreflang}" href="{store_url(slug)}">')
    lines.append(f'<link rel="alternate" hreflang="x-default" href="{store_url("")}">')
    return "\n".join(lines)


def lang_switcher(current_slug: str) -> str:
    parts = []
    for _, slug, _, name, _, _ in LOCALES:
        if slug == current_slug:
            parts.append(f'<strong>{name}</strong>')
        else:
            parts.append(f'<a href="{store_url(slug)}">{name}</a>')
    return "\n    ".join(parts)


def asset_base(slug: str) -> str:
    """Path from store/{slug}/index.html → assets/."""
    if slug == "":
        # store/index.html → ../assets/
        return "../assets/"
    # store/<slug>/index.html → ../../assets/
    return "../../assets/"


_NOTES_URL_LINE = re.compile(
    r"^[^\n]*https?://sakuradevjp\.github\.io/split-screen-launcher-notes/[^\n]*$",
    re.M,
)


def _strip_notes_url(full: str) -> str:
    """Drop trailing 'More info: <notes URL>' line — redundant on the
    landing page itself, and the build otherwise renders it as a bare
    <p> with a raw URL."""
    return _NOTES_URL_LINE.sub("", full).rstrip("\n") + "\n"


def build_locale(play_locale, slug, hreflang, _name, direction, play_hl):
    if play_locale not in PLAY_DATA:
        print(f"  SKIP {play_locale}: missing in _play_listings.json")
        return None

    data = PLAY_DATA[play_locale]
    title = data.get("title", "Split Screen Launcher")
    short = data.get("shortDescription", "")
    full = _strip_notes_url(data.get("fullDescription", ""))

    body_html = fulldesc_to_html(full)
    ui = UI.get(hreflang, UI["en"])

    subs = {
        "LANG_ATTR": hreflang,
        "DIR_ATTR": ' dir="rtl"' if direction == "rtl" else "",
        "TITLE": html_escape(title),
        "SHORT_DESC": html_escape(short),
        "VIDEO_HTML": video_html(hreflang, title),
        "BODY_HTML": body_html,
        "REVIEWS_HTML": render_testimonials(hreflang),
        "CANONICAL_URL": store_url(slug),
        "HREFLANG_LINKS": hreflang_block(),
        "LANG_SWITCHER": lang_switcher(slug),
        "ASSET_BASE": asset_base(slug),
        "PLAY_HL": play_hl,
        "NOTES_LINK": notes_url(slug),
        "LEGAL_LINK": legal_link(hreflang),
        "CTA_GET": html_escape(ui["CTA_GET"]),
        "CTA_NOTES": html_escape(ui["CTA_NOTES"]),
        "FINAL_CTA_LEAD": html_escape(ui["FINAL_CTA_LEAD"]),
        "REVIEWS_LINK_LABEL": html_escape(ui["REVIEWS_HEADING"]),
    }

    out = TEMPLATE
    for k, v in subs.items():
        out = out.replace(f"{{{{{k}}}}}", v)

    leftover = re.findall(r"\{\{[A-Z0-9_]+\}\}", out)
    if leftover:
        print(f"  ! {hreflang}: unsubstituted placeholders: {set(leftover)}")

    if slug == "":
        target = STORE_ROOT / "index.html"
    else:
        target = STORE_ROOT / slug / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(out, encoding="utf-8")
    print(f"  wrote {target.relative_to(ROOT)} ({len(out)} chars, body {len(body_html)} chars)")
    return slug


def write_sitemap(slugs):
    lines = ['<?xml version="1.0" encoding="UTF-8"?>']
    lines.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"')
    lines.append('        xmlns:xhtml="http://www.w3.org/1999/xhtml">')
    for slug in slugs:
        priority = "1.0" if slug == "" else "0.8"
        lines.append("  <url>")
        lines.append(f"    <loc>{store_url(slug)}</loc>")
        lines.append("    <changefreq>monthly</changefreq>")
        lines.append(f"    <priority>{priority}</priority>")
        for _, sub, hl, _, _, _ in LOCALES:
            lines.append(f'    <xhtml:link rel="alternate" hreflang="{hl}" href="{store_url(sub)}"/>')
        lines.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{store_url("")}"/>')
        lines.append("  </url>")
    lines.append("</urlset>")
    sitemap_path = STORE_ROOT / "sitemap.xml"
    sitemap_path.parent.mkdir(parents=True, exist_ok=True)
    sitemap_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"  wrote store/sitemap.xml ({len(slugs)} URLs)")


def main():
    STORE_ROOT.mkdir(exist_ok=True)
    written = []
    for entry in LOCALES:
        slug = build_locale(*entry)
        if slug is not None:
            written.append(slug)
    write_sitemap(written)
    print(f"\nDone. {len(written)} locale pages written under store/.")


if __name__ == "__main__":
    main()
