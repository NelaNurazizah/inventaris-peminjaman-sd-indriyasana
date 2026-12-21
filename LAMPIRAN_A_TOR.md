# LAMPIRAN A — RINCIAN SISTEM DAN GAMBARAN APLIKASI

## 1. Identitas Kerja Praktik

- **Judul:** Pembuatan Aplikasi Inventaris dan Peminjaman Barang Menggunakan Metode Design Science Research di SD Indriyasana
- **Nama / NIM:** Nela Nurazizah / 301230029
- **Program Studi / Universitas:** Teknik Informatika, Fakultas Teknologi Informasi, Universitas Bale Bandung (UNIBBA)
- **Dosen Pembimbing:** Yusuf Muharam, S.Kom., M.Kom.
- **Lokasi KP:** SD Indriyasana (Yayasan Dharma Ibu Jawa Barat), Jl. Laswi No. 56 B, Kec. Baleendah, Kab. Bandung
- **Kepala Sekolah:** Sonya Kurnianingsih, S.Pd
- **Pembimbing Lapangan:** Regina Foresta Rossie
- **Periode:** 12 Minggu

## 2. Latar Belakang dan Ringkasan Hasil Observasi

SD Indriyasana memiliki banyak ruangan dan sarana prasarana penunjang kegiatan belajar mengajar, seperti proyektor, laptop, perangkat seni dan musik, serta perlengkapan olahraga. Berdasarkan observasi lapangan dan wawancara awal, barang fasilitas bersama masih disimpan menumpuk dan tercampur di laboratorium komputer tanpa penanggung jawab yang jelas. Peminjaman barang juga hanya dicatat secara lisan, sehingga riwayat penggunaan sulit dilacak dan pernah menyebabkan barang hilang tanpa jejak pertanggungjawaban.

Pengelolaan yang berjalan belum mencatat kondisi fisik barang secara terstruktur, baik kondisi **Baik**, **Rusak Ringan**, maupun **Rusak Berat**. Sekolah juga belum memiliki laporan rekapitulasi aset yang dapat digunakan Kepala Sekolah untuk melihat jumlah barang, lokasi penyimpanan, stok tersedia, kondisi fisik, serta riwayat peminjaman dalam satu dokumen yang mudah dibaca dan dicetak.

Untuk menjawab kebutuhan tersebut, dikembangkan aplikasi berbasis web yang membatasi akses berdasarkan peran pengguna, mencatat inventaris dan transaksi peminjaman, memperbarui stok secara otomatis, menjaga riwayat kondisi barang, serta menyajikan dashboard dan laporan rekapitulasi.

## 3. Tujuan Kerja Praktik

1. Mengembangkan aplikasi inventaris barang berbasis web untuk mencatat identitas barang, kategori, lokasi penyimpanan, jumlah stok, dan kondisi fisik aset.
2. Menyediakan pencatatan peminjaman dan pengembalian barang yang terstruktur, termasuk identitas peminjam, jabatan, keperluan, tanggal, jumlah, status, kondisi kembali, dan catatan.
3. Mengotomatisasi pembaruan stok tersedia serta perubahan kondisi fisik barang pada saat transaksi peminjaman dan pengembalian diproses.
4. Membatasi hak akses antara Staf Tata Usaha sebagai pengelola transaksi dan Kepala Sekolah sebagai pengguna dengan akses baca.
5. Menyediakan dashboard analitis dan laporan rekapitulasi inventaris maupun peminjaman yang dapat ditampilkan atau dicetak melalui fitur pencetakan browser.

## 4. Gambaran Aplikasi dan Rincian Fitur Sistem

### 4.1 Spesifikasi Teknologi dan Basis Data

Aplikasi dibangun menggunakan **Python dengan kerangka kerja Flask**. Koneksi data menggunakan **mysql-connector-python** dan basis data **MySQL/MariaDB**. Antarmuka menggunakan **Jinja2**, **Bootstrap 5.3.3**, **Bootstrap Icons 1.11.3**, serta **CSS khusus** pada `static/css/style.css`. Dashboard menggunakan **Chart.js 4.4.7** untuk menampilkan grafik kondisi aset dan barang yang paling sering dipinjam. Aplikasi juga memanfaatkan sesi Flask untuk autentikasi, `Werkzeug` untuk pemeriksaan password berbasis hash, dan variabel lingkungan untuk konfigurasi koneksi basis data serta *secret key*.

