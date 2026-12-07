import os
import uuid
from datetime import date
from functools import wraps

import mysql.connector
from flask import Flask, abort, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash


KATEGORI_BARANG = ("Elektronik", "Seni & Musik", "Olahraga")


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


def query_db(query, params=(), one=False):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, params)
        return cursor.fetchone() if one else cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        if connection.is_connected():
            connection.close()


def execute_db(query, params=()):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(query, params)
        connection.commit()
        return cursor.rowcount
    except mysql.connector.Error:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection.is_connected():
            connection.close()


def parse_barang_form():
    nama_barang = request.form.get("nama_barang", "").strip()
    kategori = request.form.get("kategori", "")
    lokasi_id = request.form.get("lokasi_id", "")
    try:
        lokasi_id = int(lokasi_id)
        stok_total = int(request.form.get("stok_total", ""))
        kondisi_baik = int(request.form.get("kondisi_baik", ""))
        kondisi_rusak_ringan = int(request.form.get("kondisi_rusak_ringan", ""))
        kondisi_rusak_berat = int(request.form.get("kondisi_rusak_berat", ""))
    except (TypeError, ValueError):
        return None, "Lokasi dan jumlah stok harus diisi dengan angka yang valid."

    if not nama_barang:
        return None, "Nama barang wajib diisi."
    if len(nama_barang) > 150:
        return None, "Nama barang maksimal 150 karakter."
    if kategori not in KATEGORI_BARANG:
        return None, "Kategori barang tidak valid."
    if min(lokasi_id, stok_total, kondisi_baik, kondisi_rusak_ringan, kondisi_rusak_berat) < 0:
        return None, "Jumlah stok tidak boleh bernilai negatif."
    if kondisi_baik + kondisi_rusak_ringan + kondisi_rusak_berat != stok_total:
        return None, "Total kondisi fisik harus sama dengan stok total."

    return {
        "nama_barang": nama_barang,
        "kategori": kategori,
        "lokasi_id": lokasi_id,
        "stok_total": stok_total,
        "kondisi_baik": kondisi_baik,
        "kondisi_rusak_ringan": kondisi_rusak_ringan,
        "kondisi_rusak_berat": kondisi_rusak_berat,
    }, None


def location_exists(lokasi_id):
    return query_db("SELECT id FROM lokasi WHERE id = %s", (lokasi_id,), one=True) is not None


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


@app.get("/lokasi")
@login_required
def lokasi():
    try:
        locations = query_db(
            "SELECT l.id, l.nama_ruangan, l.keterangan, "
            "COUNT(DISTINCT b.nama_barang) AS jumlah_jenis_barang "
            "FROM lokasi l LEFT JOIN barang b ON b.lokasi_id = l.id "
            "GROUP BY l.id, l.nama_ruangan, l.keterangan "
            "ORDER BY l.nama_ruangan"
        )
    except mysql.connector.Error:
        current_app.logger.exception("Gagal memuat daftar lokasi")
        flash("Daftar lokasi gagal dimuat. Silakan coba lagi.", "danger")
        locations = []
    return render_template("lokasi.html", locations=locations)


@app.post("/lokasi/tambah")
@admin_required
def tambah_lokasi():
    nama_ruangan = request.form.get("nama_ruangan", "").strip()
    keterangan = request.form.get("keterangan", "").strip() or None
    if not nama_ruangan:
        flash("Nama ruangan wajib diisi.", "danger")
        return redirect(url_for("lokasi"))
    if len(nama_ruangan) > 120:
        flash("Nama ruangan maksimal 120 karakter.", "danger")
        return redirect(url_for("lokasi"))

    try:
        execute_db(
            "INSERT INTO lokasi (nama_ruangan, keterangan) VALUES (%s, %s)",
            (nama_ruangan, keterangan),
        )
        flash("Lokasi berhasil ditambahkan.", "success")
    except mysql.connector.IntegrityError:
        flash("Nama lokasi tersebut sudah digunakan.", "danger")
    except mysql.connector.Error:
        current_app.logger.exception("Gagal menambahkan lokasi")
        flash("Lokasi gagal ditambahkan. Silakan coba lagi.", "danger")
    return redirect(url_for("lokasi"))


