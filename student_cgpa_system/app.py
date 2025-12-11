# app.py

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, send_file, make_response
)
import sqlite3
import os
from io import BytesIO
from xhtml2pdf import pisa

from model_utils import (
    calculate_semester_gpa,
    calculate_overall_cgpa,
    required_gpa_for_target,
    placement_eligibility
)

app = Flask(__name__)
app.secret_key = "student_cgpa_secret_key"


# ---------- DB HELPERS (for login) ----------

DB_PATH = "users.db"


def init_user_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


init_user_db()


def get_user_by_email(email):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id, name, email, password FROM users WHERE email = ?", (email,))
    row = cur.fetchone()
    conn.close()
    return row


def create_user(name, email, password):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users(name, email, password) VALUES (?, ?, ?)",
        (name, email, password),
    )
    conn.commit()
    conn.close()


# ---------- LOGIN REQUIRED DECORATOR ----------

from functools import wraps


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return wrapper


# ---------- ROUTES: AUTH ----------

@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("semester"))
    return redirect(url_for("login"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    error = None
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        pw = request.form.get("password")

        if not name or not email or not pw:
            error = "All fields are required."
        else:
            existing = get_user_by_email(email)
            if existing:
                error = "Email already registered. Please login."
            else:
                create_user(name, email, pw)
                return redirect(url_for("login"))

    return render_template("signup.html", error=error)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        email = request.form.get("email")
        pw = request.form.get("password")

        user = get_user_by_email(email)
        if user and user[3] == pw:
            session["user_id"] = user[0]
            session["user_name"] = user[1]
            return redirect(url_for("semester"))
        else:
            error = "Invalid email or password."

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- ROUTES: SEMESTER GPA ----------

@app.route("/semester", methods=["GET", "POST"])
@login_required
def semester():
    gpa = None
    results = []
    performance = None
    motivation = {}

    if request.method == "POST":
        subjects, marks, credits, passmarks = [], [], [], []

        for i in range(1, 9):  # 8 subjects
            s = request.form.get(f"subject{i}")
            m = request.form.get(f"marks{i}")
            c = request.form.get(f"credit{i}")
            p = request.form.get(f"pass{i}")

            if s and m and c and p:
                subjects.append(s)
                marks.append(float(m))
                credits.append(float(c))
                passmarks.append(float(p))

        gpa, results, performance, motivation = calculate_semester_gpa(
            marks, credits, passmarks, subjects
        )

        # store in session so we can generate PDF
        session["last_report"] = {
            "gpa": gpa,
            "results": results,
            "performance": performance,
            "motivation": motivation,
            "user": session.get("user_name", "")
        }

    return render_template(
        "semester.html",
        gpa=gpa,
        results=results,
        performance=performance,
        motivation=motivation,
    )


# ---------- ROUTES: CGPA TRACKER & GRAPHS ----------

@app.route("/cgpa_tracker", methods=["GET", "POST"])
@login_required
def cgpa_tracker():
    overall_cgpa = None
    sem_gpas = []
    sem_credits = []
    if request.method == "POST":
        for i in range(1, 9):
            g = request.form.get(f"sem_gpa{i}")
            c = request.form.get(f"sem_credit{i}")
            if g and c:
                sem_gpas.append(float(g))
                sem_credits.append(float(c))

        overall_cgpa = calculate_overall_cgpa(sem_gpas, sem_credits)

    # pass data to chart (even if empty arrays)
    return render_template(
        "cgpa_tracker.html",
        overall_cgpa=overall_cgpa,
        sem_gpas=sem_gpas,
        sem_credits=sem_credits,
    )


# ---------- ROUTES: TARGET CGPA PREDICTION ----------

@app.route("/target", methods=["GET", "POST"])
@login_required
def target():
    result = None
    impossible = False
    if request.method == "POST":
        current_cgpa = float(request.form.get("current_cgpa") or 0)
        completed_credits = float(request.form.get("completed_credits") or 0)
        target_cgpa = float(request.form.get("target_cgpa") or 0)
        total_credits = float(request.form.get("total_credits") or 0)

        required = required_gpa_for_target(
            current_cgpa, completed_credits, target_cgpa, total_credits
        )
        if required is None:
            impossible = True
        else:
            result = required

    return render_template("target.html", result=result, impossible=impossible)


# ---------- ROUTES: PLACEMENT ELIGIBILITY ----------

@app.route("/placement", methods=["GET", "POST"])
@login_required
def placement():
    eligible = None
    message = None
    if request.method == "POST":
        cgpa = float(request.form.get("cgpa") or 0)
        backlog = request.form.get("backlog") == "yes"
        eligible, message = placement_eligibility(cgpa, backlog)

    return render_template("placement.html", eligible=eligible, message=message)


# ---------- ROUTES: PDF REPORT ----------

def render_pdf_from_html(html):
    pdf = BytesIO()
    pisa.CreatePDF(BytesIO(html.encode("utf-8")), dest=pdf)
    pdf.seek(0)
    return pdf


@app.route("/report")
@login_required
def report():
    data = session.get("last_report")
    return render_template("report.html", data=data)


@app.route("/download_report")
@login_required
def download_report():
    data = session.get("last_report")
    if not data:
        return redirect(url_for("semester"))

    html = render_template("report_pdf.html", data=data)
    pdf = render_pdf_from_html(html)

    return send_file(
        pdf,
        as_attachment=True,
        download_name="semester_report.pdf",
        mimetype="application/pdf",
    )


if __name__ == "__main__":
    app.run(debug=True)
