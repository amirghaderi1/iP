import os, sqlite3, datetime
from flask import Flask, request, render_template, redirect, url_for, send_from_directory, flash
from pathlib import Path
from werkzeug.utils import secure_filename

app=Flask(__name__)
app.secret_key=os.environ.get("SECRET_KEY","change-this-before-deploy")
ROOT=Path(__file__).parent
UPLOADS=Path(os.environ.get("UPLOAD_FOLDER",ROOT/"uploads"))
UPLOADS.mkdir(parents=True,exist_ok=True)
DB=os.environ.get("DATABASE_PATH",str(ROOT/"events.db"))

def connect():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init():
    with connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS events(
        id INTEGER PRIMARY KEY,time TEXT,event TEXT,file TEXT,ip TEXT,browser TEXT)""")
def log(event,file=""):
    # Log connection IP, timestamp, browser/user-agent for transparent site analytics.
    ip=request.remote_addr or "unknown"
    browser=request.headers.get("User-Agent","unknown")[:220]
    with connect() as c:
        c.execute("INSERT INTO events(time,event,file,ip,browser) VALUES(?,?,?,?,?)",
        (datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),event,file,ip,browser))
@app.route("/")
def home():
    log("VISIT")
    with connect() as c: events=c.execute("SELECT * FROM events ORDER BY id DESC LIMIT 100").fetchall()
    return render_template("index.html",files=sorted(p.name for p in UPLOADS.iterdir() if p.is_file()),events=events)
@app.route("/upload",methods=["POST"])
def upload():
    f=request.files.get("file")
    if not f or not f.filename: flash("فایلی انتخاب نشده."); return redirect("/")
    name=secure_filename(f.filename)
    if not name: flash("نام فایل معتبر نیست."); return redirect("/")
    f.save(UPLOADS/name); log("UPLOAD",name); flash("فایل آپلود شد."); return redirect("/")
@app.route("/download/<name>")
def download(name):
    name=secure_filename(name); p=UPLOADS/name
    if not p.exists(): flash("فایل پیدا نشد."); return redirect("/")
    log("DOWNLOAD",name); return send_from_directory(UPLOADS,name,as_attachment=True)
@app.route("/delete/<name>",methods=["POST"])
def delete(name):
    name=secure_filename(name); p=UPLOADS/name
    if p.exists(): p.unlink(); log("DELETE",name); flash("فایل حذف شد.")
    return redirect("/")
@app.route("/clear",methods=["POST"])
def clear():
    with connect() as c: c.execute("DELETE FROM events")
    flash("لاگ‌ها پاک شدند."); return redirect("/")
init()
if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
