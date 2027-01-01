#!/usr/bin/python3
"""Builds the project website:  scripts/build-site.py FOLDER     Needs python3-markdown.

The guides are wiki-pages/*.md, the home page and the design are in website/, the pictures in docs/images.
A picture called NAME-light.webp is shown together with NAME-dark.webp, and the visitor's colours decide which one."""
import html, json, pathlib, re, shutil, struct, sys

import markdown

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB, IMAGES, out = ROOT / "website", ROOT / "docs/images", pathlib.Path(sys.argv[1])
conf = dict(re.findall(r'^(\w+)="([^"]*)"', (ROOT / "config/os.conf").read_text(), re.M))
NAME, REPO, VERSION = conf["OS_NAME"], conf["OS_URL"], conf["OS_VERSION"]
SITE = conf["UPDATES_URL"].rstrip("/") + "/"
ISO = f"{conf['OS_ID']}-{VERSION}-amd64.iso"
VALUES = {"NAME": NAME, "REPO": REPO, "VERSION": VERSION, "CODENAME": conf["OS_CODENAME"], "BASE": conf["SUITE_VERSION"], "ISO": ISO, "ISO_URL": f"{REPO}/releases/latest/download/{ISO}"}

GUIDES = {  # group: (what it is about, its pages in reading order)
    "Get started": ("Download it, try it and install it.", ["Getting Started", "Download and Verify", "System Requirements", "Install and First Boot", "Test on a Real Computer"]),
    "Use it": ("Everything for every day.", ["Desktop and Applications", "Application Catalogue", "Paksa AI", "Daily Jobs", "Office and PDF", "Backup", "Family", "Check and Repair", "Troubleshooting"]),
    "Stay safe": ("What protects you, and what it can't do.", ["Security and Privacy", "Paksa Guard", "Safe Banking", "Updates and Signing"]),
    "For companies": ("Look after many computers.", ["Business", "Company Controls", "Security Benchmark"]),
    "For developers": ("Build it, change it, take part.", ["Contributing", "Build from Source", "Customization", "Architecture", "Screenshots"]),
}
MOVED = {"Paksa-Guard-and-Company-Controls": "Paksa-Guard", "Application-Roadmap": "Application-Catalogue"}  # old addresses that others may have saved


def address(title): return title.replace(" ", "-")


def size(path):
    """Width and height of a picture, so that the page doesn't jump while it loads."""
    b = path.read_bytes()[:32]
    if b[:8] == b"\x89PNG\r\n\x1a\n": return struct.unpack(">II", b[16:24])
    if b[12:16] == b"VP8L": n = int.from_bytes(b[21:25], "little"); return (n & 0x3FFF) + 1, (n >> 14 & 0x3FFF) + 1
    raise SystemExit(f"FAILED: {path} is neither PNG nor lossless WebP")


def picture(name, alt, first=False, both=True):
    """One picture, or the light and the dark one. The hidden one is never downloaded, because it is “lazy”."""
    def one(file, kind=""):
        w, h = size(IMAGES / file)
        return f'<img{kind} src="images/{file}" width="{w}" height="{h}" loading="lazy" decoding="async"{" fetchpriority=high" if first else ""} alt="{html.escape(alt)}">'
    if both and f"{name}-light.webp" in files: return one(f"{name}-light.webp", ' class="on-light"') + one(f"{name}-dark.webp", ' class="on-dark"')
    return one(f"{name}.webp")


def fill(text):
    """{{NAME}} and the like, and {{shot:NAME|what it shows}}."""
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: VALUES[m[1]], text)
    return re.sub(r"\{\{(shot|first):([\w-]+)\|([^}]*)\}\}", lambda m: picture(m[2], m[3], m[1] == "first"), text)


def plain(text):
    text = re.sub(r"</?(?:a|b|strong|em|code|span)\b[^>]*>", "", text)  # these stand inside a sentence, the others between two
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def icon(name): return f'<svg class="i" aria-hidden="true" viewBox="0 0 24 24">{ICONS[name]}</svg>'


ICONS = {
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    "theme": '<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
}

