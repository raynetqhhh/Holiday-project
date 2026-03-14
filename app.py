import sqlite3
import os
from datetime import datetime, date, timedelta
from functools import wraps

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    g,
    session,
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", os.urandom(24))

DATABASE = os.path.join(os.path.dirname(__file__), "study_planner.db")

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
    return db


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            username     TEXT    NOT NULL UNIQUE,
            email        TEXT    NOT NULL UNIQUE,
            password     TEXT    NOT NULL,
            created_at   TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS assignments (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title        TEXT    NOT NULL,
            subject      TEXT    NOT NULL,
            description  TEXT,
            due_date     TEXT    NOT NULL,
            priority     TEXT    NOT NULL DEFAULT 'medium',
            status       TEXT    NOT NULL DEFAULT 'pending',
            created_at   TEXT    NOT NULL DEFAULT (datetime('now'))
        );
        """
    )
    db.commit()
    db.close()


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def current_user():
    if "user_id" not in session:
        return None
    db = get_db()
    return db.execute(
        "SELECT id, username, email FROM users WHERE id = ?", (session["user_id"],)
    ).fetchone()


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm  = request.form.get("confirm_password", "")

        errors = []
        if not username or len(username) < 3:
            errors.append("Username must be at least 3 characters.")
        if not email or "@" not in email:
            errors.append("A valid email address is required.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")
        if password != confirm:
            errors.append("Passwords do not match.")

        if not errors:
            db = get_db()
            existing = db.execute(
                "SELECT id FROM users WHERE username = ? OR email = ?",
                (username, email),
            ).fetchone()
            if existing:
                errors.append("Username or email already taken.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template(
                "register.html",
                username=username,
                email=email,
            )

        db = get_db()
        db.execute(
            "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
            (username, email, generate_password_hash(password)),
        )
        db.commit()
        flash("Account created! You can now log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", username="", email="")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        if user and check_password_hash(user["password"], password):
            session.permanent = True
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash(f"Welcome back, {user['username']}!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.", "danger")
        return render_template("login.html", username=username)

    return render_template("login.html", username="")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    db   = get_db()
    uid  = session["user_id"]
    today = date.today().isoformat()
    week  = (date.today() + timedelta(days=7)).isoformat()

    total      = db.execute("SELECT COUNT(*) FROM assignments WHERE user_id=?", (uid,)).fetchone()[0]
    completed  = db.execute("SELECT COUNT(*) FROM assignments WHERE user_id=? AND status='completed'", (uid,)).fetchone()[0]
    pending    = db.execute("SELECT COUNT(*) FROM assignments WHERE user_id=? AND status='pending'", (uid,)).fetchone()[0]
    in_progress= db.execute("SELECT COUNT(*) FROM assignments WHERE user_id=? AND status='in_progress'", (uid,)).fetchone()[0]
    overdue    = db.execute(
        "SELECT COUNT(*) FROM assignments WHERE user_id=? AND due_date < ? AND status != 'completed'",
        (uid, today),
    ).fetchone()[0]

    upcoming = db.execute(
        """SELECT * FROM assignments
           WHERE user_id=? AND due_date BETWEEN ? AND ? AND status != 'completed'
           ORDER BY due_date ASC LIMIT 5""",
        (uid, today, week),
    ).fetchall()

    recent = db.execute(
        "SELECT * FROM assignments WHERE user_id=? ORDER BY created_at DESC LIMIT 5",
        (uid,),
    ).fetchall()

    progress_pct = round(completed / total * 100) if total else 0

    return render_template(
        "dashboard.html",
        user=current_user(),
        total=total,
        completed=completed,
        pending=pending,
        in_progress=in_progress,
        overdue=overdue,
        upcoming=upcoming,
        recent=recent,
        progress_pct=progress_pct,
        today=today,
    )


# ---------------------------------------------------------------------------
# Assignments CRUD
# ---------------------------------------------------------------------------

@app.route("/assignments")
@login_required
def assignments():
    db  = get_db()
    uid = session["user_id"]

    status_filter   = request.args.get("status", "all")
    priority_filter = request.args.get("priority", "all")
    subject_filter  = request.args.get("subject", "all")
    sort_by         = request.args.get("sort", "due_date")

    query  = "SELECT * FROM assignments WHERE user_id=?"
    params = [uid]

    if status_filter != "all":
        query  += " AND status=?"
        params.append(status_filter)
    if priority_filter != "all":
        query  += " AND priority=?"
        params.append(priority_filter)
    if subject_filter != "all":
        query  += " AND subject=?"
        params.append(subject_filter)

    allowed_sorts = {"due_date", "title", "priority", "status", "created_at"}
    sort_col = sort_by if sort_by in allowed_sorts else "due_date"
    query += f" ORDER BY {sort_col} ASC"

    rows = db.execute(query, params).fetchall()

    subjects = [
        r["subject"]
        for r in db.execute(
            "SELECT DISTINCT subject FROM assignments WHERE user_id=? ORDER BY subject",
            (uid,),
        ).fetchall()
    ]

    today = date.today().isoformat()
    return render_template(
        "assignments.html",
        user=current_user(),
        assignments=rows,
        subjects=subjects,
        status_filter=status_filter,
        priority_filter=priority_filter,
        subject_filter=subject_filter,
        sort_by=sort_by,
        today=today,
    )


@app.route("/assignments/add", methods=["GET", "POST"])
@login_required
def add_assignment():
    if request.method == "POST":
        title       = request.form.get("title", "").strip()
        subject     = request.form.get("subject", "").strip()
        description = request.form.get("description", "").strip()
        due_date    = request.form.get("due_date", "").strip()
        priority    = request.form.get("priority", "medium")

        errors = []
        if not title:
            errors.append("Title is required.")
        if not subject:
            errors.append("Subject is required.")
        if not due_date:
            errors.append("Due date is required.")
        if priority not in ("low", "medium", "high"):
            errors.append("Invalid priority.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template(
                "assignment_form.html",
                user=current_user(),
                action="Add",
                form=request.form,
            )

        db = get_db()
        db.execute(
            """INSERT INTO assignments (user_id, title, subject, description, due_date, priority)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (session["user_id"], title, subject, description, due_date, priority),
        )
        db.commit()
        flash("Assignment added!", "success")
        return redirect(url_for("assignments"))

    return render_template(
        "assignment_form.html",
        user=current_user(),
        action="Add",
        form={},
    )