@app.post("/lokasi/<int:lokasi_id>/edit")
@admin_required
def edit_lokasi(lokasi_id):
    nama_ruangan = request.form.get("nama_ruangan", "").strip()
    keterangan = request.form.get("keterangan", "").strip() or None
    if not nama_ruangan:
        flash("Nama ruangan wajib diisi.", "danger")
        return redirect(url_for("lokasi"))
    if len(nama_ruangan) > 120:
        flash("Nama ruangan maksimal 120 karakter.", "danger")
        return redirect(url_for("lokasi"))

    try:
        if query_db("SELECT id FROM lokasi WHERE id = %s", (lokasi_id,), one=True) is None:
            abort(404)
        execute_db(
            "UPDATE lokasi SET nama_ruangan = %s, keterangan = %s WHERE id = %s",
            (nama_ruangan, keterangan, lokasi_id),
        )
        flash("Lokasi berhasil diperbarui.", "success")
    except mysql.connector.IntegrityError:
        flash("Nama lokasi tersebut sudah digunakan.", "danger")
    except mysql.connector.Error:
        current_app.logger.exception("Gagal memperbarui lokasi")
        flash("Lokasi gagal diperbarui. Silakan coba lagi.", "danger")
    return redirect(url_for("lokasi"))


@app.post("/lokasi/<int:lokasi_id>/hapus")
@admin_required
def hapus_lokasi(lokasi_id):
    try:
        if query_db("SELECT id FROM lokasi WHERE id = %s", (lokasi_id,), one=True) is None:
            abort(404)
        execute_db("DELETE FROM lokasi WHERE id = %s", (lokasi_id,))
        flash("Lokasi berhasil dihapus.", "success")
    except mysql.connector.IntegrityError:
        flash("Lokasi tidak dapat dihapus karena masih digunakan oleh barang.", "danger")
    except mysql.connector.Error:
        current_app.logger.exception("Gagal menghapus lokasi")
        flash("Lokasi gagal dihapus. Silakan coba lagi.", "danger")
    return redirect(url_for("lokasi"))


@app.get("/barang")
@login_required
def barang():
    search = request.args.get("q", "").strip()
    kategori = request.args.get("kategori", "")
    lokasi_filter = request.args.get("lokasi_id", "")
    conditions = []
    params = []

    if search:
        conditions.append("(b.nama_barang LIKE %s OR b.kode_barang LIKE %s)")
        params.extend((f"%{search}%", f"%{search}%"))
    if kategori in KATEGORI_BARANG:
        conditions.append("b.kategori = %s")
        params.append(kategori)

    if lokasi_filter:
        try:
            lokasi_filter = int(lokasi_filter)
            conditions.append("b.lokasi_id = %s")
            params.append(lokasi_filter)
        except ValueError:
            lokasi_filter = ""

    sql = (
        "SELECT b.id, b.kode_barang, b.nama_barang, b.kategori, b.lokasi_id, "
        "l.nama_ruangan, b.stok_total, b.stok_tersedia, b.kondisi_baik, "
        "b.kondisi_rusak_ringan, b.kondisi_rusak_berat "
        "FROM barang b JOIN lokasi l ON l.id = b.lokasi_id"
    )
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY b.created_at DESC, b.id DESC"

    try:
        items = query_db(sql, tuple(params))
        locations = query_db("SELECT id, nama_ruangan FROM lokasi ORDER BY nama_ruangan")
    except mysql.connector.Error:
        current_app.logger.exception("Gagal memuat data inventaris")
        flash("Data inventaris gagal dimuat. Silakan coba lagi.", "danger")
        items = []
        try:
            locations = query_db("SELECT id, nama_ruangan FROM lokasi ORDER BY nama_ruangan")
        except mysql.connector.Error:
            current_app.logger.exception("Gagal memuat pilihan lokasi barang")
            locations = []

    return render_template(
        "barang.html",
        items=items,
        locations=locations,
        categories=KATEGORI_BARANG,
        search=search,
        selected_category=kategori,
        selected_location=str(lokasi_filter),
    )


