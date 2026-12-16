#!/usr/bin/env python3
"""แผนที่ช่องของ (๙) ใบแต่งทนายความ ฉบับที่ศาลทรัพย์สินทางปัญญาและการค้าระหว่างประเทศกลางเผยแพร่
ใช้: build_map_ipitc_lawyer.py <โฟลเดอร์ผล detect (09_1.json 09_2.json)> <forms>
เลขคือ id ของเส้นที่ detect_fields.py พบ (เปิดภาพกำกับเลขดูแล้วจึงตั้งชื่อ 16 ธ.ค. 2569)"""
import sys, json, os
DET, OUT = sys.argv[1:3]
det = {p: json.load(open(os.path.join(DET, f"09_{p}.json"))) for p in (1, 2)}
F = {}
CENTER = {"black_no", "black_year", "red_no", "red_year", "day", "month", "year", "case_kind", "plaintiff", "defendant",
          "postcode", "office_postcode", "birth_month", "birth_year", "license_no"}
def seg(p, i): return [round(v, 1) for v in next(s for s in det[p]["segs"] if s[0] == i)[1:]]
def add(name, label, ids, p=1, **kw):
    f = dict(label=label, p=p, segs=[seg(p, i) for i in ids])
    if name in CENTER: f["align"] = "center"
    if name.endswith("email"): f["raw"] = True
    f.update(kw); F[name] = f
add("black_no", "คดีหมายเลขดำที่", [5]); add("black_year", "คดีหมายเลขดำ ปี พ.ศ. (สองหลักท้าย)", [6])
add("red_no", "คดีหมายเลขแดงที่", [9]); add("red_year", "คดีหมายเลขแดง ปี พ.ศ. (สองหลักท้าย)", [10])
add("court_name", "ศาล (ชื่อต่อจากคำว่า ศาล)", [11]); add("day", "วันที่", [12]); add("month", "เดือน", [13])
add("year", "พุทธศักราช (สองหลักท้าย)", [14]); add("case_kind", "ความ (แพ่ง/อาญา)", [15])
add("plaintiff", "โจทก์", [16]); add("defendant", "จำเลย", [17])
add("client", "ข้าพเจ้า (ผู้แต่งทนายความ และฐานะในคดี — สองบรรทัด)", [18, 19])
add("lawyer", "ขอแต่งให้ (ชื่อทนายความ)", [20])
add("responsible_for", "ข้าพเจ้ายอมรับผิดชอบตามที่ (ชื่อทนายความ)", [24])
add("lawyer_name", "คำรับเป็นทนายความ: ข้าพเจ้า (ชื่อทนายความ)", [1], p=2)
F["lawyer_id_no"] = dict(label="เลขประจำตัวประชาชนของทนายความ ๑๓ หลัก", p=2, kind="boxes", boxes=det[2]["boxes"][:13])
add("birth_month", "เกิด เดือน", [5], p=2); add("birth_year", "เกิด พ.ศ.", [6], p=2)
add("license_no", "ใบอนุญาตให้เป็นทนายความเลขที่", [7], p=2)
for pre, th, ids in (("", "ที่อยู่ปัจจุบัน", [9, 10, 11, 12, 13, 14, 15, 16, 17, 18]), ("office_", "สำนักงาน", [19, 20, 21, 22, 23, 24, 25, 26, 27, 28])):
    for n, l, i in zip(("house_no", "road", "soi", "subdistrict", "district", "province", "postcode", "phone", "fax", "email"),
                       ("เลขที่", "ถนน", "ตรอก/ซอย", "ตำบล/แขวง", "อำเภอ/เขต", "จังหวัด", "รหัสไปรษณีย์", "โทรศัพท์", "โทรสาร", "ไปรษณีย์อิเล็กทรอนิกส์"), ids):
        add(pre + n, f"{th} {l}", [i], p=2)
add("accept_for", "ขอรับเป็นทนายความของ", [29], p=2)
M = dict(form="ipitc_lawyer_appointment", title="(๙) ใบแต่งทนายความ (ฉบับของศาลทรัพย์สินทางปัญญาฯ กลาง)",
         court="ศาลทรัพย์สินทางปัญญาและการค้าระหว่างประเทศกลาง", page_size=[595, 842], pages=2, font_pt=16,
         unfilled=["ช่องลงชื่อผู้แต่งทนายความ ทนายความ และผู้พิพากษา เว้นไว้ให้ลงลายมือชื่อจริง", "คำสั่ง (ของศาล)",
                   "ข้อความอำนาจจำหน่ายสิทธิ ศาลพิมพ์ไว้ในแบบแล้ว (ยอมรับตามที่คู่ความอีกฝ่ายเรียกร้อง ถอนฟ้อง ประนีประนอมยอมความ สละสิทธิหรือใช้สิทธิอุทธรณ์ฎีกา ขอให้พิจารณาคดีใหม่) — ไม่ประสงค์ให้อำนาจข้อใดให้ขีดฆ่าด้วยมือ",
                   "เชื้อชาติ สัญชาติ ไทย · อาชีพ ทนายความ · ได้รับอนุญาตให้ว่าความ ทั่วราชอาณาจักร ศาลพิมพ์ไว้แล้ว",
                   "เกิดวันที่ และ หมู่ที่ (ช่องแคบ ไม่มีเส้นให้พิมพ์) กรอกด้วยมือ"], fields=F)
json.dump(M, open(os.path.join(OUT, "ipitc_lawyer_appointment.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(F), "ช่อง")
