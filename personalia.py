"""Akses data pegawai dari SUBSISTEM PERSONALIA (hanya BACA, tidak pernah menulis).

SEKARANG : membaca personalia_dummy.db, yaitu salinan SQLite dari data kiriman tim Personalia
           (dibuat lewat:  python import_personalia.py personalia_dump.sql).
NANTI    : kalau database Personalia asli (MySQL) sudah bisa diakses, cukup ganti isi _baca() di bawah
           (atau panggil API mereka). Bagian lain aplikasi cukup memakai semua(), by_nip(), by_id(), peta().

Prinsip: hanya kolom yang dibutuhkan Perumahan yang diambil (tidak ada NIK, no KK, alamat, telepon, dll).
"""
import os, sqlite3
from datetime import date
import logic

PERSONALIA_DB = os.environ.get("PERSONALIA_DB", "personalia_dummy.db")

def _baca():
    if not os.path.exists(PERSONALIA_DB):
        raise RuntimeError(f"{PERSONALIA_DB} belum ada. Jalankan: python import_personalia.py personalia_dump.sql")
    con = sqlite3.connect(f"file:{PERSONALIA_DB}?mode=ro", uri=True); con.row_factory = sqlite3.Row
    rows = con.execute("""SELECT p.id_pegawai, p.nip_pegawai, p.nama, p.tanggal_lahir, p.tanggal_masuk, p.status_aktif,
                                 g.id_golongan, g.kode_golongan, g.nama_golongan, j.nama_jabatan
                          FROM pegawai p JOIN golongan g USING(id_golongan) LEFT JOIN jabatan j USING(id_jabatan)
                          ORDER BY p.nip_pegawai""").fetchall()
    con.close(); return rows

def semua():
    """Daftar pegawai. Kunci: id_pegawai (int, kunci bersama antar subsistem), nip, nama, tgl_lahir, tgl_masuk,
    tahun_masuk, id_golongan (int), kode_golongan, nama_golongan, jabatan, aktif, mk (masa kerja sampai hari ini)."""
    out = []
    for r in _baca():
        out.append(dict(id_pegawai=r["id_pegawai"], nip=r["nip_pegawai"], nama=r["nama"], tgl_lahir=r["tanggal_lahir"],
                        tgl_masuk=r["tanggal_masuk"], tahun_masuk=int(r["tanggal_masuk"][:4]), id_golongan=r["id_golongan"],
                        kode_golongan=r["kode_golongan"], nama_golongan=r["nama_golongan"], jabatan=r["nama_jabatan"],
                        aktif=bool(r["status_aktif"]), mk=logic.masa_kerja(r["tanggal_masuk"])))
    return out

def peta():            # {id_pegawai: pegawai}  (sekali baca, untuk menempelkan nama ke banyak baris)
    return {p["id_pegawai"]: p for p in semua()}

def by_id(id_pegawai):
    return peta().get(id_pegawai)

def by_nip(nip):
    return next((p for p in semua() if p["nip"] == (nip or "").strip()), None)