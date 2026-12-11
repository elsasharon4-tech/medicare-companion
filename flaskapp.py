import os
import smtplib
import sqlite3
from datetime import datetime
from email.message import EmailMessage
from functools import wraps
from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, abort)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-key-not-for-production")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "medicare.db")


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        )
    """)
    # NEW: add an email column to an existing users table (a "migration")
    columns = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "email" not in columns:
        conn.execute("ALTER TABLE users ADD COLUMN email TEXT")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            dose TEXT NOT NULL,
            time TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS dose_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER NOT NULL,
            log_date TEXT NOT NULL,
            taken_at TEXT NOT NULL,
            UNIQUE (medicine_id, log_date),
            FOREIGN KEY (medicine_id) REFERENCES medicines (id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS family_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            family_id INTEGER NOT NULL,
            UNIQUE (patient_id, family_id),
            FOREIGN KEY (patient_id) REFERENCES users (id),
            FOREIGN KEY (family_id) REFERENCES users (id)
        )
    """)
    # NEW: remembers which missed doses were already emailed today
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reminders_sent (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER NOT NULL,
            log_date TEXT NOT NULL,
            UNIQUE (medicine_id, log_date),
            FOREIGN KEY (medicine_id) REFERENCES medicines (id)
        )
    """)
    conn.commit()
    conn.close()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


# NEW: sends one email. Returns True if it worked, False if not.
def send_email(to_address, subject, body):
    mail_user = os.environ.get("MAIL_USER")
    mail_password = os.environ.get("MAIL_PASSWORD")
    if not mail_user or not mail_password:
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = mail_user
    msg["To"] = to_address
    msg.set_content(body)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as server:
            server.login(mail_user, mail_password)
            server.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError):
        return False


def get_schedule(conn, user_id):
    """Return today's medicines for a user, each with a status."""
    now = datetime.now()
    today_str = now.date().isoformat()
    now_hm = now.strftime("%H:%M")

    rows = conn.execute("""
        SELECT m.id, m.name, m.dose, m.time, d.taken_at
        FROM medicines m
        LEFT JOIN dose_logs d
               ON d.medicine_id = m.id AND d.log_date = ?
        WHERE m.user_id = ?
        ORDER BY m.time
    """, (today_str, user_id)).fetchall()

    schedule = []
    for r in rows:
        if r["taken_at"]:
            status = "Taken"
        elif r["time"] < now_hm:
            status = "Missed"
        else:
            status = "Pending"
        schedule.append({
            "id": r["id"], "name": r["name"], "dose": r["dose"],
            "time": r["time"], "taken_at": r["taken_at"], "status": status,
        })
    return schedule, today_str


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        email = request.form.get("email", "").strip()

        if not username or len(password) < 6:
            flash("Enter a username and a password of at least 6 characters.")
            return render_template("register.html")
        if email and "@" not in email:
            flash("That email address doesn't look right.")
            return render_template("register.html")

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (username, password_hash, email) VALUES (?, ?, ?)",
                (username, generate_password_hash(password), email or None),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            flash("That username is already taken.")
            return render_template("register.html")
        finally:
            conn.close()

        flash("Account created. Please log in.")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("home"))

        flash("Wrong username or password.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# NEW: a user adds or changes their own email address
@app.route("/account", methods=["GET", "POST"])
@login_required
def account():
    conn = get_db()
    if request.method == "POST":
        email = request.form["email"].strip()
        if email and "@" not in email:
            flash("That email address doesn't look right.")
        else:
            conn.execute(
                "UPDATE users SET email = ? WHERE id = ?",
                (email or None, session["user_id"]),
            )
            conn.commit()
            flash("Email saved." if email else "Email removed.")
    user = conn.execute(
        "SELECT username, email FROM users WHERE id = ?", (session["user_id"],)
    ).fetchone()
    conn.close()
    return render_template("account.html", user=user)


@app.route("/add", methods=["GET", "POST"])
@login_required
def add_medicine():
    if request.method == "POST":
        name = request.form["name"]
        dose = request.form["dose"]
        time = request.form["time"]

        conn = get_db()
        conn.execute(
            "INSERT INTO medicines (user_id, name, dose, time) VALUES (?, ?, ?, ?)",
            (session["user_id"], name, dose, time),
        )
        conn.commit()
        conn.close()
        return redirect(url_for("show_medicines"))
    return render_template("add_medicine.html")


@app.route("/medicines")
@login_required
def show_medicines():
    conn = get_db()
    medicines = conn.execute(
        "SELECT * FROM medicines WHERE user_id = ? ORDER BY time",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return render_template("medicines.html", medicines=medicines)


@app.route("/delete/<int:medicine_id>", methods=["POST"])
@login_required
def delete_medicine(medicine_id):
    conn = get_db()
    owned = "(SELECT id FROM medicines WHERE id = ? AND user_id = ?)"
    params = (medicine_id, session["user_id"])
    conn.execute(f"DELETE FROM dose_logs WHERE medicine_id IN {owned}", params)
    conn.execute(f"DELETE FROM reminders_sent WHERE medicine_id IN {owned}", params)
    conn.execute(
        "DELETE FROM medicines WHERE id = ? AND user_id = ?",
        (medicine_id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("show_medicines"))


@app.route("/today")
@login_required
def today():
    conn = get_db()
    schedule, today_str = get_schedule(conn, session["user_id"])
    conn.close()
    return render_template("today.html", medicines=schedule, today=today_str)


@app.route("/take/<int:medicine_id>", methods=["POST"])
@login_required
def take_medicine(medicine_id):
    conn = get_db()
    owned = conn.execute(
        "SELECT id FROM medicines WHERE id = ? AND user_id = ?",
        (medicine_id, session["user_id"]),
    ).fetchone()
    if owned:
        now = datetime.now()
        conn.execute(
            "INSERT OR IGNORE INTO dose_logs (medicine_id, log_date, taken_at) "
            "VALUES (?, ?, ?)",
            (medicine_id, now.date().isoformat(), now.strftime("%H:%M")),
        )
        conn.commit()
    conn.close()
    return redirect(url_for("today"))


# NEW: email the family about today's missed doses
@app.route("/send_reminders", methods=["POST"])
@login_required
def send_reminders():
    conn = get_db()
    schedule, today_str = get_schedule(conn, session["user_id"])

    # missed doses that haven't been emailed yet today
    missed = []
    for m in schedule:
        if m["status"] != "Missed":
            continue
        already = conn.execute(
            "SELECT 1 FROM reminders_sent WHERE medicine_id = ? AND log_date = ?",
            (m["id"], today_str),
        ).fetchone()
        if not already:
            missed.append(m)

    if not missed:
        conn.close()
        flash("No new missed doses to report.")
        return redirect(url_for("today"))

    recipients = conn.execute("""
        SELECT u.email
        FROM family_links f JOIN users u ON u.id = f.family_id
        WHERE f.patient_id = ? AND u.email IS NOT NULL AND u.email != ''
    """, (session["user_id"],)).fetchall()

    if not recipients:
        conn.close()
        flash("None of your family members have added an email address yet.")
        return redirect(url_for("today"))

    lines = "\n".join(
        f"- {m['name']} ({m['dose']}), due at {m['time']}" for m in missed
    )
    body = (
        f"Hello,\n\n"
        f"{session['username']} has not marked these medicines as taken "
        f"today ({today_str}):\n\n{lines}\n\n"
        f"This message was sent by MediCare Companion."
    )

    sent = 0
    for r in recipients:
        if send_email(r["email"], f"Missed medicine: {session['username']}", body):
            sent += 1

    if sent:
        for m in missed:
            conn.execute(
                "INSERT OR IGNORE INTO reminders_sent (medicine_id, log_date) "
                "VALUES (?, ?)",
                (m["id"], today_str),
            )
        conn.commit()
        flash(f"Reminder sent to {sent} family member(s).")
    else:
        flash("Could not send the email. Check the mail settings in the terminal.")
    conn.close()
    return redirect(url_for("today"))


@app.route("/share", methods=["GET", "POST"])
@login_required
def share():
    conn = get_db()
    if request.method == "POST":
        username = request.form["username"].strip()
        person = conn.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()
        if not person:
            flash("No user with that username.")
        elif person["id"] == session["user_id"]:
            flash("You can't share with yourself.")
        else:
            conn.execute(
                "INSERT OR IGNORE INTO family_links (patient_id, family_id) "
                "VALUES (?, ?)",
                (session["user_id"], person["id"]),
            )
            conn.commit()
            flash(f"Shared your schedule with {username}.")

    members = conn.execute("""
        SELECT u.id, u.username
        FROM family_links f JOIN users u ON u.id = f.family_id
        WHERE f.patient_id = ?
    """, (session["user_id"],)).fetchall()
    conn.close()
    return render_template("share.html", members=members)


@app.route("/unshare/<int:family_id>", methods=["POST"])
@login_required
def unshare(family_id):
    conn = get_db()
    conn.execute(
        "DELETE FROM family_links WHERE patient_id = ? AND family_id = ?",
        (session["user_id"], family_id),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("share"))


@app.route("/family")
@login_required
def family():
    conn = get_db()
    patients = conn.execute("""
        SELECT u.id, u.username
        FROM family_links f JOIN users u ON u.id = f.patient_id
        WHERE f.family_id = ?
    """, (session["user_id"],)).fetchall()
    conn.close()
    return render_template("family.html", patients=patients)


@app.route("/family/<int:patient_id>")
@login_required
def family_patient(patient_id):
    conn = get_db()
    allowed = conn.execute(
        "SELECT 1 FROM family_links WHERE patient_id = ? AND family_id = ?",
        (patient_id, session["user_id"]),
    ).fetchone()
    if not allowed:
        conn.close()
        abort(403)

    patient = conn.execute(
        "SELECT username FROM users WHERE id = ?", (patient_id,)
    ).fetchone()
    schedule, today_str = get_schedule(conn, patient_id)
    conn.close()
    return render_template("family_patient.html", patient=patient,
                           medicines=schedule, today=today_str)


init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5001)