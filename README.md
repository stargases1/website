# Star Industrial Gases — website

Single-page website for Star Industrial Gases, Kota (oxygen, CO₂, nitrogen and argon cylinders).

- **Frontend:** HTML, CSS, JavaScript (`templates/`, `static/`)
- **Backend / build:** Python + Flask templates (`app.py`, `build.py`) render the page to static HTML
- **Hosting:** Render Static Site (`render.yaml`)

## Edit the content

All text, phone numbers, products, purity and cylinder sizes are in **`content.py`**.
Lines marked `# CONFIRM` are placeholders that should be checked before launch.
Commit and push the change; Render redeploys automatically.

## Run locally

```bash
pip install -r requirements.txt
python app.py        # live preview at http://localhost:5000
python build.py      # builds the final static site into build/
```

## Hero photo

Save a landscape photo (at least 1920px wide, under ~400 KB) as `static/img/hero.jpg`.
It appears behind the hero text automatically; without it the hero is plain navy.

## Project layout

```
app.py              Flask app (page templates, WhatsApp links, map link)
cylinders.py        Track License data rules (shared by the build and the admin service)
data/cylinders.json Track License data: gases, serial ranges, single serials, license images
admin/              Admin service (login, save data, upload licenses) — runs on Render
build.py            Renders the site to static HTML in build/
content.py          All website content — edit this
templates/index.html  The page
static/css/style.css  Styles
static/js/main.js     Mobile menu
static/img/           Logo, favicon
static/fonts/         Archivo (self-hosted, SIL Open Font License)
render.yaml         Render settings
requirements.txt    Python packages
```

## Deploy on Render (Static Site — free, never sleeps)

1. Push this folder to GitHub (`stargases1/website`).
2. In Render: **New → Static Site** → connect the repo.
3. Settings:
   - Branch: `main`
   - Build command: `pip install -r requirements.txt && python build.py`
   - Publish directory: `build`
4. Optional, under **Headers**: path `/static/*`, name `Cache-Control`, value `public, max-age=604800`.
   (Or use **New → Blueprint**, which reads all of this from `render.yaml`.)
5. Every push to `main` rebuilds and redeploys the site.

## Connect your domain

1. In Render, open the service → **Settings → Custom Domains → Add**.
   Add both `yourdomain.com` and `www.yourdomain.com`.
2. At your domain registrar (GoDaddy, Hostinger, etc.), add the DNS records Render shows:
   - `www` → **CNAME** → `<static-site-name>.onrender.com`
   - root `@` → **A** record → `216.24.57.1`
   - delete any **AAAA** records and turn off GoDaddy domain forwarding
3. Wait for DNS to update (minutes to a few hours). Render issues the HTTPS certificate automatically.

## Admin page (/admin)

`https://starindustrialgases.in/admin` lets one admin edit the Track License data: gases,
serial-number ranges, single serial numbers and license images.

How it works: the page sends the login and edits to the **admin service** (a free Render Web
Service from this same repo, folder `admin/`). The service saves the change as a commit to
`data/cylinders.json` (and license images to `static/img/licenses/`) on GitHub; the website then
rebuilds and Track License shows the change in about 2 minutes. Every edit stays in the GitHub
history, so any change can be undone.

Rules for the data (checked before anything is saved):
- Ranges can't overlap, even between different gases.
- A single serial number counts for its gas even inside another gas's range.
- The same single number can't belong to two gases.

### One-time setup

1. **GitHub token** — github.com → Settings → Developer settings → Personal access tokens →
   Fine-grained tokens → Generate new token.
   Repository access: *Only select repositories* → `stargases1/website`.
   Permissions → Repository permissions → **Contents: Read and write**. Copy the token.
2. **Render** → New → Web Service → `stargases1/website`:
   - Name: `star-industrial-gases-admin` · Language: Python 3 · Branch: `main` · Instance: Free
   - Build command: `pip install -r admin/requirements.txt`
   - Start command: `gunicorn admin.server:app`
   - Environment variables: `ADMIN_USERNAME`, `ADMIN_PASSWORD` (both case-sensitive),
     `SECRET_KEY` (long random text), `GITHUB_TOKEN` (from step 1),
     `RESEND_API_KEY` (step 4), `RECOVERY_EMAIL` = `stargases2025@gmail.com`
   - Advanced: Health check path `/healthz`; Build filters → included paths `admin/**` and `cylinders.py`
4. **Forgot-password email** — sign up at resend.com with stargases2025@gmail.com, create an
   API key, and put it in `RESEND_API_KEY`. "Forgot username or password?" on the sign-in page
   then emails the login to that address (at most once every 10 minutes).
   (Free Render services can't send email over SMTP, so this goes through Resend's web API.)
5. If Render gives the service a different address than
   `https://star-industrial-gases-admin.onrender.com`, put the real one in `ADMIN_API_URL` in `content.py`.

On the free plan the admin service sleeps when idle, so the first sign-in after a while can take
up to a minute. The public website is not affected.

To change the password: Render → admin service → Environment → `ADMIN_PASSWORD`.
The GitHub token expires on the date you chose; make a new one and update `GITHUB_TOKEN` before then.

