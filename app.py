
import os
import sqlite3
import datetime
import secrets

from flask import (
    Flask, request, render_template, redirect,
    url_for, send_from_directory, flash
)
from pathlib import Path
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-before-deploy")

ROOT = Path(__file__).parent
UPLOADS = Path(os.environ.get("UPLOAD_FOLDER", ROOT / "uploads"))
UPLOADS.mkdir(parents=True, exist_ok=True)
DB = os.environ.get("DATABASE_PATH", str(ROOT / "events.db"))


def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init():
    with connect() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS events(
            id INTEGER PRIMARY KEY,
            time TEXT,
            event TEXT,
            file TEXT,
            ip TEXT,
            browser TEXT
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS shares(
            token TEXT PRIMARY KEY,
            filename TEXT
        )
        """)


def log(event, file=""):
    ip = request.remote_addr or "unknown"
    browser = request.headers.get("User-Agent", "unknown")[:220]

    with connect() as c:
        c.execute(
            "INSERT INTO events(time,event,file,ip,browser) VALUES(?,?,?,?,?)",
            (
                datetime.datetime.now(datetime.timezone.utc).strftime(
                    "%Y-%m-%d %H:%M:%S UTC"
                ),
                event,
                file,
                ip,
                browser
            )
        )


@app.route("/")
def home():
    log("VISIT")

    with connect() as c:
        events = c.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT 100"
        ).fetchall()

    files = sorted(
        p.name for p in UPLOADS.iterdir() if p.is_file()
    )

    return render_template(
        "index.html",
        files=files,
        events=events
    )


@app.route("/upload", methods=["POST"])
def upload():
    f = request.files.get("file")

    if not f or not f.filename:
        flash("فایلی انتخاب نشده.")
        return redirect("/")

    name = secure_filename(f.filename)

    if not name:
        flash("نام فایل معتبر نیست.")
        return redirect("/")

    f.save(UPLOADS / name)
    log("UPLOAD", name)

    token = secrets.token_urlsafe(16)

    with connect() as c:
        c.execute(
            "INSERT INTO shares(token,filename) VALUES(?,?)",
            (token, name)
        )

    share_link = url_for(
        "share_file",
        token=token,
        _external=True
    )

    flash("لینک اشتراک فایل: " + share_link)

    return redirect("/")


@app.route("/share/<token>")
def share_file(token):
    with connect() as c:
        item = c.execute(
            "SELECT filename FROM shares WHERE token=?",
            (token,)
        ).fetchone()

    if not item:
        return "لینک معتبر نیست یا حذف شده.", 404

    name = item["filename"]

    if not (UPLOADS / name).exists():
        return "فایل پیدا نشد.", 404

    log("SHARE_VIEW", name)

    return f"""
    <!DOCTYPE html>
    <html lang="fa" dir="rtl">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Easy Download | File Share</title>
    </head>

    <body style="
        margin:0;
        min-height:100vh;
        display:flex;
        align-items:center;
        justify-content:center;
        background:#05080f;
        color:#e0f7ef;
        font-family:Tahoma,sans-serif;
    ">

        <div style="
            background:#0b1220;
            border:1px solid #00ff9c55;
            border-radius:18px;
            padding:35px;
            width:85%;
            max-width:420px;
            text-align:center;
            box-shadow:0 0 30px #00ff9c15;
        ">

            <h2 style="
                color:#00ff9c;
                text-shadow:0 0 12px #00ff9c55;
            ">⚡ EASY DOWNLOAD</h2>

            <p style="color:#8299a8">
                SECURE FILE SHARING
            </p>

            <hr style="border-color:#1b2938">

            <p>نام فایل:</p>

            <p style="overflow-wrap:anywhere">
                {name}
            </p>

            <a href="/share/{token}/download" style="
                display:block;
                background:linear-gradient(90deg,#00ff9c,#00d9ff);
                color:#04110d;
                padding:14px;
                border-radius:10px;
                text-decoration:none;
                font-weight:bold;
                margin-top:25px;
            ">⬇ دانلود فایل</a>

            <p style="
                color:#526878;
                font-size:11px;
                margin-top:25px;
            ">EASY DOWNLOAD // SECURE SHARING</p>

        </div>

    </body>
    </html>
    """


@app.route("/share/<token>/download")
def share_download(token):
    with connect() as c:
        item = c.execute(
            "SELECT filename FROM shares WHERE token=?",
            (token,)
        ).fetchone()

    if not item:
        return "لینک معتبر نیست.", 404

    name = item["filename"]

    if not (UPLOADS / name).exists():
        return "فایل پیدا نشد.", 404

    log("SHARE_DOWNLOAD", name)

    return send_from_directory(
        UPLOADS,
        name,
        as_attachment=True
    )


@app.route("/download/<name>")
def download(name):
    name = secure_filename(name)
    p = UPLOADS / name

    if not p.exists():
        flash("فایل پیدا نشد.")
        return redirect("/")

    log("DOWNLOAD", name)

    return send_from_directory(
        UPLOADS,
        name,
        as_attachment=True
    )


@app.route("/delete/<name>", methods=["POST"])
def delete(name):
    name = secure_filename(name)
    p = UPLOADS / name

    if p.exists():
        p.unlink()

        with connect() as c:
            c.execute(
                "DELETE FROM shares WHERE filename=?",
                (name,)
            )

        log("DELETE", name)
        flash("فایل حذف شد.")

    return redirect("/")


@app.route("/clear", methods=["POST"])
def clear():
    with connect() as c:
        c.execute("DELETE FROM events")

    flash("لاگ‌ها پاک شدند.")
    return redirect("/")


init()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
    )

