"""Automated smoke tests. Run: python smoke_test.py  (uses a temp database)"""
import os
import tempfile

os.environ["PMS_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")

import app as pms  # noqa: E402

pms.app.config["TESTING"] = True
results = []


def check(name, condition):
    results.append((name, bool(condition)))
    print(("PASS" if condition else "FAIL"), "-", name)


def login(client, username, password):
    return client.post("/login", data={"username": username,
                                       "password": password},
                       follow_redirects=True)


with pms.app.test_client() as c:
    # 1. Unauthenticated users are redirected to login
    r = c.get("/dashboard")
    check("unauthenticated redirect to login", r.status_code == 302
          and "/login" in r.headers["Location"])

    # 2. Wrong password rejected, correct freelancer login works
    r = login(c, "freelancer", "wrong")
    check("wrong password rejected", b"Invalid username" in r.data)
    r = login(c, "freelancer", "freelancer123")
    check("freelancer login + dashboard", b"Dashboard" in r.data
          and b"Business Website" in r.data)

    # 3. Create project for demo client (id lookup via DB)
    with pms.app.app_context():
        db = pms.get_db()
        client_id = db.execute(
            "SELECT id FROM users WHERE username='client'").fetchone()["id"]
        other_pid = db.execute(
            "SELECT p.id FROM projects p JOIN users u ON u.id=p.client_id"
            " WHERE u.username='client2'").fetchone()["id"]
    r = c.post("/projects/new", data={
        "title": "Test Project Alpha", "description": "smoke",
        "client_id": client_id, "budget": "50000",
        "deadline": "2027-01-31", "status": "In Progress"},
        follow_redirects=True)
    check("project create", b"Test Project Alpha" in r.data)
    with pms.app.app_context():
        pid = pms.get_db().execute(
            "SELECT id FROM projects WHERE title='Test Project Alpha'"
        ).fetchone()["id"]

    # 4. Tasks + auto progress: 2 tasks, 1 done => 50%
    c.post(f"/projects/{pid}/tasks", data={"title": "Task one"})
    c.post(f"/projects/{pid}/tasks", data={"title": "Task two"})
    with pms.app.app_context():
        tid = pms.get_db().execute(
            "SELECT id FROM tasks WHERE project_id=? ORDER BY id LIMIT 1",
            (pid,)).fetchone()["id"]
    r = c.post(f"/tasks/{tid}/status", data={"status": "Done"},
               follow_redirects=True)
    check("task progress auto-calculated 50%", b"Progress: 50%" in r.data)

    # 5. Invoice create + mark paid
    r = c.post(f"/projects/{pid}/invoices",
               data={"amount": "20000", "due_date": "2027-01-15"},
               follow_redirects=True)
    check("invoice created unpaid", b"PKR 20,000" in r.data and b"Unpaid" in r.data)
    with pms.app.app_context():
        inv_id = pms.get_db().execute(
            "SELECT id FROM invoices WHERE project_id=?", (pid,)).fetchone()["id"]
    r = c.post(f"/invoices/{inv_id}/pay", follow_redirects=True)
    check("invoice marked paid", b"marked Paid" in r.data)

    # 6. Message thread
    r = c.post(f"/projects/{pid}/messages",
               data={"body": "Hello client, first update is ready."},
               follow_redirects=True)
    check("message posted", b"first update is ready" in r.data)

    # 7. Project edit + CSV exports
    r = c.post(f"/projects/{pid}/edit", data={
        "title": "Test Project Alpha v2", "description": "smoke",
        "budget": "55000", "deadline": "2027-02-15", "status": "In Progress"},
        follow_redirects=True)
    check("project edit", b"Test Project Alpha v2" in r.data)
    r = c.get("/export/projects.csv")
    check("projects CSV export", r.status_code == 200
          and b"Test Project Alpha v2" in r.data)
    r = c.get("/export/invoices.csv")
    check("invoices CSV export", r.status_code == 200 and b"INV-" in r.data)

    # 8. Role isolation: client sees own project, not client2's
    c.get("/logout")
    r = login(c, "client", "client123")
    check("client sees own project", b"Test Project Alpha v2" in r.data)
    check("client does not see other client's project",
          b"Fatima" not in r.data)
    r = c.get(f"/projects/{other_pid}")
    check("client blocked (403) from other's project", r.status_code == 403)
    r = c.get("/projects/new")
    check("client cannot create projects (403)", r.status_code == 403)
    r = c.post(f"/projects/{pid}/messages",
               data={"body": "Thank you, looks great!"}, follow_redirects=True)
    check("client can reply in thread", b"Thank you, looks great" in r.data)

    # 9. Admin sees all users + all projects
    c.get("/logout")
    login(c, "admin", "admin123")
    r = c.get("/admin/users")
    check("admin user list", b"freelancer" in r.data and b"client2" in r.data)
    r = c.get("/projects")
    check("admin sees all projects", b"Fatima" in r.data)

    # 10. Register a new client
    c.get("/logout")
    r = c.post("/register", data={
        "full_name": "New Client", "username": "newclient",
        "email": "new@demo.local", "password": "secret123", "role": "client"},
        follow_redirects=True)
    check("registration works", b"Welcome" in r.data and b"Dashboard" in r.data)

    # 11. Delete project (as freelancer)
    c.get("/logout")
    login(c, "freelancer", "freelancer123")
    r = c.post(f"/projects/{pid}/delete", follow_redirects=True)
    check("project delete", b"Project deleted" in r.data
          and b"Test Project Alpha v2" not in r.data)

passed = sum(1 for _, ok in results if ok)
print(f"\n{passed}/{len(results)} tests passed")
raise SystemExit(0 if passed == len(results) else 1)
