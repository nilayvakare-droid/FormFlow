import json, secrets
import click
from flask import Blueprint, abort, current_app, jsonify, request, session
from sqlalchemy import MetaData, Table, inspect, select
from werkzeug.security import generate_password_hash
from models import db, User, Form, Response

bp = Blueprint("admin", __name__, cli_group=None)

def current_user():
    u = db.session.get(User, session.get("uid") or 0)
    if not u or not u.active or session.get("pw") != u.password[-16:]:
        abort(401, "Please log in")
    return u

@bp.before_request
def guard():
    if request.path.startswith("/api/admin") and not current_user().is_admin:
        abort(403, "Admins only")

@bp.get("/admin")
def page():
    return current_app.send_static_file("admin.html")

@bp.get("/api/admin/overview")
def overview():
    return jsonify(
        totals=dict(users=User.query.count(), forms=Form.query.count(), responses=Response.query.count()),
        users=[dict(id=u.id, email=u.email, admin=u.is_admin, active=u.active, forms=len(u.forms))
               for u in User.query.order_by(User.id)],
        forms=[dict(id=f.id, title=f.title, owner=f.user.email, slug=f.slug, published=f.published,
                    count=len(f.responses)) for f in Form.query.order_by(Form.id.desc())])

@bp.post("/api/admin/<kind>/<int:item>/<action>")
def act(kind, item, action):
    model = {"users": User, "forms": Form}.get(kind) or abort(404)
    x = db.session.get(model, item) or abort(404)
    if kind == "users" and x.is_admin: abort(400, "Admin accounts are managed from the command line")
    out = {"ok": True}
    if action == "delete": db.session.delete(x)
    elif kind == "users" and action == "toggle": x.active = not x.active
    elif kind == "users" and action == "reset":
        out["password"] = secrets.token_urlsafe(12)
        x.password = generate_password_hash(out["password"])
    elif kind == "forms" and action == "toggle": x.published = not x.published
    else: abort(404)
    db.session.commit()
    return jsonify(out)

@bp.cli.command("create-admin")
@click.argument("email")
def create_admin(email):
    """Create an admin (or reset one) and print a new password."""
    email, pw = email.strip().lower(), secrets.token_urlsafe(12)
    u = User.query.filter_by(email=email).first() or User(email=email)
    u.password, u.is_admin, u.active = generate_password_hash(pw), True, True
    db.session.add(u)
    db.session.commit()
    click.echo(f"Email:    {email}\nPassword: {pw}")

@bp.cli.command("migrate-old")
def migrate_old():
    """Copy data from the old user/form/response tables. Old tables are not changed."""
    if not inspect(db.engine).has_table("user"):
        return click.echo("No old tables found.")
    meta = MetaData()
    def read(name):
        t = Table(name, meta, autoload_with=db.engine)
        return db.session.execute(select(t).order_by(t.c.id)).mappings().all()
    load = lambda v: json.loads(v) if isinstance(v, str) else v
    users, forms, n = {}, {}, 0
    for r in read("user"):
        u = User.query.filter_by(email=r["email"]).first() or User(email=r["email"], password=r["password"])
        db.session.add(u); db.session.flush()
        users[r["id"]] = u.id
    for r in read("form"):
        if Form.query.filter_by(slug=r["slug"]).first(): continue
        f = Form(owner=users[r["owner"]], slug=r["slug"], title=r["title"], published=r["published"])
        f.questions = load(r["questions"]) or []
        db.session.add(f); db.session.flush()
        forms[r["id"]] = f.id
    for r in read("response"):
        if r["form_id"] in forms:
            db.session.add(Response(form_id=forms[r["form_id"]], created=r["created"], answers=load(r["answers"])))
            n += 1
    db.session.commit()
    click.echo(f"Copied {len(users)} users, {len(forms)} forms, {n} responses.")
