# app.py
import os
import sqlite3
import sys
from flask import Flask, request, session, redirect, render_template, g
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "users.db")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "replace-this-with-a-real-secret")  # set FLASK_SECRET in env for prod

# DEVELOPMENT ONLY: define admin email
ADMIN_EMAIL = "admin@example.com"

# ---- DB helpers ----
def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

def init_db():
    """Create users table if it doesn't exist."""
    with sqlite3.connect(DATABASE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()

def find_user_by_email(email):
    cur = get_db().execute("SELECT * FROM users WHERE email = ?", (email,))
    return cur.fetchone()

def create_user(email, password):
    try:
        db = get_db()
        db.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)",
                   (email, generate_password_hash(password)))
        db.commit()
        return True
    except sqlite3.IntegrityError:
        return False

def update_password_for_user(email, new_password):
    db = get_db()
    db.execute("UPDATE users SET password_hash = ? WHERE email = ?",
               (generate_password_hash(new_password), email))
    db.commit()

# ---- Routes ----
@app.route("/")
def home():
    return redirect("/login")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "GET":
        return render_template("signup.html")

    email = request.form["email"].strip().lower()
    password = request.form["password"]

    if find_user_by_email(email):
        return "<p>User already exists!</p>"

    success = create_user(email, password)
    if success:
        return "<p>Signed up! <a href='/login'>Login here</a></p>"
    else:
        return "<p>Could not create user (maybe email already taken).</p>"

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    email = request.form["email"].strip().lower()
    password = request.form["password"]

    user = find_user_by_email(email)
    if user and check_password_hash(user["password_hash"], password):
        session["user"] = email
        return f"<p>Welcome, {email}! <a href='/dashboard'>Go to dashboard</a></p>"
    return "<p>Invalid login!</p>"

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/login")
    return render_template("dashboard.html", user=session["user"])

@app.route("/logout")
def logout():
    session.clear()
    return "<p>Logged out. <a href='/login'>Login again</a></p>"

@app.route("/change-password", methods=["GET", "POST"])
def change_password():
    if "user" not in session:
        return redirect("/login")

    if request.method == "GET":
        return render_template("change_password.html")

    email = session["user"]
    current_password = request.form["current_password"]
    new_password = request.form["new_password"]

    user = find_user_by_email(email)
    if not user:
        return "<p>User not found (strange).</p>"
    if not check_password_hash(user["password_hash"], current_password):
        return "<p>Current password is incorrect.</p>"

    update_password_for_user(email, new_password)
    return "<p>Password updated successfully! <a href='/dashboard'>Back</a></p>"

@app.route("/admin/users")
def admin_users():
    # simple dev check
    if "user" not in session or session["user"] != ADMIN_EMAIL:
        return "<p>Access denied. Only admin can see this page.</p>"

    db = get_db()
    cur = db.execute("SELECT email, created_at FROM users ORDER BY created_at DESC")
    users_list = cur.fetchall()
    return render_template("admin_users.html", users=users_list)


# ---- CLI helper to init DB ----
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "initdb":
        init_db()
        print("Initialized DB at", DATABASE)
        sys.exit(0)

    if not os.path.exists(DATABASE):
        init_db()
        print("Created DB because it didn't exist:", DATABASE)

    app.run(debug=True)
