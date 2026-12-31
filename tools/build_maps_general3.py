#!/usr/bin/env python3
"""แผนที่ช่องแบบทั่วไปที่คู่ความยื่น ชุดที่สาม (31 ธ.ค. 2569 · ผู้ใช้สั่งให้กรอกลงไฟล์ของศาลทุกแบบ ไม่วาดแบบหรือตราครุฑเอง)
(๔)+(๕) คำฟ้องแพ่ง · (๔)+(๖) คำฟ้องอาญา · (๘) บัญชีทรัพย์ · (๒๑ ทวิ) บันทึกถ้อยคำ · (๒๙) สัญญาประนีประนอมยอมความ ·
(๓๒)–(๓๙) อุทธรณ์ คำแก้อุทธรณ์ ฎีกา คำแก้ฎีกา · (๕๗) คำร้องขอปล่อยชั่วคราว · (๕๘) สัญญาประกัน
ใช้: build_maps_general3.py <โฟลเดอร์ผล detect: <ชื่อไฟล์ใน originals/coj>_<หน้า>.json> <forms>"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN
DET, OUT = sys.argv[1:3]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A4 = [595.3, 842.0]
CEN = {"day", "month", "moo", "postcode", "black_no", "red_no", "age", "court_name", "case_type", "plaintiff", "defendant", "copies", "claim_baht", "claim_satang"}
CEN |= {a + "_" + b for a in ("plaintiff", "defendant", "drafter", "typist", "filer", "reg", "p1", "p2", "p1_reg", "p2_reg") for b in ("moo", "postcode", "age")}
YR2 = " ปี (สองหลักท้าย หลัง ๒๕)"
det = lambda n: json.load(open(os.path.join(DET, n + ".json")))
sha = lambda f: hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest()
full = lambda n, wmin=380: [[round(v, 1) for v in s[1:]] for s in det(n)["segs"] if s[2] - s[1] > wmin]
PNO = {"x0": 270.0, "x1": 326.0, "y_base": 62.0, "y_cont": [74.0, 62.0]}
K = "originals/coj/40k_continuation.pdf"
CONT = json.load(open(os.path.join(ROOT, "forms", "coj_request.json")))["body"]["cont"]
AL = {"house_no": "อยู่บ้านเลขที่", "moo": "หมู่ที่", "road": "ถนน", "soi": "ตรอก/ซอย", "subdistrict": "ตำบล/แขวง", "district": "อำเภอ/เขต", "province": "จังหวัด",
      "postcode": "รหัสไปรษณีย์", "phone": "โทรศัพท์", "fax": "โทรสาร", "email": "ไปรษณีย์อิเล็กทรอนิกส์", "race": "เชื้อชาติ", "nationality": "สัญชาติ",
      "occupation": "อาชีพ", "age": "อายุ (ปี)", "license": "ทนายความใบอนุญาตที่"}


def form(fid, f, title, n):
    x = Form(DET, OUT, "ศาล", fid, f, f"originals/coj/{f}.pdf", title, n, A4, CEN)
    return x


def tail_from(x, f, p):
    """อ่านเส้นของไฟล์หน้าท้าย (อีกไฟล์) เข้าเป็นหน้าที่ p เป็นต้นไป"""
    i = 1
    while os.path.exists(os.path.join(DET, f"{f}_{i}.json")):
        x.det[p + i - 1] = det(f"{f}_{i}"); i += 1
    return {"file": f"originals/coj/{f}.pdf", "sha256": sha(f"originals/coj/{f}.pdf")}


def head(x, ids, red=True):
    """ids: เลขดำ ปีดำ [เลขแดง ปีแดง] ศาล วัน เดือน ปี ความ โจทก์ จำเลย"""
    i = list(ids)
    x.add("black_no", "คดีหมายเลขดำที่ (เลข)", [i.pop(0)]).add("black_year", "คดีหมายเลขดำ" + YR2, [i.pop(0)], align="left")
    if red:
        x.add("red_no", "คดีหมายเลขแดงที่ (เลข)", [i.pop(0)]).add("red_year", "คดีหมายเลขแดง" + YR2, [i.pop(0)], align="left")
    x.add("court_name", "ศาล (สคริปต์เติมจากชื่อศาลใน spec)", [i.pop(0)]).add("day", "วันที่", [i.pop(0)]).add("month", "เดือน", [i.pop(0)])
    x.add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [i.pop(0)], align="left")
    c = i.pop(0)
    if c is not None:
        x.add("case_type", "ความ (เช่น แพ่ง อาญา)", [c])
    x.add("plaintiff", "โจทก์", [i.pop(0)]).add("defendant", "จำเลย", [i.pop(0)])


def addr(x, pre, who, keys, i0, p):
    for j, k in enumerate(keys):
        x.add(pre + k, f"{who} {AL[k]}", [i0 + j if isinstance(i0, int) else i0[j]], p, **({"raw": True} if k == "email" else {}))


def drafters(x, doc, p, dr, ty, dk=None, tk=None, id_boxes=None, p2=None, ty_name=None, typ="ผู้เขียนหรือผู้พิมพ์"):
    """ผู้เรียง / ผู้เขียนหรือผู้พิมพ์ — dr[0] ty[0] = ช่องชื่อ"""
    dk = dk or ["license", "house_no", "moo", "road", "soi", "subdistrict", "district", "province", "postcode", "phone", "fax", "email"]
    tk = tk or ["house_no", "moo", "road", "soi", "subdistrict", "district", "province", "postcode", "phone"]
    x.add("drafter_name", f"{doc}ฉบับนี้ข้าพเจ้า (ผู้เรียง)", [dr[0]], p)
    if id_boxes is not None:
        x.idboxes("drafter_id", "เลขประจำตัวประชาชนผู้เรียง ๑๓ หลัก", id_boxes, p)
    addr(x, "drafter_", "ผู้เรียง", dk, list(dr[1:]), p)
    x.add("typist_name", f"{doc}ฉบับนี้ข้าพเจ้า ({typ})", [ty[0]], p2 or p)
    addr(x, "typist_", typ, tk, list(ty[1:]), p2 or p)


def body(x, first, p2=None, tail=0, tail_file=None, **kw):
    ls = [[1] + x.seg(1, i) for i in first] + ([[2] + s for s in full(p2)] if p2 else [])
    x.extra["body"] = dict({"lines": ls, "indent": 72.0, "first_label": "ข้อ ๑", "sign_x": 300.0, "cont": CONT, "pageno": PNO}, **kw)
    if tail:
        x.extra["body"]["tail_pages"] = tail
        x.extra["body"]["min_pages"] = 2 if p2 else 1
    if tail_file:
        x.extra["body"]["tail_file"] = tail_file


# ---- (๔) คำฟ้อง + (๕)/(๖) คำขอท้ายคำฟ้อง
def complaint(fid, crim):
    x = form(fid, "04_complaint", "(๔) คำฟ้อง + " + ("(๖) คำขอท้ายคำฟ้องอาญา" if crim else "(๕) คำขอท้ายคำฟ้องแพ่ง"), 4)
    head(x, (8, 9, 10, 11, 12, 13, 14, 15, 16), red=False)
    x.add("charge", "ข้อหาหรือฐานความผิด", [17]).add("claim_baht", "จำนวนทุนทรัพย์ (บาท)", [18]).add("claim_satang", "จำนวนทุนทรัพย์ (สตางค์)", [19])
    PK = ["race", "nationality", "occupation", "age", "house_no", "moo", "road", "soi", "subdistrict", "district", "province", "postcode", "phone", "fax", "email"]
    for pre, who, nm, i0, bx in (("plaintiff_", "โจทก์", 20, 21, range(1, 14)), ("defendant_", "จำเลย", 36, 37, range(14, 27))):
        x.add(pre + "name", ("ข้าพเจ้า (โจทก์" if pre[0] == "p" else "ขอยื่นฟ้อง (จำเลย") + " · หลายคนใส่คนที่ ๑)", [nm])
        x.idboxes(pre + "id", f"เลขประจำตัวประชาชน{who} ๑๓ หลัก", bx)
        addr(x, pre, who, PK, i0, 1)
    tf = tail_from(x, "06_criminal_prayer" if crim else "05_civil_prayer", 3)
    if crim:
        x.add("sections", "ถือว่าเป็นความผิดต่อกฎหมายและบทมาตรา (สี่บรรทัด)", [0, 1, 2, 3], 3).add("warrant", "ขอให้ศาลออกหมาย (เรียก/จับ)", [4], 3, align="center")
        items, cp = ((5, 6), (7, 8), (9, 10), (11, 12, 13)), 14
    else:
        items, cp = ((0, 1), (2, 3), (4, 5), (6, 7, 8, 9)), 10
    for n, ids in enumerate(items, 1):
        x.add(f"prayer_{n}", f"คำขอข้อ {n}" + (" (ข้อที่เกินสี่ลงต่อในช่องนี้)" if n == 4 else ""), ids, 3, min_pt=14)
    x.add("copies", "ยื่นสำเนาคำฟ้องมาด้วย (ฉบับ)", [cp], 3)
    if crim:
        drafters(x, "คำฟ้อง", 3, (16, 17, 18, 19, 20, 21, 22), (7, 8, 9, 10, 11, 12, 13, 14, 15, 16), dk=["license", "house_no", "moo", "road", "soi", "subdistrict"],
                 id_boxes=range(1, 14), p2=4, typ="ผู้เขียนหรือพิมพ์")
        addr(x, "drafter_", "ผู้เรียง", ["district", "province", "postcode", "phone", "fax", "email"], 0, 4)
    else:
        drafters(x, "คำฟ้อง", 4, range(0, 13), range(14, 24), id_boxes=range(0, 13), typ="ผู้เขียนหรือพิมพ์")
    body(x, (52, 53, 54), "04_complaint_2", 2, tf, min_pages=2)
    x.unfilled = [SIGN + " (โจทก์ · ผู้เรียง · ผู้เขียนหรือพิมพ์)", "เนื้อความ: หน้า ๑ มี ๓ บรรทัด หน้า ๒ มี ๒๐ บรรทัด เกินแล้วต่อใบ (๔๐ ก.) ของศาล แล้วจึงถึงคำขอท้ายคำฟ้อง",
                  "คำขอท้ายคำฟ้อง: แบบพิมพ์เลขข้อ ๑–๔ ไว้ ข้อ ๑–๓ มีข้อละสองบรรทัด ข้อ ๔ มี" + ("สามบรรทัด" if crim else "สี่บรรทัด")]
    x.write()


complaint("coj_complaint_civil", False)
complaint("coj_complaint_criminal", True)


# ---- (๓๒)–(๓๙)
def tail_std(x, doc, f, dk=None, tk=None):
    tf = tail_from(x, f, 3)
    x.add("copies", f"ยื่นสำเนา{doc}มาด้วย (ฉบับ)", [0], 3)
    drafters(x, doc, 3, range(2, 15), range(16, 26), dk, tk)
    return tf


def money(x, i):
    x.add("charge", "ข้อหาหรือฐานความผิด", [i]).add("claim_baht", "จำนวนทุนทรัพย์ (บาท)", [i + 1]).add("claim_satang", "จำนวนทุนทรัพย์ (สตางค์)", [i + 2])


def filer(x, i, who):
    x.add("filer", f"ข้าพเจ้า ({who} พร้อมฐานะ)", [i]).add("filer_2", "ข้าพเจ้า บรรทัดที่สอง", [i + 1])


def note(x, a, b, who, tail_no):
    x.unfilled = [SIGN + f" ({who} · ผู้เรียง · ผู้เขียนหรือผู้พิมพ์ ในหน้าท้าย)",
                  f"เนื้อความ: หน้า ๑ มี {a} บรรทัด หน้า ๒ มี {b} บรรทัด เกินแล้วต่อใบ (๔๐ ก.) ของศาล แล้วจึงถึง {tail_no}"]


C = dict(align="center")
x = form("coj_appeal", "32_appeal", "(๓๒) อุทธรณ์ + (๓๓) ท้ายอุทธรณ์", 3)
head(x, range(8, 19)); money(x, 19); filer(x, 22, "ผู้อุทธรณ์")
x.add("against", "ขอยื่นอุทธรณ์คัดค้าน (เช่น คำพิพากษาศาลแพ่ง)", [24]).add("judgment_day", "ลงวันที่", [25], **C).add("judgment_month", "ลงเดือน", [26], **C)
x.add("judgment_year", "ลง พ.ศ." + YR2, [27]).add("read_day", "ที่ได้อ่านเมื่อวันที่", [28], **C).add("read_month", "อ่านเดือน", [29], **C).add("read_year", "อ่าน พ.ศ." + YR2, [30])
tf = tail_std(x, "อุทธรณ์", "33_appeal_end"); body(x, range(31, 41), "32_appeal_2", 1, tf); note(x, "๑๐", "๒๐", "ผู้อุทธรณ์", "(๓๓) ท้ายอุทธรณ์"); x.write()

x = form("coj_appeal_reply", "34_appeal_reply", "(๓๔) คำแก้อุทธรณ์ + (๓๕) ท้ายคำแก้อุทธรณ์", 3)
head(x, range(8, 19)); filer(x, 19, "ผู้แก้อุทธรณ์"); x.add("of_whom", "ได้รับสำเนาอุทธรณ์ของ", [21])
tf = tail_std(x, "คำแก้อุทธรณ์", "35_appeal_reply_end"); body(x, range(22, 34), "34_appeal_reply_2", 1, tf); note(x, "๑๒", "๒๑", "ผู้แก้อุทธรณ์", "(๓๕) ท้ายคำแก้อุทธรณ์"); x.write()

x = form("coj_dika", "36_dika", "(๓๖) ฎีกา + (๓๗) ท้ายฎีกา", 3)
head(x, (4, 5, 10, 11, 12, 13, 14, 15, 16, 17, 18)); money(x, 19); filer(x, 22, "ผู้ฎีกา")
x.add("against", "ขอยื่นฎีกาคัดค้าน (คำพิพากษาหรือคำสั่ง — แบบพิมพ์คำว่า ศาลอุทธรณ์ ต่อท้ายไว้แล้ว)", [24]).add("judgment_day", "ศาลอุทธรณ์ลงวันที่", [25], **C)
x.add("judgment_month", "ลงเดือน", [26], **C).add("judgment_year", "ลง พ.ศ." + YR2, [27]).add("read_at", "ที่ได้อ่าน (ศาลที่อ่าน)", [28]).add("read_day", "เมื่อวันที่", [29], **C)
x.add("read_month", "อ่านเดือน", [30], **C).add("read_year", "อ่าน พ.ศ." + YR2, [31])
tf = tail_std(x, "ฎีกา", "37_dika_end"); body(x, range(32, 42), "36_dika_2", 1, tf); note(x, "๑๐", "๒๑", "ผู้ฎีกา", "(๓๗) ท้ายฎีกา"); x.write()

x = form("coj_dika_reply", "38_dika_reply", "(๓๘) คำแก้ฎีกา + (๓๙) ท้ายคำแก้ฎีกา", 3)
head(x, range(9, 20)); filer(x, 20, "ผู้แก้ฎีกา"); x.add("of_whom", "ได้รับสำเนาฎีกาของ", [22])
tf = tail_std(x, "คำแก้ฎีกา", "39_dika_reply_end"); body(x, range(23, 32), "38_dika_reply_2", 1, tf); note(x, "๙", "๑๘", "ผู้แก้ฎีกา", "(๓๙) ท้ายคำแก้ฎีกา")
x.unfilled.append("ไฟล์ (๓๙) ของศาลพิมพ์ป้ายลงชื่อว่า ผู้ฎีกา ทั้งที่เป็นท้ายคำแก้ฎีกา ระบบไม่แก้ตัวพิมพ์ของศาล ต้องบอกผู้ใช้"); x.write()

# ---- (๒๙) สัญญาประนีประนอมยอมความ · (๒๑ ทวิ) บันทึกถ้อยคำแทนการซักถามพยาน — หน้า ๒ มีทั้งเนื้อความและช่องลงชื่อ
x = form("coj_settlement", "29_settlement", "(๒๙) สัญญาประนีประนอมยอมความ", 2)
head(x, range(8, 19)); x.add("subject", "เรื่อง", [19]).add("declarant", "ข้าพเจ้า (เช่น โจทก์และจำเลย)", [20])
body(x, range(21, 30), None, 1, tail_lines=full("29_settlement_2")); x.extra["body"]["min_pages"] = 1
nm = lambda k, l, seg: x.add(k, l + " (ชื่อในวงเล็บใต้เส้นลงชื่อ)", [seg], 2, align="center", pt=14)
nm("plaintiff_sign_name", "โจทก์", [260.0, 533.0, 384.5]); nm("defendant_sign_name", "จำเลย", [259.0, 529.0, 415.0])
nm("judge1_name", "ผู้พิพากษาคนที่หนึ่ง", [257.0, 509.0, 477.0]); nm("judge2_name", "ผู้พิพากษาคนที่สอง", [257.0, 509.0, 537.5])
x.unfilled = [SIGN + " (โจทก์ จำเลย ผู้พิพากษา หน้าสุดท้าย)", "เนื้อความ: หน้า ๑ มี ๙ บรรทัด หน้าสุดท้ายมี ๘ บรรทัด ยาวกว่านั้นแทรกใบต่อ (๔๐ ก.) ของศาลไว้ก่อนหน้าสุดท้าย",
              "สองบรรทัดท้ายหน้า ๑ อยู่ใต้คำว่า (พลิก) ตามไฟล์ของศาล"]
x.write()

x = form("coj_witness_statement", "21bis_witness_statement", "(๒๑ ทวิ) บันทึกถ้อยคำแทนการซักถามพยาน", 2)
head(x, range(9, 20)); x.add("witness_name", "๑. ข้าพเจ้าชื่อ", [20]).add("birth_day", "๒. เกิดวันที่", [21], **C).add("birth_month", "เกิดเดือน", [22], **C)
x.add("birth_year", "เกิด พ.ศ. (สี่หลัก)", [[370.0, 454.0, 425.7]], **C).add("age", "อายุ (ปี)", [24]).add("occupation", "๓. ตำแหน่งหรืออาชีพ", [25])
x.add("domicile", "๔. ภูมิลำเนา", [26]).add("relation", "๕. เกี่ยวพันกับคู่ความ", [27])
body(x, range(28, 40), None, 1, tail_lines=full("21bis_witness_statement_2")); x.extra["body"]["min_pages"] = 1; x.extra["body"].pop("first_label")
nm("witness_sign_name", "พยาน", [86.0, 210.0, 641.0]); nm("plaintiff_sign_name", "โจทก์", [243.0, 367.0, 641.0]); nm("defendant_sign_name", "จำเลย", [398.0, 528.0, 641.0])
x.unfilled = [SIGN + " (พยาน โจทก์ จำเลย หน้าสุดท้าย)", "เนื้อความ: หน้า ๑ มี ๑๒ บรรทัด หน้าสุดท้ายมี ๑๗ บรรทัด ยาวกว่านั้นแทรกใบต่อ (๔๐ ก.) ของศาลไว้ก่อนหน้าสุดท้าย",
              "ถ้อยคำที่แบบพิมพ์ไว้: ขอยืนยันข้อเท็จจริงหรือความเห็นของข้าพเจ้าต่อศาลแทนการซักถามว่า · สองบรรทัดท้ายหน้า ๑ อยู่ใต้คำว่า (พลิก) ตามไฟล์ของศาล"]
x.write()

# ---- (๘) บัญชีทรัพย์ — แถวสูง ๔๙ pt ลงได้แถวละสองบรรทัด · เกินหนึ่งแผ่นต่อด้วยแผ่น (๘) อีกแผ่น ยอดรวมลงแผ่นสุดท้าย
x = form("coj_property_list", "08_property_list", "(๘) บัญชีทรัพย์", 1)
x.add("black_no", "คดีหมายเลขดำที่ (เลข)", [4]).add("black_year", "คดีหมายเลขดำ" + YR2, [5], align="left")
x.add("red_no", "คดีหมายเลขแดงที่ (เลข)", [8]).add("red_year", "คดีหมายเลขแดง" + YR2, [9], align="left")
cols = [[83.5, 127.0], [128.5, 281.5], [283.0, 337.5], [339.0, 421.5], [423.0, 463.5], [468.0, 540.0]]
x.add("total_baht", "รวม (บาท)", [[339.0, 421.5, 757.0]], align="right", last_sheet=True).add("total_satang", "รวม (สตางค์)", [[423.0, 463.5, 757.0]], align="center", last_sheet=True)
ys = [v for i in range(12, 22) for y in [x.seg(1, i)[2]] for v in (round(y - 25.0, 1), round(y - 4.0, 1))]
P8 = "originals/coj/08_property_list.pdf"
x.extra["table"] = {"sub": 2, "keys": ["no", "name", "qty", "baht", "satang", "note"], "labels": ["อันดับ", "รายการ", "จำนวน", "บาท", "สตางค์", "หมายเหตุ"],
                    "aligns": ["center", "left", "center", "right", "center", "left"], "groups": [{"p": 1, "ys": ys, "cols": cols}],
                    "cont": {"file": P8, "sha256": sha(P8), "page_count": 1, "groups": [{"p": 1, "ys": ys, "cols": cols}],
                             "head": {k: x.seg(1, i) for k, i in (("black_no", 4), ("black_year", 5), ("red_no", 8), ("red_year", 9))}}}
x.unfilled = [SIGN + " (ผู้ยื่น)", "ตาราง ๑๐ แถวต่อแผ่น แถวละสองบรรทัด เกินแล้วต่อแผ่น (๘) อีกแผ่น ยอดรวมลงแผ่นสุดท้าย", "แบบนี้ไม่มีช่องชื่อศาลและชื่อคู่ความ"]
x.write()

# ---- (๕๘) สัญญาประกัน
x = form("coj_bail_contract", "58_bail_contract", "(๕๘) สัญญาประกัน", 2)
head(x, (9, 10, 11, 12, 13, 14, 15, 16, None, 17, 18))
x.add("surety", "ข้าพเจ้า (ผู้ประกัน)", [19]).idboxes("surety_id", "เลขประจำตัวประชาชนผู้ประกัน ๑๓ หลัก", range(1, 14))
x.add("accused", "ข้อ ๑ รับประกันตัว (ผู้ต้องหา/จำเลย)", [20]).add("penalty_baht", "ข้อ ๒ ยอมรับผิดใช้เงินจำนวน (บาท)", [21], **C).add("penalty_text", "ข้อ ๒ จำนวนเงินเป็นตัวหนังสือ", [22], **C)
x.add("collateral", "ข้อ ๓ ขอวางหลักประกัน (สองบรรทัด)", [23, 24]).add("cash_baht", "ข้อ ๓ และ/หรือเงินสด (บาท)", [25], **C).add("cash_text", "ข้อ ๓ เงินสดเป็นตัวหนังสือ", [26], **C)
x.unfilled = [SIGN + " (ผู้ประกัน พยานสองคน)", "หน้า ๒ คำสั่งและการรับทราบนัด เป็นส่วนของศาล ไม่กรอก", "ศาลพิมพ์คำว่า ความอาญา ไว้ · คำว่า ผู้ร้อง/โจทก์ และ ผู้ต้องหา/จำเลย ขีดฆ่าคำที่ไม่ใช้ด้วยมือ"]
x.write()

# ---- (๕๗) คำร้องขอปล่อยชั่วคราว
x = form("coj_bail_request", "57_bail_request", "(๕๗) คำร้องขอปล่อยชั่วคราว", 3)
head(x, (8, 9, 10, 11, 12, 13, 14, 15, None, 16, 17)); x.add("filer", "ข้าพเจ้า (ผู้ต้องหา/จำเลย)", [18])
for k, l, b in (("stage_inquiry", "ชั้นสอบสวน", 1), ("stage_trial", "ชั้นพิจารณา", 2), ("stage_appeal", "ชั้นอุทธรณ์/ฎีกา", 3), ("has_relatives", "มีญาติหรือบุคคลที่สามารถติดต่อได้", 4),
                ("agree_conditions", "ยินยอมปฏิบัติตามคำสั่งหรือเงื่อนไขของศาล", 5), ("agree_em", "ยินยอมใช้อุปกรณ์อิเล็กทรอนิกส์ติดตามตัว (EM)", 6)):
    x.check(k, "กา: " + l, b)
for n, i in ((1, 19), (2, 22)):
    x.add(f"relative{n}_name", f"ญาติหรือบุคคลที่ติดต่อได้ คนที่ {n} ชื่อ", [i]).add(f"relative{n}_relation", f"คนที่ {n} เกี่ยวข้องเป็น", [i + 1]).add(f"relative{n}_phone", f"คนที่ {n} หมายเลขโทรศัพท์", [i + 2])
AK = ["house_no", "moo", "soi", "road", "subdistrict", "district", "province", "postcode"]
for pre, who, i in (("data_", "ผู้ต้องหา/จำเลย", 0), ("p1_", "บุคคลที่ติดต่อได้ที่ ๑", 22), ("p2_", "บุคคลที่ติดต่อได้ที่ ๒", 43)):
    x.add(pre + "name", who + " ชื่อ-นามสกุล (แบบพิมพ์ นาย/นาง/นางสาว ไว้หน้าช่อง)", [i], 3, after_title=True).add(pre + "id", who + " เลขประจำตัวประชาชน", [i + 1], 3)
    x.add(pre + "phone", who + " โทรศัพท์เคลื่อนที่", [i + 2], 3).add(pre + "line_id", who + " ID Line", [i + 3], 3, raw=True)
    addr(x, pre, who + " ที่อยู่ปัจจุบัน", AK, i + 4, 3); addr(x, pre + "reg_", who + " ที่อยู่ตามทะเบียนราษฎร", AK, i + 12, 3)
    if i:
        x.add(pre + "relation", who + " เกี่ยวข้องเป็น", [i + 20], 3)
    else:
        x.add(pre + "education", who + " ระดับการศึกษา", [20], 3).add(pre + "occupation", who + " อาชีพ", [21], 3)
x.unfilled = [SIGN + " (ผู้ต้องหา/จำเลย หน้า ๑ สองแห่ง)", "หน้า ๒ คำสั่งปล่อยชั่วคราว เป็นส่วนของศาล ไม่กรอก", "ช่องกาทุกช่องต้องได้จากผู้ใช้ ห้ามกาเอง",
              "ศาลพิมพ์คำว่า ความอาญา ไว้ · คำที่ให้เลือก (ชั้นสอบสวน/พิจารณา/อุทธรณ์/ฎีกา · ผู้ร้อง/โจทก์ · ผู้ต้องหา/จำเลย · นาย/นาง/นางสาว) ขีดฆ่าคำที่ไม่ใช้ด้วยมือ"]
x.write()