Basis data yang digunakan adalah `db_inventaris_sd` dengan empat tabel utama:

1. **`users`**
   - `id`: kunci utama bertipe bilangan bulat tanpa tanda dan otomatis bertambah.
   - `nama_lengkap`: nama pengguna.
   - `username`: nama masuk yang bersifat unik.
   - `password`: password dalam format hash.
   - `role`: peran pengguna dengan nilai `admin` atau `kepsek`.

2. **`lokasi`**
   - `id`: kunci utama otomatis.
   - `nama_ruangan`: nama lokasi yang bersifat unik dengan panjang maksimum 120 karakter.
   - `keterangan`: keterangan lokasi bersifat opsional.

3. **`barang`**
   - `id`: kunci utama otomatis.
   - `kode_barang`: kode barang unik.
   - `nama_barang`: nama barang.
   - `kategori`: kategori `Elektronik`, `Seni & Musik`, atau `Olahraga`.
   - `lokasi_id`: hubungan ke tabel `lokasi`; penghapusan lokasi dibatasi apabila masih dipakai barang.
   - `stok_total`: jumlah seluruh unit barang.
   - `stok_tersedia`: jumlah unit yang dapat dipinjam.
   - `kondisi_baik`, `kondisi_rusak_ringan`, dan `kondisi_rusak_berat`: jumlah unit menurut kondisi fisik.
   - `created_at`: waktu pencatatan barang.

4. **`peminjaman`**
   - `id`: kunci utama otomatis.
   - `kode_transaksi`: kode transaksi unik.
   - `barang_id`: hubungan ke tabel `barang`; penghapusan barang dibatasi apabila masih memiliki riwayat peminjaman.
   - `nama_peminjam`, `jabatan_peminjam`, `jumlah_pinjam`, dan `keperluan`.
   - `tanggal_pinjam` dan `tanggal_kembali`.
   - `status`: `Dipinjam` atau `Dikembalikan`.
   - `kondisi_kembali`: `Baik`, `Rusak Ringan`, atau `Rusak Berat`.
   - `catatan`: catatan pengembalian bersifat opsional.

Schema juga telah menyediakan dua akun awal, yaitu `admin` dan `kepsek`, serta empat lokasi awal: Ruang Lab Komputer, Ruang Guru, Ruang Kepala Sekolah, dan Gudang Olahraga.

### 4.2 Manajemen Hak Akses

Aplikasi menggunakan dua peran:

| Fitur dan aksi | `admin` — Staf Tata Usaha | `kepsek` — Kepala Sekolah |
|---|---|---|
| Masuk dan keluar aplikasi | Dapat | Dapat |
| Dashboard | Dapat melihat | Dapat melihat |
| Lokasi | Melihat, menambah, mengubah, dan menghapus | Hanya melihat |
| Inventaris barang | Melihat, mencari/filter, menambah, mengubah, dan menghapus | Hanya melihat serta mencari/filter |
| Peminjaman | Melihat, membuat peminjaman baru, dan memproses pengembalian | Hanya melihat |
| Laporan | Melihat dan mencetak/simpan PDF melalui browser | Melihat dan mencetak/simpan PDF melalui browser |
| Area Admin (`/admin`) | Dapat membuka | Ditolak dengan halaman 403 |

Halaman Dashboard, Lokasi, Inventaris, Peminjaman, dan Laporan dilindungi oleh pemeriksaan sesi. Pengguna yang belum masuk diarahkan ke halaman login. Aksi perubahan data pada Lokasi, Barang, Peminjaman, Pengembalian, dan halaman Area Admin dilindungi pemeriksaan peran `admin`; pengguna `kepsek` yang mencoba membuka aksi tersebut akan menerima respons 403 melalui halaman khusus. Alamat yang tidak ditemukan akan menampilkan halaman 404. Selain itu, pengguna yang sudah masuk akan diarahkan langsung ke Dashboard apabila membuka halaman login.

### 4.3 Rincian Fitur Per Modul

