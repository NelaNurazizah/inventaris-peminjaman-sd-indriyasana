# Sistem Inventaris dan Peminjaman Barang SD Indriyasana

Aplikasi web untuk mencatat lokasi penyimpanan, inventaris barang, transaksi peminjaman dan pengembalian, ringkasan dashboard, serta laporan yang siap dicetak atau disimpan sebagai PDF.

## Fitur

- Login dengan role **Admin** dan **Kepala Sekolah**.
- Manajemen lokasi dan data inventaris; Kepala Sekolah memiliki akses baca saja.
- Import inventaris dari Excel (.xlsx) dengan template unduhan, validasi data, dan pembuatan kode barang otomatis.
- Pencarian barang berdasarkan nama/kode serta filter kategori dan lokasi.
- Peminjaman dan pengembalian dengan pembaruan stok otomatis serta pencatatan kondisi barang.
- Dashboard KPI, grafik kondisi aset, grafik barang yang sering dipinjam, dan transaksi terbaru.
- Laporan inventaris/lokasi atau riwayat peminjaman dengan filter tanggal dan tata letak cetak.
- Halaman kesalahan khusus untuk akses ditolak (403) dan halaman tidak ditemukan (404).

## Teknologi

- Python 3.10 atau lebih baru
- Flask
- MySQL melalui `mysql-connector-python`
- `openpyxl` untuk membaca dan membuat template Excel
- Bootstrap 5 dan Bootstrap Icons
- Chart.js
- Werkzeug password hashing

## Menyiapkan MySQL dengan XAMPP

1. Pasang dan jalankan **MySQL** dari XAMPP Control Panel. Pastikan port MySQL (umumnya `3306`) tidak sedang digunakan layanan lain.
2. Buat database dan tabel dengan mengimpor [`schema.sql`](./schema.sql):
   - Buka phpMyAdmin, pilih **Import**, pilih `schema.sql`, lalu jalankan.
   - Alternatifnya, jalankan `mysql -u root -p < schema.sql` dari **Command Prompt (CMD)** jika MySQL CLI tersedia di `PATH`.
3. Konfigurasi aplikasi. Nilai bawaan adalah host `localhost`, port `3306`, user `root`, password kosong, dan database `db_inventaris_sd`. Jika konfigurasi XAMPP berbeda, set variabel lingkungan sebelum menjalankan aplikasi:

   ```powershell
   $env:MYSQL_HOST = "localhost"
   $env:MYSQL_PORT = "3306"
   $env:MYSQL_USER = "root"
   $env:MYSQL_PASSWORD = ""
   $env:MYSQL_DATABASE = "db_inventaris_sd"
   $env:SECRET_KEY = "ganti-dengan-kunci-rahasia-acak"
   ```

## Instalasi dan menjalankan aplikasi

Jalankan perintah berikut dari folder proyek di PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Buka <http://127.0.0.1:5000> di browser. Jika PowerShell menolak aktivasi virtualenv, gunakan langsung `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` lalu `.\.venv\Scripts\python.exe app.py`.

## Akun demo

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Kepala Sekolah | `kepsek` | `kepsek123` |

Akun tersebut disimpan dengan hash password di database. Kredensial ini hanya untuk demo/pengembangan; ganti kredensial dan gunakan `SECRET_KEY` rahasia sebelum aplikasi dipakai di lingkungan produksi.

## Cetak laporan

Buka menu **Laporan**, pilih jenis laporan dan—untuk riwayat peminjaman—rentang tanggal, lalu pilih **Cetak / Simpan PDF**. Pada dialog cetak browser, pilih **Save as PDF** untuk menyimpan berkas.
