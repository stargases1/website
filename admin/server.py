"""Admin service for Star Industrial Gases (runs on Render as its own Web Service).

The /admin page on the website talks to this service. It:
  - checks the admin username and password and hands back a sign-in token (valid 8 hours),
  - reads and saves data/cylinders.json,
  - uploads license images to static/img/licenses/.
Saving commits the change to the GitHub repo; the website then rebuilds by itself.

Settings (Render > Environment):
  ADMIN_USERNAME, ADMIN_PASSWORD  the admin login
  SECRET_KEY                      random text used to sign sign-in tokens
  GITHUB_TOKEN                    fine-grained token with Contents read/write on the repo
  GITHUB_REPO                     e.g. stargases1/website     (default)
  GITHUB_BRANCH                   e.g. main                   (default)
  RESEND_API_KEY                  key from resend.com, used to email the login details ("Forgot password")
  RECOVERY_EMAIL                  where those details go (default: stargases2025@gmail.com)
  ALLOWED_ORIGINS                 comma-separated sites allowed to call this service
                                  (default: https://starindustrialgases.in, https://www.starindustrialgases.in)
Without GITHUB_TOKEN, or with ADMIN_STORAGE=local, it saves to the local folder instead (testing only).
"""

import base64
import hashlib
import hmac
import io
import json
import os
import sys
import time
from pathlib import Path

import requests
from flask import Flask, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from PIL import Image, UnidentifiedImageError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import cylinders  # noqa: E402

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB uploads

USERNAME = os.environ.get("ADMIN_USERNAME", "")
PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
SECRET_KEY = os.environ.get("SECRET_KEY", "")
ALLOWED_ORIGINS = {
    o.strip().rstrip("/")
    for o in os.environ.get(
        "ALLOWED_ORIGINS", "https://starindustrialgases.in,https://www.starindustrialgases.in"
    ).split(",")
    if o.strip()
}
TOKEN_HOURS = 8
RECOVERY_EMAIL = os.environ.get("RECOVERY_EMAIL", "stargases2025@gmail.com")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
RESEND_API_URL = os.environ.get("RESEND_API_URL", "https://api.resend.com/emails")
MAIL_FROM = os.environ.get("MAIL_FROM", "Star Industrial Gases <onboarding@resend.dev>")
RECOVERY_GAP = 10 * 60  # at most one reminder email every 10 minutes
_last_recovery = [0.0]
signer = URLSafeTimedSerializer(SECRET_KEY or "not-configured", salt="star-admin")

# ---------------------------------------------------------------- storage


class Conflict(Exception):
    """The file changed since it was loaded (someone else saved first)."""


class LocalStorage:
    """Saves into the project folder. Only for testing on a computer."""

    def __init__(self, root: Path):
        self.root = root

    def read(self, path):
        data = (self.root / path).read_bytes()
        return data, hashlib.sha1(data).hexdigest()

    def write(self, path, content: bytes, message, sha=None):
        target = self.root / path
        if sha is not None and target.exists() and hashlib.sha1(target.read_bytes()).hexdigest() != sha:
            raise Conflict()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return hashlib.sha1(content).hexdigest()

    def list(self, folder):
        d = self.root / folder
        return sorted(p.name for p in d.iterdir() if p.is_file()) if d.is_dir() else []


class GitHubStorage:
    """Reads and commits files through the GitHub contents API."""

    def __init__(self, repo, token, branch):
        self.base = f"https://api.github.com/repos/{repo}/contents/"
        self.branch = branch
        self.s = requests.Session()
        self.s.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })

    def _get(self, path):
        return self.s.get(self.base + path, params={"ref": self.branch}, timeout=20)

    def read(self, path):
        r = self._get(path)
        r.raise_for_status()
        body = r.json()
        return base64.b64decode(body["content"]), body["sha"]

    def write(self, path, content: bytes, message, sha=None):
        if sha is None:  # new or replaced file: find the current version, if any
            r = self._get(path)
            sha = r.json().get("sha") if r.status_code == 200 else None
        payload = {"message": message, "content": base64.b64encode(content).decode(), "branch": self.branch}
        if sha:
            payload["sha"] = sha
        r = self.s.put(self.base + path, json=payload, timeout=30)
        if r.status_code in (409, 422) and "sha" in r.text:
            raise Conflict()
        r.raise_for_status()
        return r.json()["content"]["sha"]

    def list(self, folder):
        r = self._get(folder)
        if r.status_code == 404:
            return []
        r.raise_for_status()
        return sorted(item["name"] for item in r.json() if item["type"] == "file")


if os.environ.get("ADMIN_STORAGE") != "local" and os.environ.get("GITHUB_TOKEN"):
    storage = GitHubStorage(
        os.environ.get("GITHUB_REPO", "stargases1/website"),
        os.environ["GITHUB_TOKEN"],
        os.environ.get("GITHUB_BRANCH", "main"),
    )
else:
    storage = LocalStorage(ROOT)


def license_files():
    return [n for n in storage.list(cylinders.LICENSE_DIR) if cylinders.FILE_RE.match(n)]


# ---------------------------------------------------------------- security


@app.after_request
def cors(resp):
    origin = (request.headers.get("Origin") or "").rstrip("/")
    if origin in ALLOWED_ORIGINS:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, OPTIONS"
        resp.headers["Access-Control-Max-Age"] = "600"
    resp.headers["Vary"] = "Origin"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.before_request
def preflight():
    if request.method == "OPTIONS":
        return ("", 204)


