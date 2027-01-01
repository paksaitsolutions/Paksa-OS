// Before anything is drawn: the colours that the visitor chose here. Without a choice, the system decides.
document.documentElement.classList.add("js");
try { const t = localStorage.getItem("theme"); if (t === "light" || t === "dark") document.documentElement.dataset.theme = t; } catch {}
