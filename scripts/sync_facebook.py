import os, json, re, urllib.request, html, datetime, pathlib

PAGE_ID = "1455591074313352"
TOKEN = os.environ.get("FB_PAGE_TOKEN", "")
ROOT = pathlib.Path(__file__).resolve().parents[1]
CATS = [
    ("us-new-york", "US & New York", r"#USNews|#NewYork|New York|United States|\bUSA\b"),
    ("uk", "UK", r"#UKNews|#London|United Kingdom|Britain|\bUK\b"),
    ("canada", "Canada", r"#Canada|Canada|Toronto|Ottawa"),
    ("australia", "Australia", r"#Australia|Australia|Sydney|Melbourne"),
    ("singapore-malaysia", "Singapore & Malaysia", r"Singapore|Malaysia|Kuala Lumpur"),
    ("economy-tech", "Economy & Tech", r"#Economy|#TechNews|economy|markets|technology|\bAI\b"),
]
SECTION_BY_KICKER = {
    "US & NEW YORK": "us-new-york", "UK": "uk", "CANADA": "canada",
    "AUSTRALIA": "australia", "SINGAPORE & MALAYSIA": "singapore-malaysia",
    "ECONOMY & TECH": "economy-tech", "WORLD": "world",
}

def cat(text):
    for slug, name, pat in CATS:
        if re.search(pat, text, re.I):
            return slug, name
    return "world", "World"

def slugify(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:70].strip("-") or "gbn-story"

def clean_title(text):
    # Full headline, never cut mid-word: first line, reduced to its first
    # complete sentence when the line continues into the story body.
    line = next((l.strip() for l in text.splitlines() if l.strip()), "GBN story")
    line = re.sub(r"(\s+#\w+)+\s*$", "", line).strip()
    m = re.match(r"(.{20,}?[.!?])\s+(?=[A-Z0-9\"'\u201c])", line)
    return (m.group(1) if m else line).strip()

def excerpt(text, limit=220):
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    return flat[:limit].rsplit(" ", 1)[0].rstrip(",;:-") + "\u2026"

def card_html(slug, title, img, cname, desc):
    return (f'<article class="card"><a href="{slug}">'
            f'<img src="{html.escape(img, quote=True)}" alt="{html.escape(title, quote=True)}" loading="lazy">'
            f'<p class="kicker">{html.escape(cname)}</p><h3>{html.escape(title)}</h3>'
            f'<p>{html.escape(desc)}</p></a></article>')

def strip_stale(path, slug, title):
    if not path.exists():
        return
    s = path.read_text()
    if slug in s and html.escape(title) not in s:
        s = re.sub(r'<a class="latest-item" href="' + re.escape(slug) + r'">.*?</a>', "", s, flags=re.S)
        s = re.sub(r'<article class="card"><a href="' + re.escape(slug) + r'">.*?</article>', "", s, flags=re.S)
        path.write_text(s)

def insert_after(path, marker, snippet, slug):
    if not path.exists():
        return False
    s = path.read_text()
    if slug in s or marker not in s:
        return False
    path.write_text(s.replace(marker, marker + snippet, 1))
    return True

