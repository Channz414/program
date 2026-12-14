"""SI Perumahan PT ABC (Flask + SQLite).  Jalankan:  python app.py  ->  http://127.0.0.1:5000"""
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import logic, personalia
from db import q, run, commit, init_db, close_db

app = Flask(__name__)
app.secret_key = "ganti-dengan-secret-key-sendiri"
app.teardown_appcontext(close_db)

@app.template_filter("rp")
def rp(n): return "Rp" + f"{int(n or 0):,}".replace(",", ".")

@app.template_filter("tgl")
def tgl(s): return date.fromisoformat(s).strftime("%d/%m/%Y") if s else "-"

@app.context_processor
def inject():
    return dict(today=date.today(), MIN_MK=logic.MIN_MASA_KERJA, PCT_P=logic.PCT_PERUSAHAAN,
                label=logic.periode_label, geser=logic.geser_periode, endpoint=request.endpoint)

def periode(): return request.args.get("periode") or date.today().strftime("%Y-%m")
def back(endpoint, **kw): return redirect(url_for(endpoint, **kw))

def enrich(rows):
    """Tempelkan NIP & nama pegawai (dari Subsistem Personalia) ke baris hasil query."""
    peta, out = personalia.peta(), []
    for r in rows:
        d = dict(r); p = peta.get(d["id_pegawai"])
        d["nip"] = p["nip"] if p else "-"; d["nama"] = p["nama"] if p else "(tidak ditemukan di Personalia)"; out.append(d)
    return out

def plafon_maks(p):
    """Batas plafon kredit per golongan. Disimpan di Perumahan (Personalia tidak punya kolom ini)."""
    r = q("SELECT plafon_maks FROM plafon_golongan WHERE id_golongan=?", (p["id_golongan"],), one=True)
    return r[0] if r else 0

# angsuran + akta + bank + pengajuan + rumah  (nama pegawai ditambahkan lewat enrich())
ANGSURAN_SQL = """SELECT an.*, ak.tenor_bulan, ak.no_rekening, b.kode_bank, b.nama_bank, b.id_bank, pj.id_pegawai, r.harga
  FROM angsuran an JOIN akta_kredit ak USING(id_akta) JOIN bank b USING(id_bank)
  JOIN pengajuan_perumahan pj USING(id_pengajuan) JOIN rumah r USING(id_rumah)
  WHERE {where} ORDER BY pj.id_pegawai, an.bulan_ke"""
PER = "substr(an.tgl_jatuh_tempo,1,7)=?"

# ================================================================== DASHBOARD
@app.route("/")
def dashboard():
    per = date.today().strftime("%Y-%m")
    peg = personalia.semua()
    bln = enrich(q(ANGSURAN_SQL.format(where=PER), (per,)))
    stat = dict(pegawai=len(peg), layak=sum(1 for p in peg if p["aktif"] and p["mk"] >= logic.MIN_MASA_KERJA),
                aktif=q("SELECT COUNT(DISTINCT id_akta) FROM angsuran WHERE status_bayar='belum'", one=True)[0],
                subsidi=sum(r["bagian_perusahaan"] for r in bln), potongan=sum(r["bagian_pegawai"] for r in bln),
                belum=sum(1 for r in bln if r["status_bayar"] == "belum"), n_bln=len(bln))
    agg = {r["per"]: (r["s"], r["p"]) for r in q("""SELECT substr(tgl_jatuh_tempo,1,7) per, SUM(bagian_perusahaan) s,
                                                   SUM(bagian_pegawai) p FROM angsuran GROUP BY per""")}
    proy, cur = [], per
    for _ in range(12):
        s, p = agg.get(cur, (0, 0))
        proy.append(dict(l=logic.BULAN[int(cur[5:])][:3].title() + " " + cur[2:4], a=s, b=p)); cur = logic.geser_periode(cur, 1)
    return render_template("dashboard.html", stat=stat, proy=proy, bln=bln, per=per)

# ================================================================== INPUT CICILAN PERBULAN
def hitung_dari_form(f, plafon_maks, tgl_lahir):
    return logic.hitung_cicilan(plafon_maks, tgl_lahir, int(f.get("harga") or 0), int(f.get("persen_bank") or logic.PERSEN_BANK),
                                int(f.get("tenor") or 0), f.get("jenis_bunga", "flat"),
                                float(f.get("suku_bunga") or 0), date.fromisoformat(f["tgl_mulai"]))

