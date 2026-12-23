# Freelancer–Client Project Management System

Final Year Project — **Muhammad Saif** (Roll No. F24BSEEN1M01125)
BS Software Engineering, The Islamia University of Bahawalpur
Supervisor: Sir Rizwan · HOD: Sir Saad Missan · Individual project

A web system where a freelancer manages client projects in one place:
projects, tasks with automatic progress, invoices, per-project messaging,
and an earnings dashboard. Clients log in to see only their own projects,
track progress, view invoices, and message the freelancer.

## Tech stack
- **Backend:** Python 3 + Flask
- **Database:** SQLite (auto-created, zero setup)
- **Frontend:** HTML5, CSS3, vanilla JavaScript (blue / dark grey / white / gold theme)
- No paid APIs, no external services.

## How to run
```bash
pip install flask        # or: pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000 — the database and demo data are created
automatically on first run (`instance/pms.db`).

## Demo logins
| Role | Username | Password |
|------|----------|----------|
| Freelancer | `freelancer` | `freelancer123` |
| Client | `client` | `client123` |
| Client 2 | `client2` | `client123` |
| Admin | `admin` | `admin123` |

Sample projects, tasks, invoices (paid + overdue) and messages are seeded,
so the dashboard demos instantly. New freelancers/clients can also register;
admin accounts cannot be self-registered.

## Modules
1. **Authentication** — register/login/logout, roles (Freelancer / Client /
   Admin), passwords hashed with Werkzeug (PBKDF2), session-protected routes.
2. **Projects** — freelancer creates a project for a client (title,
   description, budget in PKR, deadline, status); edit/delete; clients see
   only their own projects (role isolation enforced server-side, HTTP 403
   otherwise); overdue projects highlighted.
3. **Tasks** — per-project task list, assign to freelancer/client, status
   To Do / In Progress / Done; **project progress % is auto-calculated**
   from completed tasks.
4. **Invoices** — create invoice per project (auto number INV-0001…,
   amount, due date), Unpaid/Paid status, mark paid, overdue highlighting,
   paid/unpaid totals.
5. **Messages** — per-project message thread between freelancer and client.
6. **Dashboard & reports** — project counts, earnings received, pending
   payments, total budget, overdue alerts; **CSV export** of projects and
   invoices. Admin additionally sees all users and all projects.

## Screenshots (what to capture for the report)
1. Login page with demo accounts box.
2. Freelancer dashboard — stat cards, overdue alerts, recent projects.
3. Project detail — progress bar, task list, invoices, message thread.
4. Client view — only own projects visible.
5. Invoices page — paid/unpaid totals and overdue badge.

## Tests
```bash
python smoke_test.py
```
20 automated checks (temporary database): login/logout, wrong password,
project CRUD, task progress calculation, invoice create/pay, messaging,
CSV export, role isolation (client blocked from other clients' projects),
admin access, registration.

## Viva Q&A points
- **Why Flask + SQLite?** Lightweight, no separate DB server, ideal for a
  single-freelancer system; schema can migrate to MySQL/PostgreSQL later.
- **How is progress calculated?** `done_tasks / total_tasks × 100`, computed
  on every page load — never stored, so it can never go out of sync.
- **How are passwords stored?** Salted PBKDF2 hashes via Werkzeug; plain
  passwords are never stored or shown.
- **How is client privacy enforced?** Every project route checks the
  logged-in user is that project's freelancer/client (or admin) on the
  server side; hiding links in the UI alone is not relied upon.
- **Database design:** 5 tables — users, projects, tasks, invoices,
  messages — with foreign keys and cascade delete from projects.
- **Future work:** online payments (JazzCash/Easypaisa/Stripe), email
  notifications, file attachments, multi-freelancer teams, charts.

## Project structure
```
app.py              # all routes, DB schema, seed data
templates/          # Jinja2 HTML templates
static/style.css    # theme
static/app.js       # delete confirmations, project search
smoke_test.py       # automated tests
requirements.txt    # Flask + gunicorn
render.yaml         # Render free-tier deploy blueprint
Procfile            # gunicorn start command
instance/pms.db     # created on first run (not in zip)
```

## Install on mobile (PWA app)
This project is an installable **Progressive Web App (PWA)** — it can be
added to an Android (or iPhone) home screen and opens full-screen like a
native app, with its own icon.

**Steps (Android / Chrome):**
1. Start the server: `python app.py`
2. Put the phone and computer on the **same Wi-Fi**, then open the app on
   the phone using the computer's local IP, e.g. `http://192.168.1.10:5000`
   (find the IP with `ipconfig` on Windows). If the app is deployed online
   (e.g. PythonAnywhere/Render free tier), just open that link instead.
3. In Chrome tap the **⋮ menu → "Add to Home screen" / "Install app"**.
4. Confirm — a **Freelancer PMS** icon appears on the home screen and
   launches the app full-screen.

On iPhone: open in Safari → Share → "Add to Home Screen".

**Honest note:** this is an installable PWA, not a Play Store APK. The app
still needs the server running — either your laptop on the same Wi-Fi, or a
free online deployment for access from anywhere. If the server is
unreachable, the app shows a friendly offline page instead of an error.
If a real APK is ever needed, this same web app can be wrapped with
**Capacitor** (or Bubblewrap/TWA) and built into an Android package without
rewriting the code.

## Deploy online free (Render)
This app is deploy-ready for [Render](https://render.com)'s free tier, so it
gets a public HTTPS link that works on mobile from anywhere — and the PWA
can then be properly installed ("Install app") from that link.

**Steps:**
1. Push this folder to a GitHub repository.
2. On Render: **New → Web Service** → connect the GitHub repo.
   Render reads `render.yaml` automatically (free plan, build
   `pip install -r requirements.txt`, start `gunicorn app:app`,
   health check `/login`, a random `SECRET_KEY` is generated).
   Or set those values manually if not using the blueprint.
3. Click **Create Web Service** and wait for the first deploy; the app
   will be live at `https://<service-name>.onrender.com`.
4. Open the link on your phone → Chrome ⋮ → **Install app**.

**Environment variables:** `PORT` is set by Render automatically;
`SECRET_KEY` should be a long random value in production (the blueprint
generates one). Locally both are optional — the app defaults to port 5000
and a development secret.

**Honest limits of the free tier:**
- The free service **sleeps after ~15 minutes** of no visits, so the
  first load after a break can take ~30–60 seconds to wake up.
- The SQLite database lives on the service's temporary disk:
  **data resets whenever the service redeploys or restarts**, and the
  demo accounts/data are re-seeded on each fresh start. That is fine for
  demos and the final year presentation, but for real client data use a
  persistent database (e.g. Render PostgreSQL / a paid disk) — the schema
  can be migrated without changing the app's design.
