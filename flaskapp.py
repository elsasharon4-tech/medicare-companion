from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)

medicines = []  # temporary storage (we'll use a database later)

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/add", methods=["GET", "POST"])
def add_medicine():
    if request.method == "POST":
        name = request.form["name"]
        dose = request.form["dose"]
        time = request.form["time"]
        medicines.append({"name": name, "dose": dose, "time": time})
        return redirect(url_for("show_medicines"))
    return render_template("add_medicine.html")

@app.route("/medicines")
def show_medicines():
    return render_template("medicines.html", medicines=medicines)

app.run(debug=True)