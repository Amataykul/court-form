#!/usr/bin/env python3
"""แผนที่ช่องแบบพิมพ์ศาลทหาร (แบบ ธน.) — ไฟล์ Word ที่ผู้ใช้ได้รับจากศาลทหารโดยตรง (โฟลเดอร์ ได้จากดูงานศาลทหาร ไฟล์ลงวันที่ 27 มี.ค. 2568)
กรอกลง PDF ที่แปลงด้วย Word 2016 (24 ธ.ค. 2569)   ใช้: build_maps_mil.py <โฟลเดอร์ผล detect> <forms>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form
DET, OUT = sys.argv[1:3]
A4 = [595.4, 842]
CEN = {"day", "year", "age", "moo"}
def form(fid, stem, title, pages, court="ศาลทหาร"):
    return Form(DET, OUT, court, fid, stem.split("_")[0], f"originals/mil/{stem}.word2016.pdf", title, pages, A4, CEN)
def case(f, name, label, seg, slash):
    x0, x1, y = f.seg(1, seg)
    f.add(name + "_no", f"{label} (เลข หน้าเครื่องหมาย /)", [[x0, slash[0] - 1.5, y]], align="center")
    f.add(name + "_year", f"{label} ปี (หลังเครื่องหมาย /)", [[slash[1] + 1.5, x1, y]], align="center")
def head(f, black, red, c, bs, rs=None, court=True):
    """c = เลขเส้นช่อง ศาล (หรือเส้น วันที่ ถ้าแบบพิมพ์ชื่อศาลไว้)"""
    case(f, "case_black", "คดีดำที่", black, bs)
    if red is not None: case(f, "case_red", "คดีแดงที่", red, rs)
    if court: f.add("court_name", "ศาล (สคริปต์เติมจากชื่อศาลใน spec)", [c], align="center"); c += 1
    f.add("day", "วันที่", [c]).add("month", "เดือน", [c + 1], align="center").add("year", "พ.ศ. (สี่หลัก)", [c + 2])
    f.add("plaintiff", "โจทก์", [c + 3], align="center").add("defendant", "จำเลย", [c + 4], align="center")
    return c + 5
def lines(f, name, label, ids, p=1): f.add(name, f"{label} ({len(ids)} บรรทัด)", ids, p)
def rng(a, b): return list(range(a, b + 1))
SIGN2 = "ช่องลงชื่อทุกช่อง เว้นไว้ให้ลงลายมือชื่อจริง"
LONG = "เนื้อความมีที่ว่างตามจำนวนบรรทัดของแบบ ยาวกว่านั้นระบบไม่ย่อให้ ต้องย่อข้อความหรือทำเอกสารแนบ"
def composer(f, pre, who, s, p=1):
    f.add(pre + "name", f"{who}: ข้าพเจ้า (ชื่อ)", [s], p).add(pre + "position", f"{who}: ตำแหน่ง", [s + 1], p).add(pre + "unit", f"{who}: สังกัด", [s + 2], p)
    f.add(pre + "subdistrict", f"{who}: ตั้งบ้านเรือนอยู่ ตำบล/แขวง", [s + 3], p).add(pre + "district", f"{who}: อำเภอ/เขต", [s + 4], p).add(pre + "province", f"{who}: จังหวัด", [s + 5], p)

# ธน.๑๐๕ คำร้อง (ไฟล์ของศาลพิมพ์ ศาลทหารกรุงเทพ และคำว่า ร้อง ไว้)
f = form("mil_request", "tn105_request", "(ธน.๑๐๕) คำร้อง (ศาลทหารกรุงเทพ)", 2, court="ศาลทหารกรุงเทพ")
n = head(f, 4, 12, 13, (159.4, 164.3), (153.8, 158.7), court=False)
f.add("name", "ข้าพเจ้า", [n]).add("age", "อายุ (ปี)", [n + 1]).add("house_no", "อยู่บ้านเลขที่", [n + 2]).add("moo", "หมู่ที่", [n + 3]).add("soi", "ตรอก/ซอย", [n + 4])
f.add("road", "ถนน", [n + 5]).add("subdistrict", "ตำบล/แขวง", [n + 6]).add("district", "อำเภอ/เขต", [n + 7]).add("province", "จังหวัด", [n + 8])
f.add("kind", "ขอทำคำ … ยื่นต่อศาล", [27], fixed="ร้อง")
lines(f, "body", "ข้อ ๑ เนื้อความ หน้า ๑", rng(28, 42)); lines(f, "body_p2", "เนื้อความต่อ หน้า ๒", rng(0, 15), 2)
f.add("composer", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เรียง (ชื่อผู้เรียง)", [17], 2)
f.unfilled += [SIGN2, LONG, "ไฟล์ของศาลพิมพ์ ศาลทหารกรุงเทพ และหัวแบบ คำร้อง ไว้ — ใช้ได้เฉพาะคำร้องที่ยื่นศาลทหารกรุงเทพ คำขอ คำแถลง หรือศาลทหารอื่น ระบบไม่สร้างไฟล์"]
f.write()

# ธน.๑๐๗ บัญชีระบุพยาน
f = form("mil_witness_list", "tn107_witness_list", "(ธน.๑๐๗) บัญชีระบุพยาน", 2)
n = head(f, 11, None, 13, (159.4, 164.3))
f.add("name", "ข้าพเจ้า (ผู้ระบุพยาน)", [n])
R1 = [414.2, 450.2, 485.8, 521.8, 557.8, 593.5, 629.5, 665.5, 701.1, 737.1, 773.1]   # เส้นใต้หัวตาราง + เส้นใต้แถว (เส้นสุดท้ายคือกรอบล่าง)
R2 = [70.0, 105.8, 141.7, 177.7, 213.3, 249.3, 285.3, 320.9, 356.9, 392.9, 428.6, 464.6, 500.6, 536.2, 572.2, 608.2, 643.9, 679.9, 715.9, 751.5]
k = 0   # ขอบคอลัมน์วัดจากภาพ: 79.2 136.1 285.1 491.0 554.4
for p, R in ((1, R1), (2, R2)):
    for bot in R[1:]:
        k += 1; y = bot - 11
        f.add(f"r{k}_no", f"แถว {k} (หน้า {p}): ลำดับที่", [[82, 133.5, y]], p, align="center")
        f.add(f"r{k}_witness", f"แถว {k}: ชื่อพยาน", [[139, 282.5, y]], p).add(f"r{k}_address", f"แถว {k}: ที่อยู่", [[288, 488.5, y]], p)
        f.add(f"r{k}_note", f"แถว {k}: หมายเหตุ", [[494, 552, y]], p)
f.unfilled += ["ลงชื่อ ผู้ระบุ (ท้ายหน้า ๑ และหน้า ๒) เว้นไว้ให้ลงลายมือชื่อ", f"ตารางแถวละหนึ่งบรรทัด กรอกได้ {k} แถว (หน้า ๑ สิบแถว หน้า ๒ สิบเก้าแถว)",
               "หมายเหตุท้ายแบบ: พยานซึ่งเป็นเด็กอายุไม่เกิน ๑๘ ปี ให้ระบุวันเดือนปีเกิดไว้ท้ายชื่อพยานด้วย"]
f.write()

# ธน.๑๑๓ ใบแต่งทนาย
f = form("mil_lawyer_appointment", "tn113_lawyer_appointment", "(ธน.๑๑๓) ใบแต่งทนาย", 3)
f.extra["output_pages"] = 2   # หน้า ๓ ของ PDF ฐานเป็นหน้าเปล่า ตัดออก
f.unfilled += ["PDF ฐานที่แปลงจากไฟล์ Word ของศาลมีหน้า ๓เป็นหน้าเปล่าท้ายไฟล์ ผลลัพธ์ตัดออก (output_pages) เหลือ 2 หน้า"]
n = head(f, 10, 12, 13, (155.7, 160.5), (153.8, 158.7))
f.add("name", "ข้าพเจ้า (จำเลย ผู้แต่งทนาย)", [n]).add("lawyer", "ขออนุญาตศาลนี้แต่งให้ (ชื่อทนาย)", [n + 1])
lines(f, "powers", "และให้มีอำนาจ* (อำนาจจำหน่ายสิทธิ ตามหมายเหตุหน้า ๒)", [n + 2, n + 3])
f.add("liability", "ข้าพเจ้ายอมรับผิดชอบตามที่ (ต้องได้จากผู้ใช้ ห้ามเติมถ้อยคำเอง)", [n + 4]).add("lawyer_name_print", "ชื่อทนายในวงเล็บ ใต้ช่องลงชื่อทนายผู้รับรอง", [26], align="center")
f.add("acc_name", "คำรับเป็นทนาย: ข้าพเจ้า (ชื่อทนาย)", [2], 2).add("acc_class", "ทนายความชั้นที่ (ต้องได้จากผู้ใช้)", [3], 2, align="center").add("acc_license", "ใบอนุญาตที่", [4], 2, align="center")
f.add("acc_scope", "ได้รับอนุญาตให้ว่าความ (ต้องได้จากผู้ใช้)", [5], 2).add("acc_house_no", "สำนักงานอยู่บ้านเลขที่", [6], 2).add("acc_road", "ถนน", [7], 2).add("acc_soi", "ตรอก หรือ ซอย", [8], 2)
f.add("acc_near", "ใกล้เคียง", [9], 2).add("acc_subdistrict", "ตำบล/แขวง", [10], 2).add("acc_district", "อำเภอ/เขต", [11], 2).add("acc_province", "จังหวัด", [12], 2)
f.add("acc_client", "ขอรับเป็นทนายความของ", [13], 2)
f.unfilled += [SIGN2, "คำสั่งของศาล (หน้า ๒) เป็นส่วนที่ศาลกรอก", "ช่อง powers: แบบให้กรอกอำนาจจำหน่ายสิทธิให้แจ้งชัด ต้องได้จากผู้ใช้ ห้ามเติมเอง"]
f.write()

def petition(fid, stem, title, black, red, c, bs, rs, subj, extra, body, word):
    f = form(fid, stem, title, 2)
    n = head(f, black, red, c, bs, rs)
    lines(f, "subject", "เรื่อง", rng(n, n + subj - 1)); n += subj
    f.add("name", "ข้าพเจ้า", [n]); n += 1
    for k, (nm, lb) in enumerate(extra): f.add(nm, lb, [n + k])
    n += len(extra)
    lines(f, "body", "ข้อ ๑ เนื้อความ หน้า ๑", rng(n, n + body - 1)); lines(f, "body_p2", "เนื้อความต่อ หน้า ๒", [0, 1, 2], 2)
    f.unfilled += [LONG + f" · ท้าย{word}ใช้แบบแยก"]
    f.write()
petition("mil_appeal", "tn120_appeal", "(ธน.๑๒๐) อุทธรณ์", 11, 13, 14, (163.4, 168.4), (158.4, 163.4), 3,
         (("against", "ขอยื่นอุทธรณ์คัดค้านคำ … (พิพากษา หรือ สั่ง)"), ("lower_court", "ของศาล … (ชื่อศาลต่อจากคำว่า ศาล)"), ("judgment_date", "ที่ได้พิพากษาหรือสั่ง ลงวันที่"), ("read_date", "และอ่านให้จำเลยฟังเมื่อวันที่")), 8, "อุทธรณ์ (ไม่มีไฟล์ท้ายอุทธรณ์ในชุดที่ได้รับ)")
petition("mil_dika", "tn125_dika", "(ธน.๑๒๕) ฎีกา", 9, 12, 13, (163.4, 168.4), (158.4, 163.4), 2,
         (("against", "ขอยื่นฎีกาคัดค้านคำ … (พิพากษา หรือ สั่ง) ศาลทหารกลาง"), ("judgment_date", "ที่ได้พิพากษาหรือสั่ง ลงวันที่"), ("read_date", "และอ่านให้จำเลยฟังเมื่อวันที่")), 8, "ฎีกา (ธน.๑๒๖ mil_dika_end)")

# ธน.๑๒๒ คำแก้ (อุทธรณ์/ฎีกา)
f = form("mil_reply", "tn122_reply", "(ธน.๑๒๒) คำแก้อุทธรณ์/คำแก้ฎีกา", 2)
f.add("kind_title", "หัวแบบ คำแก้ … (อุทธรณ์ หรือ ฎีกา)", [3])
n = head(f, 10, 13, 14, (159.4, 164.4), (153.8, 158.8))
f.add("name", "ข้าพเจ้า", [n]).add("copy_of", "ได้รับสำเนา … (อุทธรณ์ หรือ ฎีกา)", [n + 1]).add("copy_from", "ของ … (ผู้อุทธรณ์/ผู้ฎีกา)", [n + 2]).add("kind", "ขอประทานทำคำแก้ … (อุทธรณ์ หรือ ฎีกา) ยื่นต่อศาล", [n + 3])
lines(f, "body", "ข้อ ๑ เนื้อความ หน้า ๑", rng(n + 4, n + 14)); lines(f, "body_p2", "เนื้อความต่อ หน้า ๒", [0, 1, 2], 2)
f.unfilled += [LONG + " · ท้ายคำแก้ใช้แบบ ธน.๑๒๓ (mil_reply_end)"]
f.write()

# ธน.๑๒๓ ท้ายคำแก้ · ธน.๑๒๖ ท้ายฎีกา
f = form("mil_reply_end", "tn123_reply_end", "(ธน.๑๒๓) ท้ายคำแก้อุทธรณ์/คำแก้ฎีกา", 2)
f.extra["output_pages"] = 1   # หน้า ๒ ของ PDF ฐานเป็นหน้าเปล่า ตัดออก
f.unfilled += ["PDF ฐานที่แปลงจากไฟล์ Word ของศาลมีหน้า ๒เป็นหน้าเปล่าท้ายไฟล์ ผลลัพธ์ตัดออก (output_pages) เหลือ 1 หน้า"]
f.add("kind_title", "หัวแบบ ท้ายคำแก้ … (อุทธรณ์ หรือ ฎีกา)", [0]).add("kind", "คำแก้ … ฉบับนี้ มีสำเนา (อุทธรณ์ หรือ ฎีกา)", [1]).add("copies", "มีสำเนา … ฉบับ (จำนวน)", [2], align="center")
f.add("kind_composer", "คำแก้ … ฉบับนี้ ข้าพเจ้า (ส่วนผู้เรียง)", [4], same="kind"); composer(f, "composer_", "ผู้เรียง", 5)
f.add("kind_typist", "คำแก้ … ฉบับนี้ ข้าพเจ้า (ส่วนผู้พิมพ์/เขียน)", [12], same="kind"); composer(f, "typist_", "ผู้พิมพ์/เขียน", 13)
f.unfilled += [SIGN2]; f.write()
f = form("mil_dika_end", "tn126_dika_end", "(ธน.๑๒๖) ท้ายฎีกา", 1)
f.add("copies", "ฎีกาฉบับนี้มีสำเนา … ฉบับ (จำนวน)", [0], align="center"); composer(f, "composer_", "ผู้เรียง", 2); composer(f, "typist_", "ผู้พิมพ์/เขียน", 9)
f.unfilled += [SIGN2]; f.write()

# ธน.๑๓๖ ใบมอบฉันทะ
f = form("mil_proxy", "tn136_proxy", "(ธน.๑๓๖) ใบมอบฉันทะ", 1)
n = head(f, 10, 12, 13, (159.4, 164.3), (157.7, 162.5))
f.add("name", "ข้าพเจ้า (ผู้มอบฉันทะ)", [n]).add("id_no", "เลขประจำตัวประชาชน ผู้มอบฉันทะ", [n + 1]).add("proxy", "ขอมอบฉันทะให้", [n + 2]).add("proxy_id_no", "เลขประจำตัวประชาชน ผู้รับมอบฉันทะ", [n + 3])
for k, (nm, lb) in enumerate((("house_no", "อยู่บ้านเลขที่"), ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"), ("subdistrict", "ตำบล/แขวง"), ("district", "อำเภอ/เขต"), ("province", "จังหวัด"), ("phone", "โทรศัพท์"))):
    f.add(nm, "ผู้รับมอบฉันทะ: " + lb, [n + 4 + k])
lines(f, "tasks", "กิจการที่มอบให้ทำการแทน", [n + 12, n + 13])
f.unfilled += [SIGN2 + " (ผู้มอบฉันทะ ผู้รับมอบฉันทะ พยานสองคน)"]; f.write()