@app.post("/barang/tambah")
@admin_required
def tambah_barang():
    item, error = parse_barang_form()
    if error:
        flash(error, "danger")
        return redirect(url_for("barang"))
    try:
        if not location_exists(item["lokasi_id"]):
            flash("Lokasi yang dipilih tidak ditemukan.", "danger")
            return redirect(url_for("barang"))

        connection = get_db_connection()
        cursor = None
        try:
            cursor = connection.cursor()
            temporary_code = "TMP-" + uuid.uuid4().hex
            cursor.execute(
                "INSERT INTO barang (kode_barang, nama_barang, kategori, lokasi_id, "
                "stok_total, stok_tersedia, kondisi_baik, kondisi_rusak_ringan, kondisi_rusak_berat) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    temporary_code,
                    item["nama_barang"],
                    item["kategori"],
                    item["lokasi_id"],
                    item["stok_total"],
                    item["stok_total"],
                    item["kondisi_baik"],
                    item["kondisi_rusak_ringan"],
                    item["kondisi_rusak_berat"],
                ),
            )
            barang_id = cursor.lastrowid
            kode_barang = f"BRG-{barang_id:03d}"
            cursor.execute(
                "UPDATE barang SET kode_barang = %s WHERE id = %s",
                (kode_barang, barang_id),
            )
            connection.commit()
        except mysql.connector.Error:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            if connection.is_connected():
                connection.close()
        flash(f"Barang berhasil ditambahkan dengan kode {kode_barang}.", "success")
    except mysql.connector.IntegrityError:
        flash("Barang gagal ditambahkan karena data terkait tidak valid atau kode sudah digunakan.", "danger")
    except mysql.connector.Error:
        current_app.logger.exception("Gagal menambahkan barang")
        flash("Barang gagal ditambahkan. Silakan coba lagi.", "danger")
    return redirect(url_for("barang"))


@app.post("/barang/<int:barang_id>/edit")
@admin_required
def edit_barang(barang_id):
    item, error = parse_barang_form()
    if error:
        flash(error, "danger")
        return redirect(url_for("barang"))

    try:
        existing = query_db(
            "SELECT stok_total, stok_tersedia FROM barang WHERE id = %s",
            (barang_id,),
            one=True,
        )
        if existing is None:
            abort(404)
        if not location_exists(item["lokasi_id"]):
            flash("Lokasi yang dipilih tidak ditemukan.", "danger")
            return redirect(url_for("barang"))

        jumlah_dipinjam = existing["stok_total"] - existing["stok_tersedia"]
        if item["stok_total"] < jumlah_dipinjam:
            flash("Stok total tidak boleh lebih kecil dari jumlah barang yang sedang dipinjam.", "danger")
            return redirect(url_for("barang"))

        execute_db(
            "UPDATE barang SET nama_barang = %s, kategori = %s, lokasi_id = %s, "
            "stok_total = %s, stok_tersedia = %s, kondisi_baik = %s, "
            "kondisi_rusak_ringan = %s, kondisi_rusak_berat = %s WHERE id = %s",
            (
                item["nama_barang"],
                item["kategori"],
                item["lokasi_id"],
                item["stok_total"],
                item["stok_total"] - jumlah_dipinjam,
                item["kondisi_baik"],
                item["kondisi_rusak_ringan"],
                item["kondisi_rusak_berat"],
                barang_id,
            ),
        )
        flash("Data barang berhasil diperbarui.", "success")
    except mysql.connector.Error:
        current_app.logger.exception("Gagal memperbarui barang")
        flash("Data barang gagal diperbarui. Silakan coba lagi.", "danger")
    return redirect(url_for("barang"))


@app.post("/barang/<int:barang_id>/hapus")
@admin_required
def hapus_barang(barang_id):
    try:
        if query_db("SELECT id FROM barang WHERE id = %s", (barang_id,), one=True) is None:
            abort(404)
        execute_db("DELETE FROM barang WHERE id = %s", (barang_id,))
        flash("Barang berhasil dihapus.", "success")
    except mysql.connector.IntegrityError:
        flash("Barang tidak dapat dihapus karena memiliki riwayat peminjaman.", "danger")
    except mysql.connector.Error:
        current_app.logger.exception("Gagal menghapus barang")
        flash("Barang gagal dihapus. Silakan coba lagi.", "danger")
    return redirect(url_for("barang"))


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
