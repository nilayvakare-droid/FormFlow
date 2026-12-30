# FormFlow
Rule-based form builder: Flask + SQLAlchemy + HTML/CSS/JavaScript.

## Run
    python -m venv venv
    source venv/bin/activate      # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    python app.py
Open http://127.0.0.1:5000, register, create a form, tick **Published**, save, then **Copy link**.

## Database
SQLite by default (`instance/formflow.db`). For PostgreSQL or MySQL set `DATABASE_URL` (MySQL needs its driver installed).
Tables: users, forms, questions, responses, answers.

Upgrading an existing install (back up first): `flask --app app migrate-old`

## Admin panel
    flask --app app create-admin admin@formflow.local
This prints a random password. Run it again to reset it. Then open http://127.0.0.1:5000/admin

## Rules
Each question can have one rule based on an earlier question: show, hide, or skip to it.
The browser applies rules live; the server checks them again on submit.

## Before real deployment
Set `SECRET_KEY`, use HTTPS and a WSGI server, and add rate limiting.
