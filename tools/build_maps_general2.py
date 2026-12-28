#!/usr/bin/env python3
"""แผนที่ช่องแบบทั่วไปที่มีเนื้อความยาว (คำสั่งงาน 25 ธ.ค. 2569 ข้อ 3) — กรอกลงไฟล์ที่ศาลเผยแพร่ ต่อใบ (๔๐ ก.) ของศาล
(๗) คำร้อง / คำแถลง / คำขอ · (๑๑) คำให้การจำเลย · (๑๕) บัญชีพยาน + (๑๕ ทวิ) ใบต่อ
ใช้: build_maps_general2.py <โฟลเดอร์ผล detect: c07_1 c07_2 c11_1 c11_2 c40k_1 c40k_2 c15_1 c15_2 c15b_1 c15b_2> <forms>"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN
DET, OUT = sys.argv[1:3]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A4 = [595.3, 842.0]
CEN = {"day", "moo", "postcode", "black_no", "red_no", "age", "birth_day"}
YR2 = " ปี (สองหลักท้าย หลัง ๒๕)"
det = lambda n: json.load(open(os.path.join(DET, n + ".json")))
full = lambda n, wmin=380: [[round(v, 1) for v in s[1:]] for s in det(n)["segs"] if s[2] - s[1] > wmin]

def cont_40k():
    f = "originals/coj/40k_continuation.pdf"
    return {"file": f, "sha256": hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest(),
            "pages": [full("c40k_1"), full("c40k_2")]}

def strike(f, name, label, rect, p=1):
    f.F[name] = dict(label=label + " (สคริปต์ขีดฆ่าคำที่ไม่ใช้เองจาก kind)", p=p, kind="strike", rect=rect)

# ---- (๗) คำร้อง / คำแถลง / คำขอ
f = Form(DET, OUT, "ศาล", "coj_request", "c07", "originals/coj/07_request.pdf", "(๗) คำร้อง / คำแถลง / คำขอ", 2, A4, CEN)
f.add("black_no", "คดีหมายเลขดำที่ (เลข)", [11]).add("black_year", "คดีหมายเลขดำ" + YR2, [12], align="left")
f.add("red_no", "คดีหมายเลขแดงที่ (เลข)", [13]).add("red_year", "คดีหมายเลขแดง" + YR2, [14], align="left")
f.add("court_name", "ศาล (สคริปต์เติมจากชื่อศาลใน spec)", [15], align="center")
f.add("day", "วันที่", [16]).add("month", "เดือน", [17], align="center").add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [18], align="left")
f.add("case_type", "ความ (เช่น แพ่ง อาญา)", [19], align="center").add("plaintiff", "โจทก์", [20], align="center").add("defendant", "จำเลย", [21], align="center")
# เรื่อง ใต้ชื่อแบบ (ไฟล์ของศาลไม่มีเส้น) — ไม่เกินสองบรรทัด ต้องไม่ยาวถึงตราครุฑ
f.add("subject1", "เรื่อง บรรทัด ๑ ใต้ชื่อแบบ (เช่น ขอเลื่อนคดี)", [[116.0, 262.0, 108.0]]).add("subject2", "เรื่อง บรรทัด ๒", [[116.0, 262.0, 130.0]])
f.add("filer", "ข้าพเจ้า (ผู้ยื่น พร้อมฐานะ)", [22]).idboxes("filer_id", "เลขประจำตัวประชาชนผู้ยื่น ๑๓ หลัก", range(1, 14))
for n, l, i in (("race", "เชื้อชาติ", 23), ("nationality", "สัญชาติ", 24), ("occupation", "อาชีพ", 25), ("birth_day", "เกิดวันที่", 26),
                ("birth_month", "เกิดเดือน", 27), ("birth_year", "เกิด พ.ศ.", 28), ("age", "อายุ (ปี)", 29), ("house_no", "อยู่บ้านเลขที่", 30),
                ("moo", "หมู่ที่", 31), ("road", "ถนน", 32), ("soi", "ตรอก/ซอย", 33), ("subdistrict", "ตำบล/แขวง", 34), ("district", "อำเภอ/เขต", 35),
                ("province", "จังหวัด", 36), ("postcode", "รหัสไปรษณีย์", 37), ("phone", "โทรศัพท์", 38), ("fax", "โทรสาร", 39)):
    f.add(n, "ผู้ยื่น " + l, [i])
f.add("email", "ผู้ยื่น ไปรษณีย์อิเล็กทรอนิกส์", [40], raw=True)
# คำที่แบบพิมพ์ให้เลือก — ตำแหน่งจาก pdftotext -bbox (คำว่า คำร้อง กับ ผู้ร้อง ชั้นข้อความของไฟล์อ่านไม่ออก วัดจากภาพ)
for part, y, xs in (("title", 81.5, ([116.5, 146.0], [157.8, 194.2], [206.1, 231.3])),
                    ("lead", 539.7, ([110.5, 140.8], [152.8, 189.1], [201.0, 226.1])),
                    ("signer", 755.8, ([451.0, 474.0], [485.5, 516.3], [528.3, 547.8]))):
    for k, (x0, x1) in zip(("request", "statement", "application"), xs):
        strike(f, f"strike_{part}_{k}", f"ขีดฆ่า {('คำร้อง','คำแถลง','คำขอ')[('request','statement','application').index(k)]} ({part})", [x0, x1, y])
p1 = [[1] + f.seg(1, i) for i in (41, 42, 43, 44)]
p2 = [[2] + s for s in full("c07_2")]
f.extra["body"] = {"lines": p1 + p2, "indent": 72.0, "first_label": "ข้อ ๑", "sign_x": 300.0, "cont": cont_40k(),
                   "pageno": {"x0": 270.0, "x1": 326.0, "y_base": 62.0, "y_cont": [74.0, 62.0]}}
f.unfilled = [SIGN + " (ผู้ร้อง/ผู้แถลง/ผู้ขอ หน้า ๑ และช่องลงชื่อท้ายเนื้อความ)", "สองบรรทัดท้ายหน้า ๑ ใต้ช่องลงชื่อ ไม่กรอก",
              "เนื้อความ: หน้า ๑ มี ๔ บรรทัด หน้า ๒ มี ๒๐ บรรทัด หน้า ๓ เป็นต้นไปต่อใบ (๔๐ ก.) ของศาล"]
f.write()

# ---- (๑๑) คำให้การจำเลย
f = Form(DET, OUT, "ศาล", "coj_answer", "c11", "originals/coj/11_answer.pdf", "(๑๑) คำให้การจำเลย", 2, A4, CEN)
f.add("black_no", "คดีหมายเลขดำที่ (เลข)", [12]).add("black_year", "คดีหมายเลขดำ" + YR2, [13], align="left")
f.add("red_no", "คดีหมายเลขแดงที่ (เลข)", [14]).add("red_year", "คดีหมายเลขแดง" + YR2, [15], align="left")
f.add("court_name", "ศาล (สคริปต์เติมจากชื่อศาลใน spec)", [16], align="center")
f.add("day", "วันที่", [17]).add("month", "เดือน", [18], align="center").add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [19], align="left")
f.add("case_type", "ความ (เช่น แพ่ง อาญา)", [20], align="center").add("plaintiff", "โจทก์", [21], align="center").add("defendant", "จำเลย", [22], align="center")
f.add("filer", "ข้าพเจ้า (จำเลยที่ให้การ — แบบพิมพ์คำว่า จำเลย ต่อท้ายไว้แล้ว)", [23]).idboxes("filer_id", "เลขประจำตัวประชาชนจำเลย ๑๓ หลัก", range(1, 14))
for n, l, i in (("race", "เชื้อชาติ", 24), ("nationality", "สัญชาติ", 25), ("occupation", "อาชีพ", 26), ("birth_day", "เกิดวันที่", 27),
                ("birth_month", "เกิดเดือน", 28), ("birth_year", "เกิด พ.ศ.", [476.5, 517.3, 416.3]), ("age", "อายุ (ปี)", 30), ("house_no", "อยู่บ้านเลขที่", 31),
                ("moo", "หมู่ที่", 32), ("road", "ถนน", 33), ("soi", "ตรอก/ซอย", 34), ("subdistrict", "ตำบล/แขวง", 35), ("district", "อำเภอ/เขต", 36),
                ("province", "จังหวัด", 37), ("postcode", "รหัสไปรษณีย์", 38), ("phone", "โทรศัพท์", 39), ("fax", "โทรสาร", 40)):
    f.add(n, "จำเลย " + l, [i])
f.add("email", "จำเลย ไปรษณีย์อิเล็กทรอนิกส์", [41], raw=True)
f.extra["body"] = {"lines": [[1] + f.seg(1, i) for i in (42, 43, 44, 45, 46)] + [[2] + s for s in full("c11_2")], "indent": 72.0, "first_label": "ข้อ ๑",
                   "sign_x": 300.0, "cont": cont_40k(), "pageno": {"x0": 270.0, "x1": 326.0, "y_base": 62.0, "y_cont": [74.0, 62.0]}}
f.unfilled = [SIGN + " (จำเลย หน้า ๑ และช่องลงชื่อท้ายเนื้อความ)", "สองบรรทัดท้ายหน้า ๑ ใต้ข้อความกรณีจำเลยหลายคน ไม่กรอก (รายละเอียดจำเลยแต่ละคนอยู่ใบต่อท้ายคำให้การ)",
              "เนื้อความ: หน้า ๑ มี ๕ บรรทัด หน้า ๒ มี ๑๙ บรรทัด หน้า ๓ เป็นต้นไปต่อใบ (๔๐ ก.) ของศาล"]
f.write()

# ---- (๑๕) บัญชีพยาน + (๑๕ ทวิ) ใบต่อ — ตารางหนึ่งบรรทัดต่อหนึ่งแถว · เส้นตั้งวัดจากภาพ 200 dpi
ys = lambda n, ids: [next(round(s[3], 1) for s in det(n)["segs"] if s[0] == i) for i in ids]
cols = lambda *xs: [[round(a + 0.6, 1), round(b - 0.2, 1)] for a, b in zip(xs, xs[1:])]
f = Form(DET, OUT, "ศาล", "coj_witness_list", "c15", "originals/coj/15_witness_list.pdf", "(๑๕) บัญชีพยาน", 2, A4, CEN)
f.add("black_no", "คดีหมายเลขดำที่ (เลข)", [9]).add("black_year", "คดีหมายเลขดำ" + YR2, [10], align="left")
f.add("red_no", "คดีหมายเลขแดงที่ (เลข)", [11]).add("red_year", "คดีหมายเลขแดง" + YR2, [12], align="left")
f.add("court_name", "ศาล (สคริปต์เติมจากชื่อศาลใน spec)", [13], align="center")
f.add("day", "วันที่", [14]).add("month", "เดือน", [15], align="center").add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [16], align="left")
f.add("case_type", "ความ (เช่น แพ่ง อาญา)", [17], align="center").add("plaintiff", "โจทก์", [18], align="center").add("defendant", "จำเลย", [19], align="center")
f.add("filer", "ข้าพเจ้า (ผู้ระบุพยาน พร้อมฐานะ)", [20]).add("count", "ขอระบุพยานรวม (อันดับ)", [21], align="center")
b = "originals/coj/15bis_witness_list_cont.pdf"
cb = cols(51.1, 91.8, 254.9, 460.8, 538.2)
f.extra["table"] = {"groups": [{"p": 1, "ys": ys("c15_1", range(24, 31)), "cols": cols(51.1, 92.2, 243.4, 456.1, 531.4)},
                               {"p": 2, "ys": ys("c15_2", range(1, 19)), "cols": cols(51.1, 91.8, 242.3, 495.7, 552.6)}],
    "cont": {"file": b, "sha256": hashlib.sha256(open(os.path.join(ROOT, b), "rb").read()).hexdigest(), "page_count": 2,
             "groups": [{"p": 1, "ys": ys("c15b_1", range(6, 21)), "cols": cb}, {"p": 1, "ys": ys("c15b_1", (24, 25)), "cols": cb},
                        {"p": 2, "ys": ys("c15b_2", range(1, 17)), "cols": cb}],
             "head": {k: [round(v, 1) for v in det("c15b_1")["segs"][i][1:]] for i, k in enumerate(("black_no", "black_year", "red_no", "red_year"))}}}
f.unfilled = [SIGN + " (ผู้ระบุ ทุกหน้าที่มีเส้นลงชื่อ)", "แถวว่างที่เหลือท้ายตาราง ไม่ขีดปิด",
              "ตาราง: หน้า ๑ มี ๗ แถว หน้า ๒ มี ๑๘ แถว เกินแล้วต่อใบ (๑๕ ทวิ) ของศาล ใบละ ๓๓ แถว (หน้าและหลัง)"]
f.write()
