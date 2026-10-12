"""Find broken image references across every page of the site.

    python _check_images.py          # against the files in this repo (run before pushing)
    python _check_images.py --live   # against the published site (run after Pages updates)

Each <img>/srcset/meta/CSS url() reference is resolved the way a browser would from the
page's own URL, so a path that is right on /ja/ but wrong on the root page is caught.
Exit code: 0 = all found, 1 = something broken.
"""
import argparse
import concurrent.futures as cf
import glob
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

SITE = "https://sakuradevjp.github.io/split-screen-launcher-notes/"
IMG = r"[^\"')\s]+\.(?:png|jpe?g|webp|gif|svg|ico)(?:\?[^\"')\s]*)?"
ATTR = re.compile(r"""(?:src|href|content)\s*=\s*["'](%s)["']""" % IMG, re.I)
SRCSET = re.compile(r"""srcset\s*=\s*["']([^"']+)["']""", re.I)
CSS_URL = re.compile(r"""url\(\s*["']?(%s)""" % IMG, re.I)


def collect(root):
    """{absolute image url: set of pages that reference it}"""
    refs = {}
    for path in glob.glob(os.path.join(root, "**", "*.html"), recursive=True):
        rel = os.path.relpath(path, root).replace("\\", "/")
        # _template.html and friends are build inputs, not published pages
        if any(part.startswith("_") for part in rel.split("/")):
            continue
        text = open(path, encoding="utf-8").read()
        found = ATTR.findall(text) + CSS_URL.findall(text)
        for srcset in SRCSET.findall(text):
            found += [c.strip().split(" ")[0] for c in srcset.split(",") if c.strip()]
        for u in found:
            if u.startswith("data:"):
                continue
            refs.setdefault(urllib.parse.urljoin(SITE + rel, u), set()).add(rel)
    return refs


def check_local(root, url):
    if urllib.parse.urlsplit(url).netloc != urllib.parse.urlsplit(SITE).netloc:
        return None  # other hosts: only --live looks at them
    if not url.startswith(SITE):
        return "outside site"  # a ../ too many climbs out of the project path
    path = urllib.parse.unquote(urllib.parse.urlsplit(url).path)
    rel = path[len(urllib.parse.urlsplit(SITE).path):]
    return "ok" if os.path.isfile(os.path.join(root, rel)) else "missing"


def check_live(url):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    try:
        return "ok" if urllib.request.urlopen(req, timeout=20).status == 200 else "not 200"
    except urllib.error.HTTPError as e:
        return str(e.code)
    except Exception as e:
        return type(e).__name__


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="check the published site instead of local files")
    ap.add_argument("--root", default=os.path.dirname(os.path.abspath(__file__)))
    args = ap.parse_args()

    refs = collect(args.root)
    if args.live:
        with cf.ThreadPoolExecutor(16) as ex:
            results = dict(zip(refs, ex.map(check_live, refs)))
    else:
        results = {u: check_local(args.root, u) for u in refs}

    broken = sorted((u, r) for u, r in results.items() if r not in ("ok", None))
    skipped = sum(r is None for r in results.values())
    mode = "live" if args.live else "local"
    print(f"[{mode}] {len(refs)} image urls, {len(broken)} broken"
          + (f", {skipped} on other hosts not checked" if skipped else ""))
    for u, r in broken:
        pages = sorted(refs[u])
        more = f" +{len(pages) - 3}" if len(pages) > 3 else ""
        print(f"  {r}  {u}\n      <- {', '.join(pages[:3])}{more}")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
