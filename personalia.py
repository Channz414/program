"""Akses data pegawai dari SUBSISTEM PERSONALIA.

SEKARANG : data dummy (rancangan database Personalia belum ada).
NANTI    : ganti isi semua() dan ambil() dengan query ke database Personalia / panggilan API.
           Bagian lain aplikasi cukup memakai dua fungsi ini, jadi tidak perlu diubah.
"""
from datetime import date
import logic

GOLONGAN = {
    "G1": ("Golongan I",   150_000_000),
    "G2": ("Golongan II",  250_000_000),
    "G3": ("Golongan III", 400_000_000),
    "G4": ("Golongan IV",  600_000_000),
}

# nip, nama, usia, masa kerja (tahun), golongan
_DUMMY = [
    ("10001", "Budi Santoso",    40, 8,  "G2"),
    ("10002", "Siti Rahma",      35, 6,  "G3"),
    ("10003", "Andi Pratama",    30, 3,  "G1"),   # belum 5 tahun
    ("10004", "Rina Wulandari",  45, 15, "G4"),
    ("10005", "Joko Susilo",     57, 20, "G2"),   # hampir pensiun (usia 58)
    ("10006", "Dewi Lestari",    28, 1,  "G1"),   # belum 5 tahun
    ("10007", "Hendra Wijaya",   38, 10, "G3"),
    ("10008", "Maya Anggraini",  33, 5,  "G2"),
    ("10009", "Fajar Nugroho",   50, 22, "G4"),
    ("10010", "Putri Amelia",    29, 2,  "G1"),   # belum 5 tahun
    ("10011", "Rudi Hartono",    44, 12, "G3"),
    ("10012", "Ani Suryani",     36, 7,  "G2"),
]

def semua():
    """Semua pegawai aktif+nonaktif. Kunci: id_pegawai, nama, tgl_lahir, tahun_masuk, id_golongan,
    nama_golongan, plafon_maks, aktif, mk (masa kerja tahun ini)."""
    t, out = date.today(), []
    for nip, nama, usia, mk, gol in _DUMMY:
        out.append(dict(id_pegawai=nip, nama=nama, tgl_lahir=date(t.year - usia, t.month, 1).isoformat(),
                        tahun_masuk=t.year - mk, id_golongan=gol, nama_golongan=GOLONGAN[gol][0],
                        plafon_maks=GOLONGAN[gol][1], aktif=True, mk=logic.masa_kerja(t.year - mk)))
    return out

def ambil(nip):
    return next((p for p in semua() if p["id_pegawai"] == nip), None)