#### a. Modul Autentikasi (`login.html`)

- Halaman login dapat diakses melalui `/` atau `/login`.
- Form meminta `username` dan `password`; kedua field wajib diisi pada sisi browser dan kembali divalidasi pada server.
- Username dipotong spasi di bagian awal dan akhir. Password diperiksa terhadap hash yang tersimpan pada tabel `users`.
- Jika username atau password salah, aplikasi menampilkan pesan “Username atau password salah”.
- Jika basis data tidak dapat diakses, aplikasi menampilkan pesan kegagalan koneksi dan mencatat kesalahan pada log server.
- Setelah berhasil, sesi menyimpan `user_id`, `nama_lengkap`, `username`, dan `role`, lalu pengguna diarahkan ke Dashboard.
- Logout tersedia melalui tombol pada sidebar dan menggunakan rute `POST /logout`; sesi dibersihkan dan pengguna dikembalikan ke halaman login.
- Pesan *flash* ditampilkan sebagai pemberitahuan yang dapat ditutup dan otomatis hilang setelah delapan detik.

#### b. Modul Dashboard Analitis (`dashboard.html`)

Dashboard tersedia untuk kedua peran melalui rute `GET /dashboard`.

Kartu ringkasan yang ditampilkan adalah:

1. **Total Jenis & Unit Barang**: jumlah nama barang unik dan akumulasi `stok_total`.
2. **Barang Sedang Dipinjam**: akumulasi jumlah unit pada transaksi berstatus `Dipinjam`.
3. **Barang Kondisi Baik**: akumulasi unit dengan kondisi baik.
4. **Barang Perlu Perbaikan**: akumulasi unit berstatus rusak ringan dan rusak berat.

Dashboard juga menampilkan:

- Grafik donat **Kelayakan Kondisi Aset** dengan tiga kategori, yaitu Baik, Rusak Ringan, dan Rusak Berat; tooltip menampilkan persentase serta jumlah unit.
- Grafik batang horizontal **Barang Paling Sering Dipinjam** untuk lima barang teratas berdasarkan jumlah transaksi, diurutkan dari frekuensi tertinggi dan dilanjutkan berdasarkan nama barang.
- Tabel lima transaksi peminjaman terbaru, berisi kode transaksi, barang dan kode barang, peminjam dan jabatan, tanggal, jumlah, serta status atau kondisi pengembalian.
- Tombol **Lihat semua** yang menuju halaman Peminjaman.
- Tanggal sistem saat dashboard dibuka.

Jika pengambilan data dashboard gagal, aplikasi menampilkan pesan kegagalan dan mempertahankan nilai ringkasan nol serta daftar kosong agar halaman tetap dapat dibuka.

#### c. Modul Master Lokasi/Ruangan (`lokasi.html`)

Halaman tersedia melalui `GET /lokasi` untuk kedua peran. Daftar lokasi ditampilkan beserta keterangan dan jumlah **jenis barang unik** yang tersimpan pada lokasi tersebut.

- **Admin** dapat menekan **Tambah Lokasi** dan mengisi nama ruangan serta keterangan opsional.
- Nama ruangan wajib diisi dan dibatasi maksimum 120 karakter.
- Nama ruangan harus unik; duplikasi ditolak oleh validasi basis data dan ditampilkan sebagai pesan kesalahan.
- **Admin** dapat mengubah nama dan keterangan melalui modal edit.
- **Admin** dapat menghapus lokasi setelah konfirmasi browser. Lokasi tidak dapat dihapus apabila masih digunakan oleh barang karena batasan *foreign key*.
- **Kepsek** hanya melihat daftar dan menerima label **Mode baca saja**; tombol tambah, edit, dan hapus tidak ditampilkan.
- Jika lokasi tidak ada, tabel menampilkan keadaan kosong.

Rute terkait:

- `POST /lokasi/tambah`
- `POST /lokasi/<lokasi_id>/edit`
- `POST /lokasi/<lokasi_id>/hapus`

#### d. Modul Inventaris Barang (`barang.html`)

Halaman tersedia melalui `GET /barang` untuk kedua peran. Tabel menampilkan kode, nama, kategori, lokasi, stok tersedia/total, serta jumlah kondisi Baik, Rusak Ringan, dan Rusak Berat.

