#!/usr/bin/env python3
"""첫 페이지(index.html)·sitemap.xml·robots.txt를 다시 만든다.
사용: python3 scripts/build_site.py <ahnboat_lab_cover_status 폴더>
목록에 있는 주소를 실제로 열어 보고, 열리고 색인이 허용된 한국어 원본 페이지만 sitemap.xml에 넣는다.
외국어판(hreflang으로 이어진 en·zh·ja·uz·ru·vi)은 열어 본 뒤 sitemap_i18n.xml에 넣고, 두 사이트맵 모두 언어판끼리 서로 잇는다(xhtml:link)."""
import concurrent.futures as cf, html, json, os, re, subprocess, sys, time
from urllib.parse import urljoin, urlsplit
BASE = "https://adminmrobo.github.io/"
SRC = sys.argv[1]
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cat = json.load(open(f"{SRC}/data/catalog.json", encoding="utf-8"))
ont = json.load(open(f"{SRC}/data/ontology.json", encoding="utf-8"))

def norm(u):
    u = u.split("#")[0].split("?")[0]
    return re.sub(r"/index\.html$", "/", u)

def attr(tag, name):
    m = re.search(name + r'\s*=\s*(["\'])(.*?)\1', tag, re.I | re.S)
    return html.unescape(m[2]) if m else ""

def fetch(u):
    code, body = "000", ""
    for _ in range(3):
        p = subprocess.run(["curl", "-s", "-L", "-m", "60", "-w", "\n%{http_code}", u], capture_output=True)
        body, _, code = p.stdout.decode("utf-8", "replace").rpartition("\n")
        if code in ("200", "404"): break
        time.sleep(3)
    r = {"u": u, "code": code, "noindex": False, "refresh": "", "canon": "", "alt": {}}
    for t in re.findall(r"<(?:meta|link)\b[^>]*>", re.sub(r"<script\b.*?</script>|<!--.*?-->", "", body, flags=re.S | re.I), re.I):
        if attr(t, "name").lower() in ("robots", "googlebot") and "noindex" in attr(t, "content").lower(): r["noindex"] = True
        if attr(t, "http-equiv").lower() == "refresh":
            m = re.search(r"url\s*=\s*['\"]?([^'\"]+)", attr(t, "content"), re.I)
            if m: r["refresh"] = norm(urljoin(u, m[1].strip()))
        if attr(t, "rel").lower() == "canonical": r["canon"] = norm(urljoin(u, attr(t, "href")))
        if attr(t, "rel").lower() == "alternate" and attr(t, "hreflang") and attr(t, "hreflang") != "x-default":
            r["alt"][attr(t, "hreflang")] = norm(urljoin(u, attr(t, "href")))
    return r

items = [i for i in cat["items"] if i["site_url"].startswith(BASE)]
repos = {urlsplit(i["site_url"]).path.split("/")[1] for i in items}
todo = {norm(i["site_url"]) for i in items}
todo |= {norm(p["url"]) for p in ont["pages"] if p["url"].startswith(BASE) and urlsplit(p["url"]).path.split("/")[1] in repos}
# 온톨로지 수집에서 잠깐 빠진 페이지가 사이트맵에서도 사라지지 않게, 지난 사이트맵의 주소도 다시 확인한다.
# 실제로 닫힌 페이지(404)나 목록에서 내린 저장소의 페이지는 아래 점검에서 빠진다.
prev = f"{OUT}/sitemap.xml"
if os.path.exists(prev):
    old = {html.unescape(u) for u in re.findall(r"<loc>(.*?)</loc>", open(prev, encoding="utf-8").read())}
    todo |= {norm(u) for u in old if u.startswith(BASE) and u != BASE and urlsplit(u).path.split("/")[1] in repos}
seen = {}
while todo:
    with cf.ThreadPoolExecutor(16) as ex:
        for r in ex.map(fetch, sorted(todo)): seen[r["u"]] = r
    nxt = {x for r in seen.values() for x in (r["refresh"], r["canon"]) if x.startswith(BASE)}
    todo = nxt - set(seen)

def why(r):
    if r["code"] != "200": return "열리지 않음 " + r["code"]
    if r["noindex"]: return "색인 막음"
    if r["refresh"]: return "다른 주소로 넘김"
    if r["canon"] and r["canon"] != r["u"]: return "대표 주소가 따로 있음"
    return ""
good = sorted(u for u, r in seen.items() if not why(r))
bad = [(why(r), u) for u, r in sorted(seen.items()) if why(r)]
flaky = [u for u, r in seen.items() if r["code"] not in ("200", "404")]
if len(flaky) > 5: sys.exit(f"일시 오류로 열지 못한 주소가 {len(flaky)}개라 중단(지금 올라간 목록을 지킨다)")
if len(good) < 200: sys.exit(f"정상 주소가 {len(good)}개뿐이라 중단")

