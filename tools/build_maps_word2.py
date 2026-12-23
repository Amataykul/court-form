#!/usr/bin/env python3
"""แผนที่ช่องของแบบที่ศาลเผยแพร่เป็นไฟล์ Word ชุดที่ ๒ (ศาลทรัพย์สินทางปัญญาฯ กลาง · ศาลแรงงานภาค ๒) — แปลงเป็น PDF ด้วย Word 2016 23 ธ.ค. 2569
ใช้: build_maps_word2.py <โฟลเดอร์ผล detect (<ชื่อ>_<หน้า>.json)> <forms>   กติกาเดียวกับ build_maps_word.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN, CHECK_NOTE

DET, OUT = sys.argv[1:3]
IP = "ศาลทรัพย์สินทางปัญญาและการค้าระหว่างประเทศกลาง"
LB2 = "ศาลแรงงานภาค ๒"
CENTER = {"black_year", "red_year", "day", "year", "age", "moo", "postcode", "birth_day", "birth_year"}
WORD_NOTE = "ฐานที่กรอกคือ PDF ที่แปลงจากไฟล์ Word ของศาลด้วย Microsoft Word 2016 โดยไม่แก้เนื้อหา — บอกผู้ใช้"
ONLY = sys.argv[3].split(",") if len(sys.argv) > 3 else None
def want(fid): return ONLY is None or fid in ONLY

# ---- คำขอให้ศาลพิพากษาตามยอม (ศาลทรัพย์สินทางปัญญาฯ กลาง · .doc → PDF ๓ หน้า)
if want("ipitc_judgment_by_consent"):
    f = Form(DET, OUT, IP, "ipitc_judgment_by_consent", "j", "originals/ipitc/02_judgment_by_consent.word2016.pdf",
             "คำขอให้ศาลพิพากษาตามยอม", 3, [595.4, 842.0], center=CENTER)
    f.add("black_no", "คดีหมายเลขดำที่ (เลข)", [11]).add("black_year", "คดีหมายเลขดำ ปี (สองหลักท้าย หลัง ๒๕)", [12])
    f.add("red_no", "คดีหมายเลขแดงที่ (เลข)", [14]).add("red_year", "คดีหมายเลขแดง ปี (สองหลักท้าย หลัง ๒๕)", [15])
    f.add("court_name", "ศาล … (สคริปต์เติมจากชื่อศาลใน spec)", [16])
    f.add("day", "วันที่", [17]).add("month", "เดือน", [18], align="center").add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [19])
    f.add("case_type", "ความ (แพ่ง/อาญา)", [21])
    f.add("petitioner", "ผู้ร้อง", [22], align="center").add("respondent", "ผู้ถูกร้อง", [23], align="center")
    f.add("applicant", "ข้าพเจ้า … (ชื่อผู้ยื่นคำขอ)", [24])
    f.idboxes("id_no", "เลขประจำตัวประชาชน ๑๓ หลัก", list(range(3, 16)))
    for n, l, i in (("race", "เชื้อชาติ", 25), ("nationality", "สัญชาติ", 26), ("occupation", "อาชีพ", 27), ("birth_day", "เกิดวันที่", 28),
                    ("birth_month", "เดือน (เกิด)", 29), ("birth_year", "พ.ศ. (เกิด)", 30), ("age", "อายุ", 31), ("house_no", "อยู่บ้านเลขที่", 32),
                    ("moo", "หมู่ที่", 33), ("road", "ถนน", 34), ("soi", "ตรอก/ซอย", 35), ("subdistrict", "ตำบล/แขวง", 36), ("district", "อำเภอ/เขต", 37),
                    ("province", "จังหวัด", 38), ("postcode", "รหัสไปรษณีย์", 39), ("phone", "โทรศัพท์", 40), ("fax", "โทรสาร", 41)):
        f.add(n, l, [i])
    f.add("email", "ไปรษณีย์อิเล็กทรอนิกส์", [42], raw=True)
    f.add("body", "ข้อ ๑ ข้อความของคำขอ (สี่บรรทัดในหน้า ๑ — ยาวกว่านี้ระบบไม่ทำไฟล์ ให้ย่อหรือแนบเอกสารท้ายคำขอ)", [43, 44, 45, 46])
    f.unfilled += ["กรอบมุมซ้ายบน (สั่งในรายงานกระบวนพิจารณา · ไม่มีความจำเป็นให้มีคำพิพากษาในเวลานี้ ยกคำขอ · ลงชื่อ) เป็นของศาล ระบบไม่กรอก",
                   "ลงชื่อ ผู้ร้อง / ผู้แถลง / ผู้ขอ (ต้นหน้า ๒) " + SIGN, "เส้นไข่ปลาหน้า ๒–๓ ใต้ช่องลงชื่อ ระบบไม่กรอก",
                   "คำว่า คำร้อง / คำแถลง / คำขอ และ ผู้ร้อง / ผู้แถลง / ผู้ขอ ขีดฆ่าคำที่ไม่ใช้ด้วยมือ", WORD_NOTE]
    f.write()