Fitur pencarian dan filter:

- Pencarian `q` berdasarkan nama barang atau kode barang dengan pencocokan sebagian.
- Filter kategori untuk `Elektronik`, `Seni & Musik`, atau `Olahraga`.
- Filter lokasi berdasarkan lokasi yang tersedia.
- Filter dapat digabungkan dan hasil diurutkan dari barang yang paling baru dicatat.
- Tombol **Reset** muncul ketika terdapat pencarian atau filter aktif.

Hak aksi admin:

- Menambah barang melalui modal bila minimal telah ada satu lokasi.
- Mengubah data barang melalui modal.
- Menghapus barang setelah konfirmasi browser.
- Barang yang telah memiliki riwayat peminjaman tidak dapat dihapus.

Validasi dan otomatisasi:

- Nama barang wajib diisi dan maksimum 150 karakter.
- Kategori harus satu dari tiga kategori yang telah ditentukan.
- Lokasi harus dipilih dan harus benar-benar ada pada basis data.
- Stok total serta ketiga jumlah kondisi harus berupa bilangan bulat tidak negatif.
- Jumlah kondisi Baik + Rusak Ringan + Rusak Berat harus sama dengan stok total.
- Pada form tambah, perubahan stok total atau jumlah kerusakan otomatis menghitung jumlah kondisi baik sebagai `stok_total - kondisi_rusak_ringan - kondisi_rusak_berat`, dengan batas minimum nol.
- Saat barang baru disimpan, aplikasi terlebih dahulu membuat kode sementara untuk memenuhi batasan unik, lalu menghasilkan kode final berbentuk `BRG-XXX` berdasarkan `id` barang, misalnya `BRG-001`.
- Pada penambahan, `stok_tersedia` disamakan dengan `stok_total` karena belum ada peminjaman.
- Saat mengubah barang, sistem menghitung jumlah barang yang sedang dipinjam sebagai `stok_total - stok_tersedia`. Stok total baru tidak boleh lebih kecil dari jumlah yang sedang dipinjam, dan stok tersedia baru dihitung sebagai stok total baru dikurangi jumlah yang sedang dipinjam.
- Pencarian, filter, dan tampilan data dapat digunakan oleh kepsek dalam mode baca saja.

Rute terkait:

- `POST /barang/tambah`
- `POST /barang/<barang_id>/edit`
- `POST /barang/<barang_id>/hapus`

#### e. Modul Transaksi Peminjaman dan Pengembalian (`peminjaman.html`)

Halaman tersedia melalui `GET /peminjaman` untuk kedua peran. Halaman membagi transaksi menjadi dua bagian:

1. **Peminjaman Aktif**: transaksi berstatus `Dipinjam`.
2. **Riwayat Pengembalian**: transaksi berstatus `Dikembalikan`.

Ringkasan atas tabel menampilkan jumlah transaksi aktif dan jumlah transaksi yang telah dikembalikan. Data diurutkan agar transaksi aktif tampil lebih dahulu, kemudian berdasarkan tanggal pinjam terbaru.

**Pembuatan peminjaman baru oleh admin**

- Tombol **Peminjaman Baru** dinonaktifkan jika tidak ada barang dengan `stok_tersedia` lebih dari nol.
- Barang dipilih dari daftar barang yang masih tersedia, lengkap dengan kode, nama, dan jumlah stok.
- Form meminta barang, jumlah pinjam, tanggal pinjam, nama peminjam, jabatan, dan keperluan.
- Pilihan jabatan adalah Guru Kelas, Guru Mapel, Pembina Ekskul, dan Staf.
- Jumlah pinjam harus berupa bilangan bulat minimal 1 dan tidak boleh melebihi stok tersedia.
- Nama peminjam wajib diisi dan maksimum 120 karakter.
- Jabatan harus berasal dari daftar yang ditentukan.
- Tanggal pinjam harus berbentuk tanggal valid.
- Keperluan wajib diisi.
- Nilai maksimum jumlah pinjam pada browser diperbarui sesuai stok barang yang dipilih.
- Kode transaksi dibuat otomatis dengan format `TRX-YYYYMMDD-NNN`, misalnya `TRX-20261213-001`.
- Nomor urut dihitung dari transaksi pada hari yang sama dan transaksi baru disimpan dalam satu transaksi database bersama pengurangan `stok_tersedia`.
- Semua perubahan dibatalkan apabila salah satu proses gagal.

