#!/usr/bin/env python3
"""แผนที่ช่องของแบบศาลปกครองที่กรอกลงไฟล์ต้นฉบับ (ใบมอบฉันทะ/ใบมอบอำนาจ · ใบแต่งตั้งผู้แทน · คำขอรับเงินสองแบบ · คำร้องขอรับเงินค่าธรรมเนียมศาลคืน)
ใช้: build_maps_admin.py <โฟลเดอร์ผล detect (<ชื่อ>_1.json)> <forms>
เลขคือ id ของเส้น/ช่องที่ detect_fields.py พบ (เปิดภาพกำกับเลขดูแล้วจึงตั้งชื่อ 18 ธ.ค. 2569)
ช่องเลขประจำตัวประชาชนที่ detect ไม่แยกเป็นช่องสี่เหลี่ยม (คำขอรับเงินสองแบบ) แบ่ง ๑๓ ช่องเท่ากันจากเส้นบนและล่างของตาราง"""
import sys, json, os
DET, OUT = sys.argv[1:3]
CENTER = {"black_no", "black_year", "red_no", "red_year", "day", "month", "year", "plaintiff", "defendant", "age", "moo",
          "birth_day", "birth_month", "birth_year", "ord_day", "ord_month", "ord_year", "court_suffix", "postcode"}
SIGN = "ช่องลงชื่อ เว้นไว้ให้ลงลายมือชื่อจริง"
ADMIN = "ศาลปกครอง"


