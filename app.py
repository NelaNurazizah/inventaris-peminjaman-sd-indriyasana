import os
import uuid
from datetime import date
from functools import wraps
from io import BytesIO
from zipfile import BadZipFile

import mysql.connector
from flask import Flask, abort, current_app, flash, redirect, render_template, request, send_file, session, url_for
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils.exceptions import InvalidFileException
from werkzeug.security import check_password_hash, generate_password_hash


KATEGORI_BARANG = ("Elektronik", "Seni & Musik", "Olahraga")
JABATAN_PEMINJAM = ("Guru Kelas", "Guru Mapel", "Pembina Ekskul", "Staf", "siswa")
KONDISI_KEMBALI = ("Baik", "Rusak Ringan", "Rusak Berat")
EXCEL_BARANG_HEADERS = (
    "nama_barang",
    "kategori",
    "nama_ruangan",
    "stok_total",
    "kondisi_rusak_ringan",
    "kondisi_rusak_berat",
)
MAX_STOK_BARANG = 4294967295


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
    return {"now_year": date.today().year, "today_date": date.today()}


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


def parse_tanggal(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def parse_excel_integer(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        number = value
    elif isinstance(value, float) and value.is_integer():
        number = int(value)
    else:
        return None
    return number if 0 <= number <= MAX_STOK_BARANG else None


def parse_peminjaman_form():
    try:
        barang_id = int(request.form.get("barang_id", ""))
        jumlah_pinjam = int(request.form.get("jumlah_pinjam", ""))
    except (TypeError, ValueError):
        return None, "Barang dan jumlah pinjam harus diisi dengan benar."

    nama_peminjam = request.form.get("nama_peminjam", "").strip()
    jabatan_peminjam = request.form.get("jabatan_peminjam", "")
    tanggal_pinjam = parse_tanggal(request.form.get("tanggal_pinjam", ""))
    keperluan = request.form.get("keperluan", "").strip()

    if barang_id <= 0 or jumlah_pinjam <= 0:
        return None, "Pilih barang dan masukkan jumlah pinjam minimal 1."
    if not nama_peminjam or len(nama_peminjam) > 120:
        return None, "Nama peminjam wajib diisi dan maksimal 120 karakter."
    if jabatan_peminjam not in JABATAN_PEMINJAM:
        return None, "Jabatan peminjam tidak valid."
    if tanggal_pinjam is None:
        return None, "Tanggal pinjam tidak valid."
    if not keperluan:
        return None, "Keperluan peminjaman wajib diisi."

    return {
        "barang_id": barang_id,
        "jumlah_pinjam": jumlah_pinjam,
        "nama_peminjam": nama_peminjam,
        "jabatan_peminjam": jabatan_peminjam,
        "tanggal_pinjam": tanggal_pinjam,
        "keperluan": keperluan,
    }, None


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
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


@app.errorhandler(403)
def forbidden(error):
    return render_template("403.html"), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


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
    try:
        summary = query_db(
            "SELECT COUNT(DISTINCT nama_barang) AS total_jenis, "
            "COALESCE(SUM(stok_total), 0) AS total_unit, "
            "COALESCE(SUM(kondisi_baik), 0) AS kondisi_baik, "
            "COALESCE(SUM(kondisi_rusak_ringan), 0) AS kondisi_rusak_ringan, "
            "COALESCE(SUM(kondisi_rusak_berat), 0) AS kondisi_rusak_berat, "
            "COALESCE(SUM(kondisi_rusak_ringan + kondisi_rusak_berat), 0) AS perlu_perbaikan "
            "FROM barang",
            one=True,
        )
        borrowed = query_db(
            "SELECT COALESCE(SUM(jumlah_pinjam), 0) AS jumlah "
            "FROM peminjaman WHERE status = 'Dipinjam'",
            one=True,
        )
        top_items = query_db(
            "SELECT b.nama_barang, b.kode_barang, COUNT(p.id) AS frekuensi_pinjam "
            "FROM barang b JOIN peminjaman p ON p.barang_id = b.id "
            "GROUP BY b.id, b.nama_barang, b.kode_barang "
            "ORDER BY frekuensi_pinjam DESC, b.nama_barang ASC LIMIT 5"
        )
        recent_transactions = query_db(
            "SELECT p.kode_transaksi, p.nama_peminjam, p.jabatan_peminjam, "
            "p.jumlah_pinjam, p.tanggal_pinjam, p.status, p.kondisi_kembali, "
            "b.nama_barang, b.kode_barang "
            "FROM peminjaman p JOIN barang b ON b.id = p.barang_id "
            "ORDER BY p.id DESC LIMIT 5"
        )
    except mysql.connector.Error:
        current_app.logger.exception("Gagal memuat ringkasan dashboard")
        flash("Data dashboard gagal dimuat. Silakan coba lagi.", "danger")
        summary = {
            "total_jenis": 0,
            "total_unit": 0,
            "kondisi_baik": 0,
            "kondisi_rusak_ringan": 0,
            "kondisi_rusak_berat": 0,
            "perlu_perbaikan": 0,
        }
        borrowed = {"jumlah": 0}
        top_items = []
        recent_transactions = []

    return render_template(
        "dashboard.html",
        summary={key: int(value or 0) for key, value in summary.items()},
        borrowed_units=int(borrowed["jumlah"] or 0),
        top_labels=[item["nama_barang"] for item in top_items],
        top_values=[int(item["frekuensi_pinjam"] or 0) for item in top_items],
        recent_transactions=recent_transactions,
    )


@app.get("/admin")
@admin_required
def admin_panel():
    try:
        users = query_db(
            "SELECT id, nama_lengkap, username, role FROM users ORDER BY nama_lengkap"
        )
    except mysql.connector.Error:
        current_app.logger.exception("Gagal memuat daftar akun")
        flash("Daftar akun gagal dimuat. Silakan coba lagi.", "danger")
        users = []
    return render_template("admin.html", users=users)


@app.post("/admin/tambah")
@admin_required
def tambah_akun():
    nama_lengkap = request.form.get("nama_lengkap", "").strip()
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    konfirmasi_password = request.form.get("konfirmasi_password", "")
    role = request.form.get("role", "")

    if not all((nama_lengkap, username, password, konfirmasi_password, role)):
        flash("Semua kolom wajib diisi.", "danger")
        return redirect(url_for("admin_panel"))
    if len(nama_lengkap) > 120:
        flash("Nama lengkap maksimal 120 karakter.", "danger")
        return redirect(url_for("admin_panel"))
    if len(username) > 50:
        flash("Username maksimal 50 karakter.", "danger")
        return redirect(url_for("admin_panel"))
    if role not in ("admin", "kepsek"):
        flash("Role akun tidak valid.", "danger")
        return redirect(url_for("admin_panel"))
    if len(password) < 6:
        flash("Password minimal 6 karakter.", "danger")
        return redirect(url_for("admin_panel"))
    if password != konfirmasi_password:
        flash("Konfirmasi password tidak cocok.", "danger")
        return redirect(url_for("admin_panel"))

    try:
        existing_user = query_db(
            "SELECT id FROM users WHERE username = %s",
            (username,),
            one=True,
        )
        if existing_user is not None:
            flash("Username tersebut sudah digunakan.", "danger")
            return redirect(url_for("admin_panel"))
        execute_db(
            "INSERT INTO users (nama_lengkap, username, password, role) "
            "VALUES (%s, %s, %s, %s)",
            (nama_lengkap, username, generate_password_hash(password), role),
        )
    except mysql.connector.IntegrityError:
        flash("Username tersebut sudah digunakan.", "danger")
        return redirect(url_for("admin_panel"))
    except mysql.connector.Error:
        current_app.logger.exception("Gagal menambahkan akun")
        flash("Akun gagal ditambahkan. Silakan coba lagi.", "danger")
        return redirect(url_for("admin_panel"))

    flash("Akun berhasil ditambahkan.", "success")
    return redirect(url_for("admin_panel"))


@app.post("/admin/<int:user_id>/edit")
@admin_required
def edit_akun(user_id):
    nama_lengkap = request.form.get("nama_lengkap", "").strip()
    if not nama_lengkap:
        flash("Nama lengkap wajib diisi.", "danger")
        return redirect(url_for("admin_panel"))
    if len(nama_lengkap) > 120:
        flash("Nama lengkap maksimal 120 karakter.", "danger")
        return redirect(url_for("admin_panel"))

    try:
        user = query_db("SELECT id FROM users WHERE id = %s", (user_id,), one=True)
        if user is None:
            flash("Akun yang akan diperbarui tidak ditemukan.", "danger")
            return redirect(url_for("admin_panel"))
        execute_db(
            "UPDATE users SET nama_lengkap = %s WHERE id = %s",
            (nama_lengkap, user_id),
        )
    except mysql.connector.Error:
        current_app.logger.exception("Gagal memperbarui nama akun")
        flash("Nama akun gagal diperbarui. Silakan coba lagi.", "danger")
        return redirect(url_for("admin_panel"))

    if session.get("user_id") == user_id:
        session["nama_lengkap"] = nama_lengkap
    flash("Nama akun berhasil diperbarui.", "success")
    return redirect(url_for("admin_panel"))


@app.post("/admin/<int:user_id>/password")
@admin_required
def ganti_password_akun(user_id):
    password_baru = request.form.get("password_baru", "")
    konfirmasi_password = request.form.get("konfirmasi_password", "")
    if len(password_baru) < 6:
        flash("Password baru minimal 6 karakter.", "danger")
        return redirect(url_for("admin_panel"))
    if password_baru != konfirmasi_password:
        flash("Konfirmasi password tidak cocok.", "danger")
        return redirect(url_for("admin_panel"))

    try:
        user = query_db("SELECT id FROM users WHERE id = %s", (user_id,), one=True)
        if user is None:
            flash("Akun yang akan diubah password-nya tidak ditemukan.", "danger")
            return redirect(url_for("admin_panel"))
        execute_db(
            "UPDATE users SET password = %s WHERE id = %s",
            (generate_password_hash(password_baru), user_id),
        )
    except mysql.connector.Error:
        current_app.logger.exception("Gagal mengganti password akun")
        flash("Password gagal diganti. Silakan coba lagi.", "danger")
        return redirect(url_for("admin_panel"))

    flash("Password akun berhasil diganti.", "success")
    return redirect(url_for("admin_panel"))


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


@app.get("/barang/template-excel")
@login_required
def template_excel_barang():
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Template Inventaris"
    worksheet.append(EXCEL_BARANG_HEADERS)
    worksheet.append(
        ("Contoh Barang", "Elektronik", "Ruang Guru", 10, 1, 0)
    )
    for cell in worksheet[1]:
        cell.font = Font(bold=True)
    worksheet.freeze_panes = "A2"

    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return send_file(
        output,
        as_attachment=True,
        download_name="template_import_barang.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.post("/barang/import")
@admin_required
def import_barang_excel():
    uploaded_file = request.files.get("file")
    if uploaded_file is None or not uploaded_file.filename:
        flash("Pilih file Excel yang akan diimpor.", "danger")
        return redirect(url_for("barang"))
    if not uploaded_file.filename.lower().endswith(".xlsx"):
        flash("File import harus berformat .xlsx.", "danger")
        return redirect(url_for("barang"))

    workbook = None
    parsed_rows = []
    skipped_rows = 0
    has_data = False
    try:
        workbook = load_workbook(uploaded_file.stream, read_only=True, data_only=True)
        worksheet = workbook.active
        header_row = next(
            worksheet.iter_rows(min_row=1, max_row=1, values_only=True),
            (),
        )
        headers = tuple(
            str(value).strip() if value is not None else ""
            for value in header_row
        )
        while headers and not headers[-1]:
            headers = headers[:-1]
        if headers != EXCEL_BARANG_HEADERS:
            flash("Header kolom tidak sesuai. Gunakan template Excel yang disediakan.", "danger")
            return redirect(url_for("barang"))

        for row in worksheet.iter_rows(min_row=2, values_only=True):
            values = tuple(row[:len(EXCEL_BARANG_HEADERS)])
            values += (None,) * (len(EXCEL_BARANG_HEADERS) - len(values))
            if all(
                value is None or (isinstance(value, str) and not value.strip())
                for value in values
            ):
                continue
            has_data = True

            nama_barang = values[0].strip() if isinstance(values[0], str) else ""
            kategori = values[1].strip() if isinstance(values[1], str) else ""
            nama_ruangan = values[2].strip() if isinstance(values[2], str) else ""
            stok_total = parse_excel_integer(values[3])
            kondisi_rusak_ringan = parse_excel_integer(values[4])
            kondisi_rusak_berat = parse_excel_integer(values[5])
            if (
                not nama_barang
                or len(nama_barang) > 150
                or kategori not in KATEGORI_BARANG
                or not nama_ruangan
                or len(nama_ruangan) > 120
                or stok_total is None
                or kondisi_rusak_ringan is None
                or kondisi_rusak_berat is None
                or kondisi_rusak_ringan + kondisi_rusak_berat > stok_total
            ):
                skipped_rows += 1
                continue

            parsed_rows.append(
                (
                    nama_barang,
                    kategori,
                    nama_ruangan,
                    stok_total,
                    kondisi_rusak_ringan,
                    kondisi_rusak_berat,
                )
            )
    except (BadZipFile, InvalidFileException, OSError, ValueError):
        flash("File Excel tidak valid atau rusak.", "danger")
        return redirect(url_for("barang"))
    finally:
        if workbook is not None:
            workbook.close()

    if not has_data:
        flash("File Excel tidak berisi baris data untuk diimpor.", "warning")
        return redirect(url_for("barang"))
    if not parsed_rows:
        flash(
            f"Import selesai: 0 barang berhasil diimpor, {skipped_rows} baris dilewati.",
            "warning",
        )
        return redirect(url_for("barang"))

    connection = None
    cursor = None
    imported_rows = 0
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        connection.start_transaction()
        cursor.execute("SELECT id, nama_ruangan FROM lokasi")
        location_ids = {
            location["nama_ruangan"].strip().casefold(): location["id"]
            for location in cursor.fetchall()
        }

        for row in parsed_rows:
            nama_barang, kategori, nama_ruangan, stok_total, rusak_ringan, rusak_berat = row
            lokasi_id = location_ids.get(nama_ruangan.casefold())
            if lokasi_id is None:
                skipped_rows += 1
                continue

            temporary_code = "TMP-" + uuid.uuid4().hex
            kondisi_baik = stok_total - rusak_ringan - rusak_berat
            cursor.execute(
                "INSERT INTO barang (kode_barang, nama_barang, kategori, lokasi_id, "
                "stok_total, stok_tersedia, kondisi_baik, kondisi_rusak_ringan, "
                "kondisi_rusak_berat) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    temporary_code,
                    nama_barang,
                    kategori,
                    lokasi_id,
                    stok_total,
                    stok_total,
                    kondisi_baik,
                    rusak_ringan,
                    rusak_berat,
                ),
            )
            barang_id = cursor.lastrowid
            cursor.execute(
                "UPDATE barang SET kode_barang = %s WHERE id = %s",
                (f"BRG-{barang_id:03d}", barang_id),
            )
            imported_rows += 1
        connection.commit()
    except mysql.connector.Error:
        if connection is not None:
            connection.rollback()
        current_app.logger.exception("Gagal mengimpor data barang dari Excel")
        flash("Import gagal dan tidak ada perubahan yang disimpan. Silakan coba lagi.", "danger")
        return redirect(url_for("barang"))
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()

    category = "warning" if skipped_rows else "success"
    flash(
        f"Import selesai: {imported_rows} barang berhasil diimpor, "
        f"{skipped_rows} baris dilewati.",
        category,
    )
    return redirect(url_for("barang"))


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


@app.get("/peminjaman")
@login_required
def peminjaman():
    try:
        transactions = query_db(
            "SELECT p.id, p.kode_transaksi, p.barang_id, b.kode_barang, b.nama_barang, "
            "p.nama_peminjam, p.jabatan_peminjam, p.jumlah_pinjam, p.keperluan, "
            "p.tanggal_pinjam, p.tanggal_kembali, p.status, p.kondisi_kembali, p.catatan "
            "FROM peminjaman p JOIN barang b ON b.id = p.barang_id "
            "ORDER BY CASE WHEN p.status = 'Dipinjam' THEN 0 ELSE 1 END, "
            "p.tanggal_pinjam DESC, p.id DESC"
        )
        borrowable_items = query_db(
            "SELECT id, kode_barang, nama_barang, stok_tersedia "
            "FROM barang WHERE stok_tersedia > 0 ORDER BY nama_barang"
        )
    except mysql.connector.Error:
        current_app.logger.exception("Gagal memuat data transaksi peminjaman")
        flash("Data transaksi gagal dimuat. Silakan coba lagi.", "danger")
        transactions = []
        borrowable_items = []

    return render_template(
        "peminjaman.html",
        active_transactions=[row for row in transactions if row["status"] == "Dipinjam"],
        returned_transactions=[row for row in transactions if row["status"] == "Dikembalikan"],
        borrowable_items=borrowable_items,
        jabatan_peminjam=JABATAN_PEMINJAM,
        today=date.today().isoformat(),
    )


@app.post("/peminjaman/tambah")
@admin_required
def tambah_peminjaman():
    data, error = parse_peminjaman_form()
    if error:
        flash(error, "danger")
        return redirect(url_for("peminjaman"))

    connection = None
    cursor = None
    kode_transaksi = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        connection.start_transaction()

        cursor.execute(
            "SELECT id FROM users WHERE role = 'admin' ORDER BY id LIMIT 1 FOR UPDATE"
        )
        if cursor.fetchone() is None:
            connection.rollback()
            flash("Akun admin tidak ditemukan. Transaksi tidak dapat dibuat.", "danger")
            return redirect(url_for("peminjaman"))

        cursor.execute(
            "SELECT stok_tersedia FROM barang WHERE id = %s FOR UPDATE",
            (data["barang_id"],),
        )
        item = cursor.fetchone()
        if item is None:
            connection.rollback()
            flash("Barang yang dipilih tidak ditemukan.", "danger")
            return redirect(url_for("peminjaman"))
        if item["stok_tersedia"] <= 0:
            connection.rollback()
            flash("Barang tersebut sedang tidak tersedia untuk dipinjam.", "warning")
            return redirect(url_for("peminjaman"))
        if data["jumlah_pinjam"] > item["stok_tersedia"]:
            connection.rollback()
            flash(
                f"Jumlah pinjam melebihi stok tersedia ({item['stok_tersedia']}).",
                "danger",
            )
            return redirect(url_for("peminjaman"))

        tanggal_kode = date.today().strftime("%Y%m%d")
        prefix_kode = f"TRX-{tanggal_kode}-"
        cursor.execute(
            "SELECT kode_transaksi FROM peminjaman WHERE kode_transaksi LIKE %s",
            (prefix_kode + "%",),
        )
        kode_hari_ini = cursor.fetchall()
        nomor_terakhir = max(
            (
                int(row["kode_transaksi"].rsplit("-", 1)[1])
                for row in kode_hari_ini
                if row["kode_transaksi"].rsplit("-", 1)[-1].isdigit()
            ),
            default=0,
        )
        kode_transaksi = f"{prefix_kode}{nomor_terakhir + 1:03d}"

        cursor.execute(
            "UPDATE barang SET stok_tersedia = stok_tersedia - %s WHERE id = %s",
            (data["jumlah_pinjam"], data["barang_id"]),
        )
        cursor.execute(
            "INSERT INTO peminjaman "
            "(kode_transaksi, barang_id, nama_peminjam, jabatan_peminjam, jumlah_pinjam, "
            "keperluan, tanggal_pinjam, status) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, 'Dipinjam')",
            (
                kode_transaksi,
                data["barang_id"],
                data["nama_peminjam"],
                data["jabatan_peminjam"],
                data["jumlah_pinjam"],
                data["keperluan"],
                data["tanggal_pinjam"],
            ),
        )
        connection.commit()
        flash(f"Peminjaman berhasil dicatat dengan kode {kode_transaksi}.", "success")
    except mysql.connector.Error:
        if connection is not None:
            connection.rollback()
        current_app.logger.exception("Gagal membuat transaksi peminjaman")
        flash("Transaksi peminjaman gagal disimpan. Silakan coba lagi.", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()

    return redirect(url_for("peminjaman"))


@app.post("/peminjaman/<int:transaksi_id>/kembali")
@admin_required
def proses_pengembalian(transaksi_id):
    tanggal_kembali = parse_tanggal(request.form.get("tanggal_kembali", ""))
    kondisi_kembali = request.form.get("kondisi_kembali", "")
    catatan = request.form.get("catatan", "").strip() or None
    if tanggal_kembali is None:
        flash("Tanggal kembali tidak valid.", "danger")
        return redirect(url_for("peminjaman"))
    if kondisi_kembali not in KONDISI_KEMBALI:
        flash("Kondisi barang saat kembali tidak valid.", "danger")
        return redirect(url_for("peminjaman"))

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        connection.start_transaction()
        cursor.execute(
            "SELECT p.status, p.barang_id, p.jumlah_pinjam, p.tanggal_pinjam, "
            "b.stok_total, b.stok_tersedia, b.kondisi_baik "
            "FROM peminjaman p JOIN barang b ON b.id = p.barang_id "
            "WHERE p.id = %s FOR UPDATE",
            (transaksi_id,),
        )
        transaction = cursor.fetchone()
        if transaction is None:
            connection.rollback()
            abort(404)
        if transaction["status"] != "Dipinjam":
            connection.rollback()
            flash("Transaksi ini sudah diproses sebelumnya.", "warning")
            return redirect(url_for("peminjaman"))
        if tanggal_kembali < transaction["tanggal_pinjam"]:
            connection.rollback()
            flash("Tanggal kembali tidak boleh sebelum tanggal pinjam.", "danger")
            return redirect(url_for("peminjaman"))

        jumlah = transaction["jumlah_pinjam"]
        jumlah_sedang_dipinjam = transaction["stok_total"] - transaction["stok_tersedia"]
        if jumlah > jumlah_sedang_dipinjam:
            connection.rollback()
            flash("Stok barang tidak konsisten. Pengembalian belum dapat diproses.", "danger")
            return redirect(url_for("peminjaman"))
        if kondisi_kembali != "Baik" and transaction["kondisi_baik"] < jumlah:
            connection.rollback()
            flash(
                "Jumlah kondisi baik tidak mencukupi untuk mencatat seluruh barang kembali dalam kondisi rusak.",
                "danger",
            )
            return redirect(url_for("peminjaman"))

        jumlah_rusak_ringan = jumlah if kondisi_kembali == "Rusak Ringan" else 0
        jumlah_rusak_berat = jumlah if kondisi_kembali == "Rusak Berat" else 0
        jumlah_dari_baik = jumlah if kondisi_kembali != "Baik" else 0
        cursor.execute(
            "UPDATE barang SET stok_tersedia = stok_tersedia + %s, "
            "kondisi_baik = kondisi_baik - %s, "
            "kondisi_rusak_ringan = kondisi_rusak_ringan + %s, "
            "kondisi_rusak_berat = kondisi_rusak_berat + %s "
            "WHERE id = %s",
            (
                jumlah,
                jumlah_dari_baik,
                jumlah_rusak_ringan,
                jumlah_rusak_berat,
                transaction["barang_id"],
            ),
        )
        cursor.execute(
            "UPDATE peminjaman SET status = 'Dikembalikan', tanggal_kembali = %s, "
            "kondisi_kembali = %s, catatan = %s "
            "WHERE id = %s AND status = 'Dipinjam'",
            (tanggal_kembali, kondisi_kembali, catatan, transaksi_id),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            flash("Status transaksi berubah. Muat ulang halaman lalu coba kembali.", "warning")
            return redirect(url_for("peminjaman"))

        connection.commit()
        flash("Pengembalian berhasil diproses dan stok telah diperbarui.", "success")
    except mysql.connector.Error:
        if connection is not None:
            connection.rollback()
        current_app.logger.exception("Gagal memproses pengembalian barang")
        flash("Pengembalian gagal diproses. Silakan coba lagi.", "danger")
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()

    return redirect(url_for("peminjaman"))


@app.get("/laporan")
@login_required
def laporan():
    jenis = request.args.get("jenis", "inventaris")
    if jenis not in ("inventaris", "peminjaman"):
        abort(400)

    tanggal_mulai_raw = request.args.get("tanggal_mulai", "").strip()
    tanggal_akhir_raw = request.args.get("tanggal_akhir", "").strip()
    tanggal_mulai = parse_tanggal(tanggal_mulai_raw) if tanggal_mulai_raw else None
    tanggal_akhir = parse_tanggal(tanggal_akhir_raw) if tanggal_akhir_raw else None
    valid_period = True
    if tanggal_mulai_raw and tanggal_mulai is None:
        flash("Tanggal mulai laporan tidak valid.", "danger")
        valid_period = False
    if tanggal_akhir_raw and tanggal_akhir is None:
        flash("Tanggal akhir laporan tidak valid.", "danger")
        valid_period = False
    if tanggal_mulai and tanggal_akhir and tanggal_mulai > tanggal_akhir:
        flash("Tanggal mulai tidak boleh melewati tanggal akhir.", "danger")
        valid_period = False

    locations = []
    inventory = []
    transactions = []
    report_failed = not valid_period
    if valid_period:
        try:
            if jenis == "inventaris":
                locations = query_db(
                    "SELECT l.id, l.nama_ruangan, l.keterangan, "
                    "COUNT(DISTINCT b.nama_barang) AS jumlah_jenis_barang, "
                    "COALESCE(SUM(b.stok_total), 0) AS jumlah_unit "
                    "FROM lokasi l LEFT JOIN barang b ON b.lokasi_id = l.id "
                    "GROUP BY l.id, l.nama_ruangan, l.keterangan "
                    "ORDER BY l.nama_ruangan"
                )
                inventory = query_db(
                    "SELECT b.kode_barang, b.nama_barang, b.kategori, l.nama_ruangan, "
                    "b.stok_total, b.stok_tersedia, b.kondisi_baik, "
                    "b.kondisi_rusak_ringan, b.kondisi_rusak_berat "
                    "FROM barang b JOIN lokasi l ON l.id = b.lokasi_id "
                    "ORDER BY l.nama_ruangan, b.nama_barang"
                )
            else:
                filters = []
                params = []
                if tanggal_mulai:
                    filters.append("p.tanggal_pinjam >= %s")
                    params.append(tanggal_mulai)
                if tanggal_akhir:
                    filters.append("p.tanggal_pinjam <= %s")
                    params.append(tanggal_akhir)
                sql = (
                    "SELECT p.kode_transaksi, p.nama_peminjam, p.jabatan_peminjam, "
                    "p.jumlah_pinjam, p.keperluan, p.tanggal_pinjam, p.tanggal_kembali, "
                    "p.status, p.kondisi_kembali, p.catatan, b.kode_barang, b.nama_barang "
                    "FROM peminjaman p JOIN barang b ON b.id = p.barang_id"
                )
                if filters:
                    sql += " WHERE " + " AND ".join(filters)
                sql += " ORDER BY p.tanggal_pinjam DESC, p.id DESC"
                transactions = query_db(sql, tuple(params))
        except mysql.connector.Error:
            current_app.logger.exception("Gagal memuat laporan")
            flash("Laporan gagal dimuat. Silakan coba lagi.", "danger")
            report_failed = True

    return render_template(
        "laporan.html",
        jenis=jenis,
        tanggal_mulai=tanggal_mulai_raw,
        tanggal_akhir=tanggal_akhir_raw,
        locations=locations,
        inventory=inventory,
        transactions=transactions,
        report_failed=report_failed,
        printed_at=date.today(),
    )


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