def add_hero(slug, title, img, cname, desc, short_date):
    # Rotating hero: the article image fills the big hero box as its
    # background, with the title inside the glass frame over it.
    index = ROOT / "index.html"
    if not index.exists():
        return
    s = index.read_text()
    marker = '<section class="hero-slider" aria-label="Top stories">'
    if marker not in s or slug in s.split('<div class="hero-thumbs">')[0]:
        return
    s = s.replace('class="slide active"', 'class="slide"').replace('class="thumb active"', 'class="thumb"')
    ei = html.escape(img, quote=True)
    slide = (f'<article class="slide active" style="background-image:url(&quot;{ei}&quot;);background-size:cover;background-position:center">'
             f'<img src="{ei}" alt="{html.escape(title, quote=True)}">'
             f'<div class="glass"><p class="kicker">{html.escape(cname)}</p>'
             f'<h2><a href="{slug}">{html.escape(title)}</a></h2>'
             f'<p>{html.escape(desc)}</p><p>{short_date} \u2022 GBN</p></div></article>')
    s = s.replace(marker, marker + slide, 1)
    thumb = f'<button class="thumb active" data-slide="0"><small>{short_date}</small><br><strong>{html.escape(title)}</strong></button>'
    s = s.replace('<div class="hero-thumbs">', '<div class="hero-thumbs">' + thumb, 1)
    for extra in re.findall(r'<article class="slide[^"]*".*?</article>', s, re.S)[8:]:
        s = s.replace(extra, "", 1)
    for extra in re.findall(r'<button class="thumb[^"]*" data-slide="\d+">.*?</button>', s, re.S)[8:]:
        s = s.replace(extra, "", 1)
    counter = iter(range(100))
    s = re.sub(r'data-slide="\d+"', lambda m: f'data-slide="{next(counter)}"', s)
    index.write_text(s)

def add_to_listings(slug, title, img, cslug, cname, desc, short_date):
    strip_stale(ROOT / "index.html", slug, title)
    strip_stale(ROOT / f"{cslug}.html", slug, title)
    add_hero(slug, title, img, cname, desc, short_date)
    # Homepage Latest News (with the Facebook image as a thumbnail).
    latest = (f'<a class="latest-item" href="{slug}">'
              f'<img src="{html.escape(img, quote=True)}" alt="{html.escape(title, quote=True)}" loading="lazy" '
              f'style="width:120px;height:80px;object-fit:cover;border-radius:8px;vertical-align:middle;margin-right:10px">'
              f'<span class="latest-date">{short_date} \u2022 LIVE</span> {html.escape(title)}</a>')
    insert_after(ROOT / "index.html", '<div class="latest-track">', latest, slug)
    # Homepage live-grid card.
    index = ROOT / "index.html"
    if index.exists():
        s = index.read_text()
        anchor = '<div class="live-grid">'
        if anchor in s:
            head, tail = s.split(anchor, 1)
            if ('<h3><a href="' + slug + '">') not in s:
                live = f'<div class="live-item"><img src="{html.escape(img, quote=True)}" alt="{html.escape(title, quote=True)}" loading="lazy"><div><span class="live-badge">\u25cf LIVE COVERAGE</span><h3><a href="{slug}">{html.escape(title)}</a></h3></div></div>'
                tail = live + tail
                index.write_text(head + anchor + tail)
    # Section page card grid.
    insert_after(ROOT / f"{cslug}.html", '<div class="grid">', card_html(slug, title, img, cname, desc), slug)

