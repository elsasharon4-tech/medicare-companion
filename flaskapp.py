import sqlite3
from functools import wraps
from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "change-this-to-any-long-random-text"  # signs the login cookie
DATABASE = "medicare.db"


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


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        if not username or len(password) < 6:
            flash("Enter a username and a password of at least 6 characters.")
            return render_template("register.html")

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, generate_password_hash(password)),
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
    conn.execute(
        "DELETE FROM medicines WHERE id = ? AND user_id = ?",
        (medicine_id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("show_medicines"))


init_db()
app.run(debug=True, port=5001)