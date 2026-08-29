from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from pathlib import Path
import importlib, sys, sqlite3, secrets, os, time

BASE = Path(__file__).resolve().parent
REPO = BASE / "DECRYPTION_SCRIPTS"

EXTENSION_MAP = {
    ".hc": "HTTPCUSTOM", ".ehi": "HTTPINJECTOR",
    ".ssc": "SSCCUSTOM", ".npv": "NPVTUNNEL", ".npvt": "NPVTUNNEL"
}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
app.secret_key = os.environ.get("DECRYPT_WEB_SECRET", secrets.token_hex(32))
DB = BASE / "decryptions.db"
ADMIN_PASSWORD = os.environ.get("DECRYPT_ADMIN_PASSWORD", "220905")
RETENTION_DAYS = int(os.environ.get("DECRYPT_RETENTION_DAYS", "30"))

# Cache only image assets in browsers; leave decrypt results, uploads,
# CSS, JS, and API responses uncached.
IMAGE_CACHE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".avif"
}

@app.after_request
def cache_images_only(response):
    path = request.path.lower()
    if path.startswith("/static/") and any(path.endswith(ext) for ext in IMAGE_CACHE_EXTENSIONS):
        response.headers["Cache-Control"] = "public, max-age=2592000, immutable"
    return response

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS decryptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_token TEXT NOT NULL,
            filename TEXT NOT NULL,
            format TEXT,
            status TEXT NOT NULL,
            result TEXT,
            error TEXT,
            size INTEGER NOT NULL,
            duration_ms INTEGER NOT NULL,
            created_at INTEGER NOT NULL
        )
    """)
    conn.commit()
    return conn

def cleanup_old():
    cutoff = int(time.time()) - RETENTION_DAYS * 86400
    conn = db()
    conn.execute("DELETE FROM decryptions WHERE created_at < ?", (cutoff,))
    conn.commit()
    conn.close()

def owner_token():
    if "owner_token" not in session:
        session["owner_token"] = secrets.token_urlsafe(24)
    return session["owner_token"]

def detect_module(filename, data):
    ext = Path(filename).suffix.lower()
    if ext in EXTENSION_MAP:
        return EXTENSION_MAP[ext], ext.upper()
    head = data[:4096].decode("utf-8", errors="ignore").strip()
    if head.startswith(("NPVT1", "NPVTSUB1")): return "NPVTUNNEL", "NPV"
    if head.startswith("ssc://"): return "SSCCUSTOM", "SSC"
    if head.lower().startswith("darktunnel://"): return "DARKTUNNEL", "DARK"
    # Dark Tunnel files may be saved without their scheme/extension.
    # Give the dedicated decryptor a chance when the filename identifies the format.
    if ext in {".darktunnel", ".dt"}: return "DARKTUNNEL", "DARK"
    return None, None

def record_decryption(filename, fmt, status, result=None, error=None, size=0, duration_ms=0):
    conn = db()
    conn.execute(
        """INSERT INTO decryptions
           (owner_token, filename, format, status, result, error, size, duration_ms, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (owner_token(), filename[:255], fmt, status, result, error, int(size), int(duration_ms), int(time.time()))
    )
    conn.commit()
    conn.close()

def run_decryptor(filename, data):
    module_name, fmt = detect_module(filename, data)
    if not module_name: return None, None, "Unsupported or unknown config format."
    if not REPO.exists(): return None, fmt, "DECRYPTION_SCRIPTS directory is missing."
    if str(REPO) not in sys.path: sys.path.insert(0, str(REPO))
    try:
        module = importlib.import_module(module_name)
        result = module.run(data)
        if not result: return None, fmt, f"{module_name}.run() returned no result."
        return result, fmt, None
    except Exception as exc:
        return None, fmt, f"{type(exc).__name__}: {exc}"

@app.get("/")
def index():
    cleanup_old()
    owner_token()
    return render_template("index.html")

