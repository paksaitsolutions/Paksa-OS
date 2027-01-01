// Colours, search, copy buttons and “On this page”. Nothing is sent anywhere, and every page works without it.
"use strict";
const $ = (id) => document.getElementById(id), root = document.documentElement;

$("theme").addEventListener("click", () => {
  const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  root.dataset.theme = dark ? "light" : "dark";
  try { localStorage.setItem("theme", root.dataset.theme); } catch {}
});

// Search
const box = $("search"), text = $("search-text"), list = $("search-found"), state = $("search-state");
let index = null;
async function openSearch() {
  if (box.open) return;
  box.showModal(); text.select();
  if (!index) {
    state.textContent = "Loading…";
    try { index = await (await fetch(box.dataset.index)).json(); } catch { state.textContent = "The search could not be loaded. Look in the list of guides."; return; }
  }
  show();
}
const simple = (t) => t.toLowerCase().replaceAll("wi-fi", "wifi").replaceAll("e-mail", "email");
const place = (t, w) => t.search(new RegExp(`(?<![\\p{L}\\p{N}])${w}`, "u"));  // only where a word begins: “cis” is not in “decision”
function show() {
  const words = simple(text.value).split(/[^\p{L}\p{N}]+/u).filter(Boolean); list.replaceChildren();
  if (!index) return;
  if (!words.length) { state.textContent = "Try “printer”, “private AI” or “backup”."; return; }
  const found = [];
  for (const e of index) {
    const page = simple(e.p), head = simple(e.h), body = simple(e.t); let points = 0;
    for (const w of words) {
      const p = (place(page, w) >= 0 ? (e.h ? 3 : 9) : 0) + (place(head, w) >= 0 ? 6 : 0) + (place(body, w) >= 0 ? 1 : 0);
      if (!p) { points = 0; break; }
      points += p;
    }
    if (points) found.push([points, e]);
  }
  found.sort((a, b) => b[0] - a[0]);
  state.textContent = found.length ? "" : "Nothing found. Try another word.";
  for (const [, e] of found.slice(0, 12)) {
    const a = document.createElement("a"), b = document.createElement("b"), s = document.createElement("span");
    let at = Math.min(...words.map((w) => place(e.t.toLowerCase(), w)).filter((n) => n >= 0), e.t.length);
    at = at < 60 || at === e.t.length ? 0 : e.t.indexOf(" ", at - 50) + 1;
    a.href = box.dataset.base + e.u; b.textContent = e.h ? `${e.p} › ${e.h}` : e.p;
    s.textContent = (at ? "… " : "") + e.t.slice(at, at + 130).replace(/\s\S*$/, "") + " …";
    a.append(b, s); const li = document.createElement("li"); li.append(a); list.append(li);
  }
}
$("search-open").addEventListener("click", openSearch);
$("search-close").addEventListener("click", () => box.close());
text.addEventListener("input", show);
list.addEventListener("click", (e) => { if (e.target.closest("a")) box.close(); });
box.addEventListener("click", (e) => { if (e.target === box) box.close(); });
box.addEventListener("keydown", (e) => {
  const links = [...list.querySelectorAll("a")], now = links.indexOf(document.activeElement);
  if (e.key === "ArrowDown" && links.length) { e.preventDefault(); links[Math.min(now + 1, links.length - 1)].focus(); }
  if (e.key === "ArrowUp" && now >= 0) { e.preventDefault(); now ? links[now - 1].focus() : text.focus(); }
  if (e.key === "Enter" && document.activeElement === text && links.length) { e.preventDefault(); links[0].click(); }
});
document.addEventListener("keydown", (e) => {
  const typing = e.target.closest?.("input, textarea, [contenteditable]");
  if ((e.key === "/" && !typing && !e.ctrlKey && !e.metaKey && !e.altKey) || (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey))) { e.preventDefault(); openSearch(); }
});

// The list of guides shows where one is
const side = document.querySelector(".side .list"), current = side?.querySelector("[aria-current]");
if (current) side.scrollTop = current.offsetTop - side.clientHeight / 2;

// The menu on a phone closes when one leaves it
const menu = document.querySelector(".menu");
document.addEventListener("click", (e) => { if (menu.open && (!menu.contains(e.target) || e.target.closest("a"))) menu.open = false; });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && menu.open) { menu.open = false; menu.firstElementChild.focus(); } });

// Copy a command
for (const pre of document.querySelectorAll("pre")) {
  if (!navigator.clipboard) break;
  const b = document.createElement("button"), around = document.createElement("div");
  b.type = "button"; b.textContent = "Copy"; b.className = "copy"; around.className = "code";
  pre.replaceWith(around); around.append(pre, b);
  b.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(pre.innerText.trimEnd()); b.textContent = "Copied"; } catch { b.textContent = "Not copied"; }
    setTimeout(() => { b.textContent = "Copy"; }, 1600);
  });
}

// “On this page”: closed on small screens, and it marks the part one is reading
const toc = document.querySelector(".toc details");
if (toc) {
  const wide = matchMedia("(min-width: 1200px)"), fit = () => { toc.open = wide.matches; }; fit(); wide.addEventListener("change", fit);
  const links = new Map([...toc.querySelectorAll("a")].map((a) => [a.hash.slice(1), a]));
  const heads = [...links.keys()].map((i) => $(i)).filter(Boolean); let wait = false;
  const mark = () => {
    wait = false; let now = heads[0];
    for (const h of heads) if (h.getBoundingClientRect().top < 140) now = h;
    if (innerHeight + scrollY >= document.body.scrollHeight - 4) now = heads.at(-1);
    for (const [i, a] of links) i === now.id ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current");
  };
  addEventListener("scroll", () => { if (!wait) { wait = true; requestAnimationFrame(mark); } }, { passive: true }); mark();
}
