"""Aturan bisnis & rumus. Murni Python: tidak menyentuh database / Flask."""
import calendar
from datetime import date

USIA_PENSIUN = 58
MIN_MASA_KERJA = 5          # tahun
PCT_PERUSAHAAN = 60         # sisanya 40% potong gaji
PERSEN_BANK = 70
BULAN = ["", "JANUARI", "FEBRUARI", "MARET", "APRIL", "MEI", "JUNI", "JULI",
         "AGUSTUS", "SEPTEMBER", "OKTOBER", "NOVEMBER", "DESEMBER"]

def periode_label(per):                      # '2026-11' -> 'NOVEMBER / 2026'
    return f"{BULAN[int(per[5:7])]} / {per[:4]}"

def add_months(d, m):
    y, mo = divmod(d.month - 1 + m, 12)
    y += d.year; mo += 1
    return date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))

def masa_kerja(tgl_masuk, acuan=None):
    """Masa kerja (tahun penuh) dari tanggal masuk 'YYYY-MM-DD' sampai tanggal acuan (default hari ini)."""
    acuan, m = acuan or date.today(), date.fromisoformat(tgl_masuk)
    return acuan.year - m.year - ((acuan.month, acuan.day) < (m.month, m.day))

def akhir_periode(per):
    """'2026-11' -> date(2026, 11, 30)"""
    y, m = int(per[:4]), int(per[5:7])
    return date(y, m, calendar.monthrange(y, m)[1])

def sisa_bulan_ke_pensiun(tgl_lahir, tgl_mulai):
    l = date.fromisoformat(tgl_lahir)
    try:
        p = l.replace(year=l.year + USIA_PENSIUN)
    except ValueError:                        # lahir 29 Feb
        p = l.replace(year=l.year + USIA_PENSIUN, day=28)
    return (p.year - tgl_mulai.year) * 12 + p.month - tgl_mulai.month

def hitung_jadwal(P, bunga_tahunan, n, jenis):
    """-> list (pokok, bunga, total) per bulan. P rupiah, bunga_tahunan persen."""
    i, out, sisa = bunga_tahunan / 100 / 12, [], P
    if jenis == "flat":
        pk, bg = round(P / n), round(P * i)
        for k in range(1, n + 1):
            pokok = pk if k < n else sisa
            out.append((pokok, bg, pokok + bg)); sisa -= pokok
    else:                                     # anuitas
        a = round(P * i / (1 - (1 + i) ** -n)) if i > 0 else round(P / n)
        for k in range(1, n + 1):
            bunga = round(sisa * i)
            pokok = a - bunga if k < n else sisa
            out.append((pokok, bunga, pokok + bunga)); sisa -= pokok
    return out

def split(total):
    """(subsidi perusahaan 60%, potongan gaji pegawai 40%)"""
    p = round(total * PCT_PERUSAHAAN / 100)
    return p, total - p

def hitung_cicilan(plafon_maks, tgl_lahir, harga, persen, tenor, jenis, suku, tgl_mulai):
    """Hitung cicilan + SESUAIKAN tenor dengan usia pensiun (sesuai ASI baru)."""
    plafon = round(harga * persen / 100)
    maks = max(sisa_bulan_ke_pensiun(tgl_lahir, tgl_mulai), 0)
    r = dict(ok=False, error=None, plafon=plafon, plafon_maks=plafon_maks, maks_tenor=maks, tenor=tenor,
             disesuaikan=False, jadwal=[], total=0, subsidi=0, potongan=0, total_bunga=0)
    if harga <= 0 or tenor <= 0:
        r["error"] = "Harga rumah dan lama cicilan harus lebih dari 0."
    elif plafon > plafon_maks:
        r["error"] = f"Plafon kredit melebihi plafon golongan (maks Rp{plafon_maks:,})".replace(",", ".") + "."
    elif maks < 1:
        r["error"] = f"Sisa masa kerja sampai usia {USIA_PENSIUN} tahun sudah habis, tidak bisa mengambil kredit."
    else:
        pakai = min(tenor, maks)
        jadwal = hitung_jadwal(plafon, suku, pakai, jenis)
        sub, pot = split(jadwal[0][2])
        r.update(ok=True, tenor=pakai, disesuaikan=tenor > maks, jadwal=jadwal, total=jadwal[0][2],
                 subsidi=sub, potongan=pot, total_bunga=sum(j[1] for j in jadwal))
    return r

def geser_periode(per, delta):
    """'2026-12', +1 -> '2027-01'"""
    t = int(per[:4]) * 12 + int(per[5:7]) - 1 + delta
    return f"{t // 12}-{t % 12 + 1:02d}"