esc = lambda s: html.escape(s, quote=True)
# 외국어판: 한국어 원본의 hreflang 목록에 있는 주소를 열어 보고, 열리고 색인을 막지 않은 것만
alt_todo = sorted({a for u in good for l, a in seen[u]["alt"].items() if l != "ko" and a.startswith(BASE) and a not in seen})
with cf.ThreadPoolExecutor(24) as ex:
    for r in ex.map(fetch, alt_todo): seen[r["u"]] = r
alt_ok = lambda a: a in seen and seen[a]["code"] == "200" and not seen[a]["noindex"] and not seen[a]["refresh"]
langs = {}   # 한국어 주소 → {hreflang: 주소} (살아 있는 것만, 한국어 포함)
for u in good:
    m = {l: a for l, a in seen[u]["alt"].items() if l != "ko" and alt_ok(a)}
    if m: langs[u] = dict(ko=u, **m)
def entry(u, group):
    x = f"<url><loc>{esc(u)}</loc>"
    if group:
        x += "".join(f'<xhtml:link rel="alternate" hreflang="{esc(l)}" href="{esc(a)}"/>' for l, a in group.items())
        x += f'<xhtml:link rel="alternate" hreflang="x-default" href="{esc(group["ko"])}"/>'
    return x + "</url>\n"
HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
with open(f"{OUT}/sitemap.xml", "w", encoding="utf-8") as f:
    f.write(HEAD)
    for u in [BASE] + good: f.write(entry(u, langs.get(u)))
    f.write("</urlset>\n")
n_i18n = 0
with open(f"{OUT}/sitemap_i18n.xml", "w", encoding="utf-8") as f:
    f.write(HEAD)
    for u in good:
        for l, a in langs.get(u, {}).items():
            if l != "ko": f.write(entry(a, langs[u])); n_i18n += 1
    f.write("</urlset>\n")
