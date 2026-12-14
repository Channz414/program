"""Bangun database TIRUAN Personalia (personalia_dummy.db, SQLite) dari file SQL kiriman tim Personalia.

Kenapa perlu: file dari Personalia berisi data saja (TRUNCATE + INSERT, gaya MySQL) dan tidak ada CREATE TABLE,
jadi tabelnya dibuat dulu di sini lalu isinya dimasukkan. Database asli Personalia TIDAK disentuh.
Pakai:  python import_personalia.py personalia_dump.sql
"""
import re, sqlite3, sys

SKEMA = """
CREATE TABLE jabatan(id_jabatan INTEGER PRIMARY KEY, nama_jabatan TEXT, unit_kerja TEXT);
CREATE TABLE golongan(id_golongan INTEGER PRIMARY KEY, kode_golongan TEXT, nama_golongan TEXT);
CREATE TABLE pegawai(
  id_pegawai INTEGER PRIMARY KEY, nip_pegawai TEXT UNIQUE, nik_ktp TEXT, no_kk TEXT, nama TEXT, tanggal_lahir TEXT,
  jenis_kelamin TEXT, alamat TEXT, no_telepon TEXT, email TEXT, pendidikan_terakhir TEXT, status_kawin TEXT,
  tanggal_masuk TEXT, id_jabatan INTEGER REFERENCES jabatan(id_jabatan), id_golongan INTEGER REFERENCES golongan(id_golongan),
  status_aktif INTEGER, tanggal_nonaktif TEXT, alasan_nonaktif TEXT);
CREATE TABLE tabel_riwayat_sertifikat(id_sertifikat INTEGER PRIMARY KEY, id_pegawai INTEGER, nama_pelatihan TEXT,
  penyelenggara TEXT, tanggal_sertifikat TEXT);
CREATE TABLE riwayat_perubahan_pegawai(id_riwayat INTEGER PRIMARY KEY, id_pegawai INTEGER, jenis_perubahan TEXT,
  nilai_lama TEXT, nilai_baru TEXT, tanggal_perubahan TEXT);
"""

def main(sql_file, out="personalia_dummy.db"):
    teks = open(sql_file, encoding="utf-8").read()
    teks = re.sub(r"(?im)^\s*(SET\s+FOREIGN_KEY_CHECKS|TRUNCATE\s+TABLE)[^;]*;", "", teks)   # perintah khusus MySQL dibuang
    import os
    if os.path.exists(out): os.remove(out)
    con = sqlite3.connect(out); con.executescript(SKEMA); con.executescript(teks); con.commit()
    for t in ("jabatan", "golongan", "pegawai", "tabel_riwayat_sertifikat", "riwayat_perubahan_pegawai"):
        print(f"{t:28s}{con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>5} baris")
    con.close()

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "personalia_dump.sql")