**Proses pengembalian oleh admin**

- Tombol **Proses Pengembalian** tersedia pada setiap transaksi aktif.
- Form meminta tanggal kembali, kondisi barang, dan catatan opsional.
- Tanggal kembali wajib valid dan tidak boleh lebih awal dari tanggal pinjam.
- Kondisi kembali harus `Baik`, `Rusak Ringan`, atau `Rusak Berat`.
- Transaksi yang sudah diproses tidak dapat diproses ulang.
- Sistem memeriksa konsistensi jumlah barang yang sedang dipinjam sebelum mengubah data.
- Jika barang dikembalikan dalam kondisi rusak, jumlah kondisi baik harus cukup untuk dikurangi sesuai jumlah yang dikembalikan.
- Pengembalian menambah `stok_tersedia` sesuai jumlah yang dikembalikan.
- Jika kondisi kembali **Baik**, jumlah kondisi baik tidak berubah.
- Jika kondisi kembali **Rusak Ringan**, jumlah kondisi baik dikurangi dan jumlah rusak ringan ditambah.
- Jika kondisi kembali **Rusak Berat**, jumlah kondisi baik dikurangi dan jumlah rusak berat ditambah.
- Status transaksi diubah menjadi `Dikembalikan`, tanggal kembali dan kondisi kembali dicatat, serta catatan disimpan apabila diisi.
- Pembaruan barang dan status transaksi dilakukan dalam satu transaksi database agar konsisten.

Riwayat pengembalian menampilkan tanggal pinjam, tanggal kembali, barang, peminjam dan jabatan, jumlah, kondisi akhir, serta catatan. Kepsek dapat membaca seluruh transaksi tetapi tidak dapat membuat peminjaman atau memproses pengembalian.

Rute terkait:

- `POST /peminjaman/tambah`
- `POST /peminjaman/<transaksi_id>/kembali`

#### f. Modul Laporan Rekapitulasi dan Cetak (`laporan.html`)

Halaman tersedia melalui `GET /laporan` untuk kedua peran. Pengguna dapat memilih dua jenis laporan:

1. **Data Inventaris & Lokasi Penyimpanan**: menampilkan rekapitulasi setiap lokasi beserta jumlah jenis barang dan total unit, kemudian rincian seluruh barang beserta lokasi, stok total, stok tersedia, dan ketiga kondisi fisik.
2. **Riwayat Peminjaman & Kondisi Pascapeminjaman**: menampilkan kode transaksi, barang, peminjam dan jabatan, jumlah, keperluan, tanggal pinjam, tanggal kembali, status, kondisi kembali, dan catatan.

Filter laporan:

- Jenis laporan harus bernilai `inventaris` atau `peminjaman`; nilai lain menghasilkan respons 400.
- Filter tanggal mulai dan tanggal akhir hanya aktif untuk laporan peminjaman dan digunakan terhadap tanggal pinjam.
- Tanggal harus valid dan tanggal mulai tidak boleh melewati tanggal akhir.
- Jika tidak ada periode, laporan peminjaman menampilkan seluruh riwayat.
- Jika periode digunakan, data dibatasi dengan rentang tanggal pinjam inklusif.
- Jika periode tidak valid atau pengambilan data gagal, laporan menampilkan pesan bahwa data belum dapat ditampilkan.

Dokumen laporan memiliki kop sekolah, judul, periode atau tanggal data, tabel rekapitulasi, serta kolom tanda tangan Kepala Sekolah dan Staf Tata Usaha. Tombol **Cetak / Simpan PDF** memanggil fungsi pencetakan browser. Tata letak cetak menggunakan ukuran A4 lanskap, menyembunyikan menu dan filter, mempertahankan tabel sebagai dokumen, serta menambahkan footer tanda tangan. Karena pencetakan ditangani browser, pengguna dapat memilih pencetak fisik atau menyimpan hasilnya sebagai PDF.

### 4.4 Komponen Umum dan Responsivitas

