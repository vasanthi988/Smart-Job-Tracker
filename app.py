
from flask import Flask, render_template, request, redirect, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32)


# Database connection
def get_db_connection():
    conn = sqlite3.connect("jobs.db")
    conn.row_factory = sqlite3.Row
    return conn


# Login check helper
def is_logged_in():
    return "user_id" in session


# Create database tables and migrate existing database
def init_db():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name TEXT NOT NULL,
            job_role TEXT NOT NULL,
            location TEXT,
            job_type TEXT,
            applied_date TEXT,
            job_url TEXT,
            status TEXT,
            description TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS interviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            application_id INTEGER NOT NULL,
            interview_date TEXT NOT NULL,
            interview_time TEXT,
            interview_type TEXT,
            notes TEXT,
            FOREIGN KEY (application_id)
            REFERENCES applications (id)
            ON DELETE CASCADE
        )
    """)

    # Add user_id column to existing applications table
    columns = conn.execute(
        "PRAGMA table_info(applications)"
    ).fetchall()

    if not any(column["name"] == "user_id" for column in columns):
        conn.execute("""
            ALTER TABLE applications
            ADD COLUMN user_id INTEGER REFERENCES users(id)
        """)

    # Assign existing applications to first registered user
    conn.execute("""
        UPDATE applications
        SET user_id = (SELECT MIN(id) FROM users)
        WHERE user_id IS NULL
          AND EXISTS (SELECT 1 FROM users)
    """)

    conn.commit()
    conn.close()


# Home page
@app.route("/")
def home():
    return render_template("index.html")


# User Registration
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not name or not email:
            flash("Please enter your name and email.")
            return render_template("register.html")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return render_template("register.html")

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()

        try:
            conn.execute("""
                INSERT INTO users (name, email, password)
                VALUES (?, ?, ?)
            """, (name, email, hashed_password))

            conn.commit()
            flash("Registration successful! Please login.")
            return redirect("/login")

        except sqlite3.IntegrityError:
            flash("This email is already registered.")

        finally:
            conn.close()

    return render_template("register.html")


# User Login
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        conn = get_db_connection()

        user = conn.execute("""
            SELECT * FROM users WHERE email = ?
        """, (email,)).fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            flash("Login successful!")
            return redirect("/dashboard")

        flash("Invalid email or password.")

    return render_template("login.html")


# User Logout
@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    flash("You have been logged out successfully.")
    return redirect("/login")


# Dashboard
@app.route("/dashboard")
def dashboard():

    if not is_logged_in():
        flash("Please login to access your dashboard.")
        return redirect("/login")

    conn = get_db_connection()
    user_id = session["user_id"]

    # Logged-in user's applications
    applications = conn.execute("""
        SELECT * FROM applications
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user_id,)).fetchall()

    # Application statistics
    stats = conn.execute("""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN status = 'Applied'
                THEN 1 ELSE 0 END), 0) AS applied,
            COALESCE(SUM(CASE WHEN status = 'Interview'
                THEN 1 ELSE 0 END), 0) AS interviews,
            COALESCE(SUM(CASE WHEN status = 'Selected'
                THEN 1 ELSE 0 END), 0) AS selected,
            COALESCE(SUM(CASE WHEN status = 'Rejected'
                THEN 1 ELSE 0 END), 0) AS rejected
        FROM applications
        WHERE user_id = ?
    """, (user_id,)).fetchone()

    # Monthly application counts
    monthly_data = conn.execute("""
        SELECT
            strftime('%Y-%m', applied_date) AS month,
            COUNT(*) AS total
        FROM applications
        WHERE user_id = ?
          AND applied_date IS NOT NULL
          AND applied_date != ''
        GROUP BY month
        ORDER BY month ASC
    """, (user_id,)).fetchall()

    monthly_labels = [row["month"] for row in monthly_data]
    monthly_counts = [row["total"] for row in monthly_data]

    # Upcoming interviews
    scheduled_interviews = conn.execute("""
        SELECT
            interviews.*,
            applications.company_name,
            applications.job_role
        FROM interviews
        JOIN applications
        ON interviews.application_id = applications.id
        WHERE interviews.interview_date >= date('now')
          AND applications.user_id = ?
        ORDER BY interviews.interview_date ASC,
                 interviews.interview_time ASC
    """, (user_id,)).fetchall()

    # Past interviews
    past_interviews = conn.execute("""
        SELECT
            interviews.*,
            applications.company_name,
            applications.job_role
        FROM interviews
        JOIN applications
        ON interviews.application_id = applications.id
        WHERE interviews.interview_date < date('now')
          AND applications.user_id = ?
        ORDER BY interviews.interview_date DESC
    """, (user_id,)).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        applications=applications,
        stats=stats,
        monthly_labels=monthly_labels,
        monthly_counts=monthly_counts,
        scheduled_interviews=scheduled_interviews,
        past_interviews=past_interviews
    )


