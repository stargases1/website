"""Star Industrial Gases website.

The page is a Flask/Jinja template filled from content.py.
- `python app.py`   -> preview locally at http://localhost:5000
- `python build.py` -> render it to plain HTML in build/ (what Render publishes)
"""

import hashlib
import json
import os
from datetime import date
from pathlib import Path
from urllib.parse import quote

from flask import Flask, Response, redirect, render_template, url_for
from markupsafe import Markup, escape

import content
import cylinders

app = Flask(__name__)
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 60 * 60 * 24 * 7  # cache static files for a week


def whatsapp_link(message: str) -> str:
    return f"https://wa.me/{content.BUSINESS['whatsapp']}?text={quote(message)}"


ROOT = Path(__file__).parent
STATIC_DIR = ROOT / "static"


def asset(filename: str) -> str:
    """URL for a file in static/, with a version tag so browsers fetch the new copy after a change."""
    path = STATIC_DIR / filename
    if not path.is_file():
        return url_for("static", filename=filename)
    version = hashlib.md5(path.read_bytes()).hexdigest()[:8]
    return url_for("static", filename=filename, v=version)


def client_logo(slug: str):
    """URL of a client's logo in static/img/clients/, or None if it hasn't been added yet."""
    for ext in ("svg", "png", "webp", "jpg", "jpeg"):
        filename = f"img/clients/{slug}.{ext}"
        if (STATIC_DIR / filename).is_file():
            return asset(filename)
    return None


def cylinder_data():
    """Track License data from data/cylinders.json, checked before it goes on the site."""
    license_dir = STATIC_DIR / "img" / "licenses"
    files = {p.name for p in license_dir.iterdir()} if license_dir.is_dir() else set()
    data = cylinders.validate(cylinders.load(ROOT), files)
    return [
        {"name": g["name"], "ranges": g["ranges"], "serials": g["serials"],
         "license": asset(f"img/licenses/{g['license']}") if g["license"] else None}
        for g in data["gases"]
    ]


@app.template_filter("chem")
def chem(text: str) -> Markup:
    """Show chemical subscripts (CO₂, O₂, N₂) as <sub>2</sub> so they match the site font."""
    return Markup(str(escape(text)).replace("₂", "<sub>2</sub>"))


@app.context_processor
def inject_globals():
    return {
        "biz": content.BUSINESS,
        "year": date.today().year,
        "whatsapp_link": whatsapp_link,
        "asset": asset,
        "has_asset": lambda filename: (STATIC_DIR / filename).is_file(),
        "client_logo": client_logo,
        "map_embed": "https://www.google.com/maps?output=embed&q=" + quote(content.BUSINESS["map_query"]),
        "map_link": "https://www.google.com/maps/search/?api=1&query=" + quote(content.BUSINESS["map_query"]),
    }


@app.route("/")
def home():
    return render_template(
        "index.html",
        products=content.PRODUCTS,
        gases_note=content.GASES_NOTE,
        industries=content.INDUSTRIES,
        clients=content.CLIENTS,
    )


@app.route("/track-license")
def track_license():
    return render_template("track_license.html", cylinders=cylinder_data())


@app.route("/admin")
def admin():
    return render_template("admin.html", api_url=os.environ.get("ADMIN_API_URL", content.ADMIN_API_URL))


@app.route("/cylinder-data.json")
def cylinder_json():
    """Public copy of the Track License data; the admin page uses it to see when an edit is live."""
    data = cylinders.validate(cylinders.load(ROOT))
    return Response(json.dumps(data, ensure_ascii=False), mimetype="application/json")


@app.route("/robots.txt")
def robots():
    return Response("User-agent: *\nAllow: /\nDisallow: /admin\n", mimetype="text/plain")


@app.route("/healthz")
def health():
    return {"status": "ok"}


@app.errorhandler(404)
def not_found(_error):
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
