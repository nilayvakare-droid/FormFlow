<<<<<<< HEAD
# FormFlow
Rule-based form builder: Flask + SQLAlchemy + HTML/CSS/JavaScript.

## Run
    python -m venv venv
    source venv/bin/activate      # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    python app.py
Open http://127.0.0.1:5000, register, create a form, tick **Published**, save, then **Copy link**.

## Database
SQLite by default (`instance/formflow.db`). For MySQL or PostgreSQL set `DATABASE_URL` and install its driver.
Tables: user, form (questions and rules as JSON), response.

## Rules
Each question can have one rule based on an earlier question: show, hide, or skip to it.
The browser applies rules live; the server checks them again on submit.

## Before real deployment
Set `SECRET_KEY`, use HTTPS and a WSGI server, and add rate limiting.
=======
# FormFlow
>>>>>>> 60833a0ff377a520227f21d4acb21fb6a376d820
