import csv, io, math, os, re, secrets
from datetime import datetime, timezone
from flask import Flask, Response as Reply, abort, jsonify, request, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///formflow.db"),
    SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=256 * 1024)
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(200), unique=True, nullable=False)
    password = db.Column(db.String(300), nullable=False)

class Form(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    owner = db.Column(db.ForeignKey("user.id"), nullable=False)
    slug = db.Column(db.String(20), unique=True, default=lambda: secrets.token_urlsafe(8))
    title = db.Column(db.String(200), default="Untitled form")
    published = db.Column(db.Boolean, default=False)
    questions = db.Column(db.JSON, default=list)
    responses = db.relationship("Response", cascade="all, delete-orphan")

class Response(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    form_id = db.Column(db.ForeignKey("form.id"), nullable=False)
    created = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    answers = db.Column(db.JSON, nullable=False)

def body():
    data = request.get_json()
    if not isinstance(data, dict): abort(400, "Invalid request")
    return data

def uid():
    return session.get("uid") or abort(401, "Please log in")

def own(fid):
    return Form.query.filter_by(id=fid, owner=uid()).first_or_404()

def as_dict(f):
    return dict(id=f.id, slug=f.slug, title=f.title, published=f.published,
                questions=f.questions, count=len(f.responses))

@app.errorhandler(400)
@app.errorhandler(401)
@app.errorhandler(404)
def error(e):
    return jsonify(error=e.description), e.code

# ---------- rule engine ----------
def matches(rule, answer):
    if answer in (None, "", []): return False
    items = answer if isinstance(answer, list) else [answer]
    items = [str(a).strip().lower() for a in items]
    want, op = str(rule["value"]).strip().lower(), rule["op"]
    if op == "equals": return want in items
    if op == "not_equals": return want not in items
    if op == "contains": return any(want in a for a in items)
    try:
        a, b = float(items[0]), float(want)
    except ValueError:
        return False
    return a > b if op == "gt" else a < b

def visible(questions, answers):
    shown, seen = {q["id"]: True for q in questions}, {}
    ids = [q["id"] for q in questions]
    for i, q in enumerate(questions):
        r = q.get("rule")
        if r:
            hit = matches(r, seen.get(r["source"]))
            if r["action"] == "show": shown[q["id"]] &= hit
            elif r["action"] == "hide": shown[q["id"]] &= not hit
            elif hit:  # skip: jump from the source question to this one
                for x in ids[ids.index(r["source"]) + 1:i]:
                    shown[x] = False
                    seen.pop(x, None)
        if shown[q["id"]]: seen[q["id"]] = answers.get(q["id"])
    return [q for q in questions if shown[q["id"]]]

def clean_questions(raw):
    out, ids = [], set()
    try:
        for q in raw[:100]:
            kind, qid = q["type"], str(q["id"])
            label = str(q["label"]).strip()
            opts = [str(o).strip() for o in q.get("options", []) if str(o).strip()]
            assert kind in ("text", "textarea", "email", "number", "radio", "checkbox", "select")
            assert label and qid not in ids
            assert opts or kind not in ("radio", "checkbox", "select")
            r = q.get("rule")
            if r:
                assert r["source"] in ids and r["action"] in ("show", "hide", "skip")
                assert r["op"] in ("equals", "not_equals", "contains", "gt", "lt")
                r = {k: str(r[k]) for k in ("action", "source", "op", "value")}
            ids.add(qid)
            out.append(dict(id=qid, type=kind, label=label, options=opts,
                            required=bool(q.get("required")), rule=r or None))
    except (AssertionError, KeyError, TypeError, AttributeError):
        abort(400, "Each question needs a label, choice questions need options, "
                   "and rules must point to an earlier question")
    return out

# ---------- auth ----------
@app.post("/api/auth/<mode>")
def auth(mode):
    if mode == "logout":
        session.clear()
        return jsonify(ok=True)
    d = body()
    email, pw = str(d.get("email", "")).strip().lower(), str(d.get("password", ""))
    user = User.query.filter_by(email=email).first()
    if mode == "register":
        if "@" not in email or len(pw) < 8: abort(400, "Use a valid email and 8+ character password")
        if user: abort(400, "Email already registered")
        user = User(email=email, password=generate_password_hash(pw))
        db.session.add(user)
        db.session.commit()
    elif not user or not check_password_hash(user.password, pw):
        abort(401, "Wrong email or password")
    session["uid"] = user.id
    return jsonify(ok=True)

# ---------- creator API ----------
@app.route("/api/forms", methods=["GET", "POST"])
def forms():
    me = uid()
    if request.method == "POST":
        body()
        f = Form(owner=me)
        db.session.add(f)
        db.session.commit()
        return jsonify(as_dict(f))
    return jsonify([as_dict(f) for f in Form.query.filter_by(owner=me).order_by(Form.id.desc())])

@app.route("/api/forms/<int:fid>", methods=["PUT", "DELETE"])
def form(fid):
    f = own(fid)
    if request.method == "DELETE":
        db.session.delete(f)
    else:
        d = body()
        f.title = str(d.get("title", "")).strip()[:200] or "Untitled form"
        f.questions = clean_questions(d.get("questions", []))
        f.published = bool(d.get("published"))
    db.session.commit()
    return jsonify(ok=True)

@app.get("/api/forms/<int:fid>/responses")
def responses(fid):
    return jsonify([dict(created=r.created.isoformat(), answers=r.answers) for r in own(fid).responses])

@app.get("/api/forms/<int:fid>/export.csv")
def export(fid):
    f, buf = own(fid), io.StringIO()
    def safe(v):  # stop spreadsheet formula injection
        s = "; ".join(v) if isinstance(v, list) else str(v)
        return "'" + s if s.startswith(("=", "+", "-", "@", "\t", "\r")) else s
    w = csv.writer(buf)
    w.writerow(["Submitted (UTC)"] + [safe(q["label"]) for q in f.questions])
    for r in f.responses:
        w.writerow([r.created.isoformat()] + [safe(r.answers.get(q["id"], "")) for q in f.questions])
    return Reply("\ufeff" + buf.getvalue(), mimetype="text/csv",
                 headers={"Content-Disposition": f"attachment; filename=form-{fid}.csv"})

# ---------- public API ----------
@app.route("/api/public/<slug>", methods=["GET", "POST"])
def public(slug):
    f = Form.query.filter_by(slug=slug, published=True).first_or_404("Form not available")
    if request.method == "GET":
        return jsonify(title=f.title, questions=f.questions)
    raw = body().get("answers")
    if not isinstance(raw, dict): abort(400, "Invalid answers")
    clean = {}
    for q in visible(f.questions, raw):
        v, kind, name = raw.get(q["id"]), q["type"], q["label"]
        if kind == "checkbox":
            v = v or []
            if not isinstance(v, list) or any(x not in q["options"] for x in v):
                abort(400, f"Invalid choice: {name}")
        else:
            v = str(v if v is not None else "").strip()[:5000]
        if not v:
            if q["required"]: abort(400, f"Required: {name}")
            continue
        if kind in ("radio", "select") and v not in q["options"]: abort(400, f"Invalid choice: {name}")
        if kind == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v): abort(400, f"Invalid email: {name}")
        if kind == "number":
            try: assert math.isfinite(float(v))
            except (ValueError, AssertionError): abort(400, f"Invalid number: {name}")
        clean[q["id"]] = v
    db.session.add(Response(form_id=f.id, answers=clean))
    db.session.commit()
    return jsonify(ok=True)

@app.get("/")
def home():
    return app.send_static_file("index.html")

@app.get("/f/<slug>")
def fill(slug):
    return app.send_static_file("form.html")

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
