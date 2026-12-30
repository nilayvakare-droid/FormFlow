const $ = s => document.querySelector(s);
function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids.filter(k => k !== null && k !== false));
  return e;
}
const btn = (text, onclick, cls = "") => el("button", {type: "button", textContent: text, onclick, className: cls});
const pick = (list, value, onchange) => {
  const s = el("select", {onchange: () => onchange(s.value)}, ...list.map(([v, t]) => new Option(t, v)));
  s.value = value;
  return s;
};
async function api(url, method = "GET", data) {
  const r = await fetch("/api" + url, {method, headers: {"Content-Type": "application/json"},
    body: data && JSON.stringify(data)});
  const j = await r.json().catch(() => ({error: "Server error"}));
  if (!r.ok) throw new Error(j.error);
  return j;
}
window.onunhandledrejection = e => alert(e.reason.message);
