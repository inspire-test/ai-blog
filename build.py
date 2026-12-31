"""Publishing agent: turns posts/*.md into a website in public/."""
import datetime as dt, html, json, os, pathlib, re, shutil
from email.utils import format_datetime
import markdown
from config import *

BASE = os.environ.get("SITE_URL", "http://localhost:8000").rstrip("/")
OUT = pathlib.Path("public")
CSS = """:root{--bg:#f6f8fb;--fg:#17213a;--mute:#56607a;--link:#2447c9;--pro:#14806a;--con:#b0305c}
@media(prefers-color-scheme:dark){:root{--bg:#121a2e;--fg:#e8ecf6;--mute:#a5aec6;--link:#93aaff;--pro:#58cfb4;--con:#ff8fb4}}
body{margin:0 auto;max-width:42rem;padding:1.5rem;background:var(--bg);color:var(--fg);font:1.1rem/1.7 Georgia,serif}
a{color:var(--link)}header{border-bottom:4px solid;border-image:linear-gradient(90deg,var(--pro) 50%,var(--con) 50%) 1;margin-bottom:2rem}
header a{color:var(--fg);text-decoration:none;font:700 1.8rem system-ui,sans-serif}
h1,h2,h3{font-family:system-ui,sans-serif;line-height:1.25}small,header p{color:var(--mute)}img,pre{max-width:100%;overflow:auto}"""

def read(path):
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    parts = text.split("---\n", 2)
    if len(parts) < 3:
        raise SystemExit(f"{path}: missing the --- block at the top")
    meta = dict(l.split(":", 1) for l in parts[1].splitlines() if ":" in l)
    meta = {k.strip(): v.strip() for k, v in meta.items()}
    for key in ("title", "description", "date"):
        if not meta.get(key):
            raise SystemExit(f"{path}: add a '{key}:' line")
    meta["date"] = dt.date.fromisoformat(meta["date"])
    meta["slug"] = re.sub(r"[^a-z0-9]+", "-", path.stem.lower()).strip("-")
    meta["body"] = markdown.markdown(parts[2], extensions=["extra"])
    return meta

def page(title, desc, url, body, schema=None):
    e = html.escape
    verify = f'<meta name="google-site-verification" content="{e(GOOGLE_VERIFICATION)}">' if GOOGLE_VERIFICATION else ""
    ld = ""
    if schema:
        ld = '<script type="application/ld+json">' + json.dumps(schema).replace("<", "\\u003c") + "</script>"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}"><meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}">
<link rel="alternate" type="application/rss+xml" href="{BASE}/feed.xml">{verify}{ld}<style>{CSS}</style></head>
<body><header><a href="{BASE}/">{e(SITE_NAME)}</a><p>{e(TAGLINE)}</p></header><main>{body}</main></body></html>"""

shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir()
today = dt.date.today()
posts = [read(p) for p in pathlib.Path("posts").glob("*.md")]
posts = sorted((p for p in posts if p["date"] <= today), key=lambda p: p["date"], reverse=True)
items, urls, rss = "", [f"{BASE}/"], ""
for p in posts:
    url = f"{BASE}/{p['slug']}/"
    e = html.escape
    schema = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"],
              "datePublished": str(p["date"]), "author": {"@type": "Person", "name": AUTHOR}}
    body = f"<article><h1>{e(p['title'])}</h1><small>{e(AUTHOR)}, {p['date']:%d %B %Y}</small>{p['body']}</article>"
    (OUT / p["slug"]).mkdir()
    (OUT / p["slug"] / "index.html").write_text(page(p["title"], p["description"], url, body, schema), encoding="utf-8")
    items += f'<h2><a href="{url}">{e(p["title"])}</a></h2><p>{e(p["description"])}</p><small>{p["date"]:%d %B %Y}</small>'
    urls.append(url)
    when = format_datetime(dt.datetime.combine(p["date"], dt.time(), dt.timezone.utc))
    rss += f"<item><title>{e(p['title'])}</title><link>{url}</link><guid>{url}</guid><description>{e(p['description'])}</description><pubDate>{when}</pubDate></item>"
(OUT / "index.html").write_text(page(SITE_NAME, TAGLINE, f"{BASE}/", items or "<p>The first post is on its way.</p>"), encoding="utf-8")
(OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>")
(OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
(OUT / "feed.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{html.escape(SITE_NAME)}</title><link>{BASE}/</link><description>{html.escape(TAGLINE)}</description>{rss}</channel></rss>', encoding="utf-8")
print(f"Published {len(posts)} post(s)")