@app.get("/api/stats")
def own_stats():
    conn = db()
    token = owner_token()
    total = conn.execute("SELECT COUNT(*) FROM decryptions WHERE owner_token=?", (token,)).fetchone()[0]
    success = conn.execute("SELECT COUNT(*) FROM decryptions WHERE owner_token=? AND status='SUCCESS'", (token,)).fetchone()[0]
    failed = total - success
    conn.close()
    return jsonify(total=total, success=success, failed=failed)

@app.get("/api/result/<int:item_id>")
def own_result(item_id):
    conn = db()
    row = conn.execute(
        "SELECT id, filename, format, status, result, error, size, duration_ms, created_at "
        "FROM decryptions WHERE id=? AND owner_token=?",
        (item_id, owner_token())
    ).fetchone()
    conn.close()
    if not row:
        return jsonify(ok=False, error="Not found."), 404
    return jsonify(ok=True, item=dict(row))

@app.get("/admin")
def admin():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    return render_template("admin.html")

@app.get("/admin/login")
def admin_login():
    return render_template("admin_login.html")

@app.post("/admin/login")
def admin_login_post():
    if request.form.get("password") == ADMIN_PASSWORD:
        session["admin"] = True
        return redirect(url_for("admin"))
    return render_template("admin_login.html", error="Invalid credentials."), 401

@app.post("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin_login"))

@app.get("/api/admin/stats")
def admin_stats():
    if not session.get("admin"):
        return jsonify(ok=False, error="Unauthorized."), 401
    conn = db()
    total = conn.execute("SELECT COUNT(*) FROM decryptions").fetchone()[0]
    success = conn.execute("SELECT COUNT(*) FROM decryptions WHERE status='SUCCESS'").fetchone()[0]
    failed = total - success
    rows = conn.execute(
        "SELECT id, owner_token, filename, format, status, size, duration_ms, error, created_at "
        "FROM decryptions ORDER BY id DESC LIMIT 100"
    ).fetchall()
    conn.close()
    items = []
    for row in rows:
        item = dict(row)
        token = item.pop("owner_token", "")
        item["user"] = token[:8] if token else "unknown"
        items.append(item)
    return jsonify(ok=True, total=total, success=success, failed=failed, items=items)

@app.get("/api/admin/result/<int:item_id>")
def admin_result(item_id):
    if not session.get("admin"):
        return jsonify(ok=False, error="Unauthorized."), 401
    conn = db()
    row = conn.execute("SELECT * FROM decryptions WHERE id=?", (item_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify(ok=False, error="Not found."), 404
    return jsonify(ok=True, item=dict(row))

@app.delete("/api/admin/result/<int:item_id>")
def admin_delete(item_id):
    if not session.get("admin"):
        return jsonify(ok=False, error="Unauthorized."), 401
    conn = db()
    conn.execute("DELETE FROM decryptions WHERE id=?", (item_id,))
    conn.commit()
    conn.close()
    return jsonify(ok=True)

@app.delete("/api/admin/all")
def admin_delete_all():
    if not session.get("admin"):
        return jsonify(ok=False, error="Unauthorized."), 401
    conn = db()
    conn.execute("DELETE FROM decryptions")
    conn.commit()
    conn.close()
    return jsonify(ok=True)

@app.post("/api/decrypt")
def decrypt():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify(ok=False, error="No file selected."), 400

    filename = Path(uploaded.filename).name[:255]
    data = uploaded.read()
    if not data:
        return jsonify(ok=False, error="The uploaded file is empty."), 400

    started = time.perf_counter()
    result, fmt, error = run_decryptor(filename, data)
    duration_ms = round((time.perf_counter() - started) * 1000)

    record_decryption(
        filename, fmt, "FAILED" if error else "SUCCESS",
        result=result if not error else None,
        error=error,
        size=len(data),
        duration_ms=duration_ms,
    )

    if error:
        return jsonify(ok=False, filename=filename, format=fmt, error=error), 422
    return jsonify(ok=True, filename=filename, format=fmt, result=result, duration_ms=duration_ms)

@app.errorhandler(413)
def too_large(_):
    return jsonify(ok=False, error="File exceeds the 20 MB limit."), 413

if __name__ == "__main__":
    # 0.0.0.0 makes the app reachable from another device on the same LAN.
    app.run(host="0.0.0.0", port=8080, debug=False)