@app.route("/assignments/<int:aid>/edit", methods=["GET", "POST"])
@login_required
def edit_assignment(aid):
    db  = get_db()
    row = db.execute(
        "SELECT * FROM assignments WHERE id=? AND user_id=?",
        (aid, session["user_id"]),
    ).fetchone()

    if not row:
        flash("Assignment not found.", "danger")
        return redirect(url_for("assignments"))

    if request.method == "POST":
        title       = request.form.get("title", "").strip()
        subject     = request.form.get("subject", "").strip()
        description = request.form.get("description", "").strip()
        due_date    = request.form.get("due_date", "").strip()
        priority    = request.form.get("priority", "medium")
        status      = request.form.get("status", "pending")

        errors = []
        if not title:
            errors.append("Title is required.")
        if not subject:
            errors.append("Subject is required.")
        if not due_date:
            errors.append("Due date is required.")
        if priority not in ("low", "medium", "high"):
            errors.append("Invalid priority.")
        if status not in ("pending", "in_progress", "completed"):
            errors.append("Invalid status.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template(
                "assignment_form.html",
                user=current_user(),
                action="Edit",
                form=request.form,
                assignment=row,
            )

        db.execute(
            """UPDATE assignments
               SET title=?, subject=?, description=?, due_date=?, priority=?, status=?
               WHERE id=? AND user_id=?""",
            (title, subject, description, due_date, priority, status, aid, session["user_id"]),
        )
        db.commit()
        flash("Assignment updated!", "success")
        return redirect(url_for("assignments"))

    return render_template(
        "assignment_form.html",
        user=current_user(),
        action="Edit",
        form=row,
        assignment=row,
    )


@app.route("/assignments/<int:aid>/delete", methods=["POST"])
@login_required
def delete_assignment(aid):
    db = get_db()
    db.execute(
        "DELETE FROM assignments WHERE id=? AND user_id=?",
        (aid, session["user_id"]),
    )
    db.commit()
    flash("Assignment deleted.", "info")
    return redirect(url_for("assignments"))


