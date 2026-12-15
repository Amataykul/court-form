#!/usr/bin/env python3
"""สร้างแผนที่ช่องของแบบศาลทรัพย์สินทางปัญญาและการค้าระหว่างประเทศกลาง จากผล detect_fields.py
ใช้: build_maps_ipitc.py <โฟลเดอร์ผล detect (NN_P.json)> <โฟลเดอร์ต้นฉบับ> <โฟลเดอร์ forms>
เลขในรายการคือ id ของเส้นที่ detect_fields.py พบ (เปิดภาพกำกับเลขดูแล้วจึงตั้งชื่อ) — แก้แบบใดให้รันใหม่แล้วตรวจภาพผลกรอกทุกครั้ง"""
import sys, json, os, hashlib

DET, SRC, OUT = sys.argv[1:4]
COURT = "ศาลทรัพย์สินทางปัญญาและการค้าระหว่างประเทศกลาง"
URL = "https://ipitc.coj.go.th/th/content/category/detail/id/2704/iid/"
PERS = [("race", "เชื้อชาติ"), ("nationality", "สัญชาติ"), ("occupation", "อาชีพ"), ("birth_day", "เกิดวันที่"),
        ("birth_month", "เดือน (เกิด)"), ("birth_year", "พ.ศ. (เกิด)"), ("age", "อายุ"), ("house_no", "อยู่บ้านเลขที่"),
        ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"), ("subdistrict", "ตำบล/แขวง"), ("district", "อำเภอ/เขต"),
        ("province", "จังหวัด"), ("postcode", "รหัสไปรษณีย์"), ("phone", "โทรศัพท์"), ("fax", "โทรสาร"),
        ("email", "ไปรษณีย์อิเล็กทรอนิกส์")]
CENTER = {"age", "moo", "birth_day", "postcode", "day", "month", "year", "black_no", "black_year", "red_no", "red_year",
          "plaintiff", "defendant", "amount", "amount_text"}


