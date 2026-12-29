#!/usr/bin/python3
"""Turns wiki-pages/*.md into the project website:  scripts/build-site.py FOLDER     Needs python3-markdown."""
import html, pathlib, re, shutil, sys

import markdown

ROOT = pathlib.Path(__file__).resolve().parent.parent
out = pathlib.Path(sys.argv[1])
conf = dict(re.findall(r'^(\w+)="([^"]*)"', (ROOT / "config/os.conf").read_text(), re.M))
NAME, REPO, ACCENT = conf["OS_NAME"], conf["OS_URL"], conf["ACCENT"]
MENU = ["Home", "Getting Started", "System Requirements", "Download and Verify", "Install and First Boot", "Test on a Real Computer", "Desktop and Applications", "Application Catalogue", "Application Roadmap", "Paksa AI",
        "Security and Privacy", "Paksa Guard and Company Controls", "Daily Jobs", "Troubleshooting", "Updates and Signing", "Customization", "Build from Source", "Architecture", "Contributing"]

CSS = """
:root{color-scheme:light dark;--bg:#fff;--soft:#f3f6f6;--text:#1c2526;--dim:#566365;--line:#dbe3e3;--link:#0d6b60;--accent:ACCENT}
@media(prefers-color-scheme:dark){:root{--bg:#13191a;--soft:#1b2324;--text:#e4eaea;--dim:#a0adae;--line:#2e393a;--link:#6fd0c3}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:17px/1.65 Inter,system-ui,"Segoe UI",Roboto,sans-serif}
a{color:var(--link);text-underline-offset:3px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.skip{position:absolute;left:-999px}.skip:focus{left:12px;top:12px;background:var(--bg);padding:8px 12px;z-index:2}
header{border-bottom:1px solid var(--line)}
header div{max-width:1140px;margin:auto;padding:12px 24px;display:flex;align-items:center;justify-content:space-between;gap:16px}
.brand{display:flex;align-items:center;gap:10px;font-weight:650;font-size:19px;color:inherit;text-decoration:none}
.brand img{width:32px;height:32px}
.page{max-width:1140px;margin:auto;padding:0 24px 64px;display:grid;grid-template-columns:230px minmax(0,1fr);gap:48px}
nav{padding-top:28px}
nav ul{list-style:none;margin:0;padding:0;position:sticky;top:20px}
nav a{display:block;padding:7px 12px;border-radius:6px;color:var(--dim);text-decoration:none;font-size:15.5px;line-height:1.4}
nav a:hover{background:var(--soft);color:var(--text)}
nav a[aria-current]{background:var(--soft);color:var(--text);font-weight:600}
summary{cursor:pointer;font-weight:600;padding:12px 0}
main{padding-top:28px;min-width:0}
main>*{max-width:74ch}
h1,h2,h3{line-height:1.25;text-wrap:balance}
h1{font-size:36px;margin:0 0 16px;letter-spacing:-.015em}h2{font-size:24px;margin:44px 0 12px}h3{font-size:19px;margin:30px 0 8px}
main img{max-width:100%;height:auto}
img.shot{display:block;width:100%;height:auto;max-width:820px;border:1px solid var(--line);border-radius:10px;margin:28px 0}
code{font:.9em ui-monospace,"Cascadia Code",Consolas,monospace;background:var(--soft);padding:2px 5px;border-radius:4px;overflow-wrap:anywhere}
pre{background:var(--soft);border:1px solid var(--line);border-radius:8px;padding:14px 16px;overflow-x:auto}pre code{background:none;padding:0;overflow-wrap:normal}
.table{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:16px}
th,td{text-align:left;vertical-align:top;padding:9px 14px 9px 0;border-bottom:1px solid var(--line)}
blockquote{margin:24px 0;padding:14px 18px;background:var(--soft);border-radius:8px}blockquote p{margin:0}
footer{border-top:1px solid var(--line);color:var(--dim);font-size:15px}footer p{max-width:1140px;margin:auto;padding:20px 24px}
.wide{display:block}.narrow{display:none}
@media(max-width:820px){body{font-size:16px}.page{display:block;padding:0 18px 48px}header div{padding:12px 18px}nav{padding:0;border-bottom:1px solid var(--line)}
.wide{display:none}.narrow{display:block}nav ul{position:static;padding-bottom:12px}nav a{padding:10px 12px}h1{font-size:29px}h2{font-size:22px}}
"""


def address(title):
    return "index" if title == "Home" else title.replace(" ", "-")


pages = {p.stem: p.read_text() for p in (ROOT / "wiki-pages").glob("*.md")}
order = [t for t in MENU if t in pages] + sorted(t for t in pages if t not in MENU)
known = {address(t) for t in order}
bad = False
(out / "images").mkdir(parents=True, exist_ok=True)
for f in (ROOT / "docs/images").iterdir():
    shutil.copy(f, out / "images")
(out / "style.css").write_text(CSS.replace("ACCENT", ACCENT))
shutil.copy(ROOT / "scripts/site-premium.css", out / "premium.css")

for title in order:
    body = markdown.markdown(pages[title], extensions=["extra", "sane_lists", "toc"], output_format="html")
    body = body.replace("<table>", '<div class="table" tabindex="0" role="region" aria-label="Table"><table>').replace("</table>", "</table></div>")
    body = re.sub(r' style="text-align: \w+;"', "", body)  # the page allows no inline styles
    for link in re.findall(r'href="([^"#:]+)(?:#[^"]*)?"', body):
        if link != "Home" and link not in known:
            print(f"FAILED: wiki-pages/{title}.md links to {link}, which does not exist"); bad = True
    body = body.replace('href="Home"', 'href="./"')
    if title == "Home":
        body = (ROOT / "scripts/site-home.html").read_text()
    items = "".join(f'<li><a href="{"./" if t == "Home" else address(t)}"{" aria-current=page" if t == title else ""}>{html.escape(t)}</a></li>' for t in order)
    text = re.sub(r"[*`_>#]|\[([^]]*)\]\([^)]*\)", r"\1", next((x for x in pages[title].split("\n\n")[1:] if x and x[0] not in "#>-|`1"), NAME))
    name = NAME if title == "Home" else f"{title} · {NAME}"
    (out / f"{address(title)}.html").write_text(f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'">
<title>{html.escape(name)}</title>
<meta name="description" content="{html.escape(" ".join(text.split())[:200])}">
<link rel="icon" href="images/logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="style.css">
<link rel="stylesheet" href="premium.css">
</head>
<body class="{"home" if title == "Home" else "docs"}">
<a class="skip" href="#main">Skip to content</a>
<header><div class="topbar"><a class="brand" href="./"><img src="images/logo.svg" alt="">{html.escape(NAME)}</a><div class="header-links"><a href="./#features">Features</a><a href="Getting-Started">Guides</a><a href="{REPO}">GitHub</a><a class="header-cta" href="Download-and-Verify">Get Paksa OS</a></div></div></header>
<div class="page">
<nav aria-label="Pages"><div class="wide"><ul>{items}</ul></div><details class="narrow"><summary>All pages</summary><ul>{items}</ul></details></nav>
<main id="main">
{body}
</main>
</div>
<footer><p>{html.escape(NAME)} is an open source project by Paksa IT Solutions. It is not affiliated with Canonical, KDE or Mozilla.</p></footer>
</body>
</html>
""")
print(f"{len(order)} pages")
sys.exit(bad)
