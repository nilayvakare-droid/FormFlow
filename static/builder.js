// q(id, type, label, options, required, rule)
const q = (id, type, label, options = [], required = true, rule = null) => ({id, type, label, options, required, rule});
const when = (source, value, action = "show", op = "equals") => ({action, source, op, value});
const YN = ["Yes", "No"];
const TEMPLATES = [
  ["🎟️ Event Registration", "Food and team details only when needed", [
    q("a", "text", "Full name"), q("b", "email", "Email"), q("c", "radio", "Participating as", ["Individual", "Team"]),
    q("d", "text", "Team name", [], true, when("c", "Team")), q("e", "radio", "Need food?", YN),
    q("f", "select", "Food preference", ["Veg", "Non-veg", "Jain"], true, when("e", "Yes"))]],
  ["⭐ Customer Feedback", "Asks what went wrong on low ratings", [
    q("a", "number", "Rate us from 1 to 10"), q("b", "textarea", "What went wrong?", [], true, when("a", "6", "show", "lt")),
    q("c", "textarea", "What did you like most?", [], false, when("a", "7", "show", "gt")), q("d", "radio", "Would you recommend us?", YN)]],
  ["💼 Job Application", "Freshers skip the experience questions", [
    q("a", "text", "Full name"), q("b", "email", "Email"), q("c", "radio", "Are you a fresher?", YN),
    q("d", "text", "Previous company"), q("e", "number", "Years of experience"),
    q("f", "checkbox", "Skills", ["Python", "JavaScript", "SQL", "Design"], true, when("c", "Yes", "skip"))]],
  ["🎓 Student Feedback", "Hostel questions only for hostellers", [
    q("a", "text", "Name"), q("b", "select", "Branch", ["CSE", "IT", "ECE", "ME", "Civil"]), q("c", "radio", "Do you live in the hostel?", YN),
    q("d", "radio", "Hostel food quality", ["Good", "Average", "Poor"], true, when("c", "Yes")),
    q("e", "textarea", "Suggestions", [], false)]]];

async function useTemplate([name, , questions]) {
  const f = await api("/forms", "POST", {});
  Object.assign(f, {title: name.slice(name.indexOf(" ") + 1), questions: structuredClone(questions)});
  await api("/forms/" + f.id, "PUT", f);
  edit(f);
}

const app = $("#app");
const show = (...n) => app.replaceChildren(el("h1", {textContent: "FormFlow"}), ...n.filter(Boolean));

function login() {
  const email = el("input", {type: "email", placeholder: "Email", className: "wide"});
  const password = el("input", {type: "password", placeholder: "Password (8+ characters)", className: "wide"});
  const go = async mode => { await api("/auth/" + mode, "POST", {email: email.value, password: password.value}); dashboard(); };
  show(el("div", {className: "card"}, email, password, btn("Log in", () => go("login")), btn("Register", () => go("register"), "alt")));
}

async function dashboard() {
  let forms;
  try { forms = await api("/forms"); } catch { return login(); }
  show(btn("+ New form", async () => edit(await api("/forms", "POST", {}))),
    btn("Log out", async () => { await api("/auth/logout", "POST"); login(); }, "alt"),
    el("h2", {textContent: "Start with a template"}),
    el("div", {className: "grid"}, ...TEMPLATES.map(t => el("div", {className: "card"},
      el("h3", {textContent: t[0]}), el("p", {textContent: t[1]}), btn("Use template", () => useTemplate(t))))),
    el("h2", {textContent: "My forms"}),
    ...forms.map(f => el("div", {className: "card"},
      el("h3", {textContent: f.title}),
      el("p", {textContent: `${f.published ? "Published" : "Draft"} · ${f.count} responses`}),
      btn("Edit", () => edit(f)), btn("Results", () => results(f), "alt"),
      f.published && btn("Copy link", () => prompt("Public link", `${location.origin}/f/${f.slug}`), "alt"),
      btn("Delete", async () => { if (confirm("Delete form and its responses?")) { await api("/forms/" + f.id, "DELETE"); dashboard(); } }, "alt"))));
}