class Form:
    def __init__(self, fid, det, title, court, page_size=(595, 842)):
        self.id, self.title, self.court, self.page_size = fid, title, court, list(page_size)
        self.det = json.load(open(os.path.join(DET, f"{det}_1.json")))
        self.F, self.unfilled = {}, [SIGN]

    def seg(self, i):
        if isinstance(i, list): return i
        return [round(v, 1) for v in next(s for s in self.det["segs"] if s[0] == i)[1:]]

    def add(self, name, label, ids, **kw):
        f = dict(label=label, p=1, segs=[self.seg(i) for i in ids])
        if name in CENTER or name.endswith("_baht") or name.endswith("_no") and name not in ("account_no", "sms_no"): f["align"] = "center"
        f.update(kw); self.F[name] = f; return self

    def check(self, name, label, k):
        self.F[name] = dict(label=label, p=1, kind="check", box=[round(v, 1) for v in self.det["boxes"][k]]); return self

    def idboxes(self, name, label, ks=None, grid=None):
        """ks = เลขช่องสี่เหลี่ยม ๑๓ ช่องจาก detect · grid = (เส้นบน, เส้นล่าง) แบ่ง ๑๓ ช่องเท่ากัน"""
        if ks:
            boxes = [[round(v, 1) for v in self.det["boxes"][k]] for k in ks]
        else:
            t, b = self.seg(grid[0]), self.seg(grid[1])
            w = (t[1] - t[0]) / 13
            boxes = [[round(t[0] + i * w, 1), round(t[2], 1), round(w, 1), round(b[2] - t[2], 1)] for i in range(13)]
        assert len(boxes) == 13, name
        self.F[name] = dict(label=label, p=1, kind="boxes", boxes=boxes); return self

    def write(self):
        M = dict(form=self.id, title=self.title, court=self.court, page_size=self.page_size, pages=1, font_pt=16,
                 unfilled=self.unfilled, fields=self.F)
        json.dump(M, open(os.path.join(OUT, self.id + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(self.id, len(self.F), "ช่อง")


def case_no(f, a, b, c, d):
    f.add("black_no", "คดีหมายเลขดำที่", [a]).add("black_year", "คดีหมายเลขดำ ปี พ.ศ. (สองหลักท้าย หลัง ๒๕)", [b])
    f.add("red_no", "คดีหมายเลขแดงที่", [c]).add("red_year", "คดีหมายเลขแดง ปี พ.ศ. (สองหลักท้าย หลัง ๒๕)", [d])


# ---- ใบมอบอำนาจ/ใบมอบฉันทะ (ชื่อศาลพิมพ์ไว้ว่า ศาลปกครองกลาง)
f = Form("admin_poa", "poa", "ใบมอบอำนาจ/ใบมอบฉันทะ (แบบของศาลปกครอง พิมพ์ชื่อ ศาลปกครองกลาง)", "ศาลปกครองกลาง")
case_no(f, 0, 1, 2, 3)
f.add("day", "วันที่", [4]).add("month", "เดือน", [5]).add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [6])
f.add("plaintiff", "ผู้ฟ้องคดี", [7]).add("defendant", "ผู้ถูกฟ้องคดี", [8]).add("grantor", "ข้าพเจ้า (ผู้มอบ)", [9])
f.idboxes("grantor_id", "เลขประจำตัวประชาชนของผู้มอบ (๑๓ หลัก)", ks=range(1, 14))
f.add("grantee", "ขอมอบฉันทะ/มอบอำนาจให้ (ผู้รับมอบ)", [12])
f.idboxes("grantee_id", "เลขประจำตัวประชาชนของผู้รับมอบ (๑๓ หลัก)", ks=range(14, 27))
for n, l, i in (("address", "อยู่ที่ (ผู้รับมอบ)", 14), ("moo", "หมู่ที่", 16), ("road", "ถนน", 17), ("soi", "ตรอก/ซอย", 18),
                ("subdistrict", "ตำบล/แขวง", 19), ("district", "อำเภอ/เขต", 20), ("province", "จังหวัด", 21), ("phone", "โทรศัพท์", 22),
                ("fax", "โทรสาร", 23), ("email", "ไปรษณีย์อิเล็กทรอนิกส์", 24)):
    f.add(n, l, [i])
f.add("matters", "กิจการที่มอบ (เจ็ดบรรทัด)", [25, 26, 27, 28, 29, 30, 31])
f.add("grantor_name", "(ชื่อผู้มอบใต้ช่องลงชื่อ)", [33], align="center").add("grantee_name", "(ชื่อผู้รับมอบใต้ช่องลงชื่อ)", [35], align="center")
f.add("witness1_name", "(ชื่อพยานใต้ช่องลงชื่อ)", [37], align="center").add("witness2_name", "(ชื่อพยาน/ผู้เขียนใต้ช่องลงชื่อ)", [39], align="center")
f.unfilled += ["คำว่า มอบฉันทะ/มอบอำนาจ ที่พิมพ์คู่กันไว้ ขีดฆ่าคำที่ไม่ใช้ด้วยมือ",
               "แบบนี้พิมพ์ชื่อศาลไว้ว่า ศาลปกครองกลาง — ยื่นที่ศาลปกครองอื่นต้องใช้แบบของศาลนั้นหรือทำเอง (ศาลระบุว่าแบบเป็นตัวอย่าง)"]
f.write()

# ---- ใบแต่งตั้งผู้แทน (หัวแบบพิมพ์ "(ค. ๒)")
f = Form("admin_rep_appointment", "rep", "ใบแต่งตั้งผู้แทน (แบบของศาลปกครอง)", ADMIN)
case_no(f, 0, 1, 2, 3)
f.add("court_suffix", "ชื่อศาลต่อจากคำว่า ศาลปกครอง (สคริปต์เติมเอง)", [4])
f.add("day", "วันที่", [5]).add("month", "เดือน", [6]).add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [7])
f.add("plaintiff", "ผู้ฟ้องคดี", [8]).add("defendant", "ผู้ถูกฟ้องคดี", [9])
f.add("appointor", "ข้าพเจ้า (ผู้ฟ้องคดีผู้แต่งตั้ง)", [10]).add("representative", "ขอแต่งตั้งให้ (ผู้แทน)", [11])
for n, l, i in (("address", "อยู่ที่ (ผู้แทน)", 12), ("moo", "หมู่ที่", 13), ("road", "ถนน", 14), ("soi", "ตรอก/ซอย", 15), ("subdistrict", "ตำบล/แขวง", 16),
                ("district", "อำเภอ/เขต", 17), ("province", "จังหวัด", 18), ("postcode", "รหัสไปรษณีย์", 19), ("phone", "โทรศัพท์", 20)):
    f.add(n, l, [i])
f.add("matters", "กิจการที่แต่งตั้ง (สี่บรรทัด)", [21, 22, 23, 24])
f.add("rep_name", "(ชื่อผู้แทนใต้ช่องลงชื่อ ซ้ายบน)", [29], align="center")
f.add("appointor1_no", "ผู้ฟ้องคดีที่ (ขวาบน)", [28], align="center").add("appointor1_name", "(ชื่อผู้แต่งตั้งผู้แทน ขวาบน)", [30], align="center")
f.add("appointor2_no", "ผู้ฟ้องคดีที่ (ซ้ายล่าง)", [32], align="center").add("appointor2_name", "(ชื่อผู้แต่งตั้งผู้แทน ซ้ายล่าง)", [35], align="center")
f.add("appointor3_no", "ผู้ฟ้องคดีที่ (ขวาล่าง)", [34], align="center").add("appointor3_name", "(ชื่อผู้แต่งตั้งผู้แทน ขวาล่าง)", [36], align="center")
f.unfilled += ["ช่องลงชื่อซ้ายบนพิมพ์ทั้ง ผู้ฟ้องคดีที่ … และ (…) ผู้แทน — ช่องเลขผู้ฟ้องคดีที่ของแถวนี้เว้นไว้ ตรวจกับเจ้าหน้าที่ศาลว่าใช้อย่างไร"]
f.write()

# ---- คำขอรับเงินวางกรณีคดียังไม่ถึงที่สุด
f = Form("admin_receive_deposit", "dep", "คำขอรับเงินวางกรณีคดียังไม่ถึงที่สุด (แบบของศาลปกครอง)", ADMIN)
case_no(f, 5, 6, 7, 8)
f.add("court_suffix", "ชื่อศาลต่อจากคำว่า ศาลปกครอง (สคริปต์เติมเอง)", [9])
f.add("day", "วันที่", [10]).add("month", "เดือน", [11]).add("year", "พุทธศักราช (สี่หลัก)", [12])
f.add("plaintiff", "ผู้ฟ้องคดี", [13]).add("defendant", "ผู้ถูกฟ้องคดี", [14]).add("applicant", "ข้าพเจ้า (เจ้าหนี้ตามคำพิพากษา)", [15])
f.idboxes("applicant_id", "เลขประจำตัวประชาชน (๑๓ หลัก)", grid=(16, 17))
for n, l, i in (("house_no", "ที่อยู่บ้านเลขที่", 18), ("moo", "หมู่ที่", 19), ("subdistrict", "ตำบล/แขวง", 20), ("district", "อำเภอ/เขต", 21),
                ("province", "จังหวัด", 22), ("postcode", "รหัสไปรษณีย์", 23), ("phone", "โทรศัพท์", 24)):
    f.add(n, l, [i])
f.add("judgment", "คดีนี้ ศาลปกครองชั้นต้นมีคำพิพากษาให้ (สองบรรทัด)", [25, 26])
f.add("amount_baht", "วางเงินเพื่อชำระหนี้เป็นเงินจำนวน (บาท)", [27]).add("amount_text", "จำนวนเงินเป็นตัวอักษร", [28])
f.check("to_bank", "ประสงค์ให้นำเงินเข้าบัญชีธนาคาร", 1)
f.add("bank", "ธนาคาร", [29]).add("branch", "สาขา", [30]).add("account_no", "เลขที่บัญชี", [31])
f.check("notify_sms", "แจ้งผลโดยข้อความแจ้งเตือนผ่านโทรศัพท์มือถือ (SMS)", 2).add("sms_no", "SMS หมายเลข", [32])
f.check("notify_email", "แจ้งผลโดยจดหมายอิเล็กทรอนิกส์", 3).add("email", "E-mail address", [33])
f.check("other", "อื่นๆ", 4).add("other_detail", "อื่นๆ (ระบุ)", [34])
f.add("applicant_name", "(ชื่อผู้ขอใต้ช่องลงชื่อ)", [36], align="center")
f.write()

# ---- คำขอรับเงินที่ชำระหนี้ตามคำพิพากษา กรณีคดีถึงที่สุด
f = Form("admin_receive_payment", "pay", "คำขอรับเงินที่ชำระหนี้ตามคำพิพากษา กรณีคดีถึงที่สุด (แบบของศาลปกครอง)", ADMIN)
case_no(f, 4, 5, 6, 7)
f.add("court_suffix", "ชื่อศาลต่อจากคำว่า ศาลปกครอง (สคริปต์เติมเอง)", [8])
f.add("day", "วันที่", [9]).add("month", "เดือน", [10]).add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [11])
f.add("plaintiff", "ผู้ฟ้องคดี", [12]).add("defendant", "ผู้ถูกฟ้องคดี", [13]).add("applicant", "ข้าพเจ้า (ผู้ขอ)", [14])
for n, l, k in (("as_plaintiff", "ในฐานะที่เป็น ผู้ฟ้องคดี", 1), ("as_defendant", "ในฐานะที่เป็น ผู้ถูกฟ้องคดี", 2), ("as_intervener", "ในฐานะที่เป็น ผู้ร้องสอด", 3),
                ("as_appellant", "ในฐานะที่เป็น ผู้อุทธรณ์", 4), ("as_attorney", "ในฐานะที่เป็น ผู้รับมอบอำนาจ", 5), ("as_other", "ในฐานะที่เป็น อื่น (ช่องท้าย)", 6)):
    f.check(n, l, k)
