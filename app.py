import csv
import io
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from flask import (Flask, abort, flash, jsonify, make_response, redirect,
                   render_template, request, session, url_for)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "students.db"))

app = Flask(__name__)
# No hard-coded key: use the environment, or a random one for local runs.
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
PER_PAGE = 10

# Admin login comes from the environment so no password is stored in the code.
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
if not ADMIN_PASSWORD:
    ADMIN_PASSWORD = secrets.token_urlsafe(9)
    print(f"ADMIN_PASSWORD not set. Temporary password: {ADMIN_PASSWORD}", flush=True)


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def check_csrf():
    """Reject POST requests that did not come from our own forms."""
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        if not secrets.compare_digest(sent.encode(), session.get("csrf_token", "").encode() or b"-"):
            abort(400, "Invalid or missing CSRF token. Please reload the page.")


@app.before_request
def require_login():
    """Every page needs a logged-in admin, except these."""
    if request.endpoint not in {"login", "health", "static"} and not session.get("logged_in"):
        return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").encode()
        password = request.form.get("password", "").encode()
        user_ok = secrets.compare_digest(username, ADMIN_USERNAME.encode())
        password_ok = secrets.compare_digest(password, ADMIN_PASSWORD.encode())
        if user_ok and password_ok:
            session.clear()
            session["logged_in"] = True
            return redirect(url_for("dashboard"))
        flash("Wrong username or password.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


def safe_cell(value):
    """Stop spreadsheet apps from running a CSV value as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text

@contextmanager
def get_db():
    """Open a connection, commit on success, and always close it."""
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()

def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                student_id TEXT NOT NULL UNIQUE,
                department TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                created_at TEXT NOT NULL
            )
        """)
        count = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        if count == 0 and os.environ.get("LOAD_DEMO_DATA", "true").lower() == "true":
            demo = [
                ("Ayesha Rahman", "CSE-2023-001", "Computer Science", "ayesha@example.com", "+880 1712-000001"),
                ("Tanvir Ahmed", "CSE-2023-002", "Computer Science", "tanvir@example.com", "+880 1712-000002"),
                ("Nusrat Jahan", "EEE-2022-014", "Electrical Engineering", "nusrat@example.com", "+880 1712-000003"),
                ("Rafi Hasan", "BBA-2024-008", "Business Administration", "rafi@example.com", "+880 1712-000004"),
                ("Sadia Islam", "ENG-2023-019", "English", "sadia@example.com", "+880 1712-000005"),
            ]
            now = utc_now().isoformat(timespec="seconds")
            db.executemany("""
                INSERT INTO students (name, student_id, department, email, phone, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, [(*row, now) for row in demo])

def clean_form(form):
    return {
        "name": form.get("name", "").strip(),
        "student_id": form.get("student_id", "").strip(),
        "department": form.get("department", "").strip(),
        "email": form.get("email", "").strip(),
        "phone": form.get("phone", "").strip(),
    }

def validate(data):
    if not data["name"] or not data["student_id"] or not data["department"]:
        return "Name, Student ID and Department are required."
    limits = {"name": 100, "student_id": 40, "department": 80, "email": 120, "phone": 30}
    for field, limit in limits.items():
        if len(data[field]) > limit:
            return f"{field.replace('_', ' ').title()} must be {limit} characters or fewer."
    if data["email"] and ("@" not in data["email"] or "." not in data["email"].split("@")[-1]):
        return "Please enter a valid email address."
    return None

@app.route("/")
def dashboard():
    query = request.args.get("q", "").strip()
    department = request.args.get("department", "").strip()
    with get_db() as db:
        where = " WHERE 1=1"
        params = []
        if query:
            where += " AND (name LIKE ? OR student_id LIKE ? OR department LIKE ? OR email LIKE ? OR phone LIKE ?)"
            params.extend([f"%{query}%"] * 5)
        if department:
            where += " AND department = ?"
            params.append(department)
        matched = db.execute("SELECT COUNT(*) FROM students" + where, params).fetchone()[0]
        pages = max(1, -(-matched // PER_PAGE))
        page = min(max(request.args.get("page", 1, type=int), 1), pages)
        students = db.execute(
            "SELECT * FROM students" + where + " ORDER BY id DESC LIMIT ? OFFSET ?",
            params + [PER_PAGE, (page - 1) * PER_PAGE],
        ).fetchall()
        total = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        departments = db.execute("SELECT department, COUNT(*) AS total FROM students GROUP BY department ORDER BY total DESC, department").fetchall()
        week_ago = (utc_now() - timedelta(days=7)).isoformat(timespec="seconds")
        new_this_week = db.execute("SELECT COUNT(*) FROM students WHERE created_at >= ?", (week_ago,)).fetchone()[0]
    return render_template("index.html", students=students, total=total,
                           department_count=len(departments), departments=departments,
                           new_this_week=new_this_week, query=query,
                           selected_department=department, matched=matched,
                           page=page, pages=pages)

@app.route("/students/add", methods=["POST"])
def add_student():
    data = clean_form(request.form)
    error = validate(data)
    if error:
        flash(error, "error")
        return redirect(url_for("dashboard"))
    try:
        with get_db() as db:
            db.execute("""
                INSERT INTO students (name, student_id, department, email, phone, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (*data.values(), utc_now().isoformat(timespec="seconds")))
        flash(f"{data['name']} was added successfully.", "success")
    except sqlite3.IntegrityError:
        flash("That Student ID already exists. Please use a unique ID.", "error")
    return redirect(url_for("dashboard"))

@app.route("/students/<int:student_id>/edit", methods=["POST"])
def edit_student(student_id):
    data = clean_form(request.form)
    error = validate(data)
    if error:
        flash(error, "error")
        return redirect(url_for("dashboard"))
    try:
        with get_db() as db:
            cursor = db.execute("""
                UPDATE students SET name=?, student_id=?, department=?, email=?, phone=?
                WHERE id=?
            """, (*data.values(), student_id))
            if cursor.rowcount == 0:
                flash("Student record was not found.", "error")
            else:
                flash("Student details updated successfully.", "success")
    except sqlite3.IntegrityError:
        flash("That Student ID is already assigned to another student.", "error")
    return redirect(url_for("dashboard"))

@app.route("/students/<int:student_id>/delete", methods=["POST"])
def delete_student(student_id):
    with get_db() as db:
        db.execute("DELETE FROM students WHERE id=?", (student_id,))
    flash("Student record deleted.", "success")
    return redirect(url_for("dashboard"))

@app.route("/export")
def export_csv():
    with get_db() as db:
        rows = db.execute("SELECT student_id, name, department, email, phone, created_at FROM students ORDER BY name").fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Student ID", "Name", "Department", "Email", "Phone", "Created At"])
    writer.writerows([[safe_cell(v) for v in row] for row in rows])
    response = make_response("\ufeff" + output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = "attachment; filename=students.csv"
    return response

@app.route("/health")
def health():
    return jsonify(status="ok")

with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=os.environ.get("FLASK_DEBUG") == "1")
