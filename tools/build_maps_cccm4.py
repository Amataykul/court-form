#!/usr/bin/env python3
"""แผนที่ช่องของแบบศาลอาญาคดีทุจริตและประพฤติมิชอบภาค ๔ ที่ชั้นข้อความ PDF เพี้ยน (ดึงผ่าน Chrome 18 ธ.ค. 2569 · ทำแผนที่ 19 ธ.ค. 2569)
ใช้: build_maps_cccm4.py <โฟลเดอร์ผล detect (<ชื่อ>_<หน้า>.json)> <forms>
เลขคือ id ของเส้น/ช่องที่ detect_fields.py พบ · ("g", id, k) = ช่องว่างลำดับ k ในเส้น id ที่ tools/ink_gaps.py หาได้จากภาพ (เส้นที่มีตัวพิมพ์แทรก)
เปิดภาพกำกับเลขทุกหน้าแล้วจึงตั้งชื่อช่อง"""
import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ink_gaps

DET, OUT = sys.argv[1:3]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
R4 = "ศาลอาญาคดีทุจริตและประพฤติมิชอบภาค ๔"
SIGN = "ช่องลงชื่อ เว้นไว้ให้ลงลายมือชื่อจริง"
CHECK_NOTE = "ช่องกาทุกช่องต้องได้จากผู้ใช้ ห้ามกาเอง"
COURT_NOTE = "ช่องคำสั่ง ผู้พิพากษา และวันที่สั่ง เป็นของศาล ระบบไม่กรอก"
CENTER = {"black_no", "black_year", "red_no", "red_year", "day", "year", "birth_day", "birth_year", "age", "moo", "postcode",
          "defendant_no", "round", "days", "item_count"}


