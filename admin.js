const show = (...n) => $("#app").replaceChildren(el("h1", {textContent: "FormFlow Admin"}), ...n);
const card = (title, info, ...buttons) => el("div", {className: "card"},
  el("h3", {textContent: title}), el("p", {textContent: info}), ...buttons);
const logout = async () => { await api("/auth/logout", "POST"); login(); };

function login(message = "") {
  const email = el("input", {type: "email", placeholder: "Admin email", className: "wide"});
  const password = el("input", {type: "password", placeholder: "Password", className: "wide"});
  show(el("div", {className: "card"}, el("p", {textContent: message}), email, password,
    btn("Log in", async () => { await api("/auth/login", "POST", {email: email.value, password: password.value}); load(); })));
}

const act = (label, path, ask) => btn(label, async () => {
  if (ask && !confirm(ask)) return;
  const r = await api("/admin/" + path, "POST", {});
  if (r.password) prompt("New password (shown once)", r.password);
  load();
}, "alt");

async function load() {
  let d;
  try { d = await api("/admin/overview"); }
  catch (e) { return login(e.message === "Admins only" ? "That account is not an admin." : ""); }
  const t = d.totals;
  show(btn("Log out", logout, "alt"),
    card("Overview", `${t.users} users · ${t.forms} forms · ${t.responses} responses`),
    el("h2", {textContent: "Users"}),
    ...d.users.map(u => card(u.email, `${u.admin ? "Admin" : u.active ? "Active" : "Disabled"} · ${u.forms} forms`,
      ...(u.admin ? [] : [act(u.active ? "Disable" : "Enable", `users/${u.id}/toggle`),
        act("Reset password", `users/${u.id}/reset`, "Reset this password?"),
        act("Delete", `users/${u.id}/delete`, "Delete this user, their forms and responses?")]))),
    el("h2", {textContent: "Forms"}),
    ...d.forms.map(f => card(f.title, `${f.owner} · ${f.published ? "Published" : "Draft"} · ${f.count} responses`,
      act(f.published ? "Unpublish" : "Publish", `forms/${f.id}/toggle`),
      act("Delete", `forms/${f.id}/delete`, "Delete this form and its responses?"))));
}
load();