files = {f.name for f in IMAGES.iterdir()}
pages = {p.stem: p.read_text() for p in (ROOT / "wiki-pages").glob("*.md")}
order = [t for _, titles in GUIDES.values() for t in titles]
bad = False
for title in sorted(set(order) ^ set(pages)):
    print(f"FAILED: “{title}” is {'not in GUIDES in scripts/build-site.py' if title in pages else 'missing in wiki-pages'}"); bad = True
order = [t for t in order if t in pages]
label = {t: re.match(r"# (.+)", pages[t])[1].strip() for t in order}
group = {t: g for g, (_, titles) in GUIDES.items() for t in titles}
known = {address(t) for t in order} | {"Guides"}

(out / "images").mkdir(parents=True, exist_ok=True)
for f in IMAGES.iterdir(): shutil.copy(f, out / "images")
shutil.copytree(WEB / "fonts", out / "fonts", dirs_exist_ok=True)
for name in ("style.css", "site.js", "theme.js"): shutil.copy(WEB / name, out)


def page(name, title, about, body, kind, *, base="", index=True, extra=""):
    """Writes one page. base is for the page “not found”, which is shown at any address."""
    here = "" if name == "index" else name
    top = "".join(f'<a href="{base}{a}"{" aria-current=page" if a == name else ""}>{t}</a>' for a, t in (("./#features", "Features"), ("Security-and-Privacy", "Security"), ("Business", "Business"), ("Guides", "Guides"), ("Screenshots", "Screenshots")))
    columns = "".join(f"<div><h2>{h}</h2><ul>" + "".join(f'<li><a href="{a if a.startswith("http") else base + a}">{t}</a></li>' for a, t in links) + "</ul></div>" for h, links in (
        ("Get it", (("Download-and-Verify", "Download"), ("System-Requirements", "System requirements"), ("Install-and-First-Boot", "Install"), ("Screenshots", "Screenshots"))),
        ("Use it", (("Getting-Started", "Getting started"), ("Guides", "All guides"), ("Troubleshooting", "Troubleshooting"), ("Application-Catalogue", "Included apps"))),
        ("Trust", (("Security-and-Privacy", "Security and privacy"), ("Security-Benchmark", "Security benchmark"), ("Updates-and-Signing", "Updates"), (f"{REPO}/security", "Report a weakness"))),
        ("Project", ((REPO, "Source code"), ("Contributing", "Take part"), ("Business", "For business"), (f"{REPO}/issues", "Report a problem")))))
    (out / f"{name}.html").write_text(f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'self'; font-src 'self'; script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(about)}">
{f'<link rel="canonical" href="{SITE}{here}">' if index else '<meta name="robots" content="noindex">'}
<meta name="theme-color" content="#eef6f7" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#08151a" media="(prefers-color-scheme: dark)">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{html.escape(NAME)}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(about)}">
<meta property="og:url" content="{SITE}{here}">
<meta property="og:image" content="{SITE}images/social.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="The {html.escape(NAME)} desktop">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{base}images/logo.svg" type="image/svg+xml">
<link rel="preload" href="{base}fonts/inter.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{base}style.css">
<script src="{base}theme.js"></script>
<script src="{base}site.js" defer></script>
{extra}</head>
<body class="{kind}">
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="bar">
<a class="brand" href="{base}./"><img src="{base}images/logo.svg" width="30" height="30" alt="">{html.escape(NAME)}</a>
<nav class="links" aria-label="Main">{top}</nav>
<div class="tools">
<button type="button" class="tool needs-js" id="search-open" aria-label="Search the guides">{icon("search")}<span class="word">Search</span><kbd>/</kbd></button>
<button type="button" class="tool round needs-js" id="theme" aria-label="Change colours">{icon("theme")}</button>
<a class="btn small" href="{base}Download-and-Verify">Download</a>
<details class="menu"><summary aria-label="Menu">{icon("menu")}</summary><nav aria-label="Menu">{top}<a href="{REPO}">Source code</a></nav></details>
</div></div></header>
{body}
<footer class="foot"><div class="columns"><div class="about"><a class="brand" href="{base}./"><img src="{base}images/logo.svg" width="30" height="30" alt="">{html.escape(NAME)}</a><p>A free desktop system that looks after you. Made by Paksa IT Solutions, in the open.</p></div>{columns}</div>
<p class="legal">{html.escape(NAME)} is an independent open source project under the GPL-3.0 license. It is not affiliated with Canonical, KDE, Mozilla or OpenAI. This website uses no cookies and no trackers.</p></footer>
<dialog id="search" aria-label="Search the guides" data-index="{base}search.json" data-base="{base}"><div class="ask">{icon("search")}<input id="search-text" type="search" placeholder="Search the guides" aria-label="Search the guides" autocomplete="off" spellcheck="false"><button type="button" id="search-close">Close</button></div><p id="search-state" role="status"></p><ul id="search-found"></ul></dialog>
</body>
</html>
""")


def menu(current):
    return "".join(f"<h2>{g}</h2><ul>" + "".join(f'<li><a href="{address(t)}"{" aria-current=page" if t == current else ""}>{html.escape(label[t])}</a></li>' for t in titles if t in label) + "</ul>" for g, (_, titles) in GUIDES.items())


download = fill((WEB / "download.html").read_text())
anchors, links, about, search = {}, [], {}, []
bodies = {}
for title in order:
    md = markdown.Markdown(extensions=["extra", "sane_lists", "toc"], output_format="html")
    body = md.convert(pages[title]).replace("<!-- download -->", download)
    lead = re.search(r"<p>(.*?)</p>", body, re.S); about[title] = plain(lead[1]) if lead else NAME
    body = body.replace("<p>", '<p class="lead">', 1)
    body = body.replace("<table>", '<div class="table" tabindex="0" role="region" aria-label="Table"><table>').replace("</table>", "</table></div>")
    body = re.sub(r' style="text-align: \w+;"', "", body)  # the page allows no inline styles
    body = re.sub(r"<thead>\s*<tr>\s*(<th></th>\s*)+</tr>\s*</thead>\s*", "", body)  # a table without headings
    body = re.sub(r'<p><img alt="([^"]*)" src="images/([\w-]+)\.webp"></p>', lambda m: f'<figure>{picture(m[2], html.unescape(m[1]), both=False) if title == "Screenshots" else picture(m[2].removesuffix("-light"), html.unescape(m[1]))}<figcaption>{m[1]}</figcaption></figure>', body)
    if "{{" in body or re.search(r'src="images/[^"]+"(?! width)', body): print(f"FAILED: wiki-pages/{title}.md has a picture or value that was not filled in"); bad = True
    body = re.sub(r'(<h[23] id="([^"]+)">)(.*?)(</h[23]>)', r'\1\3<a class="anchor" href="#\2" aria-label="Link to this part">#</a>\4', body)
    anchors[address(title)] = set(re.findall(r'id="([^"]+)"', body))
    for to, part in re.findall(r'href="([^":#]*)(?:#([^"]*))?"', body):
        if to or part: links.append((title, to or address(title), part))
    bodies[title] = body, [t for h1 in md.toc_tokens for t in h1["children"]]
    for part in re.split(r"(?=<h[23] id=)", body):
        h = re.match(r'<h[23] id="([^"]+)">(.*?)</h[23]>', part, re.S)
        text = plain(part[h.end():] if h else re.sub(r"<h1.*?</h1>", "", part, flags=re.S))
        search.append({"p": label[title], "u": address(title) + (f"#{h[1]}" if h else ""), "h": plain(h[2]).removesuffix("#").strip() if h else "", "t": text[:600]})
for title, to, part in links:
    if to.startswith(("http", "mailto")) or to == "./": continue
    if to not in known: print(f"FAILED: wiki-pages/{title}.md links to {to}, which does not exist"); bad = True
    elif part and to in anchors and part not in anchors[to]: print(f"FAILED: wiki-pages/{title}.md links to {to}#{part}, which does not exist"); bad = True

for n, title in enumerate(order):
    body, parts = bodies[title]
    here = "".join(f'<li><a href="#{t["id"]}">{html.escape(html.unescape(t["name"]))}</a></li>' for t in parts)
    toc = f'<aside class="toc"><details open><summary>On this page</summary><ul>{here}</ul></details></aside>' if len(parts) > 2 else ""
    near = "".join(f'<a class="{c}" rel="{c}" href="{address(order[k])}"><span>{w}</span>{html.escape(label[order[k]])}</a>' for c, w, k in (("prev", "Before", n - 1), ("next", "Next", n + 1)) if 0 <= k < len(order))
    page(address(title), f"{label[title]} · {NAME}", about[title][:200], f"""<div class="guide">