class Form:
    def __init__(self, fid, det, pdf, title, pages):
        self.id, self.title, self.pages, self.pdf = fid, title, pages, os.path.join(ROOT, pdf)
        self.det = {p: json.load(open(os.path.join(DET, f"{det}_{p}.json"))) for p in range(1, pages + 1)}
        self.img = {}
        self.F, self.unfilled = {}, [SIGN]

    def seg(self, p, i):
        if isinstance(i, list): return i
        if isinstance(i, tuple):
            _, sid, k, *dy = i   # dy: ยกบรรทัดขึ้นให้ฐานตรงตัวพิมพ์ที่ลอยเหนือเส้นไข่ปลา (pt ติดลบ)
            s = next(s for s in self.det[p]["segs"] if s[0] == sid)
            if p not in self.img: self.img[p] = ink_gaps.page_img(self.pdf, p)
            gx = ink_gaps.gaps(self.img[p], s[1], s[2], s[3])
            return [gx[k][0], gx[k][1], round(s[3] + (dy[0] if dy else 0), 1)]
        return [round(v, 1) for v in next(s for s in self.det[p]["segs"] if s[0] == i)[1:]]

    def add(self, name, label, ids, p=1, **kw):
        f = dict(label=label, p=p, segs=[self.seg(p, i) for i in ids])
        if name.split("__")[0] in CENTER or name.endswith("_baht"): f["align"] = "center"
        f.update(kw); self.F[name] = f; return self

    def same(self, name, master, ids, p):
        return self.add(name, self.F[master]["label"] + f" (หน้า {p})", ids, p, same=master)

    def check(self, name, label, k, p=1):
        self.F[name] = dict(label=label, p=p, kind="check", box=[round(v, 1) for v in self.det[p]["boxes"][k]]); return self

    def idboxes(self, name, label, ks, p=1):
        boxes = [[round(v, 1) for v in self.det[p]["boxes"][k]] for k in ks]
        assert len(boxes) == 13
        self.F[name] = dict(label=label, p=p, kind="boxes", boxes=boxes); return self

    def write(self):
        M = dict(form=self.id, title=self.title, court=R4, page_size=[595, 842], pages=self.pages, font_pt=16,
                 unfilled=self.unfilled, fields=self.F)
        json.dump(M, open(os.path.join(OUT, self.id + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(self.id, len(self.F), "ช่อง")


def head(f, nos, dates, pl, de):
    """เลขคดี (หลัง อท) วันที่ และคู่ความ ของแบบ (๗) ภาค ๔"""
    f.add("black_no", "คดีหมายเลขดำที่ อท", [nos[0]]).add("black_year", "คดีหมายเลขดำ ปี (สองหลักท้าย หลัง ๒๕)", [nos[1]])
    f.add("red_no", "คดีหมายเลขแดงที่ อท", [nos[2]]).add("red_year", "คดีหมายเลขแดง ปี (สองหลักท้าย หลัง ๒๕)", [nos[3]])
    f.add("day", "วันที่", [dates[0]]).add("month", "เดือน", [dates[1]], align="center").add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [dates[2]])
    f.add("plaintiff", "โจทก์", [pl]).add("defendant", "จำเลย", [de])


def person(f, s0, byear, age=None):
    """เลขประจำตัวประชาชน … ไปรษณีย์อิเล็กทรอนิกส์ — s0 = id ของช่องเลขประจำตัวประชาชน เรียงตามแบบ (๗) ภาค ๔"""
    names = (("id_no", "เลขประจำตัวประชาชน"), ("race", "เชื้อชาติ"), ("nationality", "สัญชาติ"), ("occupation", "อาชีพ"),
             ("birth_day", "เกิดวันที่"), ("birth_month", "เดือน (เกิด)"), ("birth_year", "พ.ศ. (เกิด)"), ("age", "อายุ"),
             ("house_no", "อยู่บ้านเลขที่"), ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"), ("subdistrict", "ตำบล/แขวง"),
             ("district", "อำเภอ/เขต"), ("province", "จังหวัด"), ("postcode", "รหัสไปรษณีย์"), ("phone", "โทรศัพท์"),
             ("fax", "โทรสาร"), ("email", "ไปรษณีย์อิเล็กทรอนิกส์"))
    k = s0
    for n, l in names:
        if n == "birth_year":
            f.add(n, l, [byear]); k += 1; continue
        if n == "age" and age is not None:
            f.add(n, l + " (ช่องแคบ)", [age], pt=13); continue
        f.add(n, l, [k], **({"raw": True} if n == "email" else {})); k += 1


# ---- (๗) คำร้องขอเปลี่ยนหลักประกัน ขอถอนและรับหลักประกันคืน (๒ หน้า)
f = Form("cccm4_change_security", "cccm4_03_change_security", "originals/cccm4/03_change_security.pdf",
         "(๗) คำร้องขอเปลี่ยนหลักประกัน ขอถอนและรับหลักประกันคืน (ฉบับของศาลอาญาคดีทุจริตฯ ภาค ๔)", 2)
head(f, (4, 5, 6, 7), (10, 11, 12), 15, 16)
f.add("petitioner", "ข้าพเจ้า … (ชื่อผู้ร้อง)", [("g", 17, 0)])
person(f, 18, ("g", 24, 0))
f.add("bail_date", "ข้อ ๑ คดีนี้เมื่อวันที่ … ศาลอนุญาตให้ปล่อยชั่วคราว", [37]).add("defendant_no", "จำเลยที่", [38])
f.add("bail_amount_baht", "มีประกันในวงเงิน จำนวน … บาท", [39])
f.add("old_security", "โดยวางหลักประกัน ดังนี้ (หลักประกันเดิม · สี่บรรทัด)", [40, 41, 42, 43])
f.check("new_land", "หลักประกันใหม่ (กา) โฉนดที่ดิน/หนังสือรับรองการทำประโยชน์", 0, 2)
f.add("land_no", "โฉนดที่ดิน/หนังสือรับรองการทำประโยชน์ เลขที่", [0], 2).add("land_area", "เนื้อที่", [1], 2)
f.add("land_value_baht", "ราคาประเมิน … บาท", [2], 2).add("land_owner", "ซึ่งมีชื่อ … เป็นเจ้าของกรรมสิทธิ์/ผู้มีสิทธิครอบครอง", [3], 2)
f.check("new_cash", "หลักประกันใหม่ (กา) เงินสด", 1, 2).add("cash_amount", "เงินสด จำนวน", [4], 2)
f.check("new_other", "หลักประกันใหม่ (กา) อื่น ๆ", 2, 2).add("new_other_detail", "อื่น ๆ (ระบุหลักประกัน)", [5], 2)
f.add("drafter", "คำร้องฉบับนี้ข้าพเจ้า … เป็นผู้เรียง/เขียน", [("g", 9, 1)], 2, align="center")
f.unfilled += [COURT_NOTE, CHECK_NOTE, "คำว่า ผู้ร้อง/ ผู้ประกัน/จำเลย ท้ายช่องข้าพเจ้า ขีดฆ่าคำที่ไม่ใช้ด้วยมือ",
               "ข้อ ๒ (ขอถอนและรับหลักประกันเดิมคืน) แบบพิมพ์ไว้แล้ว ไม่มีช่องกรอก"]
f.write()

# ---- (๗) คำร้อง/คำแถลง/คำขอ ขอรับหลักประกันคืน (๒ หน้า)
f = Form("cccm4_return_security", "cccm4_04_return_security", "originals/cccm4/04_return_security.pdf",
         "(๗) คำร้อง/คำแถลง/คำขอ ขอรับหลักประกันคืน (ฉบับของศาลอาญาคดีทุจริตฯ ภาค ๔)", 2)
head(f, (("g", 5, 1), 6, ("g", 7, 0), 8), (9, 10, 11), 16, 17)
f.add("petitioner", "ข้าพเจ้า … ผู้ประกัน/ผู้ร้อง", [("g", 18, 0)])
f.add("id_no", "เลขประจำตัวประชาชน", [19])
for n, l, i in (("race", "เชื้อชาติ", 20), ("nationality", "สัญชาติ", 21), ("occupation", "อาชีพ", 22), ("birth_day", "เกิดวันที่", 23),
                ("birth_month", "เดือน (เกิด)", 24)):
    f.add(n, l, [i])
f.add("birth_year", "พ.ศ. (เกิด)", [("g", 25, 0)])   # ช่องอายุระหว่าง อายุ…ปี กว้างราว ๙ pt พิมพ์ไม่ได้ ให้เขียนด้วยมือ
for n, l, i in (("house_no", "อยู่บ้านเลขที่", 26), ("moo", "หมู่ที่", 27), ("road", "ถนน", 28), ("soi", "ตรอก/ซอย", 29),
                ("subdistrict", "ตำบล/แขวง", 30), ("district", "อำเภอ/เขต", 31), ("province", "จังหวัด", 32), ("postcode", "รหัสไปรษณีย์", 33),
                ("phone", "โทรศัพท์", 34), ("fax", "โทรสาร", 35)):
    f.add(n, l, [i])
f.add("email", "ไปรษณีย์อิเล็กทรอนิกส์", [36], raw=True)
f.add("security", "ข้อ ๑ ผู้ประกันได้วางหลักประกันเป็น … (สองบรรทัด)", [("g", 37, 1), ("g", 38, 0)])
f.add("defendant_no", "ไว้ประกันจำเลยที่ (ช่องแคบ ใส่เลขตัวเดียว)", [("g", 38, 1)])
f.check("reason_judgment", "(กา) คดีนี้ศาลได้มีคำพิพากษาแล้ว", 0)
f.check("reason_replaced", "(กา) ศาลมีคำสั่งอนุญาตให้จำเลยเปลี่ยนผู้ประกันและหลักประกันแล้ว", 1)
f.check("reason_complaint_withdrawn", "(กา) ศาลมีคำสั่งอนุญาตให้ผู้เสียหายถอนคำร้องทุกข์แล้ว", 2)
f.check("reason_prosecution_withdrawn", "(กา) ศาลมีคำสั่งอนุญาตให้โจทก์ถอนฟ้องจำเลยแล้ว", 0, 2)
f.check("reason_other", "(กา) อื่น ๆ", 1, 2).add("reason_other_detail", "อื่น ๆ (ระบุ)", [("g", 2, 0)], 2)
f.add("drafter", "คำร้องฉบับนี้ข้าพเจ้า … เป็นผู้เรียง/พิมพ์", [("g", 7, 1)], 2, align="center")
f.unfilled += ["ช่อง ตรวจคืน แจ้งถอนอายัด ผู้พิพากษา และวันที่สั่ง เป็นของศาล ระบบไม่กรอก", CHECK_NOTE,
               "คำว่า คำร้อง/คำแถลง/คำขอ และ ผู้ประกัน/ผู้ร้อง ขีดฆ่าคำที่ไม่ใช้ด้วยมือ",
               "ช่องอายุ (ระหว่าง อายุ … ปี) แคบเกินพิมพ์ ให้เขียนด้วยมือ และบอกผู้ใช้"]
f.write()

# ---- (๗) คำร้องขอปล่อยชั่วคราวก่อนวันนัด (๒ หน้า)
f = Form("cccm4_bail_before_filing", "cccm4_05_bail_before_filing", "originals/cccm4/05_bail_before_filing.pdf",
         "(๗) คำร้องขอปล่อยชั่วคราวก่อนวันนัด (ฉบับของศาลอาญาคดีทุจริตฯ ภาค ๔)", 2)
head(f, (4, 5, 6, 7), (10, 11, 12), 14, 15)
f.add("petitioner", "ข้าพเจ้า … จำเลย/ผู้ร้อง", [("g", 16, 0)])
person(f, 17, ("g", 23, 0))
f.add("order_date", "ข้อ ๑ คดีนี้เมื่อวันที่ … ศาลได้มีคำสั่งให้ประทับฟ้อง", [("g", 36, 1)])
f.add("defendant_no", "ได้มีคำสั่งให้หมายเรียกจำเลยที่", [("g", 39, 0)])
f.add("answer_date", "มาสอบคำให้การ ในวันที่", [("g", 39, 1)]).add("answer_time", "เวลา … นาฬิกา", [("g", 40, 0)], align="center")
f.same("defendant_no_2", "defendant_no", [("g", 41, 2)], 1)
f.F["defendant_no_2"]["align"] = "center"
f.add("item_count", "ขอยื่นหลักทรัพย์เป็นหลักประกัน จำนวน … รายการ", [("g", 43, 0)])
f.add("securities", "รายการหลักทรัพย์ ดังนี้ (บรรทัดแรกหน้า ๑ ต่อหน้า ๒ ข้อ ๑) ห้าบรรทัด", [("g", 43, 1)])
f.add("securities_2", "รายการหลักทรัพย์ (ต่อ) หน้า ๒ (สี่บรรทัด)", [("g", 0, 1), 1, 2, 3], 2)
f.add("owner", "ซึ่งหลักทรัพย์ที่เป็นประกันรายการดังกล่าว เป็นของ … ผู้ขอประกัน", [("g", 4, 1, -4.5)], 2, align="center")
f.add("total_value_baht", "รวมราคาหลักทรัพย์เป็นประกันในวงเงิน … บาท", [("g", 5, 0, -4.5)], 2)
f.same("defendant_no_3", "defendant_no", [("g", 6, 2, -4.5)], 2)
f.F["defendant_no_3"]["align"] = "center"
f.add("drafter", "คำร้องฉบับนี้ข้าพเจ้า … เป็นผู้เรียง/เขียน", [("g", 11, 1, -4.5)], 2, align="center")
f.unfilled += [COURT_NOTE, "ต้องยื่นพร้อมคำร้องขอปล่อยชั่วคราว สัญญาประกัน และเอกสารประกอบ ตามที่แบบระบุ", "ลงชื่อ ๒ ช่อง (จำเลย/ผู้ร้อง และผู้ขอประกัน)"]
f.write()

# ---- (๗) คำร้องขอให้ตรวจสอบและเปลี่ยนอุปกรณ์ EM (๒ หน้า)
f = Form("cccm4_em_device_change", "cccm4_06_em_device_change", "originals/cccm4/06_em_device_change.pdf",
         "(๗) คำร้องขอให้ตรวจสอบและเปลี่ยนอุปกรณ์ EM หรืออุปกรณ์อื่น ๆ ที่ใช้งานร่วมกับอุปกรณ์ EM (ฉบับของศาลอาญาคดีทุจริตฯ ภาค ๔)", 2)
head(f, (("g", 4, 0), 5, ("g", 6, 0), 7), (9, 10, 11), [203.0, 504.4, 251.5], 15)   # เส้นวันที่สั่งของศาลอยู่เหนือต้นเส้นโจทก์ เริ่มหลังเส้นนั้น
f.add("petitioner", "ข้าพเจ้า … จำเลย/ผู้ขอประกัน", [("g", 16, 0)])
person(f, 17, ("g", 23, 0))
f.F["id_no"] = dict(label="เลขประจำตัวประชาชน (หลังข้อความ รายละเอียดปรากฏตามเอกสารแนบท้าย · พิมพ์ตัวเลขติดกัน)", p=1,
                    segs=[f.seg(1, ("g", 17, 1))], pt=14)
f.add("bail_date", "ข้อ ๑ คดีนี้เมื่อวันที่ … ศาลมีคำสั่งอนุญาตให้ปล่อยชั่วคราว", [("g", 36, 3)])
f.add("defendant_no", "ผู้ร้องซึ่งเป็นจำเลยที่", [("g", 37, 0)]).add("stage", "ในระหว่าง … (สอบสวน/พิจารณา/อุทธรณ์/ฎีกา)", [("g", 37, 1)], align="center")
f.add("security_value_baht", "ตีราคาหลักประกันในวงเงิน … บาท", [("g", 38, 0)])
f.check("problem_strap", "(กา) ระบบแจ้งเตือนสายรัดถูกทำลาย", 0).check("problem_signal", "(กา) อุปกรณ์ขาดการติดต่อเนื่องจากไม่ชาร์จแบตเตอรี่ / สัญญาณขาดหาย", 1)
f.add("problem_other", "อื่น ๆ โปรดระบุ (ต้นฉบับกาช่องนี้ไว้แล้ว)", [("g", 42, 1)])
f.add("drafter", "คำร้องฉบับนี้ข้าพเจ้า … เป็นผู้เรียง/เขียน", [("g", 7, 1, -4.5)], 2, align="center")
f.unfilled += [COURT_NOTE, CHECK_NOTE,
               "ต้นฉบับของศาลพิมพ์เครื่องหมายถูกในช่อง อื่น ๆ โปรดระบุ ไว้แล้ว — ระบบไม่ลบ ต้องบอกผู้ใช้ ถ้าไม่ใช้ข้อนี้ให้ขีดฆ่าด้วยมือ"]
f.write()

# ---- (๗) คำร้องขอขยายระยะเวลายื่นอุทธรณ์/ฎีกา (๒ หน้า)
f = Form("cccm4_extend_appeal", "cccm4_07_extend_appeal", "originals/cccm4/07_extend_appeal.pdf",
         "(๗) คำร้องขอขยายระยะเวลายื่นอุทธรณ์/ฎีกา (ฉบับของศาลอาญาคดีทุจริตฯ ภาค ๔)", 2)
f.add("filing", "คำร้องขอขยายระยะเวลายื่น … (อุทธรณ์ หรือ ฎีกา)", [3], align="center").add("round", "ครั้งที่", [7])
head(f, (("g", 8, 0), 9, ("g", 10, 0), 11), (15, 16, 17), 20, 21)
f.add("petitioner", "ข้าพเจ้า … (ชื่อผู้ร้อง)", [("g", 22, 0)]).add("defendant_no", "จำเลยที่ (ท้ายช่องข้าพเจ้า)", [("g", 22, 1)])
person(f, 23, ("g", 29, 0))
f.add("judgment_date", "ข้อ ๑ คดีนี้ศาล … ได้มีคำพิพากษาแล้ว เมื่อวันที่", [("g", 42, 1)])
f.same("defendant_no_2", "defendant_no", [("g", 43, 0)], 1)
f.F["defendant_no_2"]["align"] = "center"
f.add("due_date", "ครบกำหนดจำเลยจะต้องยื่นอุทธรณ์/ฎีกา ในวันที่", [("g", 43, 1)])
f.add("reason", "เนื่องจากผู้ร้อง … (สามบรรทัด)", [("g", 44, 1), 45, 46])
f.add("from_date", "ขอขยายระยะเวลายื่นอุทธรณ์/ฎีกา จากวันที่", [("g", 48, 1)])
f.add("days", "ไปอีกจำนวน … วัน", [("g", 49, 0)]).add("new_due_date", "ครบกำหนดวันที่", [("g", 49, 1)])
f.same("defendant_no_3", "defendant_no", [("g", 2, 2)], 2)
f.F["defendant_no_3"]["align"] = "center"
f.add("drafter", "คำร้องฉบับนี้ข้าพเจ้า … เป็นผู้เรียง/ผู้พิมพ์", [("g", 3, 1)], 2, align="center")
f.unfilled += [COURT_NOTE, "ศาลชั้นต้น/ ศาลอุทธรณ์/ ศาลฎีกา และ อุทธรณ์/ฎีกา ในข้อ ๑ แบบพิมพ์ไว้ ขีดฆ่าคำที่ไม่ใช้ด้วยมือ",
               "กำหนดเวลายื่นอุทธรณ์ฎีกาและเหตุขยายระยะเวลา ต้องเปิดตัวบทตรวจก่อนกรอก"]
f.write()

# ---- (๗) คำร้องขอปล่อยชั่วคราวใบเดียว (ไม่มีหลักประกันหรือมีหลักประกันบางส่วน · หน้า ๒ คำสั่งศาล)
f = Form("cccm4_bail_single", "cccm4_01_bail_single", "originals/cccm4/01_bail_single.pdf",
         "(๗) คำร้องขอปล่อยชั่วคราว ชั้นสอบสวน/พิจารณา/อุทธรณ์/ฎีกา โดยยื่นหลักประกันบางส่วนและขอขยายระยะเวลาวางหลักประกันในส่วนที่เหลือในภายหลัง (ฉบับของศาลอาญาคดีทุจริตฯ ภาค ๔)", 2)
f.add("black_no", "คดีหมายเลขดำที่ อท … /๒๕๖๓ (ต้นฉบับพิมพ์ปี ๒๕๖๓ ไว้)", [("g", 1, 0)], align="center")
f.add("case_no_2", "บรรทัดที่สอง คดีหมายเลข…ที่ อท (ต้นฉบับพิมพ์ว่า ดำ ซ้ำ)", [("g", 3, 0)], align="center")
f.add("case_no_2_year", "บรรทัดที่สอง ปี (สองหลักท้าย หลัง ๒๕)", [("g", 4, 0)], align="center")
f.add("day", "วันที่", [("g", 7, 0)], align="center").add("month", "เดือน", [("g", 8, 0)], align="center").add("year", "พ.ศ. (สองหลักท้าย หลัง ๒๕)", [("g", 9, 0)], align="center")
f.add("defendant", "ผู้ต้องหา/จำเลย", [11]).add("petitioner", "ข้าพเจ้า … ผู้ร้อง", [("g", 12, 0)])
f.add("role_other", "เกี่ยวข้องเป็นผู้ต้องหา/จำเลย/ผู้ขอประกัน/อื่น ๆ (ระบุ)", [("g", 13, 0)])
for n, l, k in (("stage_inquiry", "สอบสวน", 0), ("stage_trial", "พิจารณา", 1), ("stage_appeal", "อุทธรณ์/ฎีกา", 2)):
    f.check(n, "ข้อ ๑ ขอให้ปล่อยชั่วคราวในชั้น (กา) " + l, k)
f.check("no_security", "(กา) โดยไม่มีหลักทรัพย์ประกัน โดยมีญาติหรือบุคคลที่สามารถติดต่อได้", 3)
for i, (a, b, c) in enumerate(((14, 15, 16), (17, 18, 19)), start=1):
    f.add(f"contact{i}_name", f"{i}. ชื่อ", [a]).add(f"contact{i}_relation", f"{i}. เกี่ยวข้องเป็น", [b]).add(f"contact{i}_phone", f"{i}. โทร", [c])
f.check("with_security", "(กา) โดยมีหลักทรัพย์ประกัน และได้ยื่นหลักประกันต่อศาลในวันนี้", 4)
f.add("security_now", "หลักประกันที่ยื่นวันนี้ เป็น … (สองบรรทัด)", [("g", 20, 0), 21]).add("security_now_baht", "รวมราคาหลักประกันจำนวน … บาท", [22])
f.check("em_consent", "(กา) โดยยินยอมใช้อุปกรณ์อิเล็กทรอนิกส์สำหรับติดตามตัว (EM)", 5)
for n, l, k, s in (("later_cash", "เงินสด", 6, 23), ("later_bank", "เงินฝากธนาคาร", 7, 25), ("later_insurance", "ประกันภัยอิสรภาพ", 8, 27),
                   ("later_lottery", "สลากออมทรัพย์", 9, 29)):
    f.check(n, "หลักประกันที่จะเสนอในภายหลัง (กา) " + l, k).add(n + "_baht", l + " … บาท", [s])
f.check("later_land", "หลักประกันที่จะเสนอในภายหลัง (กา) บ้าน/ที่ดินโฉนด น.ส.๓ ก./ห้องชุด", 10).add("later_land_baht", "ราคาประเมิน … บาท", [31])
f.check("later_other", "หลักประกันที่จะเสนอในภายหลัง (กา) อื่น ๆ", 11).add("later_other_detail", "อื่น ๆ (ระบุ)", [("g", 32, 0)])
f.add("signer_name", "ชื่อตัวบรรจงใต้ลายมือชื่อ (… ) จำเลย/ผู้ต้องหา/ผู้ขอประกัน", [34], align="center")
f.unfilled += ["หน้า ๒ (คำสั่งศาล) และกรอบ ขอประทานเสนอ มุมซ้ายล่างของหน้า ๑ เป็นของศาล ระบบไม่กรอก", CHECK_NOTE,
               "ต้นฉบับพิมพ์ชื่อโจทก์ (พนักงานอัยการ สำนักงานอัยการพิเศษฝ่ายคดีปราบปรามการทุจริต ๑ ภาค ๔) และปีคดีดำ ๒๕๖๓ ไว้ — "
               "ระบบไม่ลบ ต้องบอกผู้ใช้ ถ้าโจทก์หรือปีคดีไม่ตรง ให้แก้ด้วยมือหรือใช้แบบอื่น",
               "ต้นฉบับพิมพ์หัวบรรทัดที่สองว่า คดีหมายเลขดำที่ ซ้ำ (น่าจะหมายถึงเลขแดง) ต้องบอกผู้ใช้",
               "คำร้องฉบับนี้ใช้เฉพาะผู้ต้องหา/จำเลย/ญาติซึ่งเป็นผู้ขอประกัน ตามที่แบบระบุ"]
f.write()

# ---- แบบฟอร์มการขอปล่อยชั่วคราวโดยใช้อุปกรณ์ EM (๔ หน้า: แสดงความประสงค์ · ยืนยันตัว · ข้อมูลจำเลย · แจ้งสิทธิ)
f = Form("cccm4_bail_em", "cccm4_02_bail_em", "originals/cccm4/02_bail_em.pdf",
         "แบบฟอร์มการขอปล่อยชั่วคราวโดยใช้อุปกรณ์อิเล็กทรอนิกส์ (EM) ๔ แบบ (ฉบับของศาลอาญาคดีทุจริตฯ ภาค ๔)", 4)
f.add("day", "แบบ ๑ วันที่", [("g", 1, 0)], align="center").add("month", "แบบ ๑ เดือน", [("g", 2, 0)], align="center")
f.add("year", "แบบ ๑ พ.ศ. (สี่หลัก)", [("g", 3, 0)], align="center")
f.add("defendant_name", "ข้าพเจ้า นาย/นาง/นางสาว … ผู้ต้องหา/จำเลย (ชื่อและนามสกุล)", [("g", 4, 0)])
f.add("black_no", "คดีหมายเลขดำที่ (เต็ม เช่น อท ๑๒/๒๕๖๙)", [6]).add("red_no", "คดีหมายเลขแดงที่ (เต็ม)", [7])
f.add("reason", "เนื่องจาก (ระบุเหตุผลความจำเป็น) · หกบรรทัด", [("g", 8, 0), 9, 10, 11, 12, 13])
f.check("disease_yes", "๑. โรคประจำตัว (กา) มี", 0).add("disease_detail", "ระบุโรค", [("g", 14, 0)]).check("disease_no", "๑. โรคประจำตัว (กา) ไม่มี", 1)
f.check("skin_yes", "๒. ผิวหนังระคายเคืองเมื่อสัมผัสวัสดุ (กา) มี", 2).add("skin_detail", "ระบุชื่อวัสดุ", [15]).check("skin_no", "๒. ผิวหนังระคายเคือง (กา) ไม่มี", 3)
f.check("health_other_yes", "๓. เหตุผลทางสุขภาพอื่น ๆ (กา) มี", 4).add("health_other_detail", "ระบุ", [16]).check("health_other_no", "๓. เหตุผลทางสุขภาพอื่น ๆ (กา) ไม่มี", 5)
f.add("signer_name", "ชื่อตัวบรรจงใต้ลายมือชื่อผู้ต้องหา/จำเลย (แบบ ๑)", [18], align="center")
f.same("defendant_name_p2", "defendant_name", [("g", 7, 0)], 2)
f.same("black_no_p2", "black_no", [("g", 9, 0)], 2).same("red_no_p2", "red_no", [("g", 10, 0)], 2)
f.same("signer_name_p2", "signer_name", [("g", 14, 0)], 2)
f.F["signer_name_p2"]["align"] = "center"
p3 = sorted(range(len(f.det[3]["boxes"])), key=lambda k: (round(f.det[3]["boxes"][k][1]), f.det[3]["boxes"][k][0]))
rows = [p3[i * 13:(i + 1) * 13] for i in range(3)]
f.add("first_name", "แบบ ๓ ข้อ ๑ ชื่อ (ไม่ต้องมีคำนำหน้า)", [0], 3).add("last_name", "นามสกุล", [1], 3)
f.idboxes("id_no", "เลขประจำตัวประชาชน ๑๓ หลัก", rows[0], 3).add("mobile", "หมายเลขโทรศัพท์เคลื่อนที่", [2], 3)
ADDR = (("house_no", "เลขที่"), ("moo", "หมู่"), ("soi", "ซอย"), ("road", "ถนน"), ("subdistrict", "ตำบล/แขวง"), ("district", "อำเภอ/เขต"),
        ("province", "จังหวัด"), ("postcode", "รหัสไปรษณีย์"))
for pre, lab, s0 in (("cur", "ที่อยู่ปัจจุบัน", 3), ("reg", "ที่อยู่ตามทะเบียนราษฎร์", 11)):
    for k, (n, l) in enumerate(ADDR):
        f.add(f"{pre}_{n}", f"{lab} {l}", [s0 + k], 3, **({"align": "center"} if n in ("moo", "postcode") else {}))
f.add("education", "ระดับการศึกษา", [19], 3).add("occupation", "อาชีพ", [20], 3)
for c, s0, row in ((1, 21, rows[1]), (2, 41, rows[2])):
    f.add(f"contact{c}_first_name", f"บุคคลที่ติดต่อได้ที่ {c} ชื่อ", [s0], 3).add(f"contact{c}_last_name", "นามสกุล", [s0 + 1], 3)
    f.idboxes(f"contact{c}_id_no", f"บุคคลที่ {c} เลขประจำตัวประชาชน", row, 3).add(f"contact{c}_mobile", f"บุคคลที่ {c} โทรศัพท์เคลื่อนที่", [s0 + 2], 3)
    for pre, lab, b in (("cur", "ที่อยู่ปัจจุบัน", s0 + 3), ("reg", "ที่อยู่ตามทะเบียนราษฎร์", s0 + 11)):
        for k, (n, l) in enumerate(ADDR):
            f.add(f"contact{c}_{pre}_{n}", f"บุคคลที่ {c} {lab} {l}", [b + k], 3)
    f.add(f"contact{c}_relation", f"บุคคลที่ {c} มีความสัมพันธ์กับผู้ต้องหา/จำเลย เป็น", [s0 + 19], 3)
f.same("defendant_name_p4", "defendant_name", [("g", 7, 0)], 4)
f.same("black_no_p4", "black_no", [("g", 8, 0)], 4).same("red_no_p4", "red_no", [("g", 9, 0)], 4)
f.same("signer_name_p4", "signer_name", [("g", 11, 0)], 4)
f.F["signer_name_p4"]["align"] = "center"
f.unfilled += ["ช่องของเจ้าหน้าที่ (แบบ ๒ และ ๔: ชื่อ ตำแหน่ง สังกัด วันที่ ลายมือชื่อ) และช่องกาแจ้งสิทธิในแบบ ๔ ทำต่อหน้าเจ้าหน้าที่ ระบบไม่กรอก",
               CHECK_NOTE, "แบบ ๑ ต้องยื่นพร้อมคำร้องขอปล่อยชั่วคราว · แบบ ๒ ต้องแนบภาพถ่ายขณะติดอุปกรณ์ตามที่แบบระบุ"]
f.write()