@app.route("/assignments/<int:aid>/status", methods=["POST"])
@login_required
def update_status(aid):
    new_status = request.form.get("status")
    if new_status not in ("pending", "in_progress", "completed"):
        return jsonify({"error": "Invalid status"}), 400

    db = get_db()
    db.execute(
        "UPDATE assignments SET status=? WHERE id=? AND user_id=?",
        (new_status, aid, session["user_id"]),
    )
    db.commit()
    return jsonify({"ok": True, "status": new_status})


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------

@app.route("/calendar")
@login_required
def calendar():
    db  = get_db()
    uid = session["user_id"]

    rows = db.execute(
        "SELECT id, title, subject, due_date, priority, status FROM assignments WHERE user_id=?",
        (uid,),
    ).fetchall()

    events = [
        {
            "id":       r["id"],
            "title":    f"[{r['subject']}] {r['title']}",
            "subject":  r["subject"],
            "start":    r["due_date"],
            "priority": r["priority"],
            "status":   r["status"],
        }
        for r in rows
    ]

    return render_template(
        "calendar.html",
        user=current_user(),
        events_json=events,
    )


# ---------------------------------------------------------------------------
# Progress
# ---------------------------------------------------------------------------

@app.route("/progress")
@login_required
def progress():
    db  = get_db()
    uid = session["user_id"]

    subjects_raw = db.execute(
        """SELECT subject,
                  COUNT(*) as total,
                  SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) as done
           FROM assignments WHERE user_id=?
           GROUP BY subject ORDER BY subject""",
        (uid,),
    ).fetchall()

    subjects = []
    for s in subjects_raw:
        pct = round(s["done"] / s["total"] * 100) if s["total"] else 0
        subjects.append({"name": s["subject"], "total": s["total"], "done": s["done"], "pct": pct})

    weekly_raw = db.execute(
        """SELECT strftime('%Y-%W', due_date) as week,
                  COUNT(*) as total,
                  SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) as done
           FROM assignments WHERE user_id=?
           GROUP BY week ORDER BY week DESC LIMIT 8""",
        (uid,),
    ).fetchall()

    weekly = [
        {"week": r["week"], "total": r["total"], "done": r["done"]}
        for r in reversed(weekly_raw)
    ]

    priority_raw = db.execute(
        """SELECT priority,
                  COUNT(*) as total,
                  SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) as done
           FROM assignments WHERE user_id=?
           GROUP BY priority""",
        (uid,),
    ).fetchall()

    by_priority = {r["priority"]: {"total": r["total"], "done": r["done"]} for r in priority_raw}

    total     = db.execute("SELECT COUNT(*) FROM assignments WHERE user_id=?", (uid,)).fetchone()[0]
    completed = db.execute("SELECT COUNT(*) FROM assignments WHERE user_id=? AND status='completed'", (uid,)).fetchone()[0]
    overall   = round(completed / total * 100) if total else 0

    return render_template(
        "progress.html",
        user=current_user(),
        subjects=subjects,
        weekly=weekly,
        by_priority=by_priority,
        total=total,
        completed=completed,
        overall=overall,
    )


# ---------------------------------------------------------------------------
# Notifications API
# ---------------------------------------------------------------------------

@app.route("/api/notifications")
@login_required
def notifications():
    db    = get_db()
    uid   = session["user_id"]
    today = date.today().isoformat()
    soon  = (date.today() + timedelta(days=3)).isoformat()

    overdue = db.execute(
        """SELECT id, title, subject, due_date FROM assignments
           WHERE user_id=? AND due_date < ? AND status != 'completed'
           ORDER BY due_date ASC""",
        (uid, today),
    ).fetchall()

    upcoming = db.execute(
        """SELECT id, title, subject, due_date FROM assignments
           WHERE user_id=? AND due_date BETWEEN ? AND ? AND status != 'completed'
           ORDER BY due_date ASC""",
        (uid, today, soon),
    ).fetchall()

    return jsonify(
        {
            "overdue":  [dict(r) for r in overdue],
            "upcoming": [dict(r) for r in upcoming],
        }
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    init_db()
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(debug=debug, port=5000)