f.add("as_other_detail", "ในฐานะที่เป็น อื่น (ระบุ)", [15])
f.idboxes("applicant_id", "เลขประจำตัวประชาชน (๑๓ หลัก)", grid=(16, 17))
for n, l, i in (("house_no", "ที่อยู่บ้านเลขที่", 18), ("moo", "หมู่ที่", 19), ("road", "ถนน", 20), ("soi", "ตรอก/ซอย", 21), ("subdistrict", "ตำบล/แขวง", 22),
                ("district", "อำเภอ/เขต", 23), ("province", "จังหวัด", 24), ("postcode", "รหัสไปรษณีย์", 25), ("phone", "โทรศัพท์", 26)):
    f.add(n, l, [i])
f.add("amount_baht", "ลูกหนี้วางเงินเพื่อชำระหนี้เป็นเงินจำนวน (บาท)", [27]).add("amount_text", "จำนวนเงินเป็นตัวอักษร", [28])
f.add("bank", "ธนาคาร", [29]).add("branch", "สาขา", [30]).add("account_name", "ชื่อบัญชี", [31]).add("account_no", "เลขที่บัญชี", [32])
f.check("notify_sms", "แจ้งผลโดยข้อความแจ้งเตือนผ่านโทรศัพท์มือถือ (SMS)", 7).add("sms_no", "SMS หมายเลข", [33])
f.check("notify_email", "แจ้งผลโดยจดหมายอิเล็กทรอนิกส์", 8).add("email", "E-mail address", [34])
f.check("other", "อื่น ๆ", 9).add("other_detail", "อื่น ๆ (ระบุ)", [35])
f.add("applicant_name", "(ชื่อผู้ขอใต้ช่องลงชื่อ)", [38], align="center")
f.unfilled += ["กรอบความเห็นของเจ้าหน้าที่ (มุมซ้ายล่าง) สำหรับศาล เว้นไว้"]
f.write()

