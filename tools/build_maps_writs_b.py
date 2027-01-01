#!/usr/bin/env python3
"""แผนที่ช่อง (๒๘) หมายห้ามชั่วคราว และ (๔๒) หมายบังคับคดี (1 ม.ค. 2570)
ก่อนรัน: fix_injunction_address.py แล้ว detect_fields.py ของ originals/coj/28_injunction.layout.pdf และ 42_execution_writ.pdf หน้า 1
ใช้: build_maps_writs_b.py <โฟลเดอร์ผล detect: 28_1.json 42_1.json> <forms>  (เขียนแผนที่ แล้วเพิ่มหรือแทนรายการใน registry.json)"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN
DET, OUT = sys.argv[1:3]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YR2 = " ปี (สองหลักท้าย หลัง ๒๕)"
CEN = {"day", "month", "moo", "postcode", "black_no", "red_no", "court_name", "case_type", "plaintiff", "defendant", "filed_day", "filed_month", "applicant", "guide", "prohibited"}


def head(x, i):
    """เลขดำ ปีดำ เลขแดง ปีแดง ศาล วัน เดือน ปี ความ(None = ศาลพิมพ์ไว้) โจทก์ จำเลย"""
    x.add("black_no", "คดีหมายเลขดำที่ (เลข)", [i[0]]).add("black_year", "คดีหมายเลขดำ" + YR2, [i[1]], align="left")
    x.add("red_no", "คดีหมายเลขแดงที่ (เลข)", [i[2]]).add("red_year", "คดีหมายเลขแดง" + YR2, [i[3]], align="left")
    x.add("court_name", "ศาล (สคริปต์เติมจากชื่อศาลใน spec)", [i[4]]).add("day", "วันที่ออกหมาย (เว้นไว้ได้)", [i[5]]).add("month", "เดือน", [i[6]])
    x.add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [i[7]], align="left")
    if i[8] is not None:
        x.add("case_type", "ความ (เช่น แพ่ง)", [i[8]])
    x.add("plaintiff", "โจทก์", [i[9]]).add("defendant", "จำเลย", [i[10]])


J, W = "28_injunction", "42_execution_writ"
x = Form(DET, OUT, "ศาล", "coj_injunction", "28", f"originals/coj/{J}.pdf", "(๒๘) หมายห้ามชั่วคราว", 1, [595.3, 842.0], CEN)
head(x, (9, 10, 11, 12, 13, 14, 15, 16, None, 17, 18))
x.add("to", "หมายถึง (ผู้ถูกห้าม สองบรรทัด)", [19, 20]).add("applicant", "ด้วย (ผู้ยื่นคำขอให้ห้ามชั่วคราว)", [21])
x.add("request", "ยื่นคำขอให้ห้ามชั่วคราว (การกระทำที่ห้ามและทรัพย์ ตามคำสั่งศาล สี่บรรทัด)", [22, 23, 24, 25])
x.add("prohibited", "ห้ามไม่ให้ท่าน (ผู้อื่นที่ถูกห้ามด้วย เช่น และบริวาร)", [26], dash=True)
for k, lab, i in (("house_no", "อยู่บ้านเลขที่", 28), ("moo", "หมู่ที่", 29), ("road", "ถนน", 30), ("soi", "ตรอก/ซอย", 31), ("subdistrict", "ตำบล/แขวง", 32),
                  ("district", "อำเภอ/เขต", 33), ("province", "จังหวัด", 34), ("postcode", "รหัสไปรษณีย์", 35), ("phone", "โทรศัพท์", 36)):
    x.add(k, "ผู้รับหมาย " + lab, [i])
x.unfilled = [SIGN + " (ผู้พิพากษา)"]
x.write()

x = Form(DET, OUT, "ศาล", "coj_execution_writ", "42", f"originals/coj/{W}.pdf", "(๔๒) หมายบังคับคดี", 1, [595.3, 842.0], CEN)
head(x, (4, 5, 10, 11, 12, 13, 14, 15, 16, 17, 18))
x.add("to", "หมายถึง (เช่น เจ้าพนักงานบังคับคดี)", [19]).add("applicant", "ด้วยคดีเรื่องนี้ (ผู้ร้องขอให้บังคับคดี)", [20])
x.add("terms", "ซึ่งศาลได้มีคำสั่งให้ (ข้อความตามคำพิพากษาหรือคำสั่ง ห้าบรรทัด)", [21, 22, 23, 24, 25])
x.add("filed_day", "โจทก์ได้ยื่นฟ้องเมื่อวันที่", [26]).add("filed_month", "ยื่นฟ้อง เดือน", [27]).add("filed_year", "ยื่นฟ้อง พ.ศ." + YR2, [28], align="left")
x.add("guide", "ผู้นำเจ้าพนักงานบังคับคดีไปดำเนินการ", [29])
x.unfilled = [SIGN + " (ผู้พิพากษา)"]
x.write()

# ---- ทะเบียน
rp = os.path.join(OUT, "registry.json"); raw = open(rp, encoding="utf-8").read(); R = json.loads(raw)
src = {f["file"]: f for f in json.load(open(os.path.join(OUT, "sources_coj.json"), encoding="utf-8"))["files"]}
tmpl = next(f for f in R["forms"] if f["id"] == "coj_witness_statement")
sha = lambda p: hashlib.sha256(open(os.path.join(ROOT, p), "rb").read()).hexdigest()
for fid, f, title in (("coj_execution_writ", W, "(๔๒) หมายบังคับคดี"), ("coj_injunction", J, "(๒๘) หมายห้ามชั่วคราว")):
    s = src[f"originals/coj/{f}.pdf"]
    assert sha(s["file"]) == s["sha256"], "ไฟล์ต้นฉบับของศาลถูกแก้: " + s["file"]
    e = dict({k: v for k, v in tmpl.items() if k != "render"}, id=fid, title=title, map=fid + ".json",
             note=("ไฟล์ที่ศาลจังหวัดพัทยาเผยแพร่" if "ptyc" in s["url"] else "ไฟล์ในชุดแบบพิมพ์ที่สำนักงานศาลยุติธรรมเผยแพร่")
             + " · แผนที่ช่อง 1 ม.ค. 2570 (tools/build_maps_writs_b.py) · แบบทั่วไปของศาลยุติธรรม ศาลหรือคดีที่มีแบบของตัวเองต้องใช้แบบของศาลนั้น (ด่านศาลอยู่ใน court_form.py)",
             original={k: s[k] for k in ("url", "file_url", "fetched", "file", "sha256")})
    if fid == "coj_injunction":
        w = "originals/coj/28_injunction.layout.pdf"
        e["render"] = {"file": w, "sha256": sha(w), "adjusted": True,
                       "made": "จากไฟล์ PDF ของศาล ซึ่งที่อยู่ผู้รับหมายค่อมสองหน้า — ย้ายสองบรรทัดจากหน้า ๒ มาต่อในหน้า ๑ ด้วยคำสั่งวาดเดิมของไฟล์ ยกบรรทัดผู้พิพากษาและที่อยู่สองบรรทัดแรกขึ้น "
                               "วางเส้นช่องรหัสไปรษณีย์ที่ตกบรรทัดให้อยู่บรรทัดเดียวกับป้าย และตัดหน้า ๒ ที่ว่างออก (tools/fix_injunction_address.py · 1 ม.ค. 2570) ถ้อยคำและตราเหมือนต้นฉบับทุกจุด"}
    R["forms"] = [y for y in R["forms"] if y["id"] != fid]
    R["forms"].insert(next(i for i, y in enumerate(R["forms"]) if y["id"] == "coj_bail_request") + 1, e)
open(rp, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False, indent=1 if raw.startswith('{\n "') else 2) + ("\n" if raw.endswith("\n") else ""))
