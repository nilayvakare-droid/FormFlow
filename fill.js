const slug = location.pathname.split("/").pop(), answers = {};

function matches(r, a) {
  const items = [].concat(a ?? []).filter(x => x !== "").map(x => String(x).trim().toLowerCase());
  if (!items.length) return false;
  const want = r.value.trim().toLowerCase();
  if (r.op === "equals") return items.includes(want);
  if (r.op === "not_equals") return !items.includes(want);
  if (r.op === "contains") return items.some(x => x.includes(want));
  if (!want) return false;
  return r.op === "gt" ? Number(items[0]) > Number(want) : Number(items[0]) < Number(want);
}
function visible(qs) {
  const shown = qs.map(() => true), seen = {};
  qs.forEach((q, i) => {
    const r = q.rule;
    if (r) {
      const hit = matches(r, seen[r.source]);
      if (r.action === "show") shown[i] &&= hit;
      else if (r.action === "hide") shown[i] &&= !hit;
      else if (hit) for (let x = qs.findIndex(y => y.id === r.source) + 1; x < i; x++) { shown[x] = false; delete seen[qs[x].id]; }
    }
    if (shown[i]) seen[q.id] = answers[q.id];
  });
  return shown;
}

(async () => {
  let form;
  try { form = await api("/public/" + slug); } catch (e) { return $("#app").append(e.message); }
  let update;
  const cards = form.questions.map(q => {
    const save = v => { answers[q.id] = v; update(); };
    let field;
    if (q.type === "radio" || q.type === "checkbox")
      field = el("div", {}, ...q.options.map(o => el("label", {className: "opt"},
        el("input", {type: q.type, name: q.id, value: o, onchange: e => save(q.type === "radio" ? o :
          [...field.querySelectorAll(":checked")].map(x => x.value))}), " " + o)));
    else if (q.type === "select") field = pick([["", "Choose…"], ...q.options.map(o => [o, o])], "", save);
    else field = el(q.type === "textarea" ? "textarea" : "input", {className: "wide", oninput: e => save(e.target.value)});
    if (q.type === "email" || q.type === "number") field.type = q.type;
    return el("div", {className: "card"}, el("p", {textContent: q.label + (q.required ? " *" : "")}), field);
  });
  update = () => visible(form.questions).forEach((s, i) => cards[i].hidden = !s);
  const send = btn("Submit", async () => {
    send.disabled = true;
    try {
      await api("/public/" + slug, "POST", {answers});
      $("#app").replaceChildren(el("h2", {textContent: "Thank you. Your response was recorded."}));
    } finally { send.disabled = false; }
  });
  $("#app").append(el("h1", {textContent: form.title}), ...cards, send);
  update();
})();