# ---- คำร้องขอรับเงินค่าธรรมเนียมศาลคืน (ไฟล์ขนาด letter)
f = Form("admin_fee_refund", "fee2", "คำร้องขอรับเงินค่าธรรมเนียมศาลคืน (แบบของศาลปกครอง)", ADMIN, page_size=(612, 792))
case_no(f, 0, 1, 2, 3)
f.add("court_suffix", "ชื่อศาลต่อจากคำว่า ศาลปกครอง (สคริปต์เติมเอง)", [4])
f.add("day", "วันที่", [5]).add("month", "เดือน", [6]).add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [7])
f.add("plaintiff", "ผู้ฟ้องคดี", [8]).add("defendant", "ผู้ถูกฟ้องคดี", [9]).add("petitioner", "ข้าพเจ้า (ผู้ร้อง)", [10])
for n, l, k in (("as_plaintiff", "ในฐานะที่เป็น ผู้ฟ้องคดี", 0), ("as_defendant", "ในฐานะที่เป็น ผู้ถูกฟ้องคดี", 1),
                ("as_appellant", "ในฐานะที่เป็น ผู้อุทธรณ์", 2), ("as_intervener", "ในฐานะที่เป็น ผู้ร้องสอด", 3)):
    f.check(n, l, k)
for n, l, i in (("birth_day", "เกิดวันที่", 11), ("birth_month", "เดือน (เกิด)", 12), ("birth_year", "พ.ศ. (เกิด)", 13), ("age", "อายุ (ปี)", 14),
                ("occupation", "อาชีพ", 15), ("address", "อยู่ที่", 16), ("moo", "หมู่ที่", 17), ("road", "ถนน", 18), ("soi", "ตรอก/ซอย", 19),
                ("subdistrict", "ตำบล/แขวง", 20), ("district", "อำเภอ/เขต", 21), ("province", "จังหวัด", 22), ("postcode", "รหัสไปรษณีย์", 23), ("phone", "โทรศัพท์", 24)):
    f.add(n, l, [i])
