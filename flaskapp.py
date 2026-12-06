import sqlite3
from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)
DATABASE = "medicare.db"


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row  # lets us use m.name in templates
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            dose TEXT NOT NULL,
            time TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/add", methods=["GET", "POST"])
def add_medicine():
    if request.method == "POST":
        name = request.form["name"]
        dose = request.form["dose"]
        time = request.form["time"]

        conn = get_db()
        conn.execute(
            "INSERT INTO medicines (name, dose, time) VALUES (?, ?, ?)",
            (name, dose, time),
        )
        conn.commit()
        conn.close()
        return redirect(url_for("show_medicines"))
    return render_template("add_medicine.html")


@app.route("/medicines")
def show_medicines():
    conn = get_db()
    medicines = conn.execute("SELECT * FROM medicines ORDER BY time").fetchall()
    conn.close()
    return render_template("medicines.html", medicines=medicines)


@app.route("/delete/<int:medicine_id>")
def delete_medicine(medicine_id):
    conn = get_db()
    conn.execute("DELETE FROM medicines WHERE id = ?", (medicine_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("show_medicines"))


init_db()
app.run(debug=True)