<nav class="side" aria-label="Guides"><details class="all"><summary>All guides</summary>{menu(title)}</details><div class="list">{menu(title)}</div></nav>
<main id="main"><p class="crumbs"><a href="Guides">Guides</a> <span aria-hidden="true">/</span> {group[title]}</p>
<article class="text">
{body}
</article>
<p class="improve"><a href="{REPO}/edit/main/wiki-pages/{title.replace(" ", "%20")}.md">Improve this page</a> or <a href="{REPO}/issues">tell us what is missing</a>.</p>
<nav class="near" aria-label="Before and next">{near}</nav></main>
{toc}</div>""", "docs")

cards = "".join(f'<section aria-labelledby="g{n}"><div><h2 id="g{n}">{g}</h2><p>{what}</p></div><ul>' + "".join(f'<li><a href="{address(t)}"><b>{html.escape(label[t])}</b><span>{html.escape(re.split(r"(?<=[.?]) ", about[t])[0])}</span></a></li>' for t in titles if t in label) + "</ul></section>" for n, (g, (what, titles)) in enumerate(GUIDES.items()))
page("Guides", f"Guides · {NAME}", f"All guides for {NAME}: start, use, protect, manage and build it.", f'<main id="main" class="index"><h1>Guides</h1><p class="lead">Short answers in plain words, for home, for work and for developers. Press <kbd>/</kbd> to search all of them.</p>{cards}</main>', "guides")

facts = {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": NAME, "softwareVersion": VERSION, "operatingSystem": "Linux", "applicationCategory": "OperatingSystem", "url": SITE, "downloadUrl": f"{SITE}Download-and-Verify",
         "license": "https://www.gnu.org/licenses/gpl-3.0.html", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "author": {"@type": "Organization", "name": "Paksa IT Solutions"}}
home = fill((WEB / "home.html").read_text())
for to, part in re.findall(r'href="([^":#]*)(?:#([^"]*))?"', home):
    if to and to != "./" and (to not in known or part and part not in anchors.get(to, ())): print(f"FAILED: website/home.html links to {to}#{part}, which does not exist"); bad = True
page("index", f"{NAME} · A free desktop system that looks after you", f"{NAME} is a free, Ubuntu-based desktop for home and business. It notices attacks, does the daily chores, and has a private AI that works on your own computer.", home, "home",
     extra=f'<script type="application/ld+json">{json.dumps(facts)}</script>\n')
page("404", f"Page not found · {NAME}", "This page does not exist.", f'<main id="main" class="lost"><h1>This page doesn\'t exist</h1><p class="lead">It may have moved. Search for it, or start from one of these.</p><p><a class="btn" href="{SITE}">Home page</a> <a class="btn quiet" href="{SITE}Guides">All guides</a></p></main>', "guides", base=SITE, index=False)
for old, new in MOVED.items():
    (out / f"{old}.html").write_text(f'<!doctype html>\n<html lang="en"><meta charset="utf-8"><title>Moved</title><meta name="robots" content="noindex"><link rel="canonical" href="{SITE}{new}"><meta http-equiv="refresh" content="0; url={new}"><p>This page has moved: <a href="{new}">{new.replace("-", " ")}</a></p></html>\n')
(out / "search.json").write_text(json.dumps(search, ensure_ascii=False, separators=(",", ":")))
(out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{SITE}{a}</loc></url>\n" for a in ["", "Guides", *map(address, order)]) + "</urlset>\n")
print(f"{len(order)} guides")
sys.exit(bad)