f.check("by_central", "คดีนี้ ศาลปกครองกลาง", 4).check("by_supreme", "คดีนี้ ศาลปกครองสูงสุด", 5)
f.check("by_judgment", "ได้มี คำพิพากษา", 6).check("by_order", "ได้มี คำสั่ง", 7)
f.add("ord_day", "เมื่อวันที่", [25]).add("ord_month", "เดือน", [26]).add("ord_year", "พ.ศ.", [27])
f.check("refund_all", "ให้คืนค่าธรรมเนียมศาล ทั้งหมด", 8).check("refund_part", "ให้คืนค่าธรรมเนียมศาล บางส่วน", 9)
f.add("bank", "บัญชีธนาคาร", [28]).add("branch", "สาขา", [29]).add("account_no", "เลขที่บัญชี", [30])
f.check("notify_sms", "แจ้งผลโดยข้อความแจ้งเตือนผ่านโทรศัพท์มือถือ (SMS)", 10).add("sms_no", "SMS หมายเลข", [31])
f.check("notify_email", "แจ้งผลโดยจดหมายอิเล็กทรอนิกส์", 11).add("email", "E-mail address", [32])
f.add("petitioner_name", "(ชื่อผู้ร้องใต้ช่องลงชื่อ)", [36], align="center")
f.unfilled += ["กรอบความเห็นของเจ้าหน้าที่ (มุมซ้ายล่าง) สำหรับศาล เว้นไว้",
               "ช่อง คดีนี้ ศาลปกครองกลาง/ศาลปกครองสูงสุด แบบพิมพ์ไว้เพียงสองศาล — คดีของศาลปกครองในภูมิภาคต้องตรวจกับศาลก่อนใช้"]
f.write()
