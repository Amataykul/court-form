#!/usr/bin/env python3
"""แผนที่ช่องแบบของศาลอาญากรุงเทพใต้ (crimsb.coj.go.th หมวดแบบฟอร์ม ดึง 24 ธ.ค. 2569)
ใช้: build_maps_crimsb.py <โฟลเดอร์ผล detect> <forms>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN
DET, OUT = sys.argv[1:3]
CT = "ศาลอาญากรุงเทพใต้"
A4 = [595.3, 841.9]
CEN = {"case_black_year", "case_red_year", "day", "year", "birth_day", "birth_year", "age", "moo", "postcode"}

def lines(f, name, label, ids, p):
    f.add(name, label + f" ({len(ids)} บรรทัด)", ids, p)

# ---- คำร้องขอปล่อยชั่วคราว ชั้นสอบสวน/พิจารณา
f = Form(DET, OUT, CT, "crimsb_bail_request", "b1", "originals/crimsb/01_bail_request.pdf",
         "(๗) คำร้องขอปล่อยชั่วคราว ชั้นสอบสวน/พิจารณา (ฉบับของศาลอาญากรุงเทพใต้)", 2, A4, CEN)
f.add("case_black_no", "คดีหมายเลขดำที่ (เลข)", [6]).add("case_black_year", "คดีหมายเลขดำ ปี (สองหลักท้าย หลัง ๒๕)", [7])
f.add("case_red_no", "คดีหมายเลขแดงที่ (เลข)", [10]).add("case_red_year", "คดีหมายเลขแดง ปี (สองหลักท้าย หลัง ๒๕)", [11])
f.add("day", "วันที่", [12]).add("month", "เดือน", [13], align="center").add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [14])
f.add("plaintiff", "ผู้ร้อง/โจทก์", [15], align="center").add("defendant", "ผู้ต้องหา/จำเลย (หัวคดี)", [16], align="center")
f.add("name", "ข้าพเจ้า (ผู้ต้องหา/จำเลย ผู้ยื่นคำร้อง)", [17])
f.check("stage_inquiry", "กา: ขอปล่อยชั่วคราวในชั้น สอบสวน", 1).check("stage_trial", "กา: ขอปล่อยชั่วคราวในชั้น พิจารณา", 2)
f.check("stage_appeal", "กา: ขอปล่อยชั่วคราวในชั้น อุทธรณ์/ฎีกา", 3)
f.check("no_security", "กา: โดยไม่มีหลักทรัพย์ประกัน โดยมีญาติหรือบุคคลที่สามารถติดต่อได้", 4)
for k, b in ((1, 18), (2, 21)):
    f.add(f"contact{k}_name", f"บุคคลติดต่อ {k}: ชื่อ", [b]).add(f"contact{k}_relation", f"บุคคลติดต่อ {k}: เกี่ยวข้องเป็น", [b + 1])
    f.add(f"contact{k}_phone", f"บุคคลติดต่อ {k}: หมายเลขโทรศัพท์", [b + 2], raw=True)
f.check("with_security", "กา: โดยมีหลักทรัพย์ประกัน (ถ้อยคำในแบบ: ซึ่งหากศาลอนุญาตให้ปล่อยชั่วคราวจะเสนอมาภายหลัง คือ — ใช้เมื่อมีหลักประกัน)", 5)
for k, (n, l) in enumerate((("cash", "เงินสด (บาท)"), ("bank_deposit", "เงินฝากธนาคาร (บาท)"), ("savings_lottery", "สลากออมสิน/สลากออมทรัพย์ ของ … (บาท)"),
                            ("bail_insurance", "ประกันภัยอิสรภาพ วงเงิน (บาท)"), ("real_estate", "บ้าน/ที่ดิน/ห้องชุด รวมราคา (บาท)"), ("other_security", "อื่น ๆ"))):
    f.check("chk_" + n, "กา: " + l.split(" (")[0], 6 + k).add(n, l, [24 + k])
f.check("em_consent", "กา: ยินยอมใช้อุปกรณ์อิเล็กทรอนิกส์สำหรับติดตามตัว (อีเอ็ม) ในระหว่างปล่อยชั่วคราว", 12)
f.unfilled += ["หน้า ๒ ทั้งหน้าเป็นคำสั่งศาลและส่วนที่ศาลกรอก ระบบไม่กรอก", "ช่องกาทุกช่องต้องได้จากผู้ใช้ ห้ามกาเอง"]
f.write()

# ---- คำร้องขอรับเงินสินบน / เงินรางวัล (ศาลพิมพ์คำว่า ร่าง ไว้มุมบน)
def reward(fid, det, pdf, title, sinbon):
    f = Form(DET, OUT, CT, fid, det, pdf, title, 2, A4, CEN)
    f.add("case_black_no", "คดีหมายเลขดำที่ (เลข)", [8]).add("case_black_year", "คดีหมายเลขดำ ปี (สองหลักท้าย หลัง ๒๕)", [9])
    f.add("case_red_no", "คดีหมายเลขแดงที่ (เลข)", [10]).add("case_red_year", "คดีหมายเลขแดง ปี (สองหลักท้าย หลัง ๒๕)", [11])
    f.add("court_name", "ศาล (ชื่อศาลต่อจากคำว่า ศาล ที่พิมพ์ไว้ เช่น อาญากรุงเทพใต้)", [12])
    f.add("day", "วันที่", [13]).add("month", "เดือน", [14], align="center").add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [15])
    f.add("case_type", "ความ (เช่น อาญา)", [16], align="center")
    f.add("plaintiff", "ผู้ร้อง/โจทก์", [17], align="center").add("defendant", "ผู้ต้องหา/จำเลย", [18], align="center")
    f.add("name", "ข้าพเจ้า (ผู้ร้อง)", [19]).idboxes("id_no", "เลขประจำตัวประชาชน ๑๓ หลัก", list(range(13)))
    for k, (n, l) in enumerate((("race", "เชื้อชาติ"), ("nationality", "สัญชาติ"), ("occupation", "อาชีพ"), ("birth_day", "เกิดวันที่"), ("birth_month", "เกิด เดือน"),
                                ("birth_year", "เกิด พ.ศ."), ("age", "อายุ (ปี)"), ("house_no", "อยู่บ้านเลขที่"), ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"),
                                ("subdistrict", "ตำบล/แขวง"), ("district", "อำเภอ/เขต"), ("province", "จังหวัด (ช่องแคบ ชื่อยาวให้ย่อ เช่น กรุงเทพฯ)"), ("postcode", "รหัสไปรษณีย์"), ("phone", "โทรศัพท์"), ("fax", "โทรสาร"))):
        f.add(n, l, [20 + k], **({"raw": True} if n in ("phone", "fax") else {}))
    f.add("email", "ไปรษณีย์อิเล็กทรอนิกส์", [37], raw=True)
    if sinbon:
        f.add("fugitive", "ผู้หลบหนีการปล่อยชั่วคราวที่แจ้งความนำจับ (ชื่อ ต่อจาก นาย/นาง/นางสาว)", [38])
        lines(f, "item1", "ข้อ ๑ พฤติการณ์ในการสืบหาและแจ้งความนำจับ", [39, 40, 41, 42], 1)
        lines(f, "item2", "ข้อ ๒ ค่าใช้จ่ายในการสืบหาตัวผู้หลบหนี", [43, 44, 45, 46], 1)
    else:
        f.add("officer_other", "ข้าพเจ้าเป็นเจ้าหน้าที่ประเภท อื่น ๆ (ระบุ)", [38]).add("fugitive", "ผู้หลบหนีการปล่อยชั่วคราวที่จับได้ (ชื่อ ต่อจาก นาย/นาง/นางสาว)", [39])
        f.add("item1_other", "ข้อ ๑ อื่น ๆ (ระบุ)", [40])
        lines(f, "item1_1", "ข้อ ๑.๑ พฤติการณ์ในการจับกุมและความเสี่ยงภัยเป็นพิเศษ", [41, 42, 43, 44], 1)
        lines(f, "item1_2", "ข้อ ๑.๒ ค่าพาหนะเดินทางในการติดตามจับกุม", [45, 46, 47, 48], 1)
        lines(f, "item1_3", "ข้อ ๑.๓ ค่าใช้จ่ายอื่น ๆ ในการติดตามจับกุม", [0, 1, 2, 3], 2)
        lines(f, "item2_1", "ข้อ ๒.๑ (เจ้าพนักงานตำรวจศาล) ค่าพาหนะเดินทาง", [4, 5, 6, 7], 2)
        lines(f, "item2_2", "ข้อ ๒.๒ (เจ้าพนักงานตำรวจศาล) ค่าใช้จ่ายอื่น ๆ", [8, 9, 10, 11], 2)
        f.unfilled.append("วงเล็บ ( ) เลือกประเภทเจ้าหน้าที่ (เจ้าพนักงานตำรวจ / เจ้าพนักงานตำรวจศาล / อื่น ๆ) ในย่อหน้าแรกและข้อ ๑ ระบบไม่ทำเครื่องหมาย ให้ทำเอง")
    f.unfilled.append("ศาลพิมพ์คำว่า ร่าง ไว้ที่มุมบนของแบบ — เป็นข้อความในไฟล์ของศาล ระบบไม่แก้")
    f.write()
reward("crimsb_bribe_reward_request", "b2", "originals/crimsb/02_bribe_reward_request.pdf", "คำร้องขอรับเงินสินบน (ผู้แจ้งความนำจับผู้หลบหนีการปล่อยชั่วคราว)", True)
reward("crimsb_capture_reward_request", "b3", "originals/crimsb/03_capture_reward_request.pdf", "คำร้องขอรับเงินรางวัล (เจ้าหน้าที่ผู้จับผู้หลบหนีการปล่อยชั่วคราว)", False)

# ---- งานการเงิน (ไฟล์สแกนของศาล): คำร้องขอรับเงินประกัน · คำร้องขอรับเงินค่าบรรเทาความเสียหาย
def money(fid, det, pdf, title, o, amount_label, extra):
    """o = เลขเส้นของ โจทก์ (หัวคดี) · ลำดับช่องถัดจากนั้นเหมือนกันทั้งสองแบบ"""
    f = Form(DET, OUT, CT, fid, det, pdf, title, 1, A4, CEN)
    f.add("plaintiff", "โจทก์", [o], align="center").add("defendant", "จำเลย", [o + 1], align="center").add("name", "ข้าพเจ้า (ผู้ร้อง)", [o + 2])
    f.idboxes("id_no", "เลขประจำตัวประชาชน ๑๓ หลัก", list(range(13)))
    for k, (n, l) in enumerate((("race", "เชื้อชาติ"), ("nationality", "สัญชาติ"), ("occupation", "อาชีพ"), ("birth_day", "เกิดวันที่"), ("birth_month", "เกิด เดือน"),
                                ("birth_year", "เกิด พ.ศ."), ("age", "อายุ (ปี)"), ("house_no", "อยู่บ้านเลขที่"), ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"),
                                ("subdistrict", "ตำบล/แขวง"), ("district", "อำเภอ/เขต"), ("province", "จังหวัด"), ("postcode", "รหัสไปรษณีย์"), ("phone", "โทรศัพท์"), ("fax", "โทรสาร"))):
        f.add(n, l, [o + 3 + k], **({"raw": True} if n in ("phone", "fax") else {}))
    f.add("email", "ไปรษณีย์อิเล็กทรอนิกส์", [o + 20], raw=True)
    f.add("case_detail", "ข้อ ๑ คดีนี้ (บรรทัดเดียว)", [o + 21]).add("amount", amount_label, [o + 22], align="center")
    extra(f, o)
    f.unfilled.append("ส่วนท้ายแบบ (ลงชื่อผู้ร้อง/ผู้เรียง ผู้เขียน) เว้นไว้ให้ลงลายมือชื่อ")
    return f
def head8(f, o):
    f.add("case_black_no", "คดีหมายเลขดำที่ (เลข)", [1]).add("case_black_year", "คดีหมายเลขดำ ปี (หลังเครื่องหมาย /)", [2])
    f.add("case_red_no", "คดีหมายเลขแดงที่ (เลข)", [4]).add("case_red_year", "คดีหมายเลขแดง ปี (หลังเครื่องหมาย /)", [5])
    f.add("day", "วันที่", [7]).add("month", "เดือน", [8], align="center").add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [9])
    f.add("amount_words", "จำนวนเงินเป็นตัวอักษร (ในวงเล็บ)", [[60, 436, 550.5]], align="center")
    f.add("writer", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เขียน (ชื่อผู้เขียน)", [35])
def head9(f, o):
    f.add("case_black_no", "คดีหมายเลขดำที่ (เลข)", [2]).add("case_black_year", "คดีหมายเลขดำ ปี (หลังเครื่องหมาย /)", [1])
    f.add("case_red_no", "คดีหมายเลขแดงที่ (เลข)", [4]).add("case_red_year", "คดีหมายเลขแดง ปี (หลังเครื่องหมาย /)", [5])
    f.add("day", "วันที่", [8]).add("month", "เดือน", [9], align="center").add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [10])
    f.add("amount_words", "จำนวนเงินเป็นตัวอักษร (ในวงเล็บ)", [34], align="center")
    f.add("writer", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เขียน (ชื่อผู้เขียน)", [39])
money("crimsb_receive_bail_money", "b4", "originals/crimsb/04_receive_bail_money.pdf", "(๗) คำร้องขอรับเงินประกัน (ฉบับของศาลอาญากรุงเทพใต้)", 10,
      "ข้อ ๒ เงินประกันที่นายประกันวางไว้ จำนวน (บาท)", head8).write()
g = money("crimsb_receive_damages_relief", "b5", "originals/crimsb/05_receive_damages_relief.pdf", "(๗) คำร้องขอรับเงินค่าบรรเทาความเสียหาย (ฉบับของศาลอาญากรุงเทพใต้)", 11,
          "ข้อ ๒ เงินบรรเทาความเสียหายที่จำเลยวางไว้ต่อศาล จำนวน (บาท)", head9)
g.unfilled.append("ศาลพิมพ์คำว่า พนักงานอัยการ ไว้หน้าช่องโจทก์ — ช่อง plaintiff ใส่ส่วนที่ต่อจากนั้น")
g.write()