class Form:
    def __init__(self, fid, nn, title, iid, pages=1):
        self.id, self.nn, self.title, self.iid, self.pages = fid, nn, title, iid, pages
        self.det = {p: json.load(open(os.path.join(DET, f"{nn[:2]}_{p}.json"))) for p in range(1, pages + 1)}
        self.F = {}
        self.unfilled = []

    def seg(self, p, i):
        if isinstance(i, (list,)):            # พิกัดกำหนดเอง [x0, x1, y]
            return i
        ids = i if isinstance(i, tuple) else (i,)
        xs = [next(s for s in self.det[p]["segs"] if s[0] == k)[1:] for k in ids]
        return [min(x[0] for x in xs), max(x[1] for x in xs), round(sum(x[2] for x in xs) / len(xs), 1)]

    def y(self, i, p=1):
        return self.seg(p, i)[2]

    def add(self, name, label, ids, p=1, dx0=0, **kw):
        segs = [self.seg(p, i) for i in ids]
        segs[0] = [segs[0][0] + dx0, segs[0][1], segs[0][2]]
        f = dict(label=label, p=p, segs=segs)
        if name in CENTER and "align" not in kw:
            f["align"] = "center"
        if name == "email" or name.endswith("_email"):
            f["raw"] = True
        f.update(kw)
        self.F[name] = f
        return self

    def head(self, bn, by, rn, ry, d, m, y):
        for n, l, i in [("black_no", "คดีหมายเลขดำที่", bn), ("black_year", "คดีหมายเลขดำ ปี พ.ศ. (สองหลักท้าย)", by),
                        ("red_no", "คดีหมายเลขแดงที่", rn), ("red_year", "คดีหมายเลขแดง ปี พ.ศ. (สองหลักท้าย)", ry),
                        ("day", "วันที่", d), ("month", "เดือน", m), ("year", "พุทธศักราช (สองหลักท้าย)", y)]:
            self.add(n, l, [i])
        return self

    def pers(self, ids):
        for (n, l), i in zip(PERS, ids):
            if i is None:
                continue
            self.add(n, l, [i], dx0=14 if n == "birth_year" else 0)
        return self

    def boxes(self, name, label, sl, p=1):
        self.F[name] = dict(label=label, p=p, kind="boxes", boxes=self.det[p]["boxes"][sl])
        return self

    def check(self, name, label, k, p=1):
        self.F[name] = dict(label=label, p=p, kind="check", box=self.det[p]["boxes"][k])
        return self

    def write(self):
        src = next(f for f in sorted(os.listdir(SRC)) if f.startswith(self.nn) and f.endswith(".pdf"))
        M = dict(form=self.id, title=self.title, court=COURT, page_size=[595, 841], pages=self.pages, font_pt=16,
                 unfilled=self.unfilled, fields=self.F)
        json.dump(M, open(os.path.join(OUT, self.id + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        sha = hashlib.sha256(open(os.path.join(SRC, src), "rb").read()).hexdigest()
        return dict(id=self.id, court=COURT, title=self.title, status="fill", map=self.id + ".json",
                    original=dict(file="originals/ipitc/" + src, sha256=sha, url=URL + self.iid, fetched="2026-12-13"))


SIGN = "ช่องลงชื่อ เว้นไว้ให้ลงลายมือชื่อจริง"
R = []

f = Form("ipitc_receive_deposit", "03", "(๗) คำร้องขอรับเงินที่วางไว้ต่อศาล", "431733")
f.head(4, 5, 8, 9, 10, 11, 12).add("case_kind", "ความ (แพ่ง/อาญา)", [13], align="center")
f.add("plaintiff", "โจทก์", [(14, 15)]).add("defendant", "จำเลย", [16]).add("petitioner", "ข้าพเจ้า (ผู้ร้อง)", [17]).add("id_no", "เลขประจำตัวประชาชน", [18])
f.pers(list(range(19, 37)))
f.add("deposit_date", "ข้อ ๑ เมื่อวันที่", [37], align="center").add("deposit_as", "ผู้ร้องได้วางเงิน … ต่อศาล", [38], align="center")
f.add("amount", "จำนวน (บาท)", [39]).add("amount_text", "จำนวนเงินเป็นตัวอักษร", [40])
f.add("capacity", "ข้อ ๒ ผู้ร้องในฐานะ", [41], align="center").add("claim_amount", "มีความประสงค์ขอรับเงิน จำนวน (บาท)", [42], align="center")
f.add("claim_amount_text", "จำนวนเงินที่ขอรับเป็นตัวอักษร", [43], align="center")
f.add("bank", "บัญชีธนาคาร", [44]).add("branch", "สาขา", [45]).add("account_no", "บัญชีเลขที่", [46]).add("account_name", "ชื่อบัญชี", [47])
f.add("drafter", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เรียงและพิมพ์", [49], align="center")
f.unfilled = [SIGN]; R.append(f.write())

f = Form("ipitc_bail_same_security", "05", "(๗) คำร้องขอปล่อยชั่วคราวโดยใช้หลักประกันเดิมและสัญญาประกันเดิม", "431731")
f.head(2, 3, 6, 7, 9, 10, 11); f.F["year"]["label"] = "พุทธศักราช (สี่หลัก)"
f.add("plaintiff", "โจทก์", [12]).add("defendant", "จำเลย", [13]).add("petitioner", "ข้าพเจ้า (ผู้ร้อง)", [14]).boxes("id_no", "เลขประจำตัวประชาชน ๑๓ หลัก", slice(0, 13))
f.pers([15, 16, 17, 18, 19, 20, 22, 23, 24, 21, 25, 26, 27, 28, 29, 30, 31, 32])
f.add("accused_no", "ข้อ ๑ ผู้ต้องหา/จำเลย (ที่)", [33], align="center").add("security", "ซึ่งได้วางหลักประกันเป็น", [34]).add("security_date", "เมื่อวันที่", [35], align="center")
f.add("continue_defendant_no", "ขอประกันตัวจำเลย (ที่)", [36], align="center").add("drafter", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เรียงและพิมพ์", [38], align="center")
f.unfilled = [SIGN, "ข้อความให้เลือก (ผู้ต้องหา/จำเลย · สอบสวน/พิจารณา/อุทธรณ์ · พิจารณา/อุทธรณ์/ฎีกา) ขีดฆ่าด้วยมือ"]; R.append(f.write())

f = Form("ipitc_withdraw_security", "06", "(๗) คำร้องขอถอนหลักประกัน", "431730")
f.head(5, 6, 7, 8, 9, 10, 11)
f.add("plaintiff", "โจทก์", [(12, 13, 14)]).add("defendant", "จำเลย", [15]).add("petitioner", "ข้าพเจ้า (ผู้ร้อง)", [16]).add("id_no", "เลขประจำตัวประชาชน", [17])
f.pers(list(range(18, 36)))
f.add("released_defendant_no", "ข้อ ๑ ปล่อยชั่วคราวจำเลยที่", [36], align="center").add("stage", "ในระหว่าง", [37])
f.add("amount", "วางเงินประกัน จำนวน (บาท)", [38]).add("amount_text", "จำนวนเงินเป็นตัวอักษร", [39]).add("later", "ต่อมา คดีนี้ …", [40, 41])
f.add("bank", "บัญชีธนาคาร", [42]).add("branch", "สาขา", [43]).add("account_no", "บัญชีเลขที่", [44]).add("account_name", "ชื่อบัญชี", [45])
f.add("drafter", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เรียงและเขียน", [47], align="center")
f.F["black_no"]["label"] = "คดีหมายเลขดำที่ อ (แบบพิมพ์ อ ไว้แล้ว ใส่เฉพาะเลข)"; f.F["red_no"]["label"] = "คดีหมายเลขแดงที่ อ (แบบพิมพ์ อ ไว้แล้ว ใส่เฉพาะเลข)"
f.unfilled = [SIGN]; R.append(f.write())

f = Form("ipitc_return_passport", "07", "(๗) คำร้องขอคืนหนังสือเดินทาง", "431728", pages=2)
f.head(4, 5, 6, 7, 8, 9, 10)
f.add("plaintiff", "โจทก์", [11]).add("defendant", "จำเลย", [12]).add("petitioner", "ข้าพเจ้า (ผู้ร้อง)", [13]).boxes("id_no", "เลขประจำตัวประชาชน/หนังสือเดินทางเลขที่ (๑๓ ช่อง)", slice(1, 14))
f.pers(list(range(14, 32)))
f.add("drafter", "คำร้องฉบับนี้ข้าพเจ้า นาย/นาง/นางสาว … เป็นผู้เขียน", [[242.0, 438.0, f.y(2, 2)]], p=2, align="center")
f.unfilled = [SIGN, "เนื้อความข้อ ๑ และข้อ ๒ ศาลพิมพ์ไว้ในแบบแล้ว", "คำนำหน้า นาย/นาง/นางสาว ขีดฆ่าด้วยมือ"]; R.append(f.write())

f = Form("ipitc_calc_judgment_debt", "09", "(๗) คำร้องขอให้เจ้าหน้าที่ศาลคำนวณเงินที่จะต้องวางชำระหนี้ตามคำพิพากษา", "431735")
f.head(1, 2, 6, 7, 10, 11, 12).add("case_kind", "ความ (แพ่ง/อาญา)", [13], align="center")
f.add("plaintiff", "โจทก์", [14]).add("defendant", "จำเลย", [(15, 16)]).add("petitioner", "ข้าพเจ้า (ผู้ร้อง)", [17]).add("id_no", "เลขประจำตัวประชาชน", [18])
f.pers(list(range(19, 37)))
f.add("judgment_date", "ข้อ ๑ ด้วยคดีนี้เมื่อวันที่", [37], align="center").add("judgment_text", "ศาลได้โปรดมีคำพิพากษา … (ผลคำพิพากษา)", [38, 39, 40, 41, 42])
f.add("debtor_name", "ข้อ ๒ ผู้ร้อง … ในฐานะลูกหนี้ตามคำพิพากษา", [43], align="center").add("calc_to_date", "คำนวณจนถึงวันที่", [44], align="center")
f.add("drafter", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เรียงและพิมพ์", [46], align="center")
f.unfilled = [SIGN]; R.append(f.write())

f = Form("ipitc_deposit_judgment_debt", "10", "(๗) คำร้องขอวางเงินชำระหนี้ตามคำพิพากษา", "431734")
# แบบนี้ช่องเลขคดีและปีไม่มีเส้นไข่ปลา — พิกัดวัดจากภาพขยาย 200 dpi
f.head([466.0, 506.0, 92.5], [530.0, 553.0, 92.5], [471.0, 507.0, 110.0], [530.0, 553.0, 110.0], 3, 4, [459.5, 482.0, 156.0])
f.add("case_kind", "ความ (แพ่ง/อาญา)", [5], align="center")
f.add("plaintiff", "โจทก์", [6]).add("defendant", "จำเลย", [7]).add("petitioner", "ข้าพเจ้า (ผู้ร้อง)", [8]).add("id_no", "เลขประจำตัวประชาชน", [9])
f.pers(list(range(10, 28)))
f.add("judgment_date", "ข้อ ๑ ด้วยคดีนี้ เมื่อวันที่", [28], align="center").add("judgment_text", "ศาลพิพากษาว่า …", [29, 30, 31, 32, 33, 34])
f.add("debtor_name", "ข้อ ๓ ผู้ร้อง … ในฐานะลูกหนี้ตามคำพิพากษา", [35], align="center").add("amount", "วางเงินเพื่อชำระหนี้ จำนวน (บาท)", [36])
f.add("amount_text", "จำนวนเงินเป็นตัวอักษร", [37]).add("calc_to_date", "คำนวณถึงวันที่", [38], align="center")
f.add("drafter", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เรียงและพิมพ์", [40], align="center")
f.unfilled = [SIGN]; R.append(f.write())

f = Form("ipitc_e_hearing_notice", "12", "แบบแจ้งขอพิจารณาคดีโดยวิธีการทางอิเล็กทรอนิกส์", "382583")
y0, y1, y3 = f.y(0), f.y(1), f.y(3)
f.add("black_no", "คดีหมายเลขดำที่ (เลขและอักษรย่อ)", [[441.0, 478.0, y0]]).add("black_year", "คดีหมายเลขดำ ปี พ.ศ. (สี่หลัก)", [[484.0, 522.0, y0]])
f.add("red_no", "คดีหมายเลขแดงที่ (เลขและอักษรย่อ)", [[441.0, 478.0, y1]]).add("red_year", "คดีหมายเลขแดง ปี พ.ศ. (สี่หลัก)", [[484.0, 522.0, y1]])
f.add("day", "วันที่", [2]).add("month", "เดือน", [[399.0, 456.0, y3]]).add("year", "พ.ศ. (สี่หลัก)", [[482.0, 522.0, y3]])
f.add("applicant_name", "๑. ผู้ยื่นคำร้อง ชื่อ", [5]).add("applicant_role", "ความเกี่ยวข้องในคดี", [4]).add("applicant_phone", "หมายเลขโทรศัพท์", [6]).add("applicant_email", "E-mail", [7])
for k, (a, b, c, d, e) in zip("abc", [(8, 9, 10, 11, [12, 13]), (15, 14, 16, 17, [18, 19]), (20, 21, 22, 23, [24, 25])]):
    th = {"a": "ก", "b": "ข", "c": "ค"}[k]
    f.add(f"user_{k}_name", f"๒ {th}. ผู้เข้าใช้ระบบ ชื่อ", [a]).add(f"user_{k}_role", f"๒ {th}. ความเกี่ยวข้องในคดี", [b])
    f.add(f"user_{k}_phone", f"๒ {th}. หมายเลขโทรศัพท์", [c]).add(f"user_{k}_email", f"๒ {th}. E-mail", [d]).add(f"user_{k}_place", f"๒ {th}. สถานที่ใช้ระบบอิเล็กทรอนิกส์นอกศาล", e)
f.check("sys_google_meet", "๓. Google Meet", 0).check("sys_webex", "๓. Cisco Webex", 1).check("sys_zoom", "๓. Zoom", 2).check("sys_other", "๓. อื่น ๆ", 3)
f.add("sys_other_text", "๓. อื่น ๆ ระบุ", [26]).check("dev_computer", "๔. เครื่องคอมพิวเตอร์", 4).check("dev_other", "๔. อื่น ๆ", 5).add("dev_other_text", "๔. อื่น ๆ ระบุ", [27])
f.unfilled = [SIGN]; R.append(f.write())

f = Form("ipitc_poa_mediation", "14", "หนังสือมอบอำนาจ เรื่อง ไกล่เกลี่ยข้อพิพาทและทำสัญญาประนีประนอมยอมความ", "294017")
for n, l, i in [("made_house_no", "ทำที่ บ้านเลขที่", 0), ("made_moo", "ทำที่ หมู่ที่", 1), ("made_soi", "ทำที่ ซอย", 2), ("made_road", "ทำที่ ถนน", 3),
                ("made_subdistrict", "ทำที่ ตำบล", 4), ("made_district", "ทำที่ อำเภอ", 5), ("made_province", "ทำที่ จังหวัด", 6)]:
    f.add(n, l, [i])
f.add("day", "วันที่", [7]).add("month", "เดือน", [8]).add("year", "พ.ศ. (สี่หลัก)", [9], dx0=14)
for pre, th, ids, nm in [("grantor", "ผู้มอบอำนาจ", range(10, 22), 35), ("attorney", "ผู้รับมอบอำนาจ", range(22, 34), 37)]:
    ids = list(ids)
    for (n, l), i in zip([("name", "ชื่อ"), ("age", "อายุ"), ("race", "เชื้อชาติ"), ("nationality", "สัญชาติ"), ("house_no", "อยู่บ้านเลขที่"), ("moo", "หมู่ที่"),
                          ("soi", "ตรอก/ซอย"), ("road", "ถนน"), ("subdistrict", "ตำบล"), ("district", "อำเภอ"), ("province", "จังหวัด"), ("phone", "โทรศัพท์")], ids):
        f.add(f"{pre}_{n}", f"{th} {l}", [i], **({"align": "center"} if n in ("age", "moo") else {}))
    f.add(f"{pre}_print", f"ชื่อตัวบรรจงใต้ลายมือชื่อ{th}", [nm], align="center")
f.add("witness1_print", "ชื่อตัวบรรจงใต้ลายมือชื่อพยานคนที่ ๑", [39], align="center").add("witness2_print", "ชื่อตัวบรรจงใต้ลายมือชื่อพยานคนที่ ๒", [41], align="center")
f.unfilled = [SIGN, "คำนำหน้า ( นาย / นาง / นางสาว ) ขีดฆ่าด้วยมือ"]; R.append(f.write())

OTHER = [
    dict(id="ipitc_affidavit", court=COURT, title="บันทึกถ้อยคำยืนยันข้อเท็จจริงหรือความเห็นของพยานแทนการซักถามต่อหน้าศาล", status="court_form",
         note="เนื้อความยาวหลายหน้า ทำด้วย court_form.py แบบ ipitc_affidavit ซึ่งจัดตามไฟล์ Word ของศาล", original=dict(url=URL + "361283", fetched="2026-12-13")),
    dict(id="ipitc_request_copy", court=COURT, title="(๗) คำร้อง/คำแถลง/คำขอ คัดถ่ายเอกสาร (ฉบับ ๒๕๖๙)", status="original_only",
         note="ยังไม่ได้ทำแผนที่ช่อง (ช่องกาในวงเล็บหลายรายการ) — ส่งไฟล์ต้นฉบับให้กรอกเอง", original=dict(url=URL + "557686", fetched="2026-12-13")),
    dict(id="ipitc_judgment_by_consent", court=COURT, title="คำร้องขอให้พิพากษาตามยอม", status="original_only",
         note="ต้นฉบับของศาลเป็นไฟล์ Word (.doc) ไม่มี PDF — ส่งไฟล์ต้นฉบับให้กรอกเอง", original=dict(url=URL + "443182", fetched="2026-12-13")),
    dict(id="ipitc_borrow_passport_visa", court=COURT, title="(๗) คำร้องขอยืมหนังสือเดินทางเพื่อต่อวีซ่าและขอหนังสือรับรองสถานะคดี", status="original_only",
         note="ไฟล์ที่ศาลเผยแพร่พิมพ์คำว่า ค้าขาย ค้างไว้ในช่องอาชีพ กรอกทับแล้วจะผิด — ส่งไฟล์ต้นฉบับให้กรอกเอง", original=dict(url=URL + "431732", fetched="2026-12-13")),
    dict(id="ipitc_copy_final_cert", court=COURT, title="(๗) คำร้องขอคัดถ่ายเอกสาร ขอหนังสือรับรองคดีถึงที่สุด", status="original_only",
         note="ไฟล์ที่ศาลเผยแพร่พิมพ์ พุทธศักราช ๒๕๖๖ · เชื้อชาติ สัญชาติ ไทย · ความอาญา · จำเลย ค้างไว้ กรอกทับแล้วจะผิด — ส่งไฟล์ต้นฉบับให้กรอกเอง", original=dict(url=URL + "431725", fetched="2026-12-13")),
    dict(id="ipitc_summons_civil_en", court=COURT, title="หมายเรียกคดีแพ่ง (ภาษาอังกฤษ)", status="original_only",
         note="ยังไม่ได้ทำแผนที่ช่อง — ส่งไฟล์ต้นฉบับให้กรอกเอง", original=dict(url=URL + "425531", fetched="2026-12-13")),
    dict(id="ipitc_premediation_request", court=COURT, title="คำร้องขอไกล่เกลี่ยข้อพิพาทก่อนฟ้อง", status="original_only",
         note="ยังไม่ได้ทำแผนที่ช่อง (สองหน้า ช่องกาจำนวนมาก) — ส่งไฟล์ต้นฉบับให้กรอกเอง", original=dict(url=URL + "294014", fetched="2026-12-13")),
]
NN = {"ipitc_affidavit": ["13_affidavit.pdf", "13_affidavit.docx"], "ipitc_request_copy": ["01_"], "ipitc_judgment_by_consent": ["02_"],
      "ipitc_borrow_passport_visa": ["04_"], "ipitc_copy_final_cert": ["08_"], "ipitc_summons_civil_en": ["11_"], "ipitc_premediation_request": ["15_"]}
for e in OTHER:
    fs = [f for f in sorted(os.listdir(SRC)) if any(f.startswith(k) for k in NN[e["id"]])]
    e["original"]["file"] = "originals/ipitc/" + fs[0]
    e["original"]["sha256"] = hashlib.sha256(open(os.path.join(SRC, fs[0]), "rb").read()).hexdigest()
    if len(fs) > 1:
        e["original"]["also"] = ["originals/ipitc/" + f for f in fs[1:]]
reg = dict(note="ทะเบียนแบบพิมพ์ที่ศาลจัดทำเอง — แหล่งเดียวที่ใช้ชี้ว่าศาลใด เอกสารใด ใช้ไฟล์ใด · status: fill = กรอกลงไฟล์ต้นฉบับด้วย court_original.py · court_form = ทำด้วย court_form.py · original_only = ส่งไฟล์ต้นฉบับของศาลให้ผู้ใช้กรอกเอง ห้ามทำแบบอื่นแทน",
           source_page="https://ipitc.coj.go.th/th/content/category/index/id/2704", forms=R + OTHER)
json.dump(reg, open(os.path.join(OUT, "registry.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(R), "แบบกรอกได้ ·", len(OTHER), "แบบอื่น")
