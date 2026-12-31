#!/usr/bin/env python3
"""แผนที่ช่องแบบทั่วไปฉบับที่ศาลแรงงานกลางเผยแพร่เอง (lbc.coj.go.th หมวดแบบพิมพ์ศาล-PDF · ดึง 31 ธ.ค. 2569)
(๗) คำร้อง คำแถลง คำขอ · (๙) ใบแต่งทนายความ · (๑๑) คำให้การจำเลย · (๑๕)+(๑๕ ทวิ) บัญชีพยาน · (๓๒)+(๓๓) อุทธรณ์ ·
(๓๔)+(๓๕) คำแก้อุทธรณ์ · ใบมอบอำนาจ · ใบต่อ (๔๐ ก.) ใช้ฉบับของศาลเดียวกัน
ใช้: build_maps_1231.py <โฟลเดอร์ผล detect: <ชื่อไฟล์>_<หน้า>.json> <forms>  (lbc_answer วัดแยกไว้แล้ว สคริปต์นี้ปรับเฉพาะค่าศาลและหน้า)"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN
DET, OUT = sys.argv[1:3]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A4 = [595.3, 842.0]
COURT = "ศาลแรงงานกลาง"
CEN = {"day", "month", "year", "moo", "postcode", "black_no", "red_no", "age", "court_name", "case_type", "plaintiff", "defendant", "copies",
       "drafter_moo", "drafter_postcode", "typist_moo", "typist_postcode", "office_moo", "office_postcode", "grantee_moo", "grantee_age"}
YR2 = " ปี (สองหลักท้าย หลัง ๒๕)"
Y4 = "พุทธศักราช (สี่หลัก เช่น ๒๕๗๐ — แบบนี้ไม่พิมพ์ ๒๕ ไว้)"
det = lambda n: json.load(open(os.path.join(DET, n + ".json")))
sha = lambda f: hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest()
full = lambda n: [[round(v, 1) for v in s[1:]] for s in det(n)["segs"] if s[2] - s[1] > 380]
K40 = "originals/lbc/40k_continuation.pdf"
PNO = {"x0": 270.0, "x1": 326.0, "y_base": 62.0, "y_cont": [74.0, 62.0]}
cont_40k = lambda: {"file": K40, "sha256": sha(K40), "pages": [full("40k_continuation_1"), full("40k_continuation_2")]}
form = lambda fid, f, title, n: Form(DET, OUT, COURT, fid, f, f"originals/lbc/{f}.pdf", title, n, A4, CEN)
strike = lambda f, name, label, rect: f.F.__setitem__(name, dict(label=label, p=1, kind="strike", rect=rect))


def idrow(f, name, label, xs, y0, y1, p):
    f.F[name] = dict(label=label, p=p, kind="boxes", boxes=[[round(x + 1.5, 1), round(y0 + 1.6, 1), 15.0, 17.0] for x in xs])
    assert len(xs) == 13


def low(seg):
    """ช่องที่ไข่ปลาเป็นจุดพิมพ์ในบรรทัดเดียวกับคำนำ (จุดอยู่ที่ฐานตัวอักษร) — ลดแนวลงให้ฐานข้อความตรงกับคำนำ"""
    return [seg[0], seg[1], round(seg[2] + 2.4, 1)]


def head(f, bn, rn, court, d, m, y, case, pl, df, split=None, inline=True):
    """หัวแบบ — split = จุดแบ่ง /๒๕ ในเส้นเลขคดี [(ก่อน, หลัง) ดำ, (ก่อน, หลัง) แดง] · ไม่มี = เลขคดีเต็มในช่องเดียว"""
    for (k, th, i, sp) in (("black", "คดีหมายเลขดำ", bn, 0), ("red", "คดีหมายเลขแดง", rn, 1)):
        x0, x1, yy = f.seg(1, i)
        if split:
            a, b = split[sp]
            f.add(k + "_no", th + "ที่ (เลข)", [[x0, a, yy]]).add(k + "_year", th + YR2, [[b, x1 + 6, yy]], align="left")
        else:
            f.add(k + "_no", th + "ที่ (เลขเต็มพร้อมปี เช่น ร ๑๒๓๔/๒๕๖๙ — แบบนี้ไม่พิมพ์ /๒๕ ไว้)", [i])
    f.add("court_name", "ศาล (สคริปต์เติมจากชื่อศาลใน spec)", [low(f.seg(1, court)) if inline else court]).add("day", "วันที่", [d]).add("month", "เดือน", [m]).add("year", Y4, [y])
    if case is not None:
        f.add("case_type", "ความ (เช่น แพ่ง)", [low(f.seg(1, case)) if inline else case])
    f.add("plaintiff", "โจทก์", [pl]).add("defendant", "จำเลย", [df])


# ---- (๗) คำร้อง / คำแถลง / คำขอ
f = form("lbc_request", "request", "(๗) คำร้อง / คำแถลง / คำขอ", 3)
head(f, 7, 8, 9, 10, 11, 12, None, 13, 14, [(483.5, 507.5), (482.2, 506.0)])
f.add("subject1", "เรื่อง บรรทัด ๑ ใต้ชื่อแบบ (เช่น ขอเลื่อนคดี)", [[69.0, 240.0, 106.0]]).add("subject2", "เรื่อง บรรทัด ๒", [[69.0, 240.0, 128.0]])
f.add("filer", "ข้าพเจ้า (ผู้ยื่น พร้อมฐานะ)", [15])
idrow(f, "filer_id", "เลขประจำตัวประชาชนผู้ยื่น ๑๓ หลัก", [189.8] + [225.8 + 18 * i for i in range(4)] + [315.8 + 18 * i for i in range(5)] + [423.8, 441.8, 477.8], 376.3, 396.5, 1)
for n, l, i in (("race", "เชื้อชาติ", 22), ("nationality", "สัญชาติ", 23), ("occupation", "อาชีพ", 24), ("birth_date", "เกิดวันที่ (วัน เดือน ปี ในช่องเดียว)", 25),
                ("age", "อายุ (ปี)", [308.2, 376.0, 445.5]), ("house_no", "อยู่บ้านเลขที่", 27), ("moo", "หมู่ที่", 28), ("road", "ถนน", 29), ("soi", "ตรอก/ซอย", 30),
                ("subdistrict", "ตำบล/แขวง", 31), ("district", "อำเภอ/เขต", 32), ("province", "จังหวัด", 33), ("postcode", "รหัสไปรษณีย์", 34),
                ("phone", "โทรศัพท์", 35), ("fax", "โทรสาร", 36)):
    f.add(n, "ผู้ยื่น " + l, [i])
f.add("email", "ผู้ยื่น ไปรษณีย์อิเล็กทรอนิกส์", [37], raw=True)
for part, y, xs in (("title", 82.0, ([69.3, 101.3], [109.6, 150.7], [159.0, 187.6])), ("lead", 582.3, ([97.4, 128.1], [135.9, 175.3], [183.2, 210.6])),
                    ("signer", 776.5, ([443.4, 468.3], [476.1, 509.8], [517.5, 539.0]))):
    for k, w, (x0, x1) in zip(("request", "statement", "application"), ("คำร้อง", "คำแถลง", "คำขอ"), xs):
        strike(f, f"strike_{part}_{k}", f"ขีดฆ่า {w} ({part}) (สคริปต์ขีดฆ่าคำที่ไม่ใช้เองจาก kind)", [x0, x1, y])
x0, x1, y = f.seg(1, 38)
f.extra["file_pages"] = 8
f.extra["body"] = {"lines": [[1, 175.0, x1, y]] + [[1] + f.seg(1, i) for i in (39, 40, 41, 42)] + [[p] + s for p in (2, 3) for s in full(f"request_{p}")],
                   "indent": 72.0, "first_label": "ข้อ ๑", "sign_x": 300.0, "run_in": False, "min_pages": 2, "cont": cont_40k(), "pageno": PNO}
f.unfilled = [SIGN + " (ผู้ร้อง/ผู้แถลง/ผู้ขอ หน้า ๑ และช่องลงชื่อท้ายเนื้อความ)", "ศาลพิมพ์คำว่า ความแพ่ง ไว้ในแบบ ไม่มีช่องให้กรอกประเภทคดี",
              "เนื้อความ: หน้า ๑ มี ๕ บรรทัด หน้า ๒ และหน้า ๓ หน้าละ ๒๔ บรรทัด (ตัดหน้า ๓ เมื่อไม่ได้ใช้) หน้า ๔ เป็นต้นไปต่อใบ (๔๐ ก.) ของศาลแรงงานกลาง",
              "ไฟล์ของศาลมี ๘ หน้า รวมใบ (๔๐ ก.) และหน้าเปล่าท้ายไฟล์ ระบบใช้ ๓ หน้าแรก"]
f.write()

# ---- (๙) ใบแต่งทนายความ
f = form("lbc_lawyer_appointment", "lawyer_appointment", "(๙) ใบแต่งทนายความ (ฝ่ายจำเลย)", 2)
head(f, 7, 8, 9, 10, 11, 12, 13, 14, 15, [(508.0, 531.0), (509.5, 532.5)], inline=False)
f.add("client", "ข้าพเจ้า (ชื่อจำเลยผู้แต่งทนายความ ตามด้วยลำดับ เช่น นาย ก (ที่ ๒) — แบบพิมพ์คำว่า จำเลย ต่อท้ายไว้แล้ว)", [16])
f.add("client_2", "ข้าพเจ้า บรรทัดที่สอง (เช่น โดยนาย… กรรมการผู้มีอำนาจ)", [17])
x0, x1, y = f.seg(1, 18)
f.add("lawyer", "ขอแต่งให้ (ชื่อทนายความ)", [[x0, 502.0, y]])
f.add("lawyer_title", "คำว่า ทนายความ ชิดขวาบรรทัด ขอแต่งให้ (สคริปต์พิมพ์เองเมื่อมีชื่อทนาย)", [[502.0, x1, y]], align="right", auto="ทนายความ", auto_when="lawyer")
CP = json.load(open(os.path.join(ROOT, "forms", "coj_lawyer_appointment.json")))["fields"]["powers"]
f.add("powers", CP["label"], [19, 20, 21], default=CP["default"])
f.add("responsible_for", "ข้าพเจ้ายอมรับผิดชอบตามที่ … (แบบเว้นช่องไว้ ปกติไม่กรอก)", [22], court_use=True)
f.add("lawyer_name", "คำรับเป็นทนายความ: ข้าพเจ้า (ชื่อทนายความ)", [0], 2)
idrow(f, "lawyer_id", "เลขประจำตัวประชาชนทนายความ ๑๓ หลัก", [212.2, 230.7, 249.2, 267.5, 286.0, 304.5, 323.0, 341.4, 359.8, 378.3, 395.4, 414.0, 433.2], 131.5, 151.4, 2)
f.add("license_no", "ใบอนุญาตให้เป็นทนายความเลขที่", [3], 2).add("license_type", "ได้รับอนุญาตให้ว่าความ (เช่น ตลอดชีพ หรือวันหมดอายุ)", [4], 2)
AD = (("house_no", "เลขที่"), ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"), ("subdistrict", "ตำบล/แขวง"), ("district", "อำเภอ/เขต"),
      ("province", "จังหวัด"), ("postcode", "รหัสไปรษณีย์"), ("phone", "โทรศัพท์"), ("fax", "โทรสาร"), ("email", "ไปรษณีย์อิเล็กทรอนิกส์"))
for pre, lab, i0 in (("", "ที่อยู่ปัจจุบันของทนายความ ", 5), ("office_", "สำนักงาน ", 16)):
    for j, (k, l) in enumerate(AD):
        f.add(pre + k, lab + l, [i0 + j], 2, **({"raw": True} if k == "email" else {}))
f.add("acting_for", "ขอรับเป็นทนายความของ", [27], 2)
f.unfilled = [SIGN + " (ผู้แต่งทนายความ หน้า ๑ · ทนายความ หน้า ๒)", "ศาลพิมพ์คำว่า จำเลย ไว้ท้ายช่อง ข้าพเจ้า จึงใช้ได้เฉพาะฝ่ายจำเลย ฝ่ายโจทก์หรือผู้ร้องใช้แบบ (๙) ทั่วไป",
              "ช่องหลังคำว่า ข้าพเจ้ายอมรับผิดชอบตามที่ และเส้นท้ายข้อความ ตามกฎหมาย (หน้า ๑) ปกติเว้นไว้", "คำสั่งและลายมือชื่อผู้พิพากษา (หน้า ๒) เป็นส่วนของศาล",
              "ช่องอำนาจที่เหลือว่าง ต้องขีดเสียด้วยมือตามหมายเหตุท้ายแบบ"]
f.write()

# ---- (๑๕) บัญชีพยาน + (๑๕ ทวิ) ในไฟล์เดียวกัน — แถวสูง ๔๑.๘ pt ลงข้อความได้แถวละสองบรรทัด
f = form("lbc_witness_list", "witness_list", "(๑๕) บัญชีพยาน", 2)
head(f, 6, 9, 10, 11, 12, 13, 14, 15, 16, [(510.5, 534.0), (509.0, 533.0)])
f.add("filer", "ข้าพเจ้า (ผู้ระบุพยาน พร้อมฐานะ)", [17]).add("count", "ขอระบุพยานรวม (อันดับ)", [18], align="center")
cols = [[43.0, 84.7], [85.5, 233.6], [234.4, 488.8], [489.6, 566.8]]
W = "originals/lbc/witness_list.pdf"
def ys(n, a, b):
    return [v for i in range(a, b + 1) for y in [next(s[3] for s in det(n)["segs"] if s[0] == i)] for v in (round(y - 22.0, 1), round(y - 1.5, 1))]
hd = {}
for k, i, (a, b) in (("black", 0, (510.5, 534.0)), ("red", 1, (509.0, 533.0))):
    _, x0, x1, y = det("witness_list_3")["segs"][i]
    hd[k + "_no"], hd[k + "_year"] = [x0, a, y], [b, x1 + 6, y]
f.extra["file_pages"] = 4
f.extra["table"] = {"sub": 2, "groups": [{"p": 1, "ys": ys("witness_list_1", 21, 26), "cols": cols}, {"p": 2, "ys": ys("witness_list_2", 2, 16), "cols": cols}],
                    "cont": {"file": W, "sha256": sha(W), "first_page": 2, "page_count": 2,
                             "groups": [{"p": 1, "ys": ys("witness_list_3", 4, 15), "cols": cols}, {"p": 2, "ys": ys("witness_list_4", 2, 16), "cols": cols}], "head": hd}}
f.unfilled = [SIGN + " (ผู้ระบุ ทุกหน้า)", "แถวว่างที่เหลือท้ายตาราง ไม่ขีดปิด",
              "ตาราง: หน้า ๑ มี ๖ แถว หน้า ๒ มี ๑๕ แถว แถวละสองบรรทัด เกินแล้วต่อใบ (๑๕ ทวิ) ของศาลแรงงานกลาง ใบละ ๒๗ แถว (หน้าและหลัง)"]
f.write()


# ---- (๓๒)+(๓๓) อุทธรณ์ · (๓๔)+(๓๕) คำแก้อุทธรณ์
def tail(f, doc, order_dr, order_ty, signer):
    f.add("copies", f"ยื่นสำเนา{doc}มาด้วย (ฉบับ)", [0], 3)
    f.add("drafter_name", f"{doc}ฉบับนี้ข้าพเจ้า (ผู้เรียง)", [2], 3).add("drafter_license", "ผู้เรียง ทนายความใบอนุญาตที่", [3], 3)
    names = (("house_no", "อยู่บ้านเลขที่"), ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"), ("near", "ใกล้เคียง"), ("subdistrict", "ตำบล/แขวง"),
             ("district", "อำเภอ/เขต"), ("province", "จังหวัด"), ("postcode", "รหัสไปรษณีย์"), ("phone", "โทรศัพท์"), ("fax", "โทรสาร"), ("email", "ไปรษณีย์อิเล็กทรอนิกส์"))
    for (k, l), i in zip(names, order_dr):
        f.add("drafter_" + k, "ผู้เรียง " + l, [i], 3, **({"raw": True} if k == "email" else {}))
    f.add("typist_name", f"{doc}ฉบับนี้ข้าพเจ้า (ผู้เขียนหรือผู้พิมพ์)", [17], 3)
    for (k, l), i in zip(names, order_ty):
        f.add("typist_" + k, "ผู้เขียนหรือผู้พิมพ์ " + l, [i], 3)
    f.unfilled = [SIGN + f" ({signer} · ผู้เรียง · ผู้เขียนหรือผู้พิมพ์ ในหน้าท้าย)"]


f = form("lbc_appeal", "appeal", "(๓๒) อุทธรณ์ + (๓๓) ท้ายอุทธรณ์", 3)
head(f, 8, 9, 10, 11, 12, 13, 14, 15, 16)
f.add("charge", "ข้อหาหรือฐานความผิด", [17])
x0, x1, y = f.seg(1, 18)
f.add("claim_baht", "จำนวนทุนทรัพย์ (บาท)", [[x0, 352.0, y]], align="center").add("claim_satang", "จำนวนทุนทรัพย์ (สตางค์)", [[377.0, 506.0, y]], align="center")
f.add("filer", "ข้าพเจ้า (ผู้อุทธรณ์ พร้อมฐานะ)", [19]).add("filer_2", "ข้าพเจ้า บรรทัดที่สอง", [20])
f.add("against", "ขอยื่นอุทธรณ์คัดค้าน (เช่น คำพิพากษาศาลแรงงานกลาง)", [21])
y = f.seg(1, 22)[2]
f.add("judgment_day", "คำพิพากษาหรือคำสั่ง ลงวันที่", [[386.3, 415.5, y]], align="center").add("judgment_month", "ลงเดือน", [[442.5, 498.5, y]], align="center")
f.add("judgment_year", "ลง พ.ศ. (สี่หลัก)", [[521.0, 553.0, y]], align="center")
y = f.seg(1, 23)[2]
f.add("read_day", "ที่ได้อ่านเมื่อวันที่", [[151.0, 192.5, y]], align="center").add("read_month", "อ่านเดือน", [[219.5, 297.5, y]], align="center")
f.add("read_year", "อ่าน พ.ศ. (สี่หลัก)", [[320.0, 379.5, y]], align="center")
tail(f, "อุทธรณ์", range(4, 16), (18, 19, 20, 21, 22, 23, 24, 25, 26, 27), "ผู้อุทธรณ์")
f.extra["body"] = {"lines": [[1] + f.seg(1, i) for i in range(24, 34)] + [[2] + s for s in full("appeal_2")], "indent": 72.0, "first_label": "ข้อ ๑",
                   "sign_x": 300.0, "run_in": False, "min_pages": 2, "tail_pages": 1, "cont": cont_40k(), "pageno": PNO}
f.unfilled.append("เนื้อความ: หน้า ๑ มี ๑๐ บรรทัด หน้า ๒ มี ๒๔ บรรทัด เกินแล้วต่อใบ (๔๐ ก.) ของศาลแรงงานกลาง แล้วจึงถึง (๓๓) ท้ายอุทธรณ์")
f.write()

f = form("lbc_appeal_reply", "appeal_reply", "(๓๔) คำแก้อุทธรณ์ + (๓๕) ท้ายคำแก้อุทธรณ์", 3)
head(f, 9, 10, 11, 12, 13, 14, 15, 16, 17)
f.add("filer", "ข้าพเจ้า (ผู้แก้อุทธรณ์ พร้อมฐานะ)", [18]).add("filer_2", "ข้าพเจ้า บรรทัดที่สอง", [19])
f.add("of_whom", "ได้รับสำเนาอุทธรณ์ของ", [20])
tail(f, "คำแก้อุทธรณ์", (4, 5, 6, 7, 8, 9, 11, 10, 12, 13, 14, 15), (18, 19, 20, 21, 22, 23, 24, 25, 26, 27), "ผู้แก้อุทธรณ์")
f.extra["body"] = {"lines": [[1] + f.seg(1, i) for i in range(21, 32)] + [[2] + s for s in full("appeal_reply_2")], "indent": 72.0, "first_label": "ข้อ ๑",
                   "sign_x": 300.0, "run_in": False, "min_pages": 2, "tail_pages": 1, "cont": cont_40k(), "pageno": dict(PNO, y_base=54.0)}
f.unfilled.append("เนื้อความ: หน้า ๑ มี ๑๑ บรรทัด หน้า ๒ มี ๓๑ บรรทัด เกินแล้วต่อใบ (๔๐ ก.) ของศาลแรงงานกลาง แล้วจึงถึง (๓๕) ท้ายคำแก้อุทธรณ์")
f.write()

# ---- ใบมอบอำนาจ (ไฟล์สแกน แถวห่าง ๑๗ pt จึงใช้อักษร ๑๔ pt)
f = form("lbc_power_of_attorney", "power_of_attorney", "ใบมอบอำนาจ (ให้ฟ้องหรือต่อสู้คดี)", 1)
f.add("written_at", "เขียนที่", [0]).add("day", "วันที่", [1]).add("month", "เดือน", [[396.7, 480.0, 177.1]]).add("year", "พ.ศ. (สี่หลัก)", [[503.5, 538.2, 177.1]])
f.add("grantor", "ข้าพเจ้า (๒) ผู้มอบอำนาจ — นิติบุคคลระบุชื่อนิติบุคคลและผู้มีอำนาจกระทำการแทน (สองบรรทัด)", [3, 4])
for (k, l), i in zip((("age", "อายุ (ปี)"), ("house_no", "อยู่บ้านเลขที่"), ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"), ("near", "ใกล้เคียง"),
                      ("subdistrict", "แขวง/ตำบล"), ("district", "เขต/อำเภอ"), ("province", "จังหวัด"), ("phone", "โทรศัพท์")), range(5, 15)):
    f.add(k, "ผู้มอบอำนาจ " + l, [i])
f.add("workplace", "ผู้มอบอำนาจ ที่ทำงาน (สองบรรทัด)", [15, 16])
f.add("grantee", "ขอมอบอำนาจให้ (๓) ผู้รับมอบอำนาจ", [17])
for (k, l), i in zip((("age", "อายุ (ปี)"), ("house_no", "อยู่บ้านเลขที่"), ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"), ("near", "ใกล้เคียง"),
                      ("subdistrict", "แขวง/ตำบล"), ("district", "เขต/อำเภอ"), ("province", "จังหวัด"), ("phone", "โทรศัพท์")), range(18, 28)):
    f.add("grantee_" + k, "ผู้รับมอบอำนาจ " + l, [i])
f.add("sued", "เป็นผู้มีอำนาจฟ้อง (๔) ชื่อผู้ถูกฟ้อง — กรอกเมื่อมอบอำนาจให้ฟ้อง", [28])
f.add("matter", "เรื่อง (๖) เช่น ค่าชดเชย ค่าจ้าง เพิกถอนคำสั่ง — มอบอำนาจต่อสู้คดีให้เติมเลขคดีดำและชื่อศาลด้วย (สองบรรทัด)", [29, 30])
strike(f, "strike_sue", "ขีดฆ่าคำว่า ฟ้อง (ใช้เมื่อมอบอำนาจให้ต่อสู้คดี ตามหมายเหตุ (๕) ท้ายแบบ)", [178.0, 196.6, 404.5])
for v in f.F.values():
    if v.get("kind") != "strike":
        v["pt"] = 14
        v["segs"] = [[a, b, round(y + 1.6, 1)] for a, b, y in v["segs"]]
f.unfilled = [SIGN + " (ผู้มอบอำนาจ ผู้รับมอบอำนาจ พยานสองคน)", "ตราประทับนิติบุคคลและอากรแสตมป์ ทำด้วยมือ (หมายเหตุ (๑) ท้ายแบบ: เฉพาะเรื่องหรือเฉพาะครั้ง ๑๐ บาท ทั้งคดี ๓๐ บาท)",
              "ศาลพิมพ์อำนาจจำหน่ายสิทธิไว้ครบทุกข้อในแบบ (ยอมรับตามที่เรียกร้อง ถอนฟ้อง ประนีประนอม สละสิทธิ อุทธรณ์ฎีกา ขอพิจารณาใหม่) ถ้าผู้มอบไม่ให้ครบ แบบนี้ใช้ไม่ได้"]
f.write()

# ---- (๑๑) คำให้การจำเลย — แผนที่ทำไว้เช้าวันเดียวกัน ปรับให้ใช้กติกาหน้าและศาลเดียวกัน
p = os.path.join(OUT, "lbc_answer.json")
M = json.load(open(p, encoding="utf-8"))
M["court"] = COURT
M["body"]["min_pages"] = 2
M["body"]["run_in"] = False
M["fields"]["answerer_id"]["boxes"] = [[round(x - 0.7, 1), 388.4, 15.0, 17.0] for x in [192.4, 228.4, 246.3, 264.2, 282.1, 318.5, 336.4, 354.3, 372.2, 390.1, 426.5, 444.2, 480.5]]
json.dump(M, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("lbc_answer", len(M["fields"]), "ช่อง (ปรับ)")