def hapus_cicilan_db(id_akta):
    a = q("SELECT id_pengajuan FROM akta_kredit WHERE id_akta=?", (id_akta,), one=True)
    pj = q("SELECT id_rumah FROM pengajuan_perumahan WHERE id_pengajuan=?", (a["id_pengajuan"],), one=True)
    run("DELETE FROM angsuran WHERE id_akta=?", (id_akta,)); run("DELETE FROM akta_kredit WHERE id_akta=?", (id_akta,))
    run("DELETE FROM pengajuan_perumahan WHERE id_pengajuan=?", (a["id_pengajuan"],)); run("DELETE FROM rumah WHERE id_rumah=?", (pj["id_rumah"],))

def terkunci(id_akta):
    return q("""SELECT 1 FROM angsuran an LEFT JOIN potongan_gaji pg USING(id_angsuran)
                WHERE an.id_akta=? AND (an.status_bayar='lunas' OR pg.id_potongan IS NOT NULL)""", (id_akta,), one=True)

def simpan_cicilan(f):
    """-> (ok, pesan, id_akta). Dipakai oleh form & data contoh."""
    p = personalia.by_nip(f.get("nip"))
    id_edit = int(f["id_akta"]) if f.get("mode") == "edit" else None
    if not p or not p["aktif"]: return False, "NIP tidak ditemukan di data Personalia.", None
    if p["mk"] < logic.MIN_MASA_KERJA: return False, f"Ditolak: masa kerja {p['mk']} tahun (minimal {logic.MIN_MASA_KERJA} tahun).", None
    if q("""SELECT 1 FROM akta_kredit ak JOIN pengajuan_perumahan pj USING(id_pengajuan) JOIN angsuran an USING(id_akta)
            WHERE pj.id_pegawai=? AND an.status_bayar='belum' AND ak.id_akta<>? LIMIT 1""", (p["id_pegawai"], id_edit or 0), one=True):
        return False, "Pegawai ini masih punya cicilan yang berjalan.", None
    if id_edit and terkunci(id_edit): return False, "Tidak bisa diubah: sudah ada pembayaran / potongan terkirim.", None
    h = hitung_dari_form(f, plafon_maks(p), p["tgl_lahir"])
    if not h["ok"]: return False, h["error"], None
    if id_edit: hapus_cicilan_db(id_edit)
    mulai = date.fromisoformat(f["tgl_mulai"]); n = h["tenor"]
    r = run("INSERT INTO rumah(alamat,harga,status_legalitas) VALUES(?,?,?)",
            (f.get("alamat") or "-", int(f["harga"]), f.get("legalitas", "SHM")))
    pj = run("INSERT INTO pengajuan_perumahan(id_pegawai,id_rumah,tgl_pengajuan,status) VALUES(?,?,?,'disetujui')",
             (p["id_pegawai"], r.lastrowid, date.today().isoformat()))
    ak = run("""INSERT INTO akta_kredit(id_pengajuan,id_bank,no_akta,tgl_akta,plafon_kredit,persen_bank,tenor_bulan,
                jenis_bunga,suku_bunga,tgl_mulai,tgl_selesai) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
             (pj.lastrowid, f["id_bank"], f["no_akta"], f["tgl_akta"], h["plafon"], int(f["persen_bank"]), n,
              f["jenis_bunga"], float(f["suku_bunga"]), mulai.isoformat(), logic.add_months(mulai, n - 1).isoformat()))
    for k, (pokok, bunga, total) in enumerate(h["jadwal"], 1):
        pr, pg = logic.split(total)
        run("""INSERT INTO angsuran(id_akta,bulan_ke,tgl_jatuh_tempo,cicilan_pokok,cicilan_bunga,total_cicilan,
               bagian_perusahaan,bagian_pegawai) VALUES(?,?,?,?,?,?,?,?)""",
            (ak.lastrowid, k, logic.add_months(mulai, k - 1).isoformat(), pokok, bunga, total, pr, pg))
    commit()
    msg = "Data cicilan tersimpan."
    if h["disesuaikan"]: msg += f" Tenor disesuaikan dengan usia pensiun: {f['tenor']} menjadi {n} bulan."
    return True, msg, ak.lastrowid

@app.route("/input/cicilan", methods=["GET", "POST"])
def input_cicilan():
    if request.method == "POST":
        ok, msg, id_akta = simpan_cicilan(request.form)
        flash(msg, "ok" if ok else "err")
        return back("input_cicilan", id=id_akta) if ok else back("input_cicilan", id=request.form.get("id_akta") or None)
    id_akta, sel = request.args.get("id", type=int), None
    if id_akta:
        sel = q("""SELECT ak.*, pj.id_pegawai, r.harga, r.alamat, r.status_legalitas FROM akta_kredit ak
                   JOIN pengajuan_perumahan pj USING(id_pengajuan) JOIN rumah r USING(id_rumah) WHERE ak.id_akta=?""", (id_akta,), one=True)
        sel = enrich([sel])[0] if sel else None
    peg = [dict(nip=p["nip"], nama=p["nama"], gol=p["kode_golongan"]) for p in personalia.semua()
           if p["aktif"] and (p["mk"] >= logic.MIN_MASA_KERJA or (sel and sel["id_pegawai"] == p["id_pegawai"]))]
    rows = enrich(q("""SELECT ak.id_akta, ak.tenor_bulan, ak.jenis_bunga, pj.id_pegawai, r.harga, b.nama_bank,
                (SELECT total_cicilan FROM angsuran WHERE id_akta=ak.id_akta AND bulan_ke=1) total1,
                (SELECT COUNT(*) FROM angsuran WHERE id_akta=ak.id_akta AND status_bayar='lunas') lunas
                FROM akta_kredit ak JOIN pengajuan_perumahan pj USING(id_pengajuan) JOIN rumah r USING(id_rumah)
                JOIN bank b USING(id_bank) ORDER BY ak.id_akta DESC"""))
    return render_template("cicilan.html", sel=sel, peg=peg, rows=rows, banks=q("SELECT * FROM bank"),
                           persen=logic.PERSEN_BANK, kunci=bool(sel and terkunci(sel["id_akta"])))

@app.route("/input/cicilan/hapus", methods=["POST"])
def hapus_cicilan():
    id_akta = int(request.form["id_akta"])
    if terkunci(id_akta):
        flash("Tidak bisa dihapus: sudah ada pembayaran / potongan terkirim.", "err"); return back("input_cicilan", id=id_akta)
    hapus_cicilan_db(id_akta); commit(); flash("Data cicilan dihapus.", "ok"); return back("input_cicilan")

@app.route("/api/hitung")                    # hitung langsung di form (rumus tetap satu sumber: logic.py)
def api_hitung():
    p = personalia.by_nip(request.args.get("nip"))
    if not p: return jsonify(ok=False, error="Pilih NIP pegawai yang memenuhi syarat.")
    if p["mk"] < logic.MIN_MASA_KERJA:
        return jsonify(ok=False, error=f"Masa kerja {p['mk']} tahun, belum memenuhi syarat minimal {logic.MIN_MASA_KERJA} tahun.")
    try:
        h = hitung_dari_form(request.args, plafon_maks(p), p["tgl_lahir"])
    except (ValueError, KeyError):
        return jsonify(ok=False, error="Data belum lengkap.")
    h.pop("jadwal"); h["total_bayar"] = h["total"] * h["tenor"] if h["ok"] else 0
    return jsonify(h)

@app.route("/api/jadwal/<int:id_akta>")
def api_jadwal(id_akta):
    a = q("""SELECT ak.*, pj.id_pegawai, b.nama_bank FROM akta_kredit ak JOIN pengajuan_perumahan pj USING(id_pengajuan)
             JOIN bank b USING(id_bank) WHERE ak.id_akta=?""", (id_akta,), one=True)
    if not a: return jsonify(ok=False), 404
    a = enrich([a])[0]
    rows = [dict(r) for r in q("SELECT * FROM angsuran WHERE id_akta=? ORDER BY bulan_ke", (id_akta,))]
    return jsonify(ok=True, akta=dict(nama=a["nama"], nip=a["nip"], bank=a["nama_bank"], plafon=a["plafon_kredit"],
                   jenis=a["jenis_bunga"], suku=a["suku_bunga"], tenor=a["tenor_bulan"], no_akta=a["no_akta"]), rows=rows)

# ================================================================== INPUT PEMBAYARAN
@app.route("/input/pembayaran", methods=["GET", "POST"])
def input_pembayaran():
    if request.method == "POST":
        f, rek = request.form, request.form["no_rekening"].strip()
        an = q(ANGSURAN_SQL.format(where="an.id_angsuran=?"), (f["id_angsuran"],), one=True)
        if not an: flash("Cicilan tidak ditemukan.", "err"); return back("input_pembayaran")
        an = enrich([an])[0]
        if not (rek.isdigit() and len(rek) <= 16): flash("Nomor rekening harus angka, maksimal 16 digit.", "err"); return back("input_pembayaran")
        if f["mode"] == "baru":
            if q("SELECT 1 FROM angsuran WHERE id_akta=? AND bulan_ke<? AND status_bayar='belum'", (an["id_akta"], an["bulan_ke"]), one=True):
                flash("Bayar cicilan sebelumnya dulu (harus berurutan).", "err"); return back("input_pembayaran")
            run("UPDATE angsuran SET status_bayar='lunas' WHERE id_angsuran=?", (an["id_angsuran"],))
        run("UPDATE akta_kredit SET no_rekening=? WHERE id_akta=?", (rek, an["id_akta"])); commit()
        flash(f"Pembayaran cicilan ke-{an['bulan_ke']} atas nama {an['nama']} tersimpan.", "ok")
        return back("input_pembayaran", id=an["id_angsuran"])
    id_ang = request.args.get("id", type=int)
    sel = enrich([q(ANGSURAN_SQL.format(where="an.id_angsuran=?"), (id_ang,), one=True)])[0] if id_ang and q("SELECT 1 FROM angsuran WHERE id_angsuran=?", (id_ang,), one=True) else None
    prog = None
    if sel:
        prog = q("SELECT COUNT(*) FROM angsuran WHERE id_akta=? AND status_bayar='lunas'", (sel["id_akta"],), one=True)[0]
    pil = enrich(q("""SELECT DISTINCT pj.id_pegawai FROM angsuran an JOIN akta_kredit ak USING(id_akta)
                      JOIN pengajuan_perumahan pj USING(id_pengajuan) WHERE an.status_bayar='belum' ORDER BY pj.id_pegawai"""))
    riwayat = enrich(q(ANGSURAN_SQL.format(where="an.status_bayar='lunas'").replace(
        "ORDER BY pj.id_pegawai, an.bulan_ke", "ORDER BY an.id_angsuran DESC LIMIT 20")))
    return render_template("pembayaran.html", sel=sel, prog=prog, pil=pil, riwayat=riwayat, nip=request.args.get("nip", ""))

@app.route("/api/cicilan-belum")             # isi otomatis form pembayaran setelah NIP dipilih
def api_cicilan_belum():
    p = personalia.by_nip(request.args.get("nip", ""))
    rows = enrich(q(ANGSURAN_SQL.format(where="pj.id_pegawai=? AND an.status_bayar='belum'"), (p["id_pegawai"] if p else 0,)))
    if not rows: return jsonify(ok=False, error="Tidak ada cicilan yang belum dibayar untuk NIP ini.")
    r = rows[0]
    lunas = q("SELECT COUNT(*) FROM angsuran WHERE id_akta=? AND status_bayar='lunas'", (r["id_akta"],), one=True)[0]
    return jsonify(ok=True, nama=r["nama"], bank=r["nama_bank"], rekening=r["no_rekening"] or "", tenor=r["tenor_bulan"], lunas=lunas,
                   cicilan=[dict(id=x["id_angsuran"], ke=x["bulan_ke"], total=x["total_cicilan"], jt=x["tgl_jatuh_tempo"]) for x in rows])

@app.route("/input/pembayaran/batal", methods=["POST"])
def batal_pembayaran():
    id_ang = request.form["id_angsuran"]
    if q("SELECT 1 FROM potongan_gaji WHERE id_angsuran=?", (id_ang,), one=True):
        flash("Tidak bisa dibatalkan: potongan sudah dikirim ke Penggajian.", "err"); return back("input_pembayaran", id=id_ang)
    run("UPDATE angsuran SET status_bayar='belum' WHERE id_angsuran=?", (id_ang,)); commit()
    flash("Pembayaran dibatalkan.", "ok"); return back("input_pembayaran")

# ================================================================== LAPORAN (OUTPUT)
@app.route("/laporan/pegawai")
def laporan_pegawai():
    per = periode(); acuan = logic.akhir_periode(per)   # data dari Personalia, masa kerja dihitung sampai akhir periode
    rows = [dict(p, mk=logic.masa_kerja(p["tgl_masuk"], acuan)) for p in personalia.semua() if p["aktif"]]
    for r in rows: r["layak"] = r["mk"] >= logic.MIN_MASA_KERJA
    return render_template("lap_pegawai.html", per=per, rows=rows, n_layak=sum(r["layak"] for r in rows))

@app.route("/laporan/cicilan")
def laporan_cicilan():
    per = periode(); rows = enrich(q(ANGSURAN_SQL.format(where=PER), (per,)))
    tot = {k: sum(r[k] for r in rows) for k in ("bagian_perusahaan", "bagian_pegawai", "total_cicilan")}
    terkirim = q("SELECT COUNT(*) FROM potongan_gaji WHERE periode=?", (per,), one=True)[0]
    return render_template("lap_cicilan.html", per=per, rows=rows, tot=tot, terkirim=terkirim)

@app.route("/penggajian/kirim", methods=["POST"])
def kirim_potongan():                           # laporan cicilan -> Subsistem Penggajian
    per, n = request.form["periode"], 0
    for r in q(ANGSURAN_SQL.format(where=PER), (per,)):
        if not q("SELECT 1 FROM potongan_gaji WHERE id_angsuran=?", (r["id_angsuran"],), one=True):
            run("INSERT INTO potongan_gaji(id_angsuran,id_pegawai,periode,jumlah_potongan) VALUES(?,?,?,?)",
                (r["id_angsuran"], r["id_pegawai"], per, r["bagian_pegawai"])); n += 1
    commit(); flash(f"{n} potongan gaji baru dikirim ke Subsistem Penggajian.", "ok")
    return back("laporan_cicilan", periode=per)

@app.route("/api/potongan/<per>")               # dipanggil Subsistem Penggajian
def api_potongan(per):
    return jsonify([dict(r) for r in q("SELECT id_pegawai, periode, jumlah_potongan FROM potongan_gaji WHERE periode=?", (per,))])

@app.route("/laporan/pembayaran")
def laporan_pembayaran():
    per, banks = periode(), q("SELECT * FROM bank ORDER BY id_bank")
    id_bank = request.args.get("bank", type=int) or (banks[0]["id_bank"] if banks else 0)
    bank = next((b for b in banks if b["id_bank"] == id_bank), None)
    rows = [r for r in enrich(q(ANGSURAN_SQL.format(where=PER + " AND an.status_bayar='lunas'"), (per,))) if r["id_bank"] == id_bank]
    return render_template("lap_bayar.html", per=per, rows=rows, banks=banks, bank=bank)

# ================================================================== DATA CONTOH
def seed_contoh():
    """Isi beberapa cicilan contoh memakai pegawai nyata dari data Personalia (yang masa kerjanya >= 5 tahun)."""
    if q("SELECT 1 FROM akta_kredit", one=True): return
    t = date.today(); awal = date(t.year, t.month, 1)
    layak = [p for p in personalia.semua() if p["aktif"] and p["mk"] >= logic.MIN_MASA_KERJA][:4]
    rencana = [("anuitas", 60, 1, 0), ("flat", 120, 2, 0), ("flat", 84, 3, -2), ("anuitas", 60, 1, 0)]
    for p, (jenis, tenor, bank, geser) in zip(layak, rencana):
        mulai = logic.add_months(awal, geser).isoformat()
        harga = int(plafon_maks(p) * 0.8 / 0.7 // 1_000_000 * 1_000_000)          # rumah seharga 80% dari batas plafon
        simpan_cicilan(dict(mode="baru", nip=p["nip"], harga=harga, tenor=tenor, jenis_bunga=jenis, suku_bunga=10, persen_bank=70,
                            tgl_mulai=mulai, id_bank=bank, no_akta=f"AK-{p['nip']}", tgl_akta=mulai, alamat="Contoh", legalitas="SHM"))
    for p, rek, n in zip([layak[0], layak[2]], ["1234567890123456", "9876543210"], [1, 3]):
        a = q("SELECT ak.id_akta FROM akta_kredit ak JOIN pengajuan_perumahan pj USING(id_pengajuan) WHERE pj.id_pegawai=?", (p["id_pegawai"],), one=True)[0]
        run("UPDATE angsuran SET status_bayar='lunas' WHERE id_akta=? AND bulan_ke<=?", (a, n))
        run("UPDATE akta_kredit SET no_rekening=? WHERE id_akta=?", (rek, a))
    commit()

if __name__ == "__main__":
    init_db()
    with app.app_context(): seed_contoh()
    app.run(debug=True)