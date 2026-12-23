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

# ---- (รง.๕) บันทึกการแต่งตั้งผู้แทนโจทก์ (ศาลแรงงานภาค ๒ · .doc → PDF ๔ หน้า: หน้า ๑ บันทึก · หน้า ๒–๔ รายชื่อโจทก์ผู้แต่งตั้ง ต่อ)
# เลขคดีกับ /๒๕ อยู่บนเส้นเดียวกัน (seg 5) แบ่งพิกัดจากภาพ · จำนวน … คน ไม่มีเส้น วัดจากตำแหน่งคำ · แถวที่ ๔ ของผู้รับแต่งตั้งไฟล์ศาลไม่มีเส้น ไม่ทำช่อง
if want("lbchnc_rep_appointment"):
    f = Form(DET, OUT, LB2, "lbchnc_rep_appointment", "rg5", "originals/lbchnc/01_rg5_rep_appointment.word2016.pdf",
             "(รง.๕) บันทึกการแต่งตั้งผู้แทนโจทก์ (ฉบับของศาลแรงงานภาค ๒)", 4, [595.4, 842.0], center=CENTER | {"count"})
    f.add("black_no", "คดีหมายเลขดำที่ (เลข)", [[460.0, 493.0, 113.8]], align="center").add("black_year", "คดีหมายเลขดำ ปี (สองหลักท้าย หลัง ๒๕)", [[518.0, 552.0, 113.8]], align="left")
    f.add("day", "วันที่", [8]).add("month", "เดือน", [9], align="center").add("year", "พุทธศักราช (สี่หลัก แบบไม่พิมพ์ ๒๕ ไว้)", [10])
    f.add("plaintiff", "โจทก์", [11], align="center").add("defendant", "จำเลย", [12], align="center")
    f.add("count", "โจทก์อื่น จำนวน … คน (จำนวนผู้รับแต่งตั้ง)", [[163.0, 201.0, 418.6]])
    for k, i in enumerate((13, 15, 17), start=1):
        f.add(f"appointee_{k}", f"ชื่อโจทก์ผู้รับแต่งตั้ง คนที่ {k}", [i])
    n = 0
    for i in (19, 21, 23):
        n += 1; f.add(f"appointer_{n}", f"ชื่อโจทก์ผู้แต่งตั้ง ลำดับ {n} (หน้า ๑)", [i])
    for p, rows in ((2, 26), (3, 25), (4, 25)):
        for r in range(rows):
            n += 1; f.add(f"appointer_{n}", f"ชื่อโจทก์ผู้แต่งตั้ง ลำดับ {n} (หน้า {p})", [2 * r], p)
    f.unfilled += ["ช่อง ลายมือชื่อ ทุกแถว " + SIGN, "คำว่า ข้างท้าย/ตามบันทึกแนบท้ายบันทึกนี้ ขีดฆ่าคำที่ไม่ใช้ด้วยมือ",
                   "ผู้รับแต่งตั้งกรอกได้ ๓ คน (แถวที่ ๔ ไฟล์ของศาลไม่มีเส้น) · ผู้แต่งตั้งเกิน ๗๙ คนใช้ใบต่อ lbchnc_rep_appointment_cont", WORD_NOTE]
    f.write()

# ---- ใบต่อ (บันทึกการแต่งตั้งผู้แทนโจทก์) (ศาลแรงงานภาค ๒ · .docx → PDF ๑ หน้า · ๒๑ แถว)
if want("lbchnc_rep_appointment_cont"):
    f = Form(DET, OUT, LB2, "lbchnc_rep_appointment_cont", "rg5c", "originals/lbchnc/02_rg5_rep_appointment_cont.word2016.pdf",
             "ใบต่อ (บันทึกการแต่งตั้งผู้แทนโจทก์ รง.๕) (ฉบับของศาลแรงงานภาค ๒)", 1, [595.4, 841.8])
    for r in range(21):
        k = r + 1
        f.add(f"seq_{k}", f"แถว {k}: ลำดับที่", [4 * r], align="center")
        f.add(f"case_{k}", f"แถว {k}: เลขคดี", [4 * r + 1], align="center")
        f.add(f"name_{k}", f"แถว {k}: ชื่อ", [4 * r + 2])
    f.unfilled += ["ช่อง ลายมือชื่อ ทุกแถว " + SIGN, "แบบไม่พิมพ์ชื่อศาล แต่ดึงจากเว็บศาลแรงงานภาค ๒ ใช้แนบ รง.๕ ของศาลนี้", WORD_NOTE]
    f.write()

