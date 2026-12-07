import os
from datetime import date
from functools import wraps

import mysql.connector
from flask import Flask, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash


app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or os.urandom(32),
    MYSQL_HOST=os.getenv("MYSQL_HOST", "localhost"),
    MYSQL_PORT=int(os.getenv("MYSQL_PORT", "3306")),
    MYSQL_USER=os.getenv("MYSQL_USER", "root"),
    MYSQL_PASSWORD=os.getenv("MYSQL_PASSWORD", ""),
    MYSQL_DATABASE=os.getenv("MYSQL_DATABASE", "db_inventaris_sd"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)


@app.context_processor
def inject_current_year():
    return {"now_year": date.today().year}


def get_db_connection():
    return mysql.connector.connect(
        host=current_app.config["MYSQL_HOST"],
        port=current_app.config["MYSQL_PORT"],
        user=current_app.config["MYSQL_USER"],
        password=current_app.config["MYSQL_PASSWORD"],
        database=current_app.config["MYSQL_DATABASE"],
    )


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("Halaman ini hanya dapat diakses oleh admin.", "warning")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)

    return wrapped_view


@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Username dan password wajib diisi.", "danger")
            return render_template("login.html")

        connection = None
        cursor = None
        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT id, nama_lengkap, username, password, role "
                "FROM users WHERE username = %s",
                (username,),
            )
            user = cursor.fetchone()
        except mysql.connector.Error:
            current_app.logger.exception("Gagal mengakses database saat login")
            flash("Tidak dapat terhubung ke database. Silakan coba lagi.", "danger")
            return render_template("login.html")
        finally:
            if cursor is not None:
                cursor.close()
            if connection is not None and connection.is_connected():
                connection.close()

        if user is None or not check_password_hash(user["password"], password):
            flash("Username atau password salah.", "danger")
            return render_template("login.html")

        session.clear()
        session.update(
            user_id=user["id"],
            nama_lengkap=user["nama_lengkap"],
            username=user["username"],
            role=user["role"],
        )
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    flash("Anda telah keluar.", "success")
    return redirect(url_for("login"))


@app.get("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


@app.get("/admin")
@admin_required
def admin_panel():
    return render_template("admin.html")


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