# Add Application
@app.route("/add-application", methods=["GET", "POST"])
def add_application():

    if not is_logged_in():
        return redirect("/login")

    if request.method == "POST":
        conn = get_db_connection()

        conn.execute("""
            INSERT INTO applications
            (company_name, job_role, location, job_type,
             applied_date, job_url, status, description, user_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            request.form["company_name"],
            request.form["job_role"],
            request.form["location"],
            request.form["job_type"],
            request.form["applied_date"],
            request.form["job_url"],
            request.form["status"],
            request.form["description"],
            session["user_id"]
        ))

        conn.commit()
        conn.close()

        flash("Application added successfully!")
        return redirect("/dashboard")

    return render_template("add_application.html")


# Edit Application
@app.route("/edit-application/<int:id>", methods=["GET", "POST"])
def edit_application(id):

    if not is_logged_in():
        return redirect("/login")

    conn = get_db_connection()
    user_id = session["user_id"]

    application = conn.execute("""
        SELECT * FROM applications
        WHERE id = ? AND user_id = ?
    """, (id, user_id)).fetchone()

    if application is None:
        conn.close()
        return "Application not found", 404

    if request.method == "POST":

        conn.execute("""
            UPDATE applications
            SET company_name = ?,
                job_role = ?,
                location = ?,
                job_type = ?,
                applied_date = ?,
                job_url = ?,
                status = ?,
                description = ?
            WHERE id = ? AND user_id = ?
        """, (
            request.form["company_name"],
            request.form["job_role"],
            request.form["location"],
            request.form["job_type"],
            request.form["applied_date"],
            request.form["job_url"],
            request.form["status"],
            request.form["description"],
            id,
            user_id
        ))

        conn.commit()
        conn.close()

        flash("Application updated successfully!")
        return redirect("/dashboard")

    conn.close()

    return render_template(
        "edit_application.html",
        application=application
    )


# Delete Application
@app.route("/delete-application/<int:id>", methods=["POST"])
def delete_application(id):

    if not is_logged_in():
        return redirect("/login")

    conn = get_db_connection()

    conn.execute("""
        DELETE FROM applications
        WHERE id = ? AND user_id = ?
    """, (id, session["user_id"]))

    conn.commit()
    conn.close()

    flash("Application deleted successfully!")
    return redirect("/dashboard")


# Add Interview
@app.route("/add-interview", methods=["GET", "POST"])
def add_interview():

    if not is_logged_in():
        return redirect("/login")

    conn = get_db_connection()
    user_id = session["user_id"]

    applications = conn.execute("""
        SELECT * FROM applications
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user_id,)).fetchall()

    if request.method == "POST":

        application = conn.execute("""
            SELECT id FROM applications
            WHERE id = ? AND user_id = ?
        """, (
            request.form["application_id"],
            user_id
        )).fetchone()

        if not application:
            conn.close()
            flash("Invalid application selected.")
            return redirect("/add-interview")

        conn.execute("""
            INSERT INTO interviews
            (application_id, interview_date, interview_time,
             interview_type, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (
            request.form["application_id"],
            request.form["interview_date"],
            request.form["interview_time"],
            request.form["interview_type"],
            request.form["notes"]
        ))

        conn.commit()
        conn.close()

        flash("Interview scheduled successfully!")
        return redirect("/dashboard")

    conn.close()

    return render_template(
        "add_interview.html",
        applications=applications
    )


# Edit Interview
@app.route("/edit-interview/<int:id>", methods=["GET", "POST"])
def edit_interview(id):

    if not is_logged_in():
        return redirect("/login")

    conn = get_db_connection()
    user_id = session["user_id"]

    # Check interview belongs to logged-in user
    interview = conn.execute("""
        SELECT interviews.*
        FROM interviews
        JOIN applications
        ON interviews.application_id = applications.id
        WHERE interviews.id = ?
          AND applications.user_id = ?
    """, (id, user_id)).fetchone()

    if interview is None:
        conn.close()
        return "Interview not found", 404

    # Only show this user's applications
    applications = conn.execute("""
        SELECT * FROM applications
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user_id,)).fetchall()

    if request.method == "POST":

        # Verify selected application belongs to user
        application = conn.execute("""
            SELECT id FROM applications
            WHERE id = ? AND user_id = ?
        """, (
            request.form["application_id"],
            user_id
        )).fetchone()

        if not application:
            conn.close()
            flash("Invalid application selected.")
            return redirect(f"/edit-interview/{id}")

        conn.execute("""
            UPDATE interviews
            SET application_id = ?,
                interview_date = ?,
                interview_time = ?,
                interview_type = ?,
                notes = ?
            WHERE id = ?
        """, (
            request.form["application_id"],
            request.form["interview_date"],
            request.form["interview_time"],
            request.form["interview_type"],
            request.form["notes"],
            id
        ))

        conn.commit()
        conn.close()

        flash("Interview updated successfully!")
        return redirect("/dashboard")

    conn.close()

    return render_template(
        "edit_interview.html",
        interview=interview,
        applications=applications
    )


# Delete Interview
@app.route("/delete-interview/<int:id>", methods=["POST"])
def delete_interview(id):

    if not is_logged_in():
        return redirect("/login")

    conn = get_db_connection()
    user_id = session["user_id"]

    # Delete only if interview belongs to logged-in user
    conn.execute("""
        DELETE FROM interviews
        WHERE id = ?
          AND application_id IN (
              SELECT id FROM applications
              WHERE user_id = ?
          )
    """, (id, user_id))

    conn.commit()
    conn.close()

    flash("Interview deleted successfully!")
    return redirect("/dashboard")


# Start Application
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