_failures = {}  # ip -> list of failed login times
MAX_FAILURES, WINDOW = 5, 15 * 60


def client_ip():
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() or request.remote_addr or "?"


def error(message, status):
    return jsonify({"error": message}), status


def require_login():
    """Return an error response if the request has no valid sign-in token, else None."""
    auth = request.headers.get("Authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else ""
    try:
        signer.loads(token, max_age=TOKEN_HOURS * 3600)
        return None
    except SignatureExpired:
        return error("Your sign-in has expired. Sign in again.", 401)
    except BadSignature:
        return error("Sign in to continue.", 401)


def configured():
    return bool(USERNAME and PASSWORD and SECRET_KEY)


# ---------------------------------------------------------------- routes


@app.get("/healthz")
def health():
    return {"status": "ok", "configured": configured()}


@app.post("/api/login")
def login():
    if not configured():
        return error("The admin login hasn't been set up on the server yet.", 503)
    ip, now = client_ip(), time.time()
    recent = [t for t in _failures.get(ip, []) if now - t < WINDOW]
    _failures[ip] = recent
    if len(recent) >= MAX_FAILURES:
        return error("Too many wrong attempts. Wait 15 minutes and try again.", 429)

    body = request.get_json(silent=True) or {}
    user_ok = hmac.compare_digest(str(body.get("username", "")).encode(), USERNAME.encode())
    pass_ok = hmac.compare_digest(str(body.get("password", "")).encode(), PASSWORD.encode())
    if not (user_ok and pass_ok):
        recent.append(now)
        time.sleep(1)
        return error("Wrong username or password.", 401)
    _failures.pop(ip, None)
    return {"token": signer.dumps({"user": USERNAME}), "hours": TOKEN_HOURS}


@app.post("/api/forgot")
def forgot():
    """Email the admin username and password to the fixed recovery address."""
    if not configured():
        return error("The admin login hasn't been set up on the server yet.", 503)
    if not RESEND_API_KEY:
        return error(f"Password reminders aren't set up yet. Contact {RECOVERY_EMAIL}.", 503)
    now = time.time()
    if now - _last_recovery[0] < RECOVERY_GAP:
        return error(f"A reminder was sent a few minutes ago. Check {RECOVERY_EMAIL} (and its spam folder), "
                     "or try again in 10 minutes.", 429)
    asked_at = time.strftime("%d %b %Y, %I:%M %p", time.gmtime(now + 5.5 * 3600)) + " IST"
    text = (
        "Here are the login details for the Star Industrial Gases admin page\n"
        "https://starindustrialgases.in/admin\n\n"
        f"Username: {USERNAME}\n"
        f"Password: {PASSWORD}\n\n"
        "Both are case-sensitive.\n\n"
        f"Someone asked for this reminder on the admin sign-in page on {asked_at}. "
        "If it wasn't you, change the password: Render > star-industrial-gases-admin > Environment > ADMIN_PASSWORD.\n"
    )
    r = requests.post(
        RESEND_API_URL,
        headers={"Authorization": f"Bearer {RESEND_API_KEY}", "Content-Type": "application/json"},
        json={"from": MAIL_FROM, "to": [RECOVERY_EMAIL],
              "subject": "Star Industrial Gases admin login details", "text": text},
        timeout=20,
    )
    if r.status_code >= 300:
        app.logger.error("Resend error %s: %s", r.status_code, r.text[:300])
        return error(f"Couldn't send the email right now. Try again later or contact {RECOVERY_EMAIL}.", 502)
    _last_recovery[0] = now
    return {"sent_to": RECOVERY_EMAIL}


@app.get("/api/cylinders")
def get_cylinders():
    if (resp := require_login()):
        return resp
    raw, sha = storage.read(cylinders.DATA_PATH)
    return {"data": json.loads(raw), "sha": sha, "license_files": license_files()}


@app.put("/api/cylinders")
def save_cylinders():
    if (resp := require_login()):
        return resp
    body = request.get_json(silent=True) or {}
    try:
        clean = cylinders.validate(body.get("data"), set(license_files()))
    except cylinders.DataError as e:
        return error(str(e), 400)
    try:
        sha = storage.write(cylinders.DATA_PATH, cylinders.dumps(clean).encode("utf-8"),
                            "Admin: update cylinder data", sha=body.get("sha"))
    except Conflict:
        return error("The data was changed somewhere else since you opened it. Reload the page and make your edit again.", 409)
    return {"data": clean, "sha": sha}


@app.post("/api/license")
def upload_license():
    if (resp := require_login()):
        return resp
    gas_id = request.form.get("gas_id", "")
    if not cylinders.ID_RE.match(gas_id):
        return error("Save the new gas first, then upload its license.", 400)
    file = request.files.get("file")
    if not file:
        return error("Choose an image to upload.", 400)
    try:
        img = Image.open(file.stream)
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return error("That file isn't an image we can read. Upload a JPG or PNG.", 400)
    img = img.convert("RGB")
    if img.width > 1600:
        img = img.resize((1600, round(img.height * 1600 / img.width)), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=82, optimize=True, progressive=True)
    name = f"{gas_id}.jpg"
    storage.write(f"{cylinders.LICENSE_DIR}/{name}", out.getvalue(), f"Admin: license image for {gas_id}")
    return {"file": name, "license_files": license_files()}


@app.errorhandler(413)
def too_big(_e):
    return error("That image is too large. Keep it under 10 MB.", 413)


@app.errorhandler(requests.RequestException)
def github_down(_e):
    return error("Couldn't reach GitHub to save. Try again in a minute.", 502)