open(f"{OUT}/robots.txt", "w").write(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\nSitemap: {BASE}sitemap_i18n.xml\n")

AVOID = re.compile("\uc0ac\ub2e4\ub9ac|\uad00\ud1b5|\uce78|\uc218\ud3ec\uc790|\ud1b5\ud3ec\uc790")  # 연구실에서 쓰지 않기로 한 낱말이 든 문장은 뺀다
def final(u):
    u = norm(u)
    for _ in range(4):
        r = seen[u]; n = r["refresh"] or (r["canon"] if r["canon"] != u else "")
        if not n or n not in seen: break
        u = n
    return u if not why(seen[u]) else ""
CHIP = {"en": "EN", "zh-CN": "中文", "ja": "日本語", "uz": "UZ", "ru": "RU", "vi": "VI"}
def chips(g):
    x = "".join(f'<a href="{esc(g[l])}" hreflang="{esc(l)}" lang="{esc(l)}">{CHIP[l]}</a>' for l in CHIP if l in g)
    return f'<span class="lg" aria-label="다른 언어로 보기">{x}</span>' if x else ""
groups, used = {}, set()
for i in items:
    u = final(i["site_url"])
    if not u or u in used: continue
    used.add(u)
    s = " ".join(x for x in re.split(r"(?<=[.!?])\s+", i["summary"].strip()) if not AVOID.search(x))
    groups.setdefault(i["cat"], []).append((i["title"], u, s, langs.get(u, {})))
order = [c for c in (x if isinstance(x, str) else x.get("name", "") for x in cat["categories"]) if c in groups]
order += [c for c in groups if c not in order]
nav = "".join(f'<a href="#c{n}">{esc(c)} <b>{len(groups[c])}</b></a>' for n, c in enumerate(order))
secs = "".join(f'<section id="c{n}"><h2>{esc(c)}</h2><ul>' + "".join(
    f'<li><a href="{esc(u)}">{esc(t)}</a>' + (f"<p>{esc(s)}</p>" if s else "") + chips(g) + "</li>" for t, u, s, g in groups[c]) + "</ul></section>" for n, c in enumerate(order))
ld = json.dumps({"@context": "https://schema.org", "@type": "CollectionPage", "name": "ahnboat lab 연구실 해설 전체 목록", "url": BASE, "inLanguage": "ko",
  "author": {"@type": "Person", "name": "안상선", "alternateName": "Ahn Sangsun", "url": BASE + "who_am_i/who_am_i.html"}, "isPartOf": {"@type": "WebSite", "name": "ahnboat lab", "url": "https://ahnboat.xyz/"}}, ensure_ascii=False)
vf = f"{OUT}/google_verification.txt"  # 구글 소유 확인 태그의 content 값(있을 때만)
tag = f'<meta name="google-site-verification" content="{esc(open(vf).read().strip())}">\n' if os.path.exists(vf) else ""
desc = f"인공지능·머신러닝·통계·수학·경제를 쉬운 말로 풀어 주는 ahnboat lab 연구실 해설 {len(used)}편을 분야별로 모은 목록."
open(f"{OUT}/index.html", "w", encoding="utf-8").write(f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{tag}<title>ahnboat lab 연구실 해설 전체 목록 — AI·통계·수학·경제</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{BASE}">
<meta property="og:title" content="ahnboat lab 연구실 해설 전체 목록">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{BASE}">
<meta property="og:type" content="website">
<script type="application/ld+json">{ld}</script>
<style>
*{{box-sizing:border-box}}html{{scroll-behavior:smooth;scroll-padding-top:16px}}
body{{margin:0;background:#fff;color:#1f2933;font:16px/1.65 "Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",sans-serif;word-break:keep-all;overflow-wrap:anywhere}}
main,header,footer{{max-width:1040px;margin:0 auto;padding:0 20px}}header{{padding-top:40px}}
h1{{font-size:clamp(26px,5vw,38px);line-height:1.3;margin:0 0 8px}}header p{{margin:0 0 20px;color:#4b5a68}}
a{{color:#1d5c8f}}label{{display:block;font-weight:700;margin-bottom:6px}}
input{{width:100%;font:inherit;padding:12px 14px;border:2px solid #1f2933;border-radius:4px;background:#fff;color:inherit}}
nav{{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 8px}}nav a{{padding:7px 12px;border:1px solid #c5ced6;border-radius:4px;text-decoration:none;font-size:15px}}nav b{{color:#4b5a68;font-weight:400}}
h2{{font-size:22px;margin:40px 0 12px;padding-bottom:6px;border-bottom:3px solid #1f2933}}
ul{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:18px 28px}}
li>a{{font-weight:700}}.lg{{display:flex;flex-wrap:wrap;gap:4px;margin-top:6px}}.lg a{{font-size:12.5px;font-weight:400;padding:1px 7px;border:1px solid #c5ced6;border-radius:3px;text-decoration:none;color:#4b5a68}}li p{{margin:4px 0 0;font-size:14.5px;color:#4b5a68;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}}
[hidden]{{display:none!important}}footer{{margin-top:56px;padding-bottom:40px;color:#4b5a68;font-size:14.5px}}
</style>
</head>
<body>
<header>
<h1>ahnboat lab 연구실 해설 전체 목록</h1>
<p>AI·통계·수학·경제를 쉬운 말로 풀어 둔 해설 {len(used)}편입니다. 연구실 홈페이지는 <a href="https://ahnboat.xyz/">ahnboat.xyz</a>입니다. 외국어판이 있는 해설은 아래에 EN·中文·日本語·UZ·RU·VI 링크가 붙어 있습니다.</p>
<label for="q">해설 찾기</label>
<input id="q" type="search" placeholder="예: 경사하강법, 그래프, 확률">
<nav aria-label="분야">{nav}</nav>
<p id="none" role="status" hidden>찾는 해설이 없습니다. 다른 낱말로 찾아보세요.</p>
</header>
<main>{secs}</main>
<footer>글 · <a href="who_am_i/who_am_i.html">안상선</a> ((주)M-Robo 대표) · CC BY-NC 4.0 · 목록 기준일 {esc(cat["updated"])}</footer>
<script>
var q=document.getElementById("q");
q.addEventListener("input",function(){{
  var w=q.value.trim().toLowerCase().split(/\\s+/),any=false;
  document.querySelectorAll("section").forEach(function(s){{
    var on=false;
    s.querySelectorAll("li").forEach(function(l){{var c=l.cloneNode(true),g=c.querySelector(".lg");if(g)g.remove();var t=c.textContent.toLowerCase(),k=w.every(function(x){{return t.indexOf(x)>=0}});l.hidden=!k;if(k)on=true}});
    s.hidden=!on;if(on)any=true;
  }});
  document.getElementById("none").hidden=any;
}});
</script>
</body>
</html>
''')
print("확인", len(seen), "사이트맵", len(good) + 1, "외국어 사이트맵", n_i18n, "언어판 있는 원본", len(langs), "첫 페이지 목록", len(used), "제외", len(bad))
import collections
print(collections.Counter(b[0] for b in bad))
for b in bad: print(*b)
