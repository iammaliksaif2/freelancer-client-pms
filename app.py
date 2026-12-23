"""
Freelancer-Client Project Management System
Final Year Project - Muhammad Saif (F24BSEEN1M01125)
BS Software Engineering, The Islamia University of Bahawalpur

Stack: Python Flask + SQLite + HTML/CSS/vanilla JavaScript.
Run:  pip install flask   then   python app.py
"""
import csv
import io
import os
import sqlite3
from datetime import date, timedelta
from functools import wraps

from flask import (Flask, Response, abort, flash, g, redirect,
                   render_template, request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY",
    os.environ.get("PMS_SECRET", "dev-secret-change-in-production"))
app.config["DATABASE"] = os.environ.get(
    "PMS_DB", os.path.join(BASE_DIR, "instance", "pms.db"))

PROJECT_STATUSES = ["Pending", "In Progress", "Completed", "Cancelled"]
TASK_STATUSES = ["To Do", "In Progress", "Done"]
ROLES = ["freelancer", "client", "admin"]


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('freelancer','client','admin')),
    created_at TEXT DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    freelancer_id INTEGER NOT NULL REFERENCES users(id),
    client_id INTEGER NOT NULL REFERENCES users(id),
    budget REAL NOT NULL DEFAULT 0,
    deadline TEXT,
    status TEXT NOT NULL DEFAULT 'Pending',
    created_at TEXT DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    assignee_id INTEGER REFERENCES users(id),
    status TEXT NOT NULL DEFAULT 'To Do',
    due_date TEXT,
    created_at TEXT DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    invoice_no TEXT UNIQUE NOT NULL,
    amount REAL NOT NULL,
    due_date TEXT,
    status TEXT NOT NULL DEFAULT 'Unpaid' CHECK (status IN ('Unpaid','Paid')),
    created_at TEXT DEFAULT (date('now')),
    paid_at TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES users(id),
    body TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);
