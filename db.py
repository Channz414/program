"""Database SI Perumahan (SQLite). Satu-satunya file yang tahu cara konek ke database.
Pindah ke MySQL/PostgreSQL nanti = ubah file ini (driver, placeholder ? -> %s, AUTOINCREMENT).
Data pegawai TIDAK disimpan di sini: diambil dari Subsistem Personalia (lihat personalia.py),
jadi id_pegawai di tabel-tabel bawah hanya menyimpan id_pegawai milik Personalia."""
import sqlite3
from flask import g

DB_PATH = "perumahan.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS plafon_golongan(          -- milik Perumahan; id_golongan mengacu ke golongan di Personalia
  id_golongan INTEGER PRIMARY KEY, plafon_maks INTEGER);
CREATE TABLE IF NOT EXISTS bank(
  id_bank INTEGER PRIMARY KEY AUTOINCREMENT, kode_bank TEXT, nama_bank TEXT, bunga_default REAL);
CREATE TABLE IF NOT EXISTS rumah(
  id_rumah INTEGER PRIMARY KEY AUTOINCREMENT, alamat TEXT, harga INTEGER, status_legalitas TEXT);
CREATE TABLE IF NOT EXISTS pengajuan_perumahan(
  id_pengajuan INTEGER PRIMARY KEY AUTOINCREMENT,
  id_pegawai INTEGER,                                -- id_pegawai dari Subsistem Personalia
  id_rumah INTEGER REFERENCES rumah(id_rumah), tgl_pengajuan TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS akta_kredit(
  id_akta INTEGER PRIMARY KEY AUTOINCREMENT,
  id_pengajuan INTEGER UNIQUE REFERENCES pengajuan_perumahan(id_pengajuan),
  id_bank INTEGER REFERENCES bank(id_bank), no_akta TEXT, tgl_akta TEXT,
  plafon_kredit INTEGER, persen_bank INTEGER, tenor_bulan INTEGER,
  jenis_bunga TEXT, suku_bunga REAL, no_rekening TEXT, tgl_mulai TEXT, tgl_selesai TEXT);
CREATE TABLE IF NOT EXISTS angsuran(
  id_angsuran INTEGER PRIMARY KEY AUTOINCREMENT, id_akta INTEGER REFERENCES akta_kredit(id_akta),
  bulan_ke INTEGER, tgl_jatuh_tempo TEXT, cicilan_pokok INTEGER, cicilan_bunga INTEGER,
  total_cicilan INTEGER, bagian_perusahaan INTEGER, bagian_pegawai INTEGER, status_bayar TEXT DEFAULT 'belum');
CREATE TABLE IF NOT EXISTS potongan_gaji(
  id_potongan INTEGER PRIMARY KEY AUTOINCREMENT,
  id_angsuran INTEGER UNIQUE REFERENCES angsuran(id_angsuran),
  id_pegawai INTEGER, periode TEXT, jumlah_potongan INTEGER);
"""

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

def close_db(_=None):
    d = g.pop("db", None)
    if d: d.close()

def q(sql, args=(), one=False):
    rows = get_db().execute(sql, args).fetchall()
    return (rows[0] if rows else None) if one else rows

def run(sql, args=()):
    return get_db().execute(sql, args)

def commit():
    get_db().commit()

def init_db():
    """Buat tabel + data bank contoh (kalau masih kosong)."""
    con = sqlite3.connect(DB_PATH); con.executescript(SCHEMA)
    if not con.execute("SELECT 1 FROM bank").fetchone():
        con.executemany("INSERT INTO bank(kode_bank,nama_bank,bunga_default) VALUES(?,?,?)",
                        [("NGR01", "Bank Nagari", 9.0), ("BRI01", "BRI", 10.0), ("BNI01", "BNI", 10.5)])
        con.commit()
    if not con.execute("SELECT 1 FROM plafon_golongan").fetchone():          # ASUMSI: sesuaikan dengan kebijakan PT ABC
        con.executemany("INSERT INTO plafon_golongan VALUES(?,?)",
                        [(1, 100_000_000), (2, 150_000_000), (3, 250_000_000), (4, 350_000_000), (5, 500_000_000)])
        con.commit()
    con.close()