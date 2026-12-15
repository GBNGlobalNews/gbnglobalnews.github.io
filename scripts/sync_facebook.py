import os,json,re,urllib.request,html,datetime,pathlib
PAGE_ID="1455591074313352"; TOKEN=os.environ.get("FB_PAGE_TOKEN","")
ROOT=pathlib.Path(__file__).resolve().parents[1]
CATS=[("us-new-york","US & New York",r"#USNews|#NewYork|New York|United States|\bUSA\b"),("uk","UK",r"#UKNews|#London|London|United Kingdom|Britain"),("canada","Canada",r"#CanadaNews|Canada|Toronto"),("australia","Australia",r"#AustraliaNews|Australia|Sydney"),("singapore-malaysia","Singapore & Malaysia",r"#Singapore|#Malaysia|Singapore|Malaysia|Kuala Lumpur"),("economy-tech","Economy & Tech",r"#Tech|#Economy|economy|technology|stocks|market"),("world","World",r".*")]
def cat(text):
 for slug,name,pat in CATS:
  if re.search(pat,text,re.I): return slug,name
 return "world","World"
def slugify(t): return re.sub(r'[^a-z0-9]+','-',t.lower()).strip('-')[:70] or "gbn-story"
if not TOKEN: print("FB_PAGE_TOKEN secret missing; skipping"); raise SystemExit(0)
url=f"https://graph.facebook.com/v21.0/{PAGE_ID}/posts?fields=id,message,created_time,permalink_url,full_picture&limit=20&access_token={TOKEN}"
data=json.load(urllib.request.urlopen(url))
state_file=ROOT/"scripts"/"synced.json"; seen=set(json.loads(state_file.read_text())) if state_file.exists() else set()
for post in data.get("data",[]):
 if post["id"] in seen: continue
 text=post.get("message","").strip()
 if len(text)<40: continue
 title=text.splitlines()[0][:120]; slug=slugify(title)+".html"; cslug,cname=cat(text)
 paras=''.join(f"<p>{html.escape(p)}</p>" for p in text.split("\n") if p.strip())
 img=post.get("full_picture","og-image.jpg")
 page=f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta property="fb:app_id" content="1519905733368847"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)} | GBN</title><meta name="description" content="{html.escape(text[:155])}"><meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(text[:155])}"><meta property="og:image" content="{html.escape(img)}"><meta property="og:url" content="https://gbnglobalnews.github.io/{slug}"><link rel="stylesheet" href="style.css"></head><body><main><p class="kicker">{cname}</p><h1>{html.escape(title)}</h1><p>{post.get('created_time','')[:10]} • GBN</p><img src="{html.escape(img)}" alt="{html.escape(title)}" style="width:100%">{paras}<h2>Watch on Facebook</h2><p><a href="{html.escape(post.get('permalink_url',''))}">View original GBN post</a></p><p><a href="{cslug}.html">More {cname}</a> • <a href="https://www.facebook.com/GBNGlobalNews">Follow @GBNGlobalNews</a></p></main></body></html>"""
 (ROOT/slug).write_text(page); seen.add(post["id"]); print("published",slug,cname)
state_file.write_text(json.dumps(sorted(seen)))
# sitemap
urls=["https://gbnglobalnews.github.io/"]+[f"https://gbnglobalnews.github.io/{p.name}" for p in sorted(ROOT.glob("*.html")) if p.name!="index.html"]
sm='<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+'\n'.join(f"<url><loc>{u}</loc><lastmod>{datetime.date.today()}</lastmod></url>" for u in urls)+"\n</urlset>\n"
(ROOT/"sitemap.xml").write_text(sm)
