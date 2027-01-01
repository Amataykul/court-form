#!/usr/bin/env python3
"""แผนที่ช่องแบบศาลแรงงานที่ค้าง (1 ม.ค. 2570 รอบสอง): (รง.๓) (รง.๔) ทุกศาลแรงงาน · หนังสือมอบอำนาจภาค ๒ ๖ ๘ · บันทึกถ้อยคำพยานบุคคลภาค ๒ ๕ ๗ ๘ ·
คำร้องขอรวมการพิจารณาภาค ๒ (สำนวนหลัก สำนวนพ่วง) · คำคัดค้านภาค ๒ · คำแถลงขอรับเงินภาค ๒
ใช้: build_maps_labor_rest.py <โฟลเดอร์ผล detect> <forms>"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN, CHECK_NOTE
DET, OUT = sys.argv[1:3]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = "originals/labor-regions/"; A4 = [595.3, 842.0]; W4 = [595.4, 842.0]
CEN = {"black_no", "red_no", "day", "month", "year", "age", "moo", "plaintiff", "defendant", "petitioner", "objector_party", "court_suffix", "court_name", "case_type", "hearing_day", "hearing_month", "hearing_year", "hearing_time",
       "birth_day", "birth_month", "birth_year", "postcode", "grantee_age", "grantee_moo", "deposit_day", "deposit_month", "deposit_year", "other_black_no"}
L = {"black_no": "คดีหมายเลขดำที่ (เลข)", "black_year": "คดีหมายเลขดำ ปี (สองหลักท้าย หลัง ๒๕)", "red_no": "คดีหมายเลขแดงที่ (เลข)", "red_year": "คดีหมายเลขแดง ปี (สองหลักท้าย หลัง ๒๕)", "day": "วันที่", "month": "เดือน",
     "year": "พุทธศักราช (สี่หลัก)", "plaintiff": "โจทก์", "defendant": "จำเลย", "house_no": "อยู่บ้านเลขที่", "moo": "หมู่ที่", "road": "ถนน", "soi": "ตรอก/ซอย", "near": "ใกล้เคียง", "subdistrict": "ตำบล/แขวง",
     "district": "อำเภอ/เขต", "province": "จังหวัด", "postcode": "รหัสไปรษณีย์", "phone": "โทรศัพท์", "fax": "โทรสาร", "email": "ไปรษณีย์อิเล็กทรอนิกส์", "race": "เชื้อชาติ", "nationality": "สัญชาติ", "occupation": "อาชีพ",
     "birth_date": "เกิดวันที่ (วัน เดือน ปี ในช่องเดียว)", "age": "อายุ (ปี)", "written_at": "เขียนที่"}


def put(x, pairs, p=1, **kw):
    for k, s in pairs: x.add(k, L[k], [s], p, **({"min_pt": 12} | ({"raw": True} if k == "email" else {}) | kw))


def seg2(x, i, x0, x1, dy=0.0, p=1): return [x0, x1, round(x.seg(p, i)[2] + dy, 1)]


# ---------- (รง.๔) หมายเรียกจำเลย · (รง.๓) คำสั่งเรียกโจทก์ — ไฟล์เว้นชื่อศาลไว้ ทุกภาคที่ลงไว้ถ้อยคำเดียวกัน (เทียบภาค ๑ ๓ ๕ ๖ ๘ กับศาลแรงงานกลาง) ----------
JUDGE = SIGN + " (ผู้พิพากษา)"
HEAR = "วันและเวลานัด ใส่ตามคำสั่งศาลที่ผู้ใช้ให้มาเท่านั้น ไม่รู้ให้เว้นว่าง"
x = Form(DET, OUT, "ศาลแรงงาน", "lbc_rg4_summons", "rg4", "originals/lbc/summons_defendant_rg4.pdf", "(รง.๔) หมายเรียกจำเลย", 2, A4, CEN)
x.add("black_no", L["black_no"], [seg2(x, 8, 448.0, 483.0)], min_pt=11).add("black_year", L["black_year"], [seg2(x, 8, 506.0, 545.0)])
x.add("court_suffix", "ศาลแรงงาน… (สคริปต์เติมจากชื่อศาลใน spec)", [9], min_pt=12)
put(x, [("day", 10), ("month", 11), ("year", 12), ("plaintiff", 13), ("defendant", 14)])
x.add("to", "หมายถึง (ชื่อจำเลยผู้รับหมาย หมายหนึ่งฉบับต่อจำเลยหนึ่งคน สองบรรทัด ศาลพิมพ์คำว่า จำเลย ไว้ท้ายบรรทัดสองแล้ว ไม่ต้องใส่)", [15, 16], min_pt=13)
put(x, [("house_no", 19), ("moo", 17), ("road", 18), ("soi", 20), ("near", 21), ("subdistrict", 22), ("district", 23), ("province", 24), ("phone", 25)])
x.add("workplace", "ที่ทำงาน (สองบรรทัด)", [26, 27], min_pt=13).add("workplace_phone", "โทรศัพท์ที่ทำงาน", [28], min_pt=12)
x.add("go_to", "ให้จำเลยไปที่ (ชื่อศาลที่นัดพิจารณา เช่น ศาลแรงงานภาค ๒ — นัดที่ศาลจังหวัดให้ใส่ชื่อศาลนั้น)", [29], min_pt=12)
x.add("hearing_day", "นัดวันที่", [30]).add("hearing_month", "นัดเดือน", [31]).add("hearing_year", "นัด พ.ศ. (สี่หลัก)", [32]).add("hearing_time", "นัดเวลา (นาฬิกา)", [33])
x.unfilled = [JUDGE, HEAR, "หน้า ๒ เป็นคำเตือนหลังหมาย ต้องพิมพ์ไปด้วยทั้งสองหน้า",
              "ศาลพิมพ์ว่า สำหรับศาลใช้ — ทางปฏิบัติศาลให้ทนายความทำไปพร้อมคำฟ้อง (ผู้ใช้แจ้ง 31 ธ.ค. 2569)", "ใช้แทนหมายเรียก (๑๓) ในคดีแรงงาน แบบ (๑๓) สั่งให้ยื่นคำให้การภายใน ๑๕ วัน ไม่ตรงกับวิธีพิจารณาคดีแรงงาน"]
x.write()

x = Form(DET, OUT, "ศาลแรงงาน", "lbc_rg3_order", "rg3", "originals/lbc/order_plaintiff_rg3.pdf", "(รง.๓) คำสั่งเรียกโจทก์", 2, A4, CEN)
x.add("black_no", L["black_no"], [[453.0, 492.0, 143.0]], min_pt=11).add("black_year", L["black_year"], [[515.0, 558.0, 143.0]])      # เส้นไข่ปลาของไฟล์ศาลตกลงไปใต้เลข วางเลขแนวเดียวกับ /๒๕
x.add("court_suffix", "ศาลแรงงาน… (สคริปต์เติมจากชื่อศาลใน spec)", [9], min_pt=12)
put(x, [("day", 10), ("month", 11), ("year", 12), ("plaintiff", 13), ("defendant", 14)])
x.add("to", "ถึง (ชื่อโจทก์หรือผู้แทนโจทก์ สองบรรทัด ศาลพิมพ์คำว่า โจทก์/ผู้แทนโจทก์ ไว้ท้ายบรรทัดสองแล้ว ไม่ต้องใส่)", [15, 16], min_pt=13)
put(x, [("house_no", 17), ("moo", 18), ("road", 19), ("soi", 20), ("near", 21), ("subdistrict", 22), ("district", 23), ("province", 24), ("phone", 25)])
x.add("workplace", "ที่ทำงาน (สองบรรทัด)", [26, 27], min_pt=13).add("workplace_phone", "โทรศัพท์ที่ทำงาน", [28], min_pt=12)
x.add("filed_at", "ตามที่โจทก์ได้ฟ้องจำเลยไว้ที่ศาล (ชื่อศาล ไม่ต้องใส่คำว่า ศาล)", [29], min_pt=12).add("defendant_go_to", "ศาลได้ออกหมายเรียกให้จำเลยไปที่ศาล (ชื่อศาล ไม่ต้องใส่คำว่า ศาล)", [30], min_pt=12)
x.add("hearing_day", "นัดวันที่", [31]).add("hearing_month", "นัดเดือน", [32], min_pt=11).add("hearing_year", "นัด พ.ศ. (สี่หลัก)", [33], min_pt=12).add("hearing_time", "นัดเวลา (นาฬิกา)", [34])
x.add("go_to", "ให้โจทก์/ผู้แทนโจทก์ไปที่ศาล (ชื่อศาล ไม่ต้องใส่คำว่า ศาล)", [35], min_pt=12)
x.unfilled = [JUDGE, HEAR, "คำว่า โจทก์/ผู้แทนโจทก์ ขีดฆ่าคำที่ไม่ใช้ด้วยมือ (สองแห่ง)", "หน้า ๒ เป็นคำเตือนหลังหมาย ต้องพิมพ์ไปด้วยทั้งสองหน้า", "ศาลพิมพ์ว่า สำหรับศาลใช้ ทำเมื่อผู้ใช้สั่งหรือศาลให้เตรียม"]
x.write()

# ---------- หนังสือมอบอำนาจ ----------
AL = {"age": "อายุ (ปี)", "race": "เชื้อชาติ", "nationality": "สัญชาติ", "house_no": "อยู่บ้านเลขที่", "moo": "หมู่", "soi": "ตรอก/ซอย", "road": "ถนน", "subdistrict": "ตำบล/แขวง", "district": "อำเภอ/เขต", "province": "จังหวัด", "phone": "โทรศัพท์"}


def who(x, pre, w, keys, ids):
    for k, i in zip(keys, ids): x.add(pre + k, f"{w} {AL[k]}", [i], min_pt=11)


def names(x, segs):
    for k, l, s in zip(("grantor_sign_name", "grantee_sign_name", "witness1_name", "witness2_name"), ("ผู้มอบอำนาจ", "ผู้รับมอบอำนาจ", "พยานคนที่หนึ่ง", "พยานคนที่สอง"), segs):
        x.add(k, l + " (ชื่อในวงเล็บใต้เส้นลงชื่อ)", [s], align="center")


SIGN4 = SIGN + " (ผู้มอบอำนาจ ผู้รับมอบอำนาจ พยานสองคน)"
x = Form(DET, OUT, "ศาลแรงงานภาค ๒", "lb2_poa", "r2_poa", R + "r2_poa.word2016.pdf", "หนังสือมอบอำนาจ", 1, W4, CEN)
x.add("written_at", L["written_at"], [0], min_pt=12).add("day", "วันที่", [1]).add("month", "เดือน", [2]).add("year", "พ.ศ. (สี่หลัก)", [seg2(x, 3, 487.5, 522.0)], min_pt=12)
x.add("grantor", "ข้าพเจ้า (ผู้มอบอำนาจ สองบรรทัด)", [4, 5], min_pt=13)
K = ["age", "race", "nationality", "house_no", "moo", "soi", "road", "subdistrict", "district", "province", "phone"]
who(x, "", "ผู้มอบอำนาจ", K, range(6, 17)); x.add("grantee", "ขอมอบอำนาจให้ (ผู้รับมอบอำนาจ สองบรรทัด)", [17, 18], min_pt=13); who(x, "grantee_", "ผู้รับมอบอำนาจ", K, range(19, 30))
names(x, (31, 33, 35, 37))
x.unfilled = [SIGN4, "แบบไม่มีช่องติดอากรแสตมป์ ชื่อคู่ความ และเลขคดี ผู้ใช้ต้องติดอากรแสตมป์เอง",
              "ศาลพิมพ์ชื่อ ศาลแรงงานภาค ๒ และขอบเขตอำนาจไว้ (ทำคำฟ้องและคำคู่ความ ยอมรับตามที่อีกฝ่ายเรียกร้อง ถอนฟ้อง ประนีประนอมยอมความ สละหรือใช้สิทธิอุทธรณ์ฎีกา ขอพิจารณาคดีใหม่ รับเงินคืนจากศาล) ข้อใดไม่ประสงค์จะมอบต้องให้ผู้มอบขีดฆ่าและลงชื่อกำกับ — ต้องบอกผู้ใช้"]
x.write()

for fid, ct in (("lb6_poa", "ศาลแรงงานภาค ๖"), ("lb8_poa", "ศาลแรงงานภาค ๘")):        # สองภาคลงไฟล์เดียวกัน (sha256 ตรงกัน) ไม่พิมพ์ชื่อศาล
    x = Form(DET, OUT, ct, fid, "r68poa", R + "r6_r8_poa.pdf", "หนังสือมอบอำนาจ", 1, [600.2, 845.3], CEN)
    x.add("written_at", L["written_at"], [0], min_pt=12).add("date", "วันที่ (วัน เดือน ปี ในช่องเดียว ช่องแคบ)", [1], min_pt=11)
    x.add("grantor", "หนังสือมอบอำนาจฉบับนี้ทำขึ้นโดย (ผู้มอบอำนาจ)", [2], min_pt=12).add("age", "ผู้มอบอำนาจ อายุ (ปี)", [3]).add("address", "ผู้มอบอำนาจ อยู่บ้านเลขที่ (ที่อยู่เต็ม สามบรรทัด)", [4, 5, 6], min_pt=13)
    x.add("grantee", "ขอมอบอำนาจให้ (ผู้รับมอบอำนาจ)", [7], min_pt=12).add("grantee_age", "ผู้รับมอบอำนาจ อายุ (ปี)", [8]).add("grantee_address", "ผู้รับมอบอำนาจ อยู่บ้านเลขที่ (ที่อยู่เต็ม สามบรรทัด)", [9, 10, 11], min_pt=13)
    names(x, (13, 15, 17, 19))
    x.unfilled = [SIGN4, "แบบไม่มีช่องติดอากรแสตมป์ ชื่อคู่ความ และเลขคดี ผู้ใช้ต้องติดอากรแสตมป์เอง",
                  "ศาลพิมพ์ขอบเขตอำนาจไว้กว้างมาก: ฟ้องและต่อสู้คดีแพ่งในศาลทั่วราชอาณาจักร จำหน่ายสิทธิทุกทาง แต่งตั้งทนายความ รับเงินจากศาล ตั้งตัวแทนช่วง และบังคับคดีจนเสร็จ — ข้อใดไม่ประสงค์จะมอบต้องให้ผู้มอบขีดฆ่าและลงชื่อกำกับ ต้องบอกผู้ใช้"]
    x.write()

# ---------- บันทึกถ้อยคำพยานบุคคล (ถ้อยคำเดียวกับของศาลแรงงานกลาง แต่แต่ละภาคลงไฟล์ของตน) ----------
C = json.load(open(os.path.join(OUT, "lbc_witness_statement.json"), encoding="utf-8"))
for fid, det, pdf, ct, n, off, sz in (("lb2_witness_statement", "r2_witness_statement", "r2_witness_statement.word2016.pdf", "ศาลแรงงานภาค ๒", 5, 0, W4), ("lb5_witness_statement", "r5_witness_statement", "r5_witness_statement.word2016.pdf", "ศาลแรงงานภาค ๕", 5, 0, W4),
                                      ("lb7_witness_statement", "r7_witness_statement", "r7_witness_statement.word2016.pdf", "ศาลแรงงานภาค ๗", 5, 7, W4), ("lb8_witness_statement", "r8ws", "r8_witness_statement.pdf", "ศาลแรงงานภาค ๘", 4, 1, [595.2, 841.9])):
    x = Form(DET, OUT, ct, fid, det, R + pdf, "บันทึกถ้อยคำพยานบุคคล", n, sz, CEN); x.extra = {"output_pages": 3}
    lab = lambda k: C["fields"][k]["label"]
    k0, k1 = (1, 5) if off == 7 else (0, 1)
    x.add("black_no", lab("black_no"), [k0], align="left", min_pt=12).add("red_no", lab("red_no"), [k1], align="left", min_pt=12)
    if fid.startswith("lb8"): x.add("court_suffix", "ศาลแรงงาน… (สคริปต์เติมจากชื่อศาลใน spec)", [2], min_pt=11)
    o = off
    x.add("plaintiff", "โจทก์", [2 + o]).add("defendant", "จำเลย", [3 + o]).add("place", lab("place"), [4 + o], min_pt=12).add("made_date", lab("made_date"), [5 + o]).add("witness", lab("witness"), [6 + o])
    b = 8 if fid.startswith("lb8") else 9 + o
    a, oc = (9, 10) if fid.startswith("lb8") else (7 + o, 8 + o)
    dx = x.seg(1, b)[0] - 132.0
    for k, s0, s1 in (("birth_day", 132.5, 168.5), ("birth_month", 196.5, 244.5), ("birth_year", 268.5, 317.0)): x.add(k, lab(k), [seg2(x, b, round(s0 + dx, 1), round(s1 + dx, 1))], min_pt=12)
    x.add("age", lab("age"), [a]).add("occupation", lab("occupation"), [oc]).add("address", lab("address"), [10 + o]).add("relation", lab("relation"), [11 + o])
    x.add("statement", lab("statement"), list(range(12 + o, 23 + o)), min_pt=14).add("statement_p2", lab("statement_p2"), list(range(24)), 2, min_pt=14)
    for k in ("statement", "statement_p2"):
        for q, v in C["fields"][k].items():
            if q not in ("label", "p", "segs"): x.F[k][q] = v
    x.same("witness_print", "witness", [1], 3, align="center").add("party_print", lab("party_print"), [3], 3, align="center")
    x.unfilled = list(C["unfilled"])
    if fid.startswith("lb7"): x.unfilled.append("ไฟล์ของศาลแรงงานภาค ๗ มีตราครุฑที่หัวหน้าแรก ต่างจากของศาลแรงงานอื่น")
    x.write()

# ---------- คำร้องขอรวมการพิจารณา ภาค ๒ ----------
run = lambda x0, w, n, y, h: [[round(x0 + w * i, 1), y, w, h] for i in range(n)]


def idb(x, x0, xs, y, h, w=18.0):      # xs = จุดเริ่มของกลุ่ม ๔ ๕ ๒ ช่อง แล้วช่องท้าย
    bs = [[x0, y, w, h]] + run(xs[0], w, 4, y, h) + run(xs[1], w, 5, y, h) + run(xs[2], w, 2, y, h) + [[xs[3], y, w, h]]
    x.F["id_no"] = dict(label="เลขประจำตัวประชาชน ๑๓ หลัก", p=1, kind="boxes", boxes=bs)


REASON = "โจทก์เป็นลูกจ้างของจำเลยรายเดียวกัน"      # ค่าที่ต้องยืนยัน สั้นแบบเดียวกับฉบับศาลแรงงานกลาง
for fid, det, pdf, tt, ids in (
        ("lb2_consolidation_main", "r2_consol_main", "r2_consol_main.word2016.pdf", "(๗) คำร้องขอรวมการพิจารณา (สำนวนหลัก)", dict(b=7, r=10, d=16, p=19, n=21, t=22, q=28, h=33, l=44)),
        ("lb2_consolidation_joined", "r2_consol_joined", "r2_consol_joined.word2016.pdf", "(๗) คำร้องขอรวมการพิจารณา (สำนวนพ่วง)", dict(b=7, r=10, d=11, p=14, n=16, t=17, q=23, h=28, l=39))):
    main = fid.endswith("main")
    x = Form(DET, OUT, "ศาลแรงงานภาค ๒", fid, det, R + pdf, tt, 4, W4, CEN); x.extra = {"output_pages": 2}
    b, r, d, p, n, t, q = (ids[k] for k in "brdpntq")
    x.add("black_no", L["black_no"] if main else "คดีหมายเลขดำที่ (เลขหลังอักษร ร ซึ่งศาลพิมพ์ไว้แล้ว)", [seg2(x, b, 443.0 if main else 458.0, 489.0)], min_pt=11).add("black_year", L["black_year"], [seg2(x, b, 513.5, 533.5)])
    x.add("red_no", L["red_no"], [seg2(x, r, 449.0, 489.5)], min_pt=11).add("red_year", L["red_year"], [seg2(x, r, 513.0, 533.5)])
    x.add("day", L["day"], [seg2(x, d, 240.5, 294.5)]).add("month", L["month"], [d + 1]).add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [seg2(x, d + 2, 527.5, 549.0)], align="left")
    x.add("plaintiff", "โจทก์", [p]).add("defendant", "จำเลย", [p + 1])
    x.add("name", "ข้าพเจ้า (ผู้ร้อง ตามด้วยฐานะ เช่น นาย ก โจทก์)" if main else "ข้าพเจ้า (โจทก์ผู้ร้อง ศาลพิมพ์คำว่า โจทก์ ไว้ท้ายช่อง)", [n] if main else [seg2(x, n, 191.0, 487.0)], min_pt=13)
    y0, y1 = x.seg(1, t)[2], x.seg(1, t + 3)[2]
    idb(x, 189.9, (226.1, 316.1, 424.1, 477.8), round(y0, 1), round(y1 - y0, 1))
    put(x, [("race", q), ("nationality", q + 1), ("occupation", q + 2), ("birth_date", q + 3), ("age", q + 4), ("house_no", q + 5), ("moo", q + 6), ("road", q + 7), ("soi", q + 8), ("subdistrict", q + 9), ("district", q + 10)])
    put(x, [("province", q + 11 if main else q + 12), ("postcode", q + 12 if main else q + 11), ("phone", q + 13), ("fax", q + 14), ("email", q + 15)])
    l = ids["l"]
    x.add("other_black_no", "ข้อ ๑ คดีนี้กับคดีหมายเลขดำที่ (เลขหลังอักษร ร ของอีกสำนวน)", [seg2(x, l, 355.0 if main else 359.0, 398.5)], min_pt=12).add("other_black_year", "คดีอีกสำนวน ปี (สองหลักท้าย หลัง ๒๕)", [seg2(x, l, 422.0, 462.0)], align="left")
    x.F["reason_confirm"] = dict(C0 := json.load(open(os.path.join(OUT, "lbc_consolidation_request.json"), encoding="utf-8"))["fields"]["reason_confirm"], segs=[[71.0, 73.0, x.seg(1, l + 1)[2]]], fixed=REASON,
                                 label="เหตุที่ขอรวม — ศาลพิมพ์ไว้ในแบบว่า โจทก์เป็นลูกจ้างของจำเลยรายเดียวกัน ข้ออ้างและข้อหาที่ฟ้องเกิดจากมูลกรณีเดียวกัน")
    x.add("drafter", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เขียน", [seg2(x, 3 if main else 1, 202.0, 435.0, p=2)], 2, align="center")
    x.unfilled = [SIGN + " (ผู้ร้อง หน้า ๑ · โจทก์/ร้อง/เรียง และผู้เขียน หน้า ๒)", "กรอบมุมซ้ายบน (พิเคราะห์แล้ว …) เป็นคำสั่งศาล ระบบไม่กรอก",
                  "เหตุที่ขอรวมศาลพิมพ์ไว้แล้ว ใช้ได้เฉพาะคดีที่โจทก์เป็นลูกจ้างของจำเลยรายเดียวกันและมูลกรณีเดียวกัน เหตุอื่นใช้แบบนี้ไม่ได้ — ต้องบอกผู้ใช้",
                  "ต้องยื่นทั้งสองสำนวน: สำนวนที่จะให้รวมถ้อยคำสำนวนไว้ใช้ฉบับสำนวนหลัก อีกสำนวนใช้ฉบับสำนวนพ่วง", "ไฟล์ของศาลมีใบต่อเปล่าอีกสองหน้า ผลลัพธ์เก็บสองหน้าที่มีเนื้อความ"]
    x.write()

# ---------- (๑๑) คำคัดค้าน ภาค ๒ ----------
x = Form(DET, OUT, "ศาลแรงงานภาค ๒", "lb2_objection", "r2_objection", R + "r2_objection.word2016.pdf", "(๑๑) คำคัดค้าน", 2, W4, CEN)
x.add("black_no", L["black_no"], [seg2(x, 7, 436.5, 489.0)], min_pt=12).add("black_year", L["black_year"], [seg2(x, 7, 513.0, 541.0)]).add("red_no", L["red_no"], [seg2(x, 8, 441.0, 491.0)], min_pt=12).add("red_year", L["red_year"], [seg2(x, 8, 514.5, 542.0)])
x.add("court_name", "ศาล (สคริปต์เติมจากชื่อศาลใน spec)", [9]); put(x, [("day", 10), ("month", 11), ("year", 12)]); x.add("case_type", "ความ (เช่น แพ่ง)", [13])
x.add("petitioner", "ผู้ร้อง", [14]).add("objector_party", "ผู้คัดค้าน (ช่องคู่ความ)", [15]).add("objector", "ข้าพเจ้า (ผู้คัดค้าน ศาลพิมพ์คำว่า ผู้คัดค้าน ไว้ท้ายช่อง)", [16], min_pt=13)
idb(x, 189.9, (226.1, 316.1, 424.1, 477.8), round(x.seg(1, 17)[2], 1), round(x.seg(1, 20)[2] - x.seg(1, 17)[2], 1))
put(x, [("race", 23), ("nationality", 24), ("occupation", 25), ("birth_date", 26), ("age", 27), ("house_no", 28), ("moo", 29), ("road", 30), ("soi", 31), ("near", 32), ("subdistrict", 33), ("district", 34), ("province", 35), ("postcode", 36),
        ("phone", 37), ("fax", 38), ("email", 39)])
B = json.load(open(os.path.join(OUT, "lbc_request.json"), encoding="utf-8"))["body"]; B = {k: v for k, v in B.items() if k != "first_label"}
B["lines"] = [[1, *x.seg(1, i)] for i in range(40, 45)] + [[2, *x.seg(2, i)] for i in range(25)]; B["run_in"] = False
x.extra = {"body": B, "file_pages": 4}
x.unfilled = [SIGN + " (ผู้คัดค้าน หน้า ๑ และช่องลงชื่อท้ายเนื้อความ)", "ศาลพิมพ์ข้อ ๑ ไว้ว่า ผู้คัดค้านขอให้การปฏิเสธคำร้องผู้ร้องตลอดข้อหา ดังนี้ เนื้อความรายการแรกจึงเขียนต่อจากคำว่า ดังนี้ ไม่ต้องขึ้นเลขข้อ — ถ้ารับข้อใดต้องเขียนให้ชัด ต้องบอกผู้ใช้",
              "เนื้อความ: หน้า ๑ มี ๕ บรรทัด หน้า ๒ มี ๒๕ บรรทัด หน้า ๓ เป็นต้นไปใช้ใบต่อ (๔๐ ก.) ของศาลแรงงานกลางทุกหน้า"]
x.write()

# ---------- คำแถลงขอรับเงิน + แบบ ๔ แจ้งความประสงค์รับโอน ภาค ๒ ----------
x = Form(DET, OUT, "ศาลแรงงานภาค ๒", "lb2_receive_money", "r2money", "originals/lbchnc/receive_money_request.pdf", "(๗) คำแถลงขอรับเงิน + แบบ ๔ แจ้งความประสงค์ในการรับเงินด้วยวิธีการโอน", 2, [595.3, 841.9], CEN)
g = lambda i, k, p=1: ("g", i, k)
x.add("black_no", L["black_no"], [seg2(x, 3, 452.5, 489.0)], min_pt=11).add("black_year", "คดีหมายเลขดำ ปี (สี่หลัก)", [seg2(x, 3, 497.0, 537.5)], min_pt=12)
x.add("red_no", L["red_no"], [seg2(x, 8, 458.0, 490.5)], min_pt=11).add("red_year", "คดีหมายเลขแดง ปี (สี่หลัก)", [seg2(x, 8, 498.5, 537.5)], min_pt=12)
x.add("day", "วันที่", [10]).add("month", "เดือน", [11], min_pt=12).add("year", "พุทธศักราช (สี่หลัก)", [12], min_pt=11).add("plaintiff", "โจทก์", [13]).add("defendant", "จำเลย", [14])
x.add("name", "ข้าพเจ้า (ผู้ขอรับเงิน ตามด้วยฐานะ สองบรรทัด)", [15, 16], min_pt=13)
put(x, [("age", 17), ("house_no", 18), ("moo", 19), ("road", 20), ("subdistrict", 21), ("district", 22), ("province", 23), ("phone", 24)])
x.add("deposit_day", "ข้อ ๑ เมื่อวันที่ (วันที่มีผู้นำเงินมาวางศาล)", [25]).add("deposit_month", "ข้อ ๑ เดือน", [26], min_pt=11).add("deposit_year", "ข้อ ๑ พ.ศ. (สี่หลัก)", [seg2(x, 27, 401.0, 443.0)], min_pt=11)
x.add("depositor", "ผู้นำเงินมาวางศาล (ช่องแคบ เช่น จำเลย)", [28], min_pt=11).add("deposit_amount", "เงินที่วางศาล จำนวน (บาท)", [29], align="center").add("receiver", "ข้าพเจ้า … มีความประสงค์ขอรับเงิน (ชื่อผู้รับ)", [30], min_pt=12)
x.add("amount", "ขอรับเงิน จำนวน (บาท)", [31], align="center").add("amount_text", "ขอรับเงิน จำนวน (ตัวอักษร)", [32], min_pt=12, align="center").add("drafter", "ข้าพเจ้า … เป็นผู้เขียน/พิมพ์", [34], min_pt=12, align="center")
x.same("name_p2", "receiver", [0], 2).same("black_no_p2", "black_no", [seg2(x, 1, 173.0, 238.0, p=2)], 2, align="center").same("black_year_p2", "black_year", [seg2(x, 1, 247.0, 315.0, p=2)], 2, align="center")
x.same("red_no_p2", "red_no", [seg2(x, 2, 399.0, 469.0, p=2)], 2, align="center").same("red_year_p2", "red_year", [seg2(x, 2, 478.0, 536.0, p=2)], 2, align="center")
x.add("id_text", "เลขประจำตัวประชาชน (หน้า ๒)", [3], 2)
for k, i in (("house_no", 4), ("moo", 5), ("road", 7), ("subdistrict", 8), ("district", 9), ("province", 10), ("phone", 12)): x.same(k + "_p2", k, [i], 2, min_pt=11)
x.add("soi", "ซอย (หน้า ๒)", [6], 2, min_pt=11).add("postcode", "รหัสไปรษณีย์ (หน้า ๒)", [11], 2)
for k, w, b in (("get_court_fee", "ขอรับ ค่าธรรมเนียมศาล", 0), ("get_fine", "ขอรับ ค่าปรับ/ค่าปรับผู้ประกัน", 1), ("get_deposit", "ขอรับ เงินกลาง", 2), ("get_service_fee", "ขอรับ ค่าส่งคำคู่ความ", 3), ("get_other", "ขอรับ อื่น ๆ", 4), ("to_promptpay", "เข้าบัญชีพร้อมเพย์ตามเลขประจำตัวประชาชน", 5),
                ("to_account", "เข้าบัญชีเงินฝากธนาคาร", 6), ("att_passbook", "แนบสำเนาหน้าสมุดบัญชี (ออมทรัพย์/เผื่อเรียก)", 7), ("att_cheque", "แนบสำเนาหน้าสมุดเช็ค/หนังสือรับรองบัญชี (กระแสรายวัน)", 8), ("att_other", "แนบ อื่น ๆ", 9), ("notify_sms", "แจ้งการโอนทาง SMS", 10), ("notify_email", "แจ้งการโอนทาง e-mail", 11)): x.check(k, w, b, 2)
x.add("deposit_detail", "เงินกลาง (รายละเอียด)", [13], 2, min_pt=12).add("other_detail", "อื่น ๆ ระบุ", [14], 2, min_pt=12).add("bank", "ธนาคาร", [15], 2, min_pt=12).add("branch", "สาขา", [16], 2, min_pt=12).add("account_no", "เลขที่บัญชีเงินฝากธนาคาร", [17], 2, min_pt=12)
x.add("bank_code", "Code (ถ้ามี)", [18], 2, min_pt=12).add("att_other_detail", "เอกสารแนบอื่น ๆ (ระบุ)", [19], 2, min_pt=12).add("sms_no", "หมายเลขโทรศัพท์รับ SMS", [20], 2).add("notify_email_addr", "e-mail รับข้อมูลการโอน", [21], 2, min_pt=12, raw=True)
x.same("name_print_p2", "receiver", [23], 2, align="center").add("date_p2", "วันที่ (ท้ายแบบ ๔ วัน เดือน ปี)", [24], 2, align="center")
x.unfilled = [SIGN + " (ผู้ร้อง/เรียง ผู้เขียน และผู้ร้องท้ายหน้า ๑ · ผู้มีสิทธิรับเงิน หน้า ๒)", CHECK_NOTE, "ศาลพิมพ์ เชื้อชาติ ไทย สัญชาติ ไทย ไว้แล้ว คนต่างด้าวใช้แบบนี้ไม่ตรง ต้องบอกผู้ใช้",
              "เลขบัญชี ธนาคาร และเลขประจำตัวประชาชน ต้องได้จากผู้ใช้ในงานนั้น ไม่ให้มาให้เว้นว่างไว้เขียนเอง", "ประเภทบัญชี (ออมทรัพย์/เผื่อเรียก/กระแสรายวัน) และคำว่า โจทก์/จำเลย/ผู้มีสิทธิรับเงิน ขีดฆ่าคำที่ไม่ใช้ด้วยมือ"]
x.write()

# ---------- ทะเบียน ----------
rp = os.path.join(OUT, "registry.json"); raw = open(rp, encoding="utf-8").read(); TAIL = "\n" if raw.endswith("\n") else ""; G = json.loads(raw)
sha = lambda p: hashlib.sha256(open(os.path.join(ROOT, p), "rb").read()).hexdigest()
LC = "https://lbc.coj.go.th/th/content/category/detail/id/2763/iid/"; L2 = "https://lbchnc.coj.go.th/th/content/category/detail/id/8/cid/2782/iid/"; F2 = "https://lbchnc.coj.go.th/th/file/get/file/"
T = "แผนที่ช่อง 1 ม.ค. 2570 (tools/build_maps_labor_rest.py)"
CSV = json.load(open(os.path.join(DET, "lbc_urls.json"), encoding="utf-8"))
E = [
    ("lbc_rg4_summons", "ศาลแรงงาน", "(รง.๔) หมายเรียกจำเลย", "originals/lbc/summons_defendant_rg4.pdf", *CSV["rg4"], "2026-12-31", "แบบที่ศาลแรงงานกลางเผยแพร่ เว้นชื่อศาลไว้ ภาค ๑ ๓ ๕ ๖ ๘ ลงแบบถ้อยคำเดียวกัน ใช้ได้กับศาลแรงงานทุกแห่ง", {"court_prefix": True}),
    ("lbc_rg3_order", "ศาลแรงงาน", "(รง.๓) คำสั่งเรียกโจทก์", "originals/lbc/order_plaintiff_rg3.pdf", *CSV["rg3"], "2026-12-31", "แบบที่ศาลแรงงานกลางเผยแพร่ เว้นชื่อศาลไว้ ภาค ๑ ๓ ๘ ลงแบบถ้อยคำเดียวกัน ใช้ได้กับศาลแรงงานทุกแห่ง", {"court_prefix": True}),
    ("lb2_poa", "ศาลแรงงานภาค ๒", "หนังสือมอบอำนาจ", R + "r2_poa.docx", L2 + "32333", F2 + "20180925dfc7ebba5c145826645647a94ec80f4f221510.docx", "2026-12-16", "ฉบับของศาลแรงงานภาค ๒ พิมพ์ชื่อศาลและขอบเขตอำนาจไว้ ใช้เฉพาะศาลนี้", {}),
    ("lb6_poa", "ศาลแรงงานภาค ๖", "หนังสือมอบอำนาจ", R + "r6_r8_poa.pdf", "https://lbnkwc.coj.go.th/th/content/category/detail/id/35/iid/223791", "https://lbnkwc.coj.go.th/th/file/get/file/2020120968639382a90e2e2c5680d0ebd35b3175105528.pdf", "2027-01-01", "ไฟล์สแกน ศาลแรงงานภาค ๖ และภาค ๘ ลงไฟล์เดียวกัน (sha256 ตรงกัน)", {}),
    ("lb8_poa", "ศาลแรงงานภาค ๘", "หนังสือมอบอำนาจ", R + "r6_r8_poa.pdf", "https://lbphkc.coj.go.th/th/content/category/detail/id/35/cid/2823/iid/145726", CSV["lb8_poa"], "2027-01-01", "ไฟล์สแกน ศาลแรงงานภาค ๖ และภาค ๘ ลงไฟล์เดียวกัน (sha256 ตรงกัน)", {}),
    ("lb2_witness_statement", "ศาลแรงงานภาค ๒", "บันทึกถ้อยคำพยานบุคคล", R + "r2_witness_statement.doc", L2 + "99093", F2 + "20221121d41d8cd98f00b204e9800998ecf8427e140318.doc", "2026-12-16", "ฉบับของศาลแรงงานภาค ๒ ถ้อยคำเดียวกับของศาลแรงงานกลาง · ศาลลงแบบ (๒๑ ทวิ) ไว้ในรายการเดียวกันด้วย", {}),
    ("lb5_witness_statement", "ศาลแรงงานภาค ๕", "บันทึกถ้อยคำพยานบุคคล", R + "r5_witness_statement.doc", "https://lbcmic.coj.go.th/th/content/category/detail/id/35/cid/6232/iid/122179", CSV["lb5_ws"], "2027-01-01", "ฉบับของศาลแรงงานภาค ๕ ถ้อยคำเดียวกับของศาลแรงงานกลาง", {}),
    ("lb7_witness_statement", "ศาลแรงงานภาค ๗", "บันทึกถ้อยคำพยานบุคคล", R + "r7_witness_statement.doc", "https://lbkcbc.coj.go.th/th/content/category/detail/id/35/cid/9717/iid/338628", "https://lbkcbc.coj.go.th/th/file/get/file/20240424d41d8cd98f00b204e9800998ecf8427e162459.doc", "2027-01-01", "ฉบับของศาลแรงงานภาค ๗ มีตราครุฑ ถ้อยคำเดียวกับของศาลแรงงานกลาง", {}),
    ("lb8_witness_statement", "ศาลแรงงานภาค ๘", "บันทึกถ้อยคำพยานบุคคล", R + "r8_witness_statement.pdf", "https://lbphkc.coj.go.th/th/content/category/detail/id/35/cid/2823/iid/33403", CSV["lb8_ws"], "2027-01-01", "ไฟล์ของศาลแรงงานภาค ๘ (สแกน) เว้นชื่อศาลไว้ สคริปต์เติมให้", {}),
    ("lb2_consolidation_main", "ศาลแรงงานภาค ๒", "(๗) คำร้องขอรวมการพิจารณา (สำนวนหลัก)", R + "r2_consol_main.doc", L2 + "32327", F2 + "2023062381b829fa107d135874eb93d76585554f141430.doc", "2026-12-16", "ฉบับของศาลแรงงานภาค ๒ พิมพ์เหตุไว้เหตุเดียว (ลูกจ้างของจำเลยรายเดียวกัน มูลกรณีเดียวกัน)", {}),
    ("lb2_consolidation_joined", "ศาลแรงงานภาค ๒", "(๗) คำร้องขอรวมการพิจารณา (สำนวนพ่วง)", R + "r2_consol_joined.doc", L2 + "32328", F2 + "20220510befb647d8bb628d569966af309649a08151946.doc", "2026-12-16", "ฉบับของศาลแรงงานภาค ๒ พิมพ์เหตุไว้เหตุเดียว (ลูกจ้างของจำเลยรายเดียวกัน มูลกรณีเดียวกัน)", {}),
    ("lb2_objection", "ศาลแรงงานภาค ๒", "(๑๑) คำคัดค้าน", R + "r2_objection.doc", L2 + "32335", F2 + "20180925d3150c93de86c41b67410d36165c7736221510.doc", "2026-12-16", "ฉบับของศาลแรงงานภาค ๒ ใช้คัดค้านคำร้องเริ่มคดี (รง.๒)", {"also": ["originals/lbc/40k_continuation.pdf"]}),
    ("lb2_receive_money", "ศาลแรงงานภาค ๒", "(๗) คำแถลงขอรับเงิน + แบบ ๔ แจ้งความประสงค์ในการรับเงินด้วยวิธีการโอน", "originals/lbchnc/receive_money_request.pdf", L2 + "365225", F2 + "20230809a1783e135cf3ba8aec0ab850e4d72943153208.pdf", "2026-12-16", "ฉบับของศาลแรงงานภาค ๒ สองหน้า ยื่นคู่กัน", {}),
]
for fid, ct, tt, f, url, fu, dt, note, kw in E:
    also = kw.pop("also", None) if isinstance(kw, dict) else None
    e = {"id": fid, "court": ct, "title": tt, "status": "fill", "note": note + " · " + T, "original": {"url": url, "file_url": fu, "fetched": dt, "file": f, "sha256": sha(f)}, "map": fid + ".json", **kw}
    if also: e["original"]["also"] = also
    if fid == "lb8_witness_statement": e["court"], e["court_prefix"] = "ศาลแรงงาน", True      # ไฟล์เว้นชื่อศาล สคริปต์เติม · labor_pick จำกัดให้ใช้เฉพาะภาค ๘
    if not f.endswith(".pdf"):
        w = f.rsplit(".", 1)[0] + ".word2016.pdf"
        e["render"] = {"file": w, "sha256": sha(w), "made": f"แปลงจากไฟล์ .{f.rsplit('.', 1)[1]} ของศาลด้วย Microsoft Word 2016 (Save As PDF) 1 ม.ค. 2570 ไม่แก้เนื้อหา · ฟอนต์ฝังครบ (pdffonts ตรวจแล้ว)"}
    G["forms"] = [z for z in G["forms"] if z["id"] != fid] + [e]
open(rp, "w", encoding="utf-8").write(json.dumps(G, ensure_ascii=False, indent=1) + TAIL)