def backfill_existing():
    # Repair already-synced articles (truncated titles, missing hero image)
    # and add any missing from hero / homepage / section listings.
    found = []
    for p in sorted(ROOT.glob("*.html"), reverse=True):
        s = p.read_text()
        if "Watch on Facebook" not in s and "View original GBN post" not in s:
            continue
        img_m = re.search(r'property="og:image" content="([^"]+)"', s)
        img = html.unescape(img_m.group(1)) if img_m else "og-image.jpg"
        body_m = (re.search(r'<div class="article-body">\s*<p>(.*?)</p>', s, re.S)
                  or re.search(r'<img[^>]+>\s*<p>(.*?)</p>', s, re.S)
                  or re.search(r'name="description" content="([^"]+)"', s))
        first = html.unescape(re.sub(r"<[^>]+>", "", body_m.group(1))) if body_m else p.stem.replace("-", " ")
        title = clean_title(first)
        kick_m = re.search(r'<p class="kicker">([^<]+)</p>', s)
        kicker = html.unescape(kick_m.group(1)).strip() if kick_m else "World"
        cslug = SECTION_BY_KICKER.get(kicker.upper(), "world")
        cname = next((n for sl, n, _ in CATS if sl == cslug), "World")
        iso_m = re.search(r"(\d{4}-\d{2}-\d{2})", s)
        time_m = re.search(r"<time>([^<]+)</time>", s)
        try:
            short_date = datetime.date.fromisoformat(iso_m.group(1)).strftime("%-d %b %Y") if iso_m else datetime.datetime.strptime(time_m.group(1).split("\u2022")[0].strip(), "%d %B %Y").strftime("%-d %b %Y")
        except Exception:
            short_date = ""
        new = re.sub(r"<title>.*?</title>", f"<title>{html.escape(title)} | GBN</title>", s, count=1, flags=re.S)
        new = re.sub(r"<h1>.*?</h1>", f"<h1>{html.escape(title)}</h1>", new, count=1, flags=re.S)
        new = re.sub(r'(property="og:title" content=")[^"]*(")', lambda m: m.group(1) + html.escape(title, quote=True) + m.group(1), new, count=1)
        new = re.sub(r'(name="twitter:title" content=")[^"]*(")', lambda m: m.group(1) + html.escape(title, quote=True) + m.group(1), new, count=1)
        new = re.sub(r'(<img src="' + re.escape(html.escape(img, quote=True)) + r'" alt=")[^"]*(")', lambda m: m.group(1) + html.escape(title, quote=True) + m.group(1), new, count=1)
        if "<img" not in new.split("Watch on Facebook")[0]:
            hero = f'<div class="article-hero"><img src="{html.escape(img, quote=True)}" alt="{html.escape(title, quote=True)}" style="width:100%;height:auto;display:block"></div>'
            new = new.replace('<div class="article-body">', hero + '<div class="article-body">', 1) if '<div class="article-body">' in new else new.replace("</h1>", "</h1>" + hero, 1)
        if new != s:
            p.write_text(new)
            print("repaired", p.name)
        found.append((p.name, title, img, cslug, cname, excerpt(first), short_date))
    for slug, title, img, cslug, cname, desc, short_date in found:
        add_to_listings(slug, title, img, cslug, cname, desc, short_date)

if not TOKEN:
    print("FB_PAGE_TOKEN secret missing; skipping")
    raise SystemExit(0)

url = (f"https://graph.facebook.com/v21.0/{PAGE_ID}/posts"
       f"?fields=id,message,created_time,permalink_url,full_picture&limit=10&access_token={TOKEN}")