function edit(f) {
  const qs = f.questions;
  const draw = () => show(
    btn("← Back", dashboard, "alt"),
    el("input", {value: f.title, className: "wide", oninput: e => f.title = e.target.value}),
    ...qs.map(card),
    btn("+ Question", () => { qs.push({id: "q" + Date.now().toString(36), type: "text", label: "", options: [], required: false, rule: null}); draw(); }, "alt"),
    el("label", {className: "opt"}, el("input", {type: "checkbox", checked: f.published, onchange: e => f.published = e.target.checked}), " Published"),
    btn("Save", async () => { await api("/forms/" + f.id, "PUT", f); dashboard(); }));

  function card(q, i) {
    const earlier = qs.slice(0, i), r = q.rule;
    if (r && !earlier.some(x => x.id === r.source)) q.rule = null;
    const move = d => { if (qs[i + d]) { [qs[i], qs[i + d]] = [qs[i + d], qs[i]]; draw(); } };
    const set = (k, redraw) => v => { q.rule[k] = v; if (redraw) draw(); };
    return el("div", {className: "card"},
      el("input", {value: q.label, placeholder: `Question ${i + 1}`, className: "wide", oninput: e => q.label = e.target.value, onchange: draw}),
      pick([["text", "Short text"], ["textarea", "Long text"], ["email", "Email"], ["number", "Number"], ["radio", "Single choice"], ["checkbox", "Multiple choice"], ["select", "Dropdown"]], q.type, v => { q.type = v; draw(); }),
      ["radio", "checkbox", "select"].includes(q.type) && el("textarea", {className: "wide", placeholder: "One option per line", value: q.options.join("\n"), oninput: e => q.options = e.target.value.split("\n")}),
      el("label", {className: "opt"}, el("input", {type: "checkbox", checked: q.required, onchange: e => q.required = e.target.checked}), " Required"),
      q.rule ? el("div", {},
        pick([["show", "Show this if"], ["hide", "Hide this if"], ["skip", "Skip to this if"]], q.rule.action, set("action")),
        pick(earlier.map((x, n) => [x.id, `Q${n + 1}: ${x.label}`]), q.rule.source, set("source", true)),
        pick([["equals", "equals"], ["not_equals", "is not"], ["contains", "contains"], ["gt", "is greater than"], ["lt", "is less than"]], q.rule.op, set("op")),
        el("input", {value: q.rule.value, placeholder: "Value", oninput: e => q.rule.value = e.target.value}),
        btn("Remove rule", () => { q.rule = null; draw(); }, "alt"))
      : i > 0 && btn("+ Rule", () => { q.rule = {action: "show", source: qs[i - 1].id, op: "equals", value: ""}; draw(); }, "alt"),
      el("div", {}, btn("↑", () => move(-1), "alt"), btn("↓", () => move(1), "alt"),
        btn("Delete", () => { qs.splice(i, 1); draw(); }, "alt")));
  }
  draw();
}

async function results(f) {
  const rows = await api(`/forms/${f.id}/responses`);
  const summary = f.questions.filter(q => q.options.length).map(q => el("div", {className: "card"},
    el("h3", {textContent: q.label}),
    ...q.options.map(o => {
      const n = rows.filter(r => [].concat(r.answers[q.id] ?? []).includes(o)).length;
      return el("div", {}, `${o}: ${n}`, el("div", {className: "bar", style: `width:${rows.length ? n / rows.length * 100 : 0}%`}));
    })));
  show(btn("← Back", dashboard, "alt"), el("a", {className: "btn", textContent: "Export CSV", href: `/api/forms/${f.id}/export.csv`}),
    el("h2", {textContent: `${f.title}: ${rows.length} responses`}), ...summary,
    ...rows.map(r => el("div", {className: "card"}, el("small", {textContent: r.created + " UTC"}),
      ...f.questions.filter(q => q.id in r.answers).map(q => el("p", {textContent: `${q.label}: ${[].concat(r.answers[q.id]).join(", ")}`})))));
}
dashboard();
