#!/usr/bin/env python3
"""แผนที่ช่องของแบบศาลอาญาคดีทุจริตและประพฤติมิชอบ (กลาง · ภาค ๑) จากผล detect_fields.py
ใช้: build_maps_cccm.py <โฟลเดอร์ผล detect (<ชื่อ>_<หน้า>.json)> <forms>
เลขคือ id ของเส้น/ช่องที่ detect_fields.py พบ (เปิดภาพกำกับเลขดูแล้วจึงตั้งชื่อ 16 ธ.ค. 2569)"""
import sys, json, os
DET, OUT = sys.argv[1:3]
CENTER = {"black_no", "black_year", "red_no", "red_year", "day", "month", "year", "plaintiff", "defendant", "age", "moo", "birth_day"}
SIGN = "ช่องลงชื่อ เว้นไว้ให้ลงลายมือชื่อจริง"

class Form:
    def __init__(self, fid, det, title, court, pages):
        self.id, self.title, self.court, self.pages = fid, title, court, pages
        self.det = {p: json.load(open(os.path.join(DET, f"{det}_{p}.json"))) for p in range(1, pages + 1)}
        self.F, self.unfilled = {}, [SIGN]
    def seg(self, p, i):
        if isinstance(i, list): return i
        return [round(v, 1) for v in next(s for s in self.det[p]["segs"] if s[0] == i)[1:]]
    def add(self, name, label, ids, p=1, **kw):
        f = dict(label=label, p=p, segs=[self.seg(p, i) for i in ids])
        if name in CENTER or name.endswith("_baht") or name.endswith("_days"): f["align"] = "center"
        f.update(kw); self.F[name] = f; return self
    def check(self, name, label, k, p=1):
        self.F[name] = dict(label=label, p=p, kind="check", box=self.det[p]["boxes"][k]); return self
    def write(self):
        M = dict(form=self.id, title=self.title, court=self.court, page_size=[595, 842], pages=self.pages, font_pt=16, unfilled=self.unfilled, fields=self.F)
        json.dump(M, open(os.path.join(OUT, self.id + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(self.id, len(self.F), "ช่อง")

R1 = "ศาลอาญาคดีทุจริตและประพฤติมิชอบภาค ๑"
f = Form("cccm1_bail_request", "r1bail", "(๗) คำร้องขอปล่อยชั่วคราว ชั้นสอบสวน/พิจารณา (ฉบับของศาลอาญาคดีทุจริตฯ ภาค ๑)", R1, 1)
f.add("black_no", "คดีหมายเลขดำที่", [8]).add("black_year", "คดีหมายเลขดำ ปี พ.ศ. (สองหลักท้าย)", [9])
f.add("red_no", "คดีหมายเลขแดงที่", [11]).add("red_year", "คดีหมายเลขแดง ปี พ.ศ. (สองหลักท้าย)", [12])
f.add("day", "วันที่", [13]).add("month", "เดือน", [14]).add("year", "พุทธศักราช (สองหลักท้าย)", [15])
f.add("plaintiff", "ผู้ร้อง/โจทก์", [16]).add("defendant", "ผู้ต้องหา/จำเลย", [17]).add("petitioner", "ข้าพเจ้า (ผู้ยื่นคำร้อง)", [18])
f.check("stage_inquiry", "ขอปล่อยชั่วคราวในชั้น สอบสวน", 1).check("stage_trial", "ขอปล่อยชั่วคราวในชั้น พิจารณา", 2).check("stage_appeal", "ขอปล่อยชั่วคราวในชั้น อุทธรณ์/ฎีกา", 3)
f.check("no_security", "โดยไม่มีหลักทรัพย์ประกัน โดยมีญาติหรือบุคคลที่สามารถติดต่อได้", 4)
f.add("contact1_name", "๑. ชื่อ", [19]).add("contact1_relation", "๑. เกี่ยวข้องเป็น", [20]).add("contact1_phone", "๑. หมายเลขโทรศัพท์", [21])
f.add("contact2_name", "๒. ชื่อ", [22]).add("contact2_relation", "๒. เกี่ยวข้องเป็น", [23]).add("contact2_phone", "๒. หมายเลขโทรศัพท์", [24])
f.check("with_security", "โดยมีหลักทรัพย์ประกัน ซึ่งหากศาลอนุญาตให้ปล่อยชั่วคราวจะเสนอมาภายหลัง", 5)
f.check("sec_cash", "เงินสด", 6).add("cash_baht", "เงินสด จำนวน (บาท)", [25])
f.check("sec_deposit", "เงินฝากธนาคาร", 7).add("deposit_baht", "เงินฝากธนาคาร (บาท)", [26])
f.check("sec_lottery", "สลากออมสิน/สลากออมทรัพย์ทวีสินของ ธกส", 8).add("lottery_baht", "สลาก (บาท)", [27])
f.check("sec_insurance", "ประกันภัยอิสรภาพ", 9)
f.check("sec_land", "บ้าน/โฉนดที่ดิน/ห้องชุด", 10).add("land_detail", "บ้าน/โฉนดที่ดิน/ห้องชุด (รายละเอียด)", [28])
f.check("sec_other", "อื่นๆ", 11).add("other_detail", "อื่นๆ (รายละเอียด)", [29])
f.check("em_consent", "ข้าพเจ้ายินยอมใช้อุปกรณ์อิเล็กทรอนิกส์สำหรับติดตามตัว (อีเอ็ม) ในระหว่างปล่อยชั่วคราว", 12)
f.add("drafter", "คำร้องฉบับนี้ข้าพเจ้า … เป็นผู้เรียงและเขียน", [31], align="center")
f.unfilled += ["ป้ายให้เลือก (ผู้ร้อง/โจทก์ · ผู้ต้องหา/จำเลย · ผู้ต้องหา/จำเลย/ผู้ร้อง) ขีดฆ่าด้วยมือ"]
f.write()

f = Form("cccm1_damages_44_1", "r1c441", "(๗) คำร้องเรียกค่าเสียหายตาม ป.วิ.อาญา มาตรา ๔๔/๑ (ฉบับของศาลอาญาคดีทุจริตฯ ภาค ๑)", R1, 2)
f.add("black_no", "คดีหมายเลขดำที่ (หน้าเครื่องหมาย /)", [[472.0, 507.0, 145.3]]).add("black_year", "คดีหมายเลขดำ ปี พ.ศ. (หลัง /)", [[517.0, 556.0, 145.3]])
f.add("red_no", "คดีหมายเลขแดงที่ (หน้าเครื่องหมาย /)", [[467.0, 505.0, 166.9]]).add("red_year", "คดีหมายเลขแดง ปี พ.ศ. (หลัง /)", [[516.0, 560.0, 166.9]])
f.add("day", "วันที่", [7]).add("month", "เดือน", [8]).add("year", "พุทธศักราช (สี่หลัก)", [9])
f.add("plaintiff", "โจทก์", [10]).add("defendant", "จำเลย", [11]).add("petitioner", "ข้าพเจ้า (ผู้ร้อง/ผู้เสียหาย)", [12])
for n, l, i in (("race", "เชื้อชาติ", 13), ("nationality", "สัญชาติ", 14), ("occupation", "อาชีพ", 15), ("birth_day", "เกิดวันที่", 16), ("birth_month", "เดือน (เกิด)", 17),
                ("birth_year", "พ.ศ. (เกิด)", 18), ("age", "อายุ", 19), ("house_no", "อยู่บ้านเลขที่", 20), ("moo", "หมู่ที่", 21), ("road", "ถนน", 22), ("soi", "ตรอก/ซอย", 23),
                ("near", "ใกล้เคียง", 24), ("subdistrict", "ตำบล/แขวง", 25), ("district", "อำเภอ/เขต", 26), ("province", "จังหวัด", 27), ("phone", "โทรศัพท์", 28)):
    f.add(n, l, [i])
f.add("offence", "ข้อ ๑. ด้วยจำเลยได้กระทำความผิดอาญา ฐาน (สองบรรทัด)", [29, 30])
P2 = (("medical_for", "(๑) ค่ารักษาพยาบาล ของ", 0), ("medical_baht", "(๑) เป็นเงิน (บาท)", 1), ("funeral_for", "(๒) ค่าปลงศพผู้ตาย ชื่อ", 2), ("funeral_baht", "(๒) เป็นเงิน (บาท)", 3),
      ("lost_days", "(๓) ค่าขาดประโยชน์ทำมาหาได้ เป็นจำนวน (วัน)", 4), ("lost_per_day_baht", "(๓) วันละ (บาท)", 5), ("lost_total_days", "(๓) รวมเป็น จำนวน (วัน)", 6),
      ("lost_baht", "(๓) รวมเป็นเงิน จำนวน (บาท)", 7), ("lost_total_baht", "(๓) รวมเป็นเงินทั้งสิ้น (บาท)", 8),
      ("support_father_name", "(๔.๑) สำหรับ", 9), ("support_father_of", "(๔.๑) บิดาของ", 10), ("support_father_baht", "(๔.๑) เป็นเงิน (บาท)", 11),
      ("support_mother_name", "(๔.๒) สำหรับ", 12), ("support_mother_of", "(๔.๒) มารดาของ", 13), ("support_mother_baht", "(๔.๒) เป็นเงิน (บาท)", 14),
      ("nonpecuniary_for", "(๕) ค่าสินไหมทดแทนอื่นๆ อันมิใช่ตัวเงิน สำหรับ", 15), ("nonpecuniary_baht", "(๕) เป็นเงินจำนวน (บาท)", 16),
      ("property", "(๖) ทรัพย์สินที่ได้รับความเสียหาย", 17), ("property_baht", "(๖) จำนวนเงิน (บาท)", 18),
      ("total_baht", "รวมเป็นเงินที่ได้รับความเสียหายทั้งสิ้น (บาท)", 22), ("total_text", "จำนวนเงินรวมเป็นตัวอักษร", 23),
      ("claim_baht", "ขอให้ศาลบังคับให้จำเลยชดใช้ค่าเสียหาย จำนวนเงินทั้งสิ้น (บาท)", 24), ("claim_text", "จำนวนเงินที่ขอเป็นตัวอักษร", 25))
for n, l, i in P2: f.add(n, l, [i], p=2)
f.add("other", "(๗) อื่น ๆ (สามบรรทัด)", [19, 20, 21], p=2).add("drafter", "คำร้องฉบับนี้ ข้าพเจ้า … ผู้ร้องเป็นผู้เรียงและผู้พิมพ์", [27], p=2, align="center")
f.unfilled += ["คำนำหน้า นาย/นาง/นางสาว ที่พิมพ์ไว้ ขีดฆ่าด้วยมือ",
               "ประโยคดอกเบี้ย (ร้อยละ ๗.๕ ต่อปี หรือร้อยละ ๕ ต่อปี แล้วแต่กรณี) ศาลพิมพ์ไว้ในแบบ — ต้องเปิดตัวบทตรวจอัตราที่ใช้ได้ก่อนยื่น"]
f.write()

# ---- ศาลกลาง: (ป.๑) คำร้องขอปล่อยชั่วคราว สี่ฉบับ (สอบสวน พิจารณา อุทธรณ์ ฎีกา) โครงเดียวกัน เลข id ต่างกัน
C0 = "ศาลอาญาคดีทุจริตและประพฤติมิชอบกลาง"
PERS = ("race", "nationality", "occupation", "birth_date", "age", "house_no", "moo", "road", "soi", "near", "subdistrict", "district", "province", "postcode", "phone", "fax", "email")
PLAB = dict(race="เชื้อชาติ", nationality="สัญชาติ", occupation="อาชีพ", birth_date="เกิดวันที่ (วัน เดือน ปี)", age="อายุ", house_no="อยู่บ้านเลขที่", moo="หมู่ที่", road="ถนน", soi="ตรอก/ซอย",
            near="ใกล้เคียง", subdistrict="ตำบล/แขวง", district="อำเภอ/เขต", province="จังหวัด", postcode="รหัสไปรษณีย์", phone="โทรศัพท์", fax="โทรสาร", email="ไปรษณีย์อิเล็กทรอนิกส์")
def p1(fid, det, stage, who, ids, year_seg, pers, rel_no, rel, whom, whom_no, drafter, black_prefix):
    f = Form(fid, det, f"(ป.๑) คำร้องขอปล่อยชั่วคราว ระหว่าง{stage} (ฉบับของศาลอาญาคดีทุจริตฯ กลาง)", C0, 1)
    b, by, r, ry, d, m, pl, df, pt = ids
    f.add("black_no", f"คดีหมายเลขดำที่ (แบบพิมพ์ {black_prefix} ไว้แล้ว ใส่เฉพาะเลข)", [b]).add("black_year", "คดีหมายเลขดำ ปี พ.ศ. (สองหลักท้าย)", [by])
    f.add("red_no", "คดีหมายเลขแดงที่ (ใส่เฉพาะเลข ถ้าแบบพิมพ์ อท ไว้แล้ว)", [r]).add("red_year", "คดีหมายเลขแดง ปี พ.ศ. (สองหลักท้าย)", [ry])
    f.add("day", "วันที่", [d]).add("month", "เดือน", [m]).add("year", "พุทธศักราช (" + ("สองหลักท้าย" if isinstance(year_seg, list) else "สี่หลัก") + ")", [year_seg])
    f.add("plaintiff", "ผู้ร้อง" if who == "ผู้ต้องหา" else "โจทก์", [pl]).add("defendant", who, [df]).add("petitioner", "ข้าพเจ้า (ผู้ร้องขอประกัน)", [pt])
    f.F["id_no"] = dict(label="เลขบัตรประจำตัวประชาชน ๑๓ หลัก", p=1, kind="boxes", boxes=f.det[1]["boxes"][1:14])
    for n, i in zip(PERS, pers): f.add(n, PLAB[n], [i], **({"raw": True} if n == "email" else {}))
    if rel_no is not None: f.add("related_no", f"ข้อ ๑. มีความเกี่ยวพันกับ{who}ที่", [rel_no], align="center")
    f.add("relation", f"โดยเป็น (ความเกี่ยวพันกับ{who} — สองบรรทัด)", rel)
    f.add("release_whom", "มีความประสงค์ขอให้ปล่อยตัว (ชื่อ)", [whom]).add("release_no", f"{who}ที่", [whom_no], align="center")
    f.add("drafter", "คำร้องฉบับนี้ข้าพเจ้า … ผู้ร้องขอประกันเป็นผู้เรียง/เขียน", [drafter], align="center")
    f.unfilled += ["ช่องด้านซ้าย (คำสั่งศาล ผู้พิพากษา ราคามาตรฐานกลาง ขอประทานเสนอ) เป็นส่วนของศาล ห้ามกรอก"]
    f.write()
p1("cccm_bail_p1_inquiry", "p1inq", "สอบสวน", "ผู้ต้องหา", (5, 6, 7, 8, 10, 11, 13, 14, 15), 12, list(range(16, 33)), 33, [34, 35], 36, 37, 40, "ฝ.")
p1("cccm_bail_p1_trial", "p1trial", "พิจารณา", "จำเลย", (5, 6, 7, 8, 10, 11, 13, 14, 15), 12, list(range(16, 33)), 33, [34, 35], 36, 37, 39, "อท")
p1("cccm_bail_p1_appeal", "p1app", "อุทธรณ์", "จำเลย", (5, 6, 8, 9, 11, 12, 15, 16, 17), [472.0, 510.0, 198.1], [18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 30, 31, 29, 32, 33, 34], None, [35, 36],
   [210.0, 470.0, 611.0], [512.0, 546.0, 611.0], 39, "อท")
p1("cccm_bail_p1_dika", "p1dika", "ฎีกา", "จำเลย", (5, 6, 7, 8, 9, 10, 12, 13, 14), [472.0, 510.0, 184.3], list(range(15, 32)), 32, [33, 34], [210.0, 473.0, 546.8], [524.0, 551.0, 546.8], 37, "อท")
