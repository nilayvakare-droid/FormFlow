from datetime import datetime, timezone
import secrets
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
now = lambda: datetime.now(timezone.utc)

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(200), unique=True, nullable=False)
    password = db.Column(db.String(300), nullable=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created = db.Column(db.DateTime, default=now)
    forms = db.relationship("Form", backref="user", cascade="all, delete-orphan")

class Question(db.Model):
    __tablename__ = "questions"
    __table_args__ = (db.UniqueConstraint("form_id", "qid"),)
    id = db.Column(db.Integer, primary_key=True)
    form_id = db.Column(db.ForeignKey("forms.id"), nullable=False, index=True)
    qid = db.Column(db.String(64), nullable=False)
    position = db.Column(db.Integer, nullable=False)
    type = db.Column(db.String(20), nullable=False)
    label = db.Column(db.Text, nullable=False)
    options = db.Column(db.JSON, default=list)
    required = db.Column(db.Boolean, default=False)
    rule = db.Column(db.JSON)

class Form(db.Model):
    __tablename__ = "forms"
    id = db.Column(db.Integer, primary_key=True)
    owner = db.Column(db.ForeignKey("users.id"), nullable=False, index=True)
    slug = db.Column(db.String(20), unique=True, default=lambda: secrets.token_urlsafe(8))
    title = db.Column(db.String(200), default="Untitled form")
    published = db.Column(db.Boolean, default=False)
    created = db.Column(db.DateTime, default=now)
    rows = db.relationship("Question", order_by=Question.position, cascade="all, delete-orphan")
    responses = db.relationship("Response", order_by="Response.id", cascade="all, delete-orphan")

    @property
    def questions(self):
        return [dict(id=q.qid, type=q.type, label=q.label, options=q.options or [],
                     required=q.required, rule=q.rule) for q in self.rows]

    @questions.setter
    def questions(self, data):
        old = {q.qid: q for q in self.rows}  # update in place so qids never collide
        rows = []
        for i, d in enumerate(data):
            q = old.get(d["id"]) or Question(qid=d["id"])
            q.position, q.type, q.label = i, d["type"], d["label"]
            q.options, q.required, q.rule = d.get("options", []), d.get("required", False), d.get("rule")
            rows.append(q)
        self.rows = rows

class Answer(db.Model):
    __tablename__ = "answers"
    id = db.Column(db.Integer, primary_key=True)
    response_id = db.Column(db.ForeignKey("responses.id"), nullable=False, index=True)
    qid = db.Column(db.String(64), nullable=False)  # no FK: answers outlive deleted questions
    value = db.Column(db.JSON, nullable=False)

class Response(db.Model):
    __tablename__ = "responses"
    id = db.Column(db.Integer, primary_key=True)
    form_id = db.Column(db.ForeignKey("forms.id"), nullable=False, index=True)
    created = db.Column(db.DateTime, default=now)
    rows = db.relationship("Answer", cascade="all, delete-orphan")

    @property
    def answers(self):
        return {a.qid: a.value for a in self.rows}

    @answers.setter
    def answers(self, data):
        self.rows = [Answer(qid=k, value=v) for k, v in data.items()]