# ---- คำร้องขอไกล่เกลี่ยข้อพิพาทก่อนฟ้อง (ศาลแรงงานภาค ๒ · .doc → PDF ๒ หน้า)
# แบบพิมพ์ ข้อพิพาทแรงงาน ไว้ แต่ช่องกาประเภทข้อพิพาทยังเป็นของคดีแพ่ง (สินเชื่อ มรดก ที่ดิน ฯลฯ) ตามไฟล์ของศาล
if want("lbchnc_premediation"):
    f = Form(DET, OUT, LB2, "lbchnc_premediation", "pm", "originals/lbchnc/03_premediation_request.word2016.pdf",
             "คำร้องขอไกล่เกลี่ยข้อพิพาทก่อนฟ้อง (ฉบับของศาลแรงงานภาค ๒)", 2, [595.4, 842.0],
             center=CENTER | {"r_age", "r_moo", "r_postcode", "r_birth_day", "r_birth_year"})
    f.add("day", "วันที่", [3]).add("month", "เดือน", [4], align="center").add("year", "พุทธศักราช (สี่หลัก แบบไม่พิมพ์ ๒๕ ไว้)", [5])
    f.add("petitioner", "ผู้ร้อง (หัวคดี)", [6], align="center").add("respondent", "ผู้ถูกร้อง (หัวคดี)", [7], align="center")
    def person(pre, who, name_seg, box0, s0):
        f.add(pre + "name", f"{who}: ชื่อ", [name_seg])
        f.idboxes(pre + "id_no", f"{who}: เลขประจำตัวประชาชน ๑๓ หลัก", list(range(box0, box0 + 13)))
        for k, (n, l) in enumerate((("race", "เชื้อชาติ"), ("nationality", "สัญชาติ"), ("occupation", "อาชีพ"), ("birth_day", "เกิดวันที่"),
                                    ("birth_month", "เดือน (เกิด)"), ("birth_year", "พ.ศ. (เกิด)"), ("age", "อายุ"), ("house_no", "อยู่บ้านเลขที่"),
                                    ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"), ("subdistrict", "ตำบล/แขวง"), ("district", "อำเภอ/เขต"),
                                    ("province", "จังหวัด"), ("postcode", "รหัสไปรษณีย์"), ("phone", "โทรศัพท์ (มือถือ)"))):
            f.add(pre + n, f"{who}: {l}", [s0 + k])
        f.add(pre + "email", f"{who}: E-mail", [s0 + 16], raw=True).add(pre + "line_id", f"{who}: ID Line", [s0 + 17], raw=True)
    person("", "ผู้ร้อง", 8, 0, 9)
    person("r_", "ผู้ถูกร้อง", 27, 13, 28)
    f.add("subject", "ข้อพิพาทเรื่อง", [46]).add("amount", "ทุนทรัพย์ (บาท)", [47], align="center")
    for k, (n, l) in enumerate((("type_credit", "สินเชื่อ/ผู้บริโภค"), ("type_contract", "สัญญาต่างๆ/เรียกให้ชำระหนี้"), ("type_tort", "ละเมิด/ค่าเสียหาย"),
                                ("type_family", "ครอบครัว"), ("type_succession", "มรดก"), ("type_land", "ที่ดิน"))):
        f.check(n, f"(กา) ประเภทข้อพิพาท: {l}", 26 + k)
    f.add("cause", "ข้อ ๑. มูลกรณี (สามบรรทัด)", [48, 49, 50])
    f.add("claim", "ข้อ ๒. ข้อเรียกร้อง (สามบรรทัด)", [0, 1, 2], 2)
    f.add("approach", "ข้อ ๓. แนวทางการเจรจาไกล่เกลี่ยในเบื้องต้น ถ้ามี (สามบรรทัด)", [3, 4, 5], 2)
    f.add("dates", "ข้อ ๔. วันที่สะดวกให้นัดไกล่เกลี่ยข้อพิพาท (สองบรรทัด)", [6, 7], 2)
    f.check("ch_in_person", "(กา) ข้อ ๕. เดินทางมาที่ศาลด้วยตนเอง", 0, 2).check("ch_online", "(กา) ข้อ ๕. วิธีการไกล่เกลี่ยออนไลน์", 1, 2)
    f.check("notify_court", "(กา) ข้อ ๖. ประสงค์จะให้ศาลเป็นผู้แจ้งและประสานวันนัด", 2, 2).check("notify_self", "(กา) ข้อ ๖. ข้าพเจ้าประสงค์จะแจ้งให้คู่กรณีทราบด้วยตนเอง", 3, 2)
    f.add("signer", "ชื่อในวงเล็บใต้ช่องลงชื่อผู้ร้อง", [9], 2, align="center")
    f.unfilled += ["ลงชื่อ ผู้ร้อง " + SIGN, CHECK_NOTE,
                   "ช่องกาประเภทข้อพิพาทในไฟล์ของศาลเป็นประเภทคดีแพ่ง ข้อพิพาทแรงงานไม่มีช่องตรง — ไม่กาเว้นผู้ใช้สั่ง", WORD_NOTE]
    f.write()