Template `base.html` menyediakan sidebar navigasi, nama pengguna dan peran, tombol logout, top bar, pesan *flash*, serta tata letak responsif. Pada layar kecil, sidebar ditampilkan sebagai *offcanvas* dan dapat dibuka melalui tombol menu. `style.css` mengatur tampilan desktop dan mobile, status stok, kondisi fisik, modal, tabel, dashboard, laporan, halaman 403/404, serta gaya khusus pencetakan A4 lanskap.

Template `admin.html` menyediakan halaman **Area Admin** yang hanya dapat dibuka oleh peran `admin`. Pada saat ini halaman tersebut berisi informasi bahwa akses dibatasi bagi admin dan belum menyediakan pengelolaan akun tambahan. Template `403.html` digunakan untuk akses ditolak, sedangkan `404.html` digunakan untuk alamat yang tidak ditemukan.

### 4.5 Batasan Sistem

1. Sistem hanya menyediakan dua akun/peran yang telah ditentukan pada schema, tanpa fitur registrasi, pengelolaan pengguna, atau perubahan password melalui antarmuka.
2. Transaksi peminjaman tidak dapat diedit atau dihapus setelah dicatat; perubahan dilakukan hanya melalui proses pengembalian, dan barang yang memiliki riwayat peminjaman tidak dapat dihapus.
3. Laporan belum menghasilkan file PDF melalui server. Dokumen dicetak atau disimpan sebagai PDF menggunakan fungsi pencetakan browser.

## 5. Metode Pengembangan Sistem (Design Science Research)

Pengembangan aplikasi mengikuti enam tahapan Design Science Research sebagai berikut:

1. **Identifikasi Masalah dan Motivasi**  
   Mengidentifikasi pencatatan peminjaman yang masih lisan, barang yang tersimpan tanpa penanggung jawab jelas, tidak adanya riwayat kondisi fisik, serta belum tersedianya laporan aset bagi Kepala Sekolah.

2. **Penentuan Tujuan Solusi**  
   Menetapkan tujuan untuk membangun aplikasi yang mampu mengelola lokasi, inventaris, peminjaman, pengembalian, kondisi barang, hak akses, dashboard, dan laporan.

3. **Perancangan dan Pengembangan**  
   Merancang struktur basis data, alur autentikasi, pembagian hak akses, validasi data, transaksi stok, antarmuka pengguna, serta laporan. Implementasi dilakukan dengan Flask, MySQL, Jinja2, Bootstrap, Chart.js, dan CSS.

4. **Demonstrasi**  
   Mendemonstrasikan proses masuk sebagai admin dan kepsek, pengelolaan lokasi dan barang, pencatatan peminjaman, pemrosesan pengembalian, pemantauan dashboard, serta pencetakan laporan.

5. **Evaluasi**  
   Mengevaluasi ketepatan validasi, pembatasan hak akses, konsistensi stok dan kondisi fisik, kebenaran hasil filter/laporan, serta keterbacaan antarmuka pada layar desktop dan mobile.

6. **Komunikasi**  
   Menyampaikan hasil pengembangan, dokumentasi fitur, hasil pengujian, dan manfaat aplikasi kepada pihak sekolah sebagai solusi pengelolaan inventaris dan peminjaman barang.

## 6. Ketentuan dan Lembar Persetujuan

Dengan ini dinyatakan bahwa laporan dan aplikasi yang disusun dalam kegiatan Kerja Praktik telah dibuat berdasarkan hasil observasi, analisis kebutuhan, pengembangan, dan pengujian pada SD Indriyasana. Isi laporan dapat digunakan sebagai dokumentasi pelaksanaan Kerja Praktik serta sebagai dasar penggunaan aplikasi oleh pihak sekolah.

| Pihak | Nama | Tanda Tangan | Tanggal |
|---|---|---|---|
| Mahasiswa | Nela Nurazizah | ____________________ | __________ |
| Pembimbing Lapangan | Regina Foresta Rossie | ____________________ | __________ |
| Kepala Sekolah | Sonya Kurnianingsih, S.Pd | ____________________ | __________ |
| Dosen Pembimbing | Yusuf Muharam, S.Kom., M.Kom. | ____________________ | __________ |
