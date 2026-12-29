import csv
import io
import os
import secrets
import sqlite3
from contextlib import contextmanager

from flask import (
    Flask,
    Response,
    abort,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from detector import analyze
from scanner import scan

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    DATABASE=os.getenv("DATABASE", "scans.db"),
    MAX_CONTENT_LENGTH=16 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE") == "1",
)


@contextmanager
def db():
    if "db" not in g:
        conn = sqlite3.connect(app.config["DATABASE"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS scans ("
            "id INTEGER PRIMARY KEY, url TEXT, score INTEGER, verdict TEXT, "
            "created TEXT DEFAULT CURRENT_TIMESTAMP)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_scans_created ON scans(created DESC)"
        )
        conn.commit()
        g.db = conn
    yield g.db


@app.teardown_appcontext
def _close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def save(r):
    clean = r["url"].split("?")[0].split("#")[0]
    with db() as conn:
        conn.execute(
            "INSERT INTO scans (url, score, verdict) VALUES (?, ?, ?)",
            (clean, r["score"], r["verdict"]),
        )
        conn.commit()


def _require_csrf():
    token = session.get("csrf")
    if not token or request.form.get("csrf") != token:
        abort(400)


@app.after_request
def _security(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    resp.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; "
        "img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; "
        "script-src 'self'; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'",
    )
    return resp


@app.route("/", methods=["GET", "POST"])
def index():
    result = error = None
    url = request.form.get("url", "")
    if request.method == "POST":
        try:
            result = scan(url, live="live" in request.form)
            for r in result["links"]:
                save(r)
        except ValueError as e:
            error = str(e)
    return render_template("index.html", result=result, error=error, url=url)


@app.route("/history", methods=["GET", "POST"])
def history():
    if request.method == "POST":
        _require_csrf()
        with db() as conn:
            conn.execute("DELETE FROM scans")
            conn.commit()
        return redirect(url_for("history"))
    session.setdefault("csrf", secrets.token_hex(16))
    with db() as conn:
        stats = dict(
            conn.execute("SELECT verdict, COUNT(*) FROM scans GROUP BY verdict").fetchall()
        )
        scans = conn.execute(
            "SELECT * FROM scans ORDER BY id DESC LIMIT 50"
        ).fetchall()
    return render_template("history.html", stats=stats, scans=scans)


@app.post("/history/delete/<int:scan_id>")
def delete_scan(scan_id: int):
    _require_csrf()
    with db() as conn:
        cur = conn.execute("DELETE FROM scans WHERE id = ?", (scan_id,))
        conn.commit()
    if cur.rowcount == 0:
        abort(404)
    return redirect(url_for("history"))


@app.get("/export.csv")
def export():
    with db() as conn:
        rows = conn.execute("SELECT * FROM scans ORDER BY id DESC").fetchall()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["url", "score", "verdict", "checked_utc"])
    writer.writerows(tuple(r)[1:] for r in rows)
    return Response(
        out.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=scans.csv"},
    )


@app.post("/api/scan")
def api_scan():
    data = request.get_json(silent=True)
    url = data.get("url") if isinstance(data, dict) else None
    if not isinstance(url, str):
        return jsonify(error='Send JSON like {"url": "example.com"}.'), 400
    try:
        return jsonify(analyze(url))
    except ValueError as e:
        return jsonify(error=str(e)), 400


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")