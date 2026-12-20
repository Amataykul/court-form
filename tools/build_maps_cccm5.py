#!/usr/bin/env python3
"""แผนที่ช่องของแบบศาลอาญาคดีทุจริตและประพฤติมิชอบภาค ๕ ที่เป็นภาพสแกน (ดึงผ่าน Chrome 18 ธ.ค. 2569 · ทำแผนที่ 20 ธ.ค. 2569)
ใช้: build_maps_cccm5.py <โฟลเดอร์ผล detect (<ชื่อ>_<หน้า>.json)> <forms>
ผล detect ได้จาก tools/detect_fields.py <ต้นฉบับ.pdf> <หน้า> <ชื่อ>_<หน้า>.json <ภาพ.png> แล้วเปิดภาพกำกับเลขทุกหน้าก่อนตั้งชื่อช่อง
เลขคือ id ของเส้นที่ detect_fields.py พบ · ("g", id, k) = ช่องว่างลำดับ k ในเส้น id ที่ tools/ink_gaps.py หาได้จากภาพ
[x0, x1, y] = ช่วงที่วัดจากภาพเอง (ไม่มีเส้นไข่ปลา เช่น ชื่อตัวบรรจงในวงเล็บ) · ช่องกา = [x, y, w, h] ระหว่างวงเล็บเหลี่ยม [ ] ที่วัดจากภาพ
ต้นฉบับ 02_bail_trial.pdf ตั้งหน้าหมุน 270 องศา — พิกัดทุกค่าเป็นพิกัดของหน้าที่หมุนแล้ว (หน้าตั้ง) ตามที่ pdftoppm วาด
court_original.py ย้ายการหมุนเข้าเนื้อหน้าก่อนซ้อนชั้นข้อความ"""
import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ink_gaps

DET, OUT = sys.argv[1:3]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
R5 = "ศาลอาญาคดีทุจริตและประพฤติมิชอบภาค ๕"
SIGN = "ช่องลงชื่อ เว้นไว้ให้ลงลายมือชื่อจริง"
CHECK_NOTE = "ช่องกาทุกช่องต้องได้จากผู้ใช้ ห้ามกาเอง"
OVER = "เส้นไข่ปลาลงชื่ออยู่เหนือวงเล็บราว ๑๒ pt ด่านตรวจ ๗ นับจุดของเส้นนั้นเป็นตัวพิมพ์ จึงข้ามด่าน ๗ เฉพาะช่องนี้ (เปิดภาพตรวจแล้ว ๒๐ ธ.ค. ๒๕๖๙)"
CENTER = {"day", "year", "age", "moo", "postcode", "condo_no"}