"""


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()
    if db.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] == 0:
        seed_demo_data(db)


def seed_demo_data(db):
    """Demo accounts + sample data so the system demos instantly."""
    users = {}
    for username, name, email, pw, role in [
        ("freelancer", "Muhammad Saif", "freelancer@demo.local",
         "freelancer123", "freelancer"),
        ("client", "Ahmed Khan (Demo Client)", "client@demo.local",
         "client123", "client"),
        ("admin", "System Admin", "admin@demo.local", "admin123", "admin"),
        ("client2", "Fatima Noor (Demo Client 2)", "client2@demo.local",
         "client123", "client"),
    ]:
        cur = db.execute(
            "INSERT INTO users (username, full_name, email, password_hash, role)"
            " VALUES (?,?,?,?,?)",
            (username, name, email, generate_password_hash(pw), role))
        users[username] = cur.lastrowid

    today = date.today()
    samples = [
        ("Business Website for Ahmed Traders",
         "Responsive 5-page business website with contact form and basic on-page SEO.",
         users["client"], 85000, today + timedelta(days=14), "In Progress",
         [("Design homepage mockup", "Done"), ("Build HTML/CSS pages", "Done"),
          ("Add contact form", "In Progress"), ("On-page SEO setup", "To Do"),
          ("Final testing & launch", "To Do")],
         [(40000, today - timedelta(days=5), "Paid"),
          (45000, today + timedelta(days=14), "Unpaid")]),
        ("SEO Audit & Action Plan",
         "Complete technical + on-page SEO audit with prioritised action plan.",
         users["client"], 30000, today - timedelta(days=2), "In Progress",
         [("Crawl website & collect data", "Done"),
          ("Write audit report", "In Progress"),
          ("Present action plan", "To Do")],
         [(30000, today - timedelta(days=1), "Unpaid")]),
        ("Landing Page for Fatima's Boutique",
         "Single-page promotional landing page with gallery and WhatsApp button.",
         users["client2"], 25000, today + timedelta(days=21), "Pending",
         [("Collect photos & content", "To Do"), ("Design landing page", "To Do")],
         []),
    ]
    inv_seq = 1
    for title, desc, client_id, budget, deadline, status, tasks, invoices in samples:
        cur = db.execute(
            "INSERT INTO projects (title, description, freelancer_id, client_id,"
            " budget, deadline, status) VALUES (?,?,?,?,?,?,?)",
            (title, desc, users["freelancer"], client_id, budget,
             deadline.isoformat(), status))
        pid = cur.lastrowid
        for t_title, t_status in tasks:
            db.execute(
                "INSERT INTO tasks (project_id, title, assignee_id, status)"
                " VALUES (?,?,?,?)",
                (pid, t_title, users["freelancer"], t_status))
        for amount, due, inv_status in invoices:
            db.execute(
                "INSERT INTO invoices (project_id, invoice_no, amount, due_date,"
                " status, paid_at) VALUES (?,?,?,?,?,?)",
                (pid, f"INV-{inv_seq:04d}", amount, due.isoformat(), inv_status,
                 today.isoformat() if inv_status == "Paid" else None))
            inv_seq += 1
        db.execute(
            "INSERT INTO messages (project_id, sender_id, body) VALUES (?,?,?)",
            (pid, users["freelancer"],
             "Assalam-o-Alaikum! Project created. You can track progress, tasks "
             "and invoices here, and message me any time."))
    db.commit()


# ---------------------------------------------------------------- helpers
def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


@app.context_processor
def inject_user():
    return {"me": current_user(), "today": date.today().isoformat()}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user or user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def visible_projects(user):
    db = get_db()
    if user["role"] == "admin":
        rows = db.execute("SELECT * FROM projects ORDER BY id DESC").fetchall()
    elif user["role"] == "freelancer":
        rows = db.execute(
            "SELECT * FROM projects WHERE freelancer_id=? ORDER BY id DESC",
            (user["id"],)).fetchall()
    else:  # client sees own projects only
        rows = db.execute(
            "SELECT * FROM projects WHERE client_id=? ORDER BY id DESC",
            (user["id"],)).fetchall()
    return [project_with_meta(r) for r in rows]


def project_with_meta(row):
    db = get_db()
    p = dict(row)
    total = db.execute("SELECT COUNT(*) c FROM tasks WHERE project_id=?",
                       (p["id"],)).fetchone()["c"]
    done = db.execute(
        "SELECT COUNT(*) c FROM tasks WHERE project_id=? AND status='Done'",
        (p["id"],)).fetchone()["c"]
    p["task_total"], p["task_done"] = total, done
    p["progress"] = round(done * 100 / total) if total else 0
    p["client_name"] = db.execute("SELECT full_name FROM users WHERE id=?",
                                  (p["client_id"],)).fetchone()[0]
    p["freelancer_name"] = db.execute("SELECT full_name FROM users WHERE id=?",
                                      (p["freelancer_id"],)).fetchone()[0]
    p["overdue"] = bool(p["deadline"] and p["status"] not in ("Completed", "Cancelled")
                        and p["deadline"] < date.today().isoformat())
    return p


def get_project_or_404(project_id, user):
    row = get_db().execute("SELECT * FROM projects WHERE id=?",
                           (project_id,)).fetchone()
    if row is None:
        abort(404)
    if user["role"] != "admin" and user["id"] not in (row["freelancer_id"],
                                                      row["client_id"]):
        abort(403)  # role isolation: other users' projects are invisible
    return row


def money(value):
    return f"PKR {value:,.0f}"


app.jinja_env.filters["money"] = money


# ---------------------------------------------------------------- PWA
@app.route("/sw.js")
def service_worker():
    """Serve the service worker from root so its scope covers the whole app."""
    return app.send_static_file("sw.js")


@app.route("/manifest.json")
def manifest():
    return app.send_static_file("manifest.json")


@app.route("/offline")
def offline():
    return render_template("offline.html")


# ---------------------------------------------------------------- auth
@app.route("/")
def index():
    return redirect(url_for("dashboard" if session.get("user_id") else "login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "client")
        if role not in ("freelancer", "client"):
            role = "client"  # admin accounts are never self-registered
        if not all([username, full_name, email]) or len(password) < 6:
            flash("Fill all fields; password must be at least 6 characters.", "danger")
        else:
            db = get_db()
            try:
                cur = db.execute(
                    "INSERT INTO users (username, full_name, email, password_hash,"
                    " role) VALUES (?,?,?,?,?)",
                    (username, full_name, email,
                     generate_password_hash(password), role))
                db.commit()
                session["user_id"] = cur.lastrowid
                flash("Account created. Welcome!", "success")
                return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError:
                flash("Username or email already exists.", "danger")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE username=?",
                                (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome back, {user['full_name']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "success")
    return redirect(url_for("login"))


# ---------------------------------------------------------------- dashboard
@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    projects = visible_projects(user)
    db = get_db()
    if projects:
        ids = ",".join(str(p["id"]) for p in projects)
        invoices = db.execute(
            f"SELECT * FROM invoices WHERE project_id IN ({ids})").fetchall()
    else:
        invoices = []
    today = date.today().isoformat()
    stats = {
        "projects": len(projects),
        "active": sum(1 for p in projects if p["status"] == "In Progress"),
        "completed": sum(1 for p in projects if p["status"] == "Completed"),
        "overdue_projects": [p for p in projects if p["overdue"]],
        "earned": sum(i["amount"] for i in invoices if i["status"] == "Paid"),
        "pending": sum(i["amount"] for i in invoices if i["status"] == "Unpaid"),
        "overdue_invoices": [dict(i) for i in invoices
                             if i["status"] == "Unpaid" and i["due_date"]
                             and i["due_date"] < today],
        "total_budget": sum(p["budget"] for p in projects),
    }
    return render_template("dashboard.html", projects=projects[:6], stats=stats)


# ---------------------------------------------------------------- projects
@app.route("/projects")
@login_required
def projects():
    return render_template("projects.html",
                           projects=visible_projects(current_user()))


@app.route("/projects/new", methods=["GET", "POST"])
@login_required
@role_required("freelancer", "admin")
def project_new():
    db = get_db()
    clients = db.execute(
        "SELECT * FROM users WHERE role='client' ORDER BY full_name").fetchall()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        client_id = request.form.get("client_id", type=int)
        try:
            budget = float(request.form.get("budget") or 0)
        except ValueError:
            budget = -1
        if not title or not client_id or budget < 0:
            flash("Title, client and a valid budget are required.", "danger")
        else:
            freelancer_id = (request.form.get("freelancer_id", type=int)
                             if current_user()["role"] == "admin"
                             else current_user()["id"])
            cur = db.execute(
                "INSERT INTO projects (title, description, freelancer_id,"
                " client_id, budget, deadline, status) VALUES (?,?,?,?,?,?,?)",
                (title, request.form.get("description", "").strip(),
                 freelancer_id or current_user()["id"], client_id, budget,
                 request.form.get("deadline") or None,
                 request.form.get("status") if request.form.get("status")
                 in PROJECT_STATUSES else "Pending"))
            db.commit()
            flash("Project created.", "success")
            return redirect(url_for("project_detail", project_id=cur.lastrowid))
    freelancers = db.execute(
        "SELECT * FROM users WHERE role='freelancer' ORDER BY full_name").fetchall()
    return render_template("project_form.html", clients=clients,
                           freelancers=freelancers, statuses=PROJECT_STATUSES,
                           project=None)


@app.route("/projects/<int:project_id>")
@login_required
def project_detail(project_id):
    user = current_user()
    project = project_with_meta(get_project_or_404(project_id, user))
    db = get_db()
    tasks = db.execute(
        "SELECT t.*, u.full_name AS assignee_name FROM tasks t"
        " LEFT JOIN users u ON u.id=t.assignee_id"
        " WHERE t.project_id=? ORDER BY t.id", (project_id,)).fetchall()
    invoices = db.execute(
        "SELECT * FROM invoices WHERE project_id=? ORDER BY id",
        (project_id,)).fetchall()
    messages = db.execute(
        "SELECT m.*, u.full_name AS sender_name, u.role AS sender_role"
        " FROM messages m JOIN users u ON u.id=m.sender_id"
        " WHERE m.project_id=? ORDER BY m.id", (project_id,)).fetchall()
    members = db.execute(
        "SELECT * FROM users WHERE id IN (?,?)",
        (project["freelancer_id"], project["client_id"])).fetchall()
    return render_template("project_detail.html", project=project, tasks=tasks,
                           invoices=invoices, messages=messages, members=members,
                           task_statuses=TASK_STATUSES,
                           project_statuses=PROJECT_STATUSES)


@app.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("freelancer", "admin")
def project_edit(project_id):
    user = current_user()
    row = get_project_or_404(project_id, user)
    db = get_db()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        try:
            budget = float(request.form.get("budget") or 0)
        except ValueError:
            budget = -1
        if not title or budget < 0:
            flash("Title and a valid budget are required.", "danger")
        else:
            db.execute(
                "UPDATE projects SET title=?, description=?, budget=?,"
                " deadline=?, status=? WHERE id=?",
                (title, request.form.get("description", "").strip(), budget,
                 request.form.get("deadline") or None,
                 request.form.get("status") if request.form.get("status")
                 in PROJECT_STATUSES else row["status"], project_id))
            db.commit()
            flash("Project updated.", "success")
            return redirect(url_for("project_detail", project_id=project_id))
    clients = db.execute("SELECT * FROM users WHERE role='client'").fetchall()
    return render_template("project_form.html", clients=clients, freelancers=[],
                           statuses=PROJECT_STATUSES, project=dict(row))


@app.route("/projects/<int:project_id>/delete", methods=["POST"])
@login_required
@role_required("freelancer", "admin")
def project_delete(project_id):
    get_project_or_404(project_id, current_user())
    db = get_db()
    db.execute("DELETE FROM projects WHERE id=?", (project_id,))
    db.commit()
    flash("Project deleted.", "success")
    return redirect(url_for("projects"))


@app.route("/projects/<int:project_id>/status", methods=["POST"])
@login_required
@role_required("freelancer", "admin")
def project_status(project_id):
    get_project_or_404(project_id, current_user())
    status = request.form.get("status")
    if status in PROJECT_STATUSES:
        db = get_db()
        db.execute("UPDATE projects SET status=? WHERE id=?", (status, project_id))
        db.commit()
        flash(f"Project marked {status}.", "success")
    return redirect(url_for("project_detail", project_id=project_id))


# ---------------------------------------------------------------- tasks
@app.route("/projects/<int:project_id>/tasks", methods=["POST"])
@login_required
@role_required("freelancer", "admin")
def task_add(project_id):
    get_project_or_404(project_id, current_user())
    title = request.form.get("title", "").strip()
    if not title:
        flash("Task title is required.", "danger")
    else:
        db = get_db()
        db.execute(
            "INSERT INTO tasks (project_id, title, description, assignee_id,"
            " status, due_date) VALUES (?,?,?,?,?,?)",
            (project_id, title, request.form.get("description", "").strip(),
             request.form.get("assignee_id", type=int) or current_user()["id"],
             request.form.get("status") if request.form.get("status")
             in TASK_STATUSES else "To Do",
             request.form.get("due_date") or None))
        db.commit()
        flash("Task added. Progress recalculated.", "success")
    return redirect(url_for("project_detail", project_id=project_id))


@app.route("/tasks/<int:task_id>/status", methods=["POST"])
@login_required
def task_status(task_id):
    db = get_db()
    task = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if task is None:
        abort(404)
    get_project_or_404(task["project_id"], current_user())
    status = request.form.get("status")
    if status in TASK_STATUSES:
        db.execute("UPDATE tasks SET status=? WHERE id=?", (status, task_id))
        db.commit()
        flash(f"Task marked {status}.", "success")
    return redirect(url_for("project_detail", project_id=task["project_id"]))


@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
@role_required("freelancer", "admin")
def task_delete(task_id):
    db = get_db()
    task = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if task is None:
        abort(404)
    get_project_or_404(task["project_id"], current_user())
    db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    db.commit()
    flash("Task deleted.", "success")
    return redirect(url_for("project_detail", project_id=task["project_id"]))


# ---------------------------------------------------------------- invoices
@app.route("/invoices")
@login_required
def invoices():
    user = current_user()
    projects = visible_projects(user)
    rows = []
    if projects:
        ids = ",".join(str(p["id"]) for p in projects)
        rows = get_db().execute(
            "SELECT i.*, p.title AS project_title FROM invoices i"
            f" JOIN projects p ON p.id=i.project_id WHERE i.project_id IN ({ids})"
            " ORDER BY i.id DESC").fetchall()
    totals = {
        "paid": sum(r["amount"] for r in rows if r["status"] == "Paid"),
        "unpaid": sum(r["amount"] for r in rows if r["status"] == "Unpaid"),
        "overdue": sum(1 for r in rows if r["status"] == "Unpaid"
                       and r["due_date"] and r["due_date"] < date.today().isoformat()),
    }
    return render_template("invoices.html", invoices=rows, totals=totals,
                           projects=projects)


@app.route("/projects/<int:project_id>/invoices", methods=["POST"])
@login_required
@role_required("freelancer", "admin")
def invoice_add(project_id):
    get_project_or_404(project_id, current_user())
    try:
        amount = float(request.form.get("amount") or 0)
    except ValueError:
        amount = 0
    if amount <= 0:
        flash("Invoice amount must be greater than zero.", "danger")
        return redirect(url_for("project_detail", project_id=project_id))
    db = get_db()
    last = db.execute("SELECT COALESCE(MAX(id),0) m FROM invoices").fetchone()["m"]
    db.execute(
        "INSERT INTO invoices (project_id, invoice_no, amount, due_date)"
        " VALUES (?,?,?,?)",
        (project_id, f"INV-{last + 1:04d}", amount,
         request.form.get("due_date") or None))
    db.commit()
    flash("Invoice created (Unpaid).", "success")
    return redirect(url_for("project_detail", project_id=project_id))


@app.route("/invoices/<int:invoice_id>/pay", methods=["POST"])
@login_required
@role_required("freelancer", "admin")
def invoice_pay(invoice_id):
    db = get_db()
    inv = db.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,)).fetchone()
    if inv is None:
        abort(404)
    get_project_or_404(inv["project_id"], current_user())
    db.execute("UPDATE invoices SET status='Paid', paid_at=? WHERE id=?",
               (date.today().isoformat(), invoice_id))
    db.commit()
    flash(f"{inv['invoice_no']} marked Paid.", "success")
    return redirect(request.referrer or url_for("invoices"))


@app.route("/invoices/<int:invoice_id>/delete", methods=["POST"])
@login_required
@role_required("freelancer", "admin")
def invoice_delete(invoice_id):
    db = get_db()
    inv = db.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,)).fetchone()
    if inv is None:
        abort(404)
    get_project_or_404(inv["project_id"], current_user())
    db.execute("DELETE FROM invoices WHERE id=?", (invoice_id,))
    db.commit()
    flash("Invoice deleted.", "success")
    return redirect(url_for("project_detail", project_id=inv["project_id"]))


# ---------------------------------------------------------------- messages
@app.route("/projects/<int:project_id>/messages", methods=["POST"])
@login_required
def message_add(project_id):
    user = current_user()
    get_project_or_404(project_id, user)
    body = request.form.get("body", "").strip()
    if body:
        db = get_db()
        db.execute("INSERT INTO messages (project_id, sender_id, body)"
                   " VALUES (?,?,?)", (project_id, user["id"], body))
        db.commit()
    return redirect(url_for("project_detail", project_id=project_id) + "#messages")


# ---------------------------------------------------------------- admin / export
@app.route("/admin/users")
@login_required
@role_required("admin")
def admin_users():
    users = get_db().execute(
        "SELECT * FROM users ORDER BY role, full_name").fetchall()
    return render_template("admin_users.html", users=users)


def csv_response(filename, header, rows):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    return Response(buf.getvalue(), mimetype="text/csv", headers={
        "Content-Disposition": f"attachment; filename={filename}"})


@app.route("/export/projects.csv")
@login_required
def export_projects():
    projects = visible_projects(current_user())
    return csv_response(
        "projects.csv",
        ["ID", "Title", "Client", "Freelancer", "Budget (PKR)", "Deadline",
         "Status", "Progress %", "Tasks Done", "Tasks Total"],
        [[p["id"], p["title"], p["client_name"], p["freelancer_name"],
          p["budget"], p["deadline"] or "", p["status"], p["progress"],
          p["task_done"], p["task_total"]] for p in projects])


@app.route("/export/invoices.csv")
@login_required
def export_invoices():
    projects = visible_projects(current_user())
    rows = []
    if projects:
        ids = ",".join(str(p["id"]) for p in projects)
        rows = get_db().execute(
            "SELECT i.*, p.title FROM invoices i JOIN projects p"
            f" ON p.id=i.project_id WHERE i.project_id IN ({ids}) ORDER BY i.id"
        ).fetchall()
    return csv_response(
        "invoices.csv",
        ["Invoice No", "Project", "Amount (PKR)", "Due Date", "Status", "Paid At"],
        [[r["invoice_no"], r["title"], r["amount"], r["due_date"] or "",
          r["status"], r["paid_at"] or ""] for r in rows])


@app.errorhandler(403)
def forbidden(_e):
    return render_template("error.html", code=403,
                           message="You do not have access to this page."), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404,
                           message="Page not found."), 404


with app.app_context():
    init_db()

if __name__ == "__main__":
    # PORT is set by hosts like Render; locally it defaults to 5000.
    port = int(os.environ.get("PORT", "5000"))
    # Debug only when explicitly requested locally (FLASK_DEBUG=1) and never
    # when a hosting PORT is present.
    debug = os.environ.get("FLASK_DEBUG") == "1" and "PORT" not in os.environ
    print(f"Freelancer-Client PMS running at http://127.0.0.1:{port}")
    print("Demo logins: freelancer/freelancer123 | client/client123 | admin/admin123")
    # host="0.0.0.0" lets phones/other devices on the same Wi-Fi open the app
    # via this computer's local IP, e.g. http://192.168.1.10:5000
    app.run(debug=debug, host="0.0.0.0", port=port)
