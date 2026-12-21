import secrets
import sqlite3
import time
from pathlib import Path
from collections import defaultdict, deque

from flask import Flask, abort, flash, g, redirect, render_template, request, session, Response
from logic import EQUIPMENT, CATEGORIES, STATES, FIELDS, classify, validate, export


def create_app(path, password):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_hex(32), MAX_CONTENT_LENGTH=65536,
                      SESSION_COOKIE_SAMESITE="Strict", TRUSTED_HOSTS=["localhost", "127.0.0.1"])
    attempts = defaultdict(deque)
    conn = sqlite3.connect(path)
    conn.execute("""CREATE TABLE IF NOT EXISTS tickets(
        id INTEGER PRIMARY KEY, created TEXT DEFAULT (datetime('now','localtime')),
        name TEXT, email TEXT, phone TEXT, subject TEXT, body TEXT,
        category TEXT, status TEXT DEFAULT 'Новое')""")
    if "equipment" not in {r[1] for r in conn.execute("PRAGMA table_info(tickets)")}:
        conn.execute("ALTER TABLE tickets ADD COLUMN equipment TEXT NOT NULL DEFAULT ''")
        conn.commit()
    conn.close()
    app.jinja_env.globals["equipment_types"] = EQUIPMENT

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(path)
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close(error):
        if "db" in g:
            g.db.close()

    @app.before_request
    def check():
        session.setdefault("token", secrets.token_hex(24))
        if request.method == "POST" and request.form.get("token") != session["token"]:
            abort(400)
        if request.endpoint in ("desk", "change", "download") and not session.get("staff"):
            return redirect("/login")

    @app.after_request
    def headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; form-action 'self'"
        return response

    def limit(count):
        queue = attempts[request.endpoint, request.remote_addr]
        now = time.monotonic()
        while queue and now - queue[0] >= 60:
            queue.popleft()
        if len(queue) >= count:
            return False
        queue.append(now)
        return True

    @app.route("/", methods=["GET", "POST"])
    def form():
        data = {k: request.form.get(k, "").strip() for k in (*FIELDS, "equipment")}
        if request.method == "POST":
            error = validate(data)
            if error:
                return render_template("form.html", data=data, error=error), 422
            if not limit(3):
                return render_template("form.html", data=data, error="Слишком много обращений. Повторите через минуту."), 429
            category = classify(data["subject"] + " " + data["body"])
            with db() as con:
                key = con.execute("INSERT INTO tickets(name,email,phone,subject,body,equipment,category) VALUES(?,?,?,?,?,?,?)",
                                  (*data.values(), category)).lastrowid
            flash(f"Обращение № {key} сохранено. Категория — {category}.")
            return redirect("/")
        return render_template("form.html", data=data)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            if not limit(8):
                return render_template("login.html", error="Повторите через минуту."), 429
            if secrets.compare_digest(request.form.get("password", "").encode(), password.encode()):
                session.clear()
                session["staff"] = True
                return redirect("/desk")
            return render_template("login.html", error="Неверный пароль."), 403
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect("/")

    def selection():
        q = request.args.get("q", "").strip().casefold()
        for row in db().execute("SELECT * FROM tickets ORDER BY id DESC"):
            if all(not request.args.get(k) or request.args[k] == row[k] for k in ("category", "status", "equipment")):
                if q in " ".join(map(str, row)).casefold():
                    yield row

    @app.get("/desk")
    def desk():
        rows = list(selection())
        return render_template("desk.html", rows=rows, cats=CATEGORIES, states=STATES,
                               counts=[sum(r["status"] == s for r in rows) for s in STATES])

    @app.post("/change/<int:key>")
    def change(key):
        cat, state = request.form["category"], request.form["status"]
        if cat not in CATEGORIES or state not in STATES:
            abort(400)
        with db() as con:
            if not con.execute("UPDATE tickets SET category=?,status=? WHERE id=?", (cat, state, key)).rowcount:
                abort(404)
        flash(f"Изменения в обращении № {key} сохранены.")
        return redirect("/desk")

    @app.get("/export")
    def download():
        return Response(export(selection()), content_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": "attachment; filename=tickets.csv"})
    return app


def staff_password():
    local = Path(__file__).with_name(".env.staff")
    password = local.read_text(encoding="utf-8-sig").strip() if local.exists() else ""
    if not password:
        password = secrets.token_urlsafe(9)
        print("Пароль сотрудника на этот запуск:", password, flush=True)
    return password


if __name__ == "__main__":
    import os
    create_app(Path(__file__).with_name("tickets.sqlite"), staff_password()).run(
        host="127.0.0.1", port=int(os.getenv("KPK_PORT", "5050")))