class Form:
    def __init__(self, fid, det, pdf, title, pages, page_size):
        self.id, self.title, self.pages, self.pdf, self.page_size = fid, title, pages, os.path.join(ROOT, pdf), page_size
        self.det = {p: json.load(open(os.path.join(DET, f"{det}_{p}.json"))) for p in range(1, pages + 1)}
        self.img = {}
        self.F, self.unfilled = {}, [SIGN]

    def seg(self, p, i):
        if isinstance(i, list): return [round(v, 1) for v in i]
        if isinstance(i, tuple):
            _, sid, k, *dy = i
            s = next(s for s in self.det[p]["segs"] if s[0] == sid)
            if p not in self.img: self.img[p] = ink_gaps.page_img(self.pdf, p)
            gx = ink_gaps.gaps(self.img[p], s[1], s[2], s[3])
            return [gx[k][0], gx[k][1], round(s[3] + (dy[0] if dy else 0), 1)]
        return [round(v, 1) for v in next(s for s in self.det[p]["segs"] if s[0] == i)[1:]]

    def join(self, p, a, b):
        """เส้นไข่ปลาเส้นเดียวที่ detect แยกเป็นสองท่อน (ช่วงจุดเข้มต่างกัน)"""
        sa, sb = self.seg(p, a), self.seg(p, b)
        return [sa[0], sb[1], round((sa[2] + sb[2]) / 2, 1)]

    def add(self, name, label, ids, p=1, **kw):
        f = dict(label=label, p=p, segs=[self.seg(p, i) for i in ids])
        if name in CENTER or name.endswith("_baht"): f["align"] = "center"
        f.update(kw); self.F[name] = f; return self

    def check(self, name, label, box, p=1):
        self.F[name] = dict(label=label, p=p, kind="check", box=box); return self

    def write(self):
        M = dict(form=self.id, title=self.title, court=R5, page_size=self.page_size, pages=self.pages, font_pt=16,
                 unfilled=self.unfilled, fields=self.F)
        json.dump(M, open(os.path.join(OUT, self.id + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(self.id, len(self.F), "ช่อง")


# ---- (๕๗) คำร้องให้ปล่อยชั่วคราวระหว่างพิจารณา (๒ หน้า · ภาพสแกน ๒๐๐ dpi)
f = Form("cccm5_bail_trial", "bail_trial", "originals/cccm5/02_bail_trial.pdf",
         "(๕๗) คำร้องให้ปล่อยชั่วคราวระหว่างพิจารณา (ฉบับของศาลอาญาคดีทุจริตฯ ภาค ๕)", 2, [595.08, 841.68])
# หน้า ๑ — หัวคำร้อง
f.add("black_no", "คดีหมายเลขดำที่ (เต็ม เช่น อท ๑๒/๒๕๖๙)", [18]).add("red_no", "คดีหมายเลขแดงที่ (เต็ม)", [19])
f.add("day", "วันที่", [21]).add("month", "เดือน", [22], align="center").add("year", "พ.ศ. (สี่หลัก)", [23])
f.add("plaintiff", "ผู้ร้อง/โจทก์", [25]).add("defendant", "ผู้ต้องหา/จำเลย", [27])
# ข้อ ๑–๒
f.add("petitioner", "ข้อ ๑ ข้าพเจ้า … ผู้ต้องหา/จำเลย (ชื่อผู้ขอปล่อยชั่วคราว)", [30])
f.add("stage_note", "ข้อ ๑ ต่อท้าย ระหว่างพิจารณา (ถ้ามี เช่น ชั้นศาลหรือจำเลยที่)", [("g", 33, 0)])
f.add("surety", "ข้อ ๒ หากศาลต้องการเรียกประกัน ข้าพเจ้า … ผู้ขอประกัน", [35])
f.add("id_no", "เลขประจำตัวประชาชน (ผู้ขอประกัน · พิมพ์ตัวเลขติดกัน)", [36])
f.add("birth_date", "เกิดวันที่ (วัน เดือน ปี)", [37]).add("age", "อายุ", [38])
for n, l, i in (("race", "เชื้อชาติ", 39), ("nationality", "สัญชาติ", 40), ("occupation", "อาชีพ", 41), ("house_no", "อยู่บ้านเลขที่", 42),
                ("moo", "หมู่ที่", 43), ("road", "ถนน", 44), ("soi", "ตรอก/ซอย", 45), ("subdistrict", "ตำบล/แขวง", 46),
                ("district", "อำเภอ/เขต", 48), ("province", "จังหวัด", 49), ("postcode", "รหัสไปรษณีย์", 50),
                ("phone", "โทรศัพท์", 51), ("fax", "โทรสาร", 52)):
    f.add(n, l, [i])
f.add("email", "ไปรษณีย์อิเล็กทรอนิกส์", [53], raw=True)
f.add("relation", "ข้อ ๓ ผู้ขอประกันมีความสัมพันธ์ โดยเป็น … ของผู้ต้องหา/จำเลย", [54])
f.add("co_owner", "ข้อ ๔ ทรัพย์สินที่ยื่นต่อศาล ข้าพเจ้ามีกรรมสิทธิ์ตามกฎหมายร่วมกับ (เว้นถ้าไม่มี)", [55])
f.add("existing_bail", "ข้อ ๕ ผู้ขอประกันค้างประกันอยู่แล้ว คือ (เว้นหรือ ไม่มี)", [56])
# หน้า ๒ — ข้อ ๙ รายละเอียดหลักประกัน
f.add("land_doc", "(๑) ที่ดิน ตาม … (โฉนดที่ดิน/น.ส.๓ ก. เลขที่)", [f.join(2, 0, 1)], 2)
f.add("land_parcel_no", "(๑) เลขที่ดิน", [2], 2)
f.add("land_subdistrict", "(๑) ตำบล/แขวง", [3], 2).add("land_district", "(๑) อำเภอ/เขต", [4], 2).add("land_province", "(๑) จังหวัด", [5], 2)
f.add("land_area", "(๑) เนื้อที่", [6], 2).add("land_value_baht", "(๑) ราคาประเมินรวม … บาท", [7], 2)
f.add("land_more", "(๑) ต่อท้าย บาท (ถ้ามี เช่น รายการที่ดินแปลงอื่นหรือเอกสารแนบ)", [8], 2)
f.add("condo_no", "(๒) กรรมสิทธิ์ห้องชุดเลขที่", [9], 2).add("condo_building", "(๒) อาคาร", [10], 2).add("condo_project", "(๒) โครงการ", [11], 2)
f.add("condo_road", "(๒) ถนน (หลังขีด - ที่ต้นฉบับพิมพ์ไว้ · ช่องแคบ)", [("g", 12, 1)], 2, pt=14)
f.add("condo_soi", "(๒) ซอย (หลังขีด - ที่ต้นฉบับพิมพ์ไว้ · ช่องแคบ)", [("g", 13, 1)], 2, pt=14)
f.add("condo_subdistrict", "(๒) ตำบล/แขวง", [14], 2).add("condo_district", "(๒) อำเภอ/เขต", [15], 2)
f.add("condo_province", "(๒) จังหวัด", [16], 2).add("condo_area", "(๒) เนื้อที่", [17], 2).add("condo_value_baht", "(๒) ราคาประเมินรวม … บาท", [18], 2)
f.add("bond_owner", "(๓) พันธบัตรรัฐบาลของ", [19], 2).add("bond_no", "(๓) เลขที่", [20], 2).add("bond_reg_no", "(๓) เลขทะเบียนที่", [21], 2)
f.add("bond_value_baht", "(๓) จำนวนมูลค่า … บาท", [22], 2)
f.add("lottery_owner", "(๔) สลากออมทรัพย์ของ", [23], 2).add("lottery_no", "(๔) เลขที่", [24], 2).add("lottery_reg_no", "(๔) เลขทะเบียนที่", [25], 2)
f.add("lottery_value_baht", "(๔) จำนวนมูลค่า … บาท", [26], 2)
f.add("insurance_cert_no", "(๕) หนังสือรับรองกรมธรรม์ประกันภัยอิสรภาพเลขที่", [27], 2)
f.add("insurance_policy_no", "(๕) ออกให้ตามกรมธรรม์ประกันภัยอิสรภาพก่อน/หลังกระทำความผิด เลขที่", [28], 2)
f.add("insurance_company", "(๕) ของบริษัท", [29], 2).add("insurance_date", "(๕) ลงวันที่", [30], 2)
f.add("insurance_value_baht", "(๕) มูลค่า … บาท", [31], 2)
f.add("bank", "(๖) สมุดบัญชีเงินฝากประจำ (ธนาคาร)", [32], 2).add("bank_branch", "(๖) สาขา", [33], 2)
f.add("bank_account_no", "(๖) เลขบัญชี", [34], 2).add("bank_balance_baht", "(๖) มียอดเงินฝากคงเหลือ … บาท", [35], 2)
f.add("cash_baht", "(๗) เงินสด จำนวน … บาท", [36], 2)
f.add("official_position", "(๘) ข้าราชการตำแหน่ง", [37], 2).add("official_salary_baht", "(๘) อัตราเงินเดือน … บาท", [38], 2)
f.add("official_agency", "(๘) สังกัด", [39], 2)
f.add("assist_cert_no", "(๙) หนังสือรับรองเพื่อช่วยเหลือข้าราชการ ที่", [40], 2).add("assist_cert_date", "(๙) ลงวันที่", [41], 2)
f.add("assist_cert_agency", "(๙) ออกโดยหน่วยงาน", [42], 2).add("assist_cert_value_baht", "(๙) มูลค่า … บาท", [43], 2)
f.check("status_single", "ข้อ ๑๐ ข้าพเจ้าขอรับรองว่า (กา) โสด", [251.3, 511.3, 5.1, 8.0], 2)
f.check("status_married", "ข้อ ๑๐ (กา) สมรส", [296.6, 511.3, 4.5, 8.0], 2)
f.check("status_widowed", "ข้อ ๑๐ (กา) เป็นหม้าย", [347.8, 511.3, 5.1, 8.0], 2)
f.add("defendant_print", "ชื่อตัวบรรจงในวงเล็บใต้ลายมือชื่อ ผู้ต้องหา/จำเลย", [[347.5, 449.5, 642.0]], 2, align="center", pt=14, over_text=OVER)
f.add("surety_print", "ชื่อตัวบรรจงในวงเล็บใต้ลายมือชื่อ ผู้ขอประกัน", [[347.0, 449.0, 686.7]], 2, align="center", pt=14, over_text=OVER)
f.unfilled += [
    "ช่องของศาล ระบบไม่กรอก: คอลัมน์ซ้ายหน้า ๑ (อนุญาตให้ปล่อยชั่วคราว ตีราคาประกัน ผู้พิพากษา ขอประทานเสนอ ราคามาตรฐานกลาง "
    "ผิดสัญญาประกัน ล้มละลาย ค่าปรับ ถูกขัง) ตรารับเรื่องของงานบริการประชาชนฯ มุมขวาบน และเส้นใต้ชื่อศาล",
    "ช่องลงชื่อ รับใบปล่อยตัวแล้ว และ รับบัตรนัดแล้ว ท้ายหน้า ๑ ลงชื่อที่ศาล",
    CHECK_NOTE,
    "ต้นฉบับพิมพ์ขีด - ไว้ในช่องถนนและซอยของห้องชุด ข้อ ๙ (๒) — ระบบไม่ลบ ต้องบอกผู้ใช้ ช่องที่เหลือหลังขีดแคบ",
    "คำว่า ผู้ร้อง/โจทก์ ผู้ต้องหา/จำเลย และ ก่อน/หลังกระทำความผิด ขีดฆ่าคำที่ไม่ใช้ด้วยมือ",
    "ผู้ต้องหา/จำเลยหรือผู้ขอประกันหลายคน ใช้ ๔๐ ก. แนบ · หลักประกันประเภทเดียวมากกว่า ๑ รายการ ใช้บัญชีทรัพย์แนบ (ตามหมายเหตุท้ายแบบ)",
    "แบบเป็นภาพสแกน ความคมของตัวพิมพ์เดิมเท่าภาพต้นฉบับ (๒๐๐ dpi)",
]
f.write()
