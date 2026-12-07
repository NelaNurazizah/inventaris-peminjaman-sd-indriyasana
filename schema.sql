CREATE DATABASE IF NOT EXISTS db_inventaris_sd
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE db_inventaris_sd;

CREATE TABLE IF NOT EXISTS users (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    nama_lengkap VARCHAR(120) NOT NULL,
    username VARCHAR(50) NOT NULL,
    password VARCHAR(255) NOT NULL,
    role ENUM('admin', 'kepsek') NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_users_username (username)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS lokasi (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    nama_ruangan VARCHAR(120) NOT NULL,
    keterangan TEXT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_lokasi_nama_ruangan (nama_ruangan)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS barang (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    kode_barang VARCHAR(50) NOT NULL,
    nama_barang VARCHAR(150) NOT NULL,
    kategori ENUM('Elektronik', 'Seni & Musik', 'Olahraga') NOT NULL,
    lokasi_id INT UNSIGNED NOT NULL,
    stok_total INT UNSIGNED NOT NULL DEFAULT 0,
    stok_tersedia INT UNSIGNED NOT NULL DEFAULT 0,
    kondisi_baik INT UNSIGNED NOT NULL DEFAULT 0,
    kondisi_rusak_ringan INT UNSIGNED NOT NULL DEFAULT 0,
    kondisi_rusak_berat INT UNSIGNED NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_barang_kode_barang (kode_barang),
    KEY idx_barang_lokasi_id (lokasi_id),
    CONSTRAINT fk_barang_lokasi
        FOREIGN KEY (lokasi_id) REFERENCES lokasi (id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS peminjaman (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    kode_transaksi VARCHAR(50) NOT NULL,
    barang_id INT UNSIGNED NOT NULL,
    nama_peminjam VARCHAR(120) NOT NULL,
    jabatan_peminjam VARCHAR(100) NOT NULL,
    jumlah_pinjam INT UNSIGNED NOT NULL,
    keperluan TEXT NOT NULL,
    tanggal_pinjam DATE NOT NULL,
    tanggal_kembali DATE NULL,
    status ENUM('Dipinjam', 'Dikembalikan') NOT NULL DEFAULT 'Dipinjam',
    kondisi_kembali ENUM('Baik', 'Rusak Ringan', 'Rusak Berat') NULL,
    catatan TEXT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_peminjaman_kode_transaksi (kode_transaksi),
    KEY idx_peminjaman_barang_id (barang_id),
    CONSTRAINT fk_peminjaman_barang
        FOREIGN KEY (barang_id) REFERENCES barang (id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

INSERT IGNORE INTO users (nama_lengkap, username, password, role) VALUES
    ('Administrator', 'admin',
     'pbkdf2:sha256:600000$indriyasana-admin$05ccce9d310dac7bee48558fe2f08f024b548cc05f7a4b4f26487f95b026ca74',
     'admin'),
    ('Kepala Sekolah', 'kepsek',
     'pbkdf2:sha256:600000$indriyasana-kepsek$2295672936e6dfdb1b86a66797a1ff70af733e82c69f2333097607c7fa6be6a0',
     'kepsek');

INSERT IGNORE INTO lokasi (nama_ruangan, keterangan) VALUES
    ('Ruang Lab Komputer', NULL),
    ('Ruang Guru', NULL),
    ('Ruang Kepala Sekolah', NULL),
    ('Gudang Olahraga', NULL);