data = json.load(urllib.request.urlopen(url))
posts = data.get("data", [])
print("Fetched", len(posts), "posts")
state_file = ROOT / "scripts" / "synced.json"
seen = set(json.loads(state_file.read_text())) if state_file.exists() else set()
new_count = 0
for post in reversed(posts):
    if post["id"] in seen:
        continue
    text = post.get("message", "").strip()
    if len(text) < 40:
        continue
    title = clean_title(text)
    slug = slugify(title) + ".html"
    if (ROOT / slug).exists():
        slug = slugify(title) + "-" + post["id"].split("_")[-1][-6:] + ".html"
    cslug, cname = cat(text)
    paras = "".join(f"<p>{html.escape(p)}</p>" for p in text.split("\n") if p.strip())
    img = post.get("full_picture") or "og-image.jpg"
    desc = excerpt(text)
    try:
        dt = datetime.datetime.strptime(post["created_time"], "%Y-%m-%dT%H:%M:%S%z")
    except Exception:
        dt = datetime.datetime.now(datetime.timezone.utc)
    date_label = dt.strftime("%-d %B %Y")
    short_date = dt.strftime("%-d %b %Y")
    et, ei, ed = html.escape(title), html.escape(img, quote=True), html.escape(desc, quote=True)
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta property="fb:app_id" content="1519905733368847"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{et} | GBN</title><meta name="description" content="{ed}"><link rel="canonical" href="https://gbnglobalnews.github.io/{slug}"><link rel="icon" href="og-image.jpg"><link rel="stylesheet" href="style.css"><meta property="og:title" content="{html.escape(title, quote=True)}"><meta property="og:description" content="{ed}"><meta property="og:type" content="article"><meta property="og:url" content="https://gbnglobalnews.github.io/{slug}"><meta property="og:image" content="{ei}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{html.escape(title, quote=True)}"><meta name="twitter:description" content="{ed}"><meta name="twitter:image" content="{ei}"></head><body><a class="skip" href="#main">Skip to content</a><header class="site-header"><div class="header-inner"><div class="header-top"><a class="brand" href="index.html" aria-label="GBN Global Broadcast News home"><span class="logo">GB<span>N</span></span><span class="brand-name">GLOBAL BROADCAST NEWS</span></a><a class="live" href="world.html">\u25cf LIVE</a></div><nav class="main-nav" aria-label="Main navigation"><a href="index.html">Home</a><a href="us-new-york.html">US &amp; New York</a><a href="uk.html">UK</a><a href="canada.html">Canada</a><a href="australia.html">Australia</a><a href="singapore-malaysia.html">Singapore &amp; Malaysia</a><a href="world.html">World</a><a href="economy-tech.html">Economy &amp; Tech</a></nav></div></header><div class="ticker" aria-label="Breaking news"><div class="ticker-inner"><strong>BREAKING</strong><div class="ticker-items"><a href="index.html">Latest GBN news</a></div></div></div><main id="main"><article class="article"><div class="article-head"><p class="kicker">{html.escape(cname.upper())}</p><h1>{et}</h1><p class="standfirst">{html.escape(desc)}</p><p class="byline">By GBN Newsroom</p><time>{date_label} \u2022 GBN</time></div><div class="article-hero"><img src="{ei}" alt="{html.escape(title, quote=True)}" style="width:100%;height:auto;display:block"></div><div class="article-body">{paras}<p><a href="{html.escape(post.get('permalink_url',''), quote=True)}">Watch on Facebook</a></p></div></article></main><footer class="site-footer"><div class="footer-inner"><div class="logo">GB<span>N</span></div><nav class="footer-links" aria-label="Footer"><a href="about.html">About Us</a><a href="editorial-policy.html">Editorial Policy</a><a href="privacy.html">Privacy Policy</a><a href="terms.html">Terms</a><a href="contact.html">Contact Us</a></nav><p class="footer-note">GBN \u2013 Global Broadcast News. Follow <a href="https://www.facebook.com/GBNGlobalNews/">@GBNGlobalNews</a> on Facebook. Contact: <a href="mailto:gbn.globalbroadcastnews@gmail.com">gbn.globalbroadcastnews@gmail.com</a></p></div></footer></body></html>"""
    (ROOT / slug).write_text(page)
    seen.add(post["id"])
    new_count += 1
    add_to_listings(slug, title, img, cslug, cname, desc, short_date)
    print("published", slug, cname)
print("Published", new_count, "new article(s).")
backfill_existing()
state_file.write_text(json.dumps(sorted(seen)))
today = datetime.date.today().isoformat()
urls = ["https://gbnglobalnews.github.io/"] + [f"https://gbnglobalnews.github.io/{p.name}" for p in sorted(ROOT.glob("*.html"))]
sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(f"<url><loc>{u}</loc><lastmod>{today}</lastmod></url>" for u in urls) + "\n</urlset>\n"
(ROOT / "sitemap.xml").write_text(sm)
# Deduplicate homepage listings by headline (keep first occurrence).
_index = ROOT / "index.html"
if _index.exists():
    _s = _index.read_text()
    def _norm(x):
        return re.sub(r"[^a-z0-9]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x)).lower()).strip()
    def _dedupe(pattern, keyfn):
        global _s
        seen_keys = set()
        for m in list(re.finditer(pattern, _s, re.S)):
            key = keyfn(m.group(0))
            if key in seen_keys:
                _s = _s.replace(m.group(0), "", 1)
            else:
                seen_keys.add(key)
    _dedupe(r'<a class="latest-item" href="[^"]+">.*?</a>', lambda x: " ".join(_norm(x).split()[4:12]))
    _dedupe(r'<article class="slide[^"]*".*?</article>', lambda x: _norm(re.search(r"<h[12]>(.*?)</h[12]>", x, re.S).group(1)) if re.search(r"<h[12]>(.*?)</h[12]>", x, re.S) else _norm(x)[:80])
    _dedupe(r'<button class="thumb[^"]*" data-slide="\d+">.*?</button>', lambda x: _norm(re.search(r"<strong>(.*?)</strong>", x, re.S).group(1)) if "<strong>" in x else _norm(x))
    _s = _s.replace('class="slide active"', 'class="slide"').replace('class="slide"', 'class="slide active"', 1)
    _s = _s.replace('class="thumb active"', 'class="thumb"').replace('class="thumb"', 'class="thumb active"', 1)
    _counter = iter(range(100))
    _s = re.sub(r'data-slide="\d+"', lambda m: f'data-slide="{next(_counter)}"', _s)
    _index.write_text(_s)
    print("deduplicated homepage listings")
# Homepage cleanup: dedupe Latest regardless of attribute order and
# drop clutter sections that repeat the same stories.
if _index.exists():
    _s = _index.read_text()
    _seen = set()
    for _m in list(re.finditer(r'<a[^>]*class="latest-item"[^>]*>.*?</a>', _s, re.S)):
        _key = " ".join(_norm(_m.group(0)).split()[-8:])
        if _key in _seen:
            _s = _s.replace(_m.group(0), "", 1)
        else:
            _seen.add(_key)
    for _heading in ["Shorts", "Recommended for You", "Most Read", "World Politics", "Canada", "Australia", "Singapore &amp; Malaysia", "GBN Economy &amp; Tech"]:
        _s = re.sub(r'<section[^>]*>(?:(?!</section>).)*?<h2>' + re.escape(_heading) + r'</h2>(?:(?!</section>).)*?</section>', "", _s, flags=re.S)
    _index.write_text(_s)
    print("cleaned homepage sections")
# Homepage section blocks (UK / World / Economy & Tech / ...): insert each
# synced article at the front of its homepage section grid, drop cards from
# other categories that were left in that block, keep at most 4 cards.
# Runs on every sync, so future articles update the homepage automatically.
_HEADINGS = {"us-new-york": "US &amp; New York", "uk": "UK", "canada": "Canada",
             "australia": "Australia", "singapore-malaysia": "Singapore &amp; Malaysia",
             "economy-tech": "Economy &amp; Tech", "world": "World"}
if _index.exists():
    _s = _index.read_text()
    for _p in sorted(ROOT.glob("*.html"), reverse=True):
        _a = _p.read_text()
        if "Watch on Facebook" not in _a and "View original GBN post" not in _a:
            continue
        _img_m = re.search(r'property="og:image" content="([^"]+)"', _a)
        _img = html.unescape(_img_m.group(1)) if _img_m else "og-image.jpg"
        _body_m = (re.search(r'<div class="article-body">\s*<p>(.*?)</p>', _a, re.S)
                   or re.search(r'<img[^>]+>\s*<p>(.*?)</p>', _a, re.S)
                   or re.search(r'name="description" content="([^"]+)"', _a))
        _first = html.unescape(re.sub(r"<[^>]+>", "", _body_m.group(1))) if _body_m else _p.stem.replace("-", " ")
        _title = clean_title(_first)
        _kick_m = re.search(r'<p class="kicker">([^<]+)</p>', _a)
        _kicker = html.unescape(_kick_m.group(1)).strip() if _kick_m else "World"
        _cslug = SECTION_BY_KICKER.get(_kicker.upper(), "world")
        if "global update" in _title.lower() or _p.name.startswith("breaking-news-gbn"):
            _cslug = "world"
        _cname = next((n for sl, n, _ in CATS if sl == _cslug), "World")
        _heading = _HEADINGS[_cslug]
        _card = card_html(_p.name, _title, _img, _cname, excerpt(_first))
        _h = _s.find(f"<h2>{_heading}</h2>")
        if _h == -1:
            _block = (f'<section class="section"><div class="section-head"><h2>{_heading}</h2>'
                      f'<a href="{_cslug}.html">More \u203a</a></div><div class="grid">{_card}</div></section>')
            _s = _s.replace("</main>", _block + "</main>", 1)
            continue
        _start = _s.rfind("<section", 0, _h)
        _end = _s.find("</section>", _h) + len("</section>")
        _seg = _s[_start:_end]
        for _m in list(re.finditer(r'<article class="card">.*?</article>', _seg, re.S)):
            _km = re.search(r'<p class="kicker">([^<]+)</p>', _m.group(0))
            if _km and html.unescape(_km.group(1)).strip().upper() != _cname.upper():
                _seg = _seg.replace(_m.group(0), "", 1)
        if _p.name not in _seg and '<div class="grid">' in _seg:
            _seg = _seg.replace('<div class="grid">', '<div class="grid">' + _card, 1)
        for _extra in re.findall(r'<article class="card">.*?</article>', _seg, re.S)[4:]:
            _seg = _seg.replace(_extra, "", 1)
        _s = _s[:_start] + _seg + _s[_end:]
    _index.write_text(_s)
    print("updated homepage section blocks")
# Image audit fix: replace GBN-logo placeholders with each story's real
# image, add missing Latest thumbnails, eager-load, and add an onerror
# fallback so no image ever renders blank.
_STORY_IMG = {"jfk-plane-collision.html": "hero-jfk.jpg", "trump-g20-ukraine.html": "hero-g20.jpg",
              "supreme-court-ten-commandments.html": "hero-court.jpg", "warren-buffett-employees.html": "hero-economy.jpg"}
_TITLE_IMG = {"two planes collide": "hero-jfk.jpg", "trump tells g20": "hero-g20.jpg",
              "supreme court lets": "hero-court.jpg", "warren buffett leaves": "hero-economy.jpg"}
for _f in ROOT.glob("*.html"):
    _h = _f.read_text()
    _orig = _h
    def _fix_placeholder(m):
        _alt = html.unescape(m.group(1)).lower()
        for _k, _v in _TITLE_IMG.items():
            if _k in _alt:
                return f'<img src="{_v}" alt="{m.group(1)}"'
        return m.group(0)
    _h = re.sub(r'<img src="og-image\.jpg" alt="([^"]*)"', lambda m: _fix_placeholder(type("M", (), {"group": lambda self, i, m=m: m.group(i)})()), _h)
    if _f.name in _STORY_IMG:
        _h = _h.replace('<img src="og-image.jpg"', f'<img src="{_STORY_IMG[_f.name]}"', 1)
    for _file, _img in _STORY_IMG.items():
        _h = re.sub(r'(<a class="latest-item" href="' + re.escape(_file) + r'">)(?!<img)', r'\1<img src="' + _img + r'" alt="" loading="eager">', _h)
        _h = re.sub(r'(<article class="live-item">)<img src="og-image\.jpg"[^>]*>(<div><span class="live-badge">[^<]*</span><h3><a href="' + re.escape(_file) + r'")', r'\1<img src="' + _img + r'" alt="" loading="eager">\2', _h)
    _h = _h.replace('loading="lazy"', 'loading="eager"')
    _h = re.sub(r'(<img src="https://scontent[^"]+"(?![^>]*onerror)[^>]*?)>', r"\1 onerror=\"this.onerror=null;this.src='og-image.jpg'\">", _h)
    if _h != _orig:
        _f.write_text(_h)
        print("fixed images in", _f.name)
# Replace gradient/logo placeholder images (any attribute order) with the
# real story image, matched by alt text or by the linked article.
for _f in ROOT.glob("*.html"):
    _h = _f.read_text()
    _orig = _h
    def _swap_src(m):
        _tag = m.group(0)
        _alt_m = re.search(r'alt="([^"]*)"', _tag)
        _alt = html.unescape(_alt_m.group(1)).lower() if _alt_m else ""
        for _k, _v in _TITLE_IMG.items():
            if _k in _alt and 'src="https://scontent' not in _tag:
                return re.sub(r'src="[^"]*"', f'src="{_v}"', _tag, count=1)
        return _tag
    _h = re.sub(r'<img[^>]*>', _swap_src, _h)
    for _file, _img in _STORY_IMG.items():
        _h = re.sub(r'(<article class="live-item">)<img[^>]*>(<div><span class="live-badge">[^<]*</span><h3><a href="' + re.escape(_file) + r'")', r'\1<img src="' + _img + r'" alt="" loading="eager">\2', _h)
        _h = re.sub(r'(<a[^>]*(?:class="latest-item"[^>]*href="' + re.escape(_file) + r'"|href="' + re.escape(_file) + r'"[^>]*class="latest-item")[^>]*>)(?!<img)', r'\1<img src="' + _img + r'" alt="" loading="eager">', _h)
    if _f.name in _STORY_IMG:
        _h = re.sub(r'src="og-image\.jpg"', f'src="{_STORY_IMG[_f.name]}"', _h, count=1)
    if _h != _orig:
        _f.write_text(_h)
        print("replaced placeholder images in", _f.name)
# Legacy Latest items have no class and no thumbnail: give them the
# premium card class and their story image.
if _index.exists():
    _s = _index.read_text()
    for _file, _img in _STORY_IMG.items():
        _s = re.sub(r'<a href="' + re.escape(_file) + r'"><time>', f'<a class="latest-item" href="{_file}"><img src="{_img}" alt="" loading="eager"><span class="latest-date">', _s)
    _index.write_text(_s)
    print("added legacy Latest thumbnails")
# Remove legacy Latest duplicates that have no thumbnail image.
if _index.exists():
    _s = _index.read_text()
    _track_m = re.search(r'<div class="latest-track">(.*?)</div></section>', _s, re.S)
    if _track_m:
        _track = _track_m.group(1)
        for _m in list(re.finditer(r'<a[^>]*href="[^"]+\.html"[^>]*>.*?</a>', _track, re.S)):
            if '<img' not in _m.group(0):
                _track = _track.replace(_m.group(0), "", 1)
        _s = _s[:_track_m.start(1)] + _track + _s[_track_m.end(1):]
        _index.write_text(_s)
        print("removed Latest items without images")
# Drop remaining text-only Latest anchors (no thumbnail) anywhere in index.
if _index.exists():
    _s = _index.read_text()
    for _m in list(re.finditer(r'<a[^>]*href="[^"]+\.html"[^>]*>\s*<time>.*?</a>', _s, re.S)):
        if '<img' not in _m.group(0):
            _s = _s.replace(_m.group(0), "", 1)
    _index.write_text(_s)
    print("dropped text-only Latest items")
# Final sweep: remove any Latest anchor with LIVE label but no image.
if _index.exists():
    _s = _index.read_text()
    for _m in list(re.finditer(r'<a[^>]*href="[^"]+\.html"[^>]*>.*?</a>', _s, re.S)):
        if 'LIVE' in _m.group(0) and '<img' not in _m.group(0):
            _s = _s.replace(_m.group(0), "", 1)
    _index.write_text(_s)
    print("final Latest sweep done")
# Repair social meta tags and remove the three legacy text-only Latest items.
for _p in ROOT.glob('*.html'):
    _s = _p.read_text()
    _m = re.search(r'<title>(.*?)</title>', _s, re.S)
    if _m:
        _t = re.sub(r'\s*[|]\s*GBN[^|]*$', '', _m.group(1)).strip().replace(chr(34), '&quot;')
        _s = re.sub(r'<meta property="og:title"[^>]*>', '<meta property="og:title" content="' + _t + '">', _s, count=1)
        _s = re.sub(r'<meta name="twitter:title"[^>]*>', '<meta name="twitter:title" content="' + _t + '">', _s, count=1)
    _p.write_text(_s)
if _index.exists():
    _s = _index.read_text()
    for _slug in ('trump-g20-ukraine', 'supreme-court-ten-commandments', 'warren-buffett-employees'):
        _s = re.sub(r'<a[^>]*href="' + _slug + r'[.]html"[^>]*>(?:(?!</a>|<img).)*?LIVE(?:(?!</a>|<img).)*?</a>', '', _s, flags=re.S)
    _index.write_text(_s)
    print('meta repair and legacy Latest removal done')
