#!/usr/bin/env python3
"""แผนที่ช่องคำร้องขอใช้วิธีพิจารณาคดีทางอิเล็กทรอนิกส์ของศาลแรงงานภาค ๓ ๕ ๗ (1 ม.ค. 2570) — คนละแบบทั้งสามภาค ใช้เฉพาะศาลของตน
ใช้: build_maps_ehearing.py <โฟลเดอร์ผล detect: r3_1.json r3_2.json r5_1.json …> <forms>"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN, CHECK_NOTE
DET, OUT = sys.argv[1:3]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEN = {"black_no", "black_year", "red_no", "red_year", "day", "month", "year", "age", "moo", "birth_day", "birth_month", "birth_year", "postcode", "hearing_time",
       "place_no", "place_moo", "plaintiff", "defendant", "nationality", "race"}
L = {"black_no": "คดีหมายเลขดำที่", "black_year": "คดีดำ ปี (สองหลักท้าย หลัง ๒๕)", "red_no": "คดีหมายเลขแดงที่", "red_year": "คดีแดง ปี (สองหลักท้าย หลัง ๒๕)", "day": "วันที่", "month": "เดือน",
     "year": "พุทธศักราช", "plaintiff": "โจทก์", "defendant": "จำเลย", "petitioner": "ข้าพเจ้า (ผู้ยื่นคำร้อง)", "race": "เชื้อชาติ", "nationality": "สัญชาติ", "occupation": "อาชีพ",
     "birth_day": "เกิดวันที่", "birth_month": "เดือนเกิด", "birth_year": "ปีเกิด พ.ศ. (สี่หลัก)", "birth_date": "เกิดวันที่ (วัน เดือน ปี เต็ม)", "age": "อายุ (ปี)", "house_no": "อยู่บ้านเลขที่", "moo": "หมู่ที่",
     "road": "ถนน", "soi": "ตรอก/ซอย", "near": "ใกล้เคียง", "subdistrict": "ตำบล/แขวง", "district": "อำเภอ/เขต", "province": "จังหวัด", "postcode": "รหัสไปรษณีย์", "phone": "โทรศัพท์",
     "fax": "โทรสาร", "email": "ไปรษณีย์อิเล็กทรอนิกส์ (หัวคำร้อง)", "hearing_date": "ข้อ ๑ ศาลนัดในวันที่ (วัน เดือน ปี)", "hearing_time": "ข้อ ๑ เวลา (นาฬิกา)"}


def put(x, pairs, p=1, **kw):
    for k, s in pairs: x.add(k, L[k], [s], p, **({"min_pt": 11} | kw))


strike = lambda x, name, label, rect, p=1: x.F.__setitem__(name, dict(label=label, p=p, kind="strike", rect=rect))
idb = lambda x, bs: x.F.__setitem__("id", dict(label="เลขประจำตัวประชาชน ๑๓ หลัก", p=1, kind="boxes", boxes=[[round(v, 1) for v in b] for b in bs]))
run = lambda x0, w, n, y, h: [[x0 + w * i, y, w, h] for i in range(n)]
ASK = CHECK_NOTE + " · โปรแกรม อุปกรณ์ เครือข่ายอินเทอร์เน็ต สถานที่ และช่องทางติดต่อ ต้องถามผู้ใช้ ห้ามเดา"

# ภาค ๓
x = Form(DET, OUT, "ศาลแรงงานภาค ๓", "lb3_ehearing", "r3", "originals/labor-regions/r3_ehearing.pdf", "(๗) คำร้องขอใช้วิธีพิจารณาคดีทางอิเล็กทรอนิกส์", 2, [595.3, 842.0], CEN)
yb = x.seg(1, 24)[2]
put(x, [("black_no", 7), ("black_year", 8), ("red_no", 10), ("red_year", 11), ("day", 13), ("month", 14)])
x.add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [15]).add("case_type", "ความ (แพ่ง)", [16], align="center")
put(x, [("plaintiff", 17), ("defendant", 18), ("petitioner", 19)])
x.idboxes("id", "เลขประจำตัวประชาชน ๑๓ หลัก", range(1, 14))
put(x, [("race", 20), ("nationality", 21), ("occupation", 22), ("birth_day", 23), ("birth_month", [445.0, 494.5, yb]), ("birth_year", [513.5, 545.0, yb]), ("age", 25), ("house_no", 26), ("moo", 27), ("road", 28),
        ("soi", 29), ("subdistrict", 30), ("district", 31), ("province", 32), ("postcode", 33), ("phone", 34), ("fax", 35), ("email", 36)])
x.add("hearing", "ข้อ ๑ คดีนี้ศาลนัด (นัดทำอะไร เช่น ไกล่เกลี่ยและสืบพยานโจทก์)", [37], min_pt=11); put(x, [("hearing_date", 38), ("hearing_time", 39)])
x.add("reason", "เนื่องจาก (เหตุที่ขอพิจารณาทางอิเล็กทรอนิกส์ สามบรรทัด)", [40, 41, 42], min_pt=14)
for k, w, b in (("program_meet", "Google Meet", 14), ("program_webex", "Cisco Webex", 15), ("program_line", "Line", 16), ("program_zoom", "Zoom", 17), ("program_other", "อื่น ๆ", 18)): x.check(k, "โปรแกรม " + w, b)
x.add("program_other_name", "โปรแกรม อื่น ๆ (ระบุ ช่องแคบ)", [43], min_pt=11)
x.add("contact_email", "ข้อ ๒ E-mail", [[127.0, 536.0, x.seg(2, 0)[2]]], 2, min_pt=11).add("line_id", "ข้อ ๒ Line ID", [[131.0, 536.0, x.seg(2, 1)[2]]], 2, min_pt=11, raw=True).add("contact_phone", "ข้อ ๒ เบอร์โทรศัพท์", [[157.5, 536.0, x.seg(2, 2)[2]]], 2)
x.check("place_home", "สถานที่: ภูมิลำเนา / ที่อยู่ ดังปรากฏข้างต้น", 0, 2).check("place_office", "สถานที่: สำนักงาน อาคาร / บ้านเลขที่", 1, 2)
for k, w, s in (("place_no", "เลขที่", 3), ("place_moo", "หมู่ที่", 4), ("place_road", "ถนน", 5), ("place_subdistrict", "ตำบล/แขวง", 6), ("place_district", "อำเภอ/เขต", 7), ("place_province", "จังหวัด", 8)):
    x.add(k, "สำนักงาน " + w, [s], 2, min_pt=11)
x.add("drafter", "คำร้องฉบับนี้ข้าพเจ้า … เป็นผู้เรียง/พิมพ์", [10], 2, align="center")
x.unfilled = [SIGN + " (ผู้ร้อง/ผู้แถลง/ผู้ขอ หน้า ๑ · ผู้ร้องและผู้เรียง/พิมพ์ หน้า ๒)", ASK, "ชื่อแบบปรับจากไฟล์ของศาลเป็นสองบรรทัด ไม่ใส่วงเล็บ ต้องบอกผู้ใช้", "ศาลแรงงานภาค ๓ แจ้งในเว็บว่าใช้ Google Meet และให้ระบุเครือข่ายโทรศัพท์เคลื่อนที่กับอินเทอร์เน็ตที่ใช้ด้วย แต่แบบไม่มีช่องนี้ ให้เขียนรวมในช่อง reason",
              "คำว่า ผู้ร้อง / ผู้แถลง / ผู้ขอ และ คำร้อง / คำแถลง / คำขอ ผู้ใช้ขีดฆ่าคำที่ไม่ใช้เอง"]
x.write()

# ภาค ๕ และ ๗ ถ้อยคำข้อ ๒ ข้อ ๓ ใกล้เคียงกัน แต่ตำแหน่ง ช่อง และถ้อยคำข้อ ๑ ต่างกัน
P2 = {"device": "ข้อ ๒ ใช้ … เป็นอุปกรณ์สื่อสาร (เช่น เครื่องคอมพิวเตอร์โน้ตบุ๊ก)", "internet": "ข้อ ๒ ใช้ระบบอินเทอร์เน็ตของ (เช่น AIS TRUE)", "place": "ข้อ ๒ ใช้สถานที่ (เช่น ภายในบ้านของคู่ความ)", "place_no": "สถานที่ เลขที่",
      "place_subdistrict": "สถานที่ ตำบล", "place_district": "สถานที่ อำเภอ", "place_province": "สถานที่ จังหวัด", "contact_phone": "ข้อ ๓ โทรศัพท์ หมายเลข", "line_id": "ข้อ ๓ Line ID", "contact_email": "ข้อ ๓ E-mail"}
FIXED1 = "ข้อ ๑ ศาลพิมพ์ไว้ว่า ศาลนัดไกล่เกลี่ย พิจารณาและสืบพยานโจทก์ — ถ้านัดนั้นเป็นนัดอื่น แบบนี้ไม่ตรง ต้องบอกผู้ใช้ก่อน"


def page2(x, segs, checks):
    for k, s in segs.items(): x.add(k, P2[k], [s], 2, min_pt=11, **({"raw": True} if k == "line_id" else {}))
    for k, (w, b) in checks.items(): x.check(k, w, b, 2)


x = Form(DET, OUT, "ศาลแรงงานภาค ๕", "lb5_ehearing", "r5", "originals/labor-regions/r5_ehearing.word2016.pdf", "(๗) คำร้องขอใช้วิธีพิจารณาคดีทางอิเล็กทรอนิกส์", 8, [595.4, 842.0], CEN)
x.extra = {"output_pages": 2}
yk, yr = x.seg(1, 7)[2], x.seg(1, 8)[2]
put(x, [("black_no", [436.5, 483.0, yk]), ("black_year", [508.0, 526.0, yk]), ("red_no", [442.5, 481.5, yr]), ("red_year", [506.5, 526.0, yr]), ("day", 9), ("month", 10)])
x.add("year", "พุทธศักราช (สี่หลัก)", [11])
put(x, [("plaintiff", 12), ("defendant", 13), ("petitioner", 14)])
idb(x, [[189.9, 376.4, 18.0, 19.6]] + run(226.1, 18.05, 4, 376.4, 19.6) + run(316.1, 18.05, 5, 376.4, 19.6) + run(424.1, 18.1, 2, 376.4, 19.6) + [[477.8, 376.4, 18.0, 19.6]])
put(x, [("race", 21), ("nationality", 22), ("occupation", 23), ("birth_date", 24), ("age", 25), ("house_no", 26), ("moo", 27), ("road", 28), ("soi", 29), ("subdistrict", 30), ("district", 31), ("province", 32),
        ("postcode", 33), ("phone", 34), ("fax", 35), ("email", 36), ("hearing_date", [434.5, 543.0, x.seg(1, 37)[2]]), ("hearing_time", [93.5, 145.5, x.seg(1, 38)[2]])])
y = lambda i: round(x.seg(2, i)[2] - 5.0, 1)      # ศาลพิมพ์ข้อความหน้า ๒ ลอยเหนือเส้นราว ๕ pt ให้ข้อความที่กรอกอยู่แนวเดียวกับตัวพิมพ์
page2(x, {"device": [178.0, 382.5, y(3)], "internet": [271.0, 371.0, y(5)], "place": [206.5, 410.0, y(6)], "place_no": [102.5, 140.5, y(7)], "place_subdistrict": [168.5, 246.5, y(7)], "place_district": [279.0, 364.0, y(7)],
          "place_province": [398.0, 541.0, y(7)], "contact_phone": [80.5, 187.5, y(10)], "line_id": [226.0, 344.0, y(10)], "contact_email": [378.5, 541.5, y(10)]},
      {"program_webex": ("โปรแกรม Cisco Webex", 0), "program_meet": ("โปรแกรม Google Meet", 1), "link_email": ("ให้ศาลส่งลิงก์ทาง E-mail", 2), "link_line": ("ให้ศาลส่งลิงก์ทาง Line", 3)})
x.add("signer_role", "ฐานะท้ายช่องลงชื่อ ต่อจากคำว่า โจทก์ ที่ศาลพิมพ์ไว้ (ใส่ จำเลย คู่กับ strike_sign_plaintiff เมื่อจำเลยเป็นผู้ยื่น)", [[446.0, 541.0, y(14)]], 2)
x.add("drafter", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เรียง", [[254.0, 416.0, y(15)]], 2, align="center")
strike(x, "strike_p2_plaintiff", "ขีดฆ่า โจทก์ ในข้อ ๒ (ใช้เมื่อจำเลยเป็นผู้ยื่น)", [187.5, 216.5, 111.0], 2)
strike(x, "strike_p2_defendant", "ขีดฆ่า จำเลย ในข้อ ๒ (ใช้เมื่อโจทก์เป็นผู้ยื่น)", [222.0, 252.0, 111.0], 2)
strike(x, "strike_p3_plaintiff", "ขีดฆ่า โจทก์ ในข้อ ๓ (ใช้เมื่อจำเลยเป็นผู้ยื่น)", [270.0, 296.5, 370.5], 2)
strike(x, "strike_p3_defendant", "ขีดฆ่า จำเลย ในข้อ ๓ (ใช้เมื่อโจทก์เป็นผู้ยื่น)", [300.5, 327.5, 370.5], 2)
strike(x, "strike_sign_plaintiff", "ขีดฆ่า โจทก์ ท้ายช่องลงชื่อ (ใช้เมื่อจำเลยเป็นผู้ยื่น)", [417.5, 442.0, 515.0], 2)
x.unfilled = [SIGN + " (ผู้ร้อง/ผู้แถลง/ผู้ขอ หน้า ๑ · ผู้ยื่นและผู้เรียง หน้า ๒)", ASK, FIXED1, "ศาลพิมพ์คำว่า โจทก์ ไว้ท้ายช่องลงชื่อ จำเลยเป็นผู้ยื่นต้องใช้ strike_sign_plaintiff กับ signer_role",
              "ไฟล์ของศาลมีใบต่อเปล่าอีกหกหน้า ผลลัพธ์เก็บสองหน้าที่มีเนื้อความ"]
x.write()

y = lambda i: x.seg(2, i)[2]
x = Form(DET, OUT, "ศาลแรงงานภาค ๗", "lb7_ehearing", "r7", "originals/labor-regions/r7_ehearing.pdf", "(๗) คำร้องขอใช้วิธีพิจารณาคดีทางอิเล็กทรอนิกส์", 2, [595.4, 842.0], CEN)
x.add("black_no", "คดีหมายเลขดำที่ (เลขหลังอักษร ร ซึ่งศาลพิมพ์ไว้แล้ว)", [[427.0, 479.0, x.seg(1, 8)[2]]])
put(x, [("black_year", 9), ("red_no", 10), ("red_year", 11), ("day", 12), ("month", 13)])
x.add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [14])
put(x, [("plaintiff", 16), ("defendant", 17), ("petitioner", [213.5, 482.5, x.seg(1, 18)[2]])])
idb(x, [[205.3, 408.2, 12.3, 17.0]] + run(230.8, 11.9, 4, 408.2, 17.0) + run(290.9, 11.9, 5, 408.2, 17.0) + run(362.7, 11.9, 2, 408.2, 17.0) + [[399.3, 408.2, 12.1, 17.0]])
put(x, [("race", 23), ("nationality", 24), ("occupation", 25), ("birth_day", 26), ("birth_month", 27), ("birth_year", 28), ("age", 29), ("house_no", 30), ("moo", 31), ("road", 32), ("soi", 33), ("near", 34), ("subdistrict", 35),
        ("district", 36), ("province", 37), ("postcode", 38), ("phone", 39), ("fax", 40), ("email", 41), ("hearing_date", [406.0, 527.5, x.seg(1, 42)[2]]), ("hearing_time", [92.0, 158.5, x.seg(1, 43)[2]])])
page2(x, {"device": [161.0, 405.5, y(4)], "internet": [252.5, 378.0, y(6)], "place": [192.0, 376.5, y(7)], "place_no": [95.5, 147.5, y(8)], "place_subdistrict": [175.5, 255.0, y(8)], "place_district": [285.5, 379.0, y(8)],
          "place_province": [411.5, 502.0, y(8)], "contact_phone": [420.5, 530.0, y(10)], "line_id": [106.5, 214.5, y(11)], "contact_email": [246.0, 482.5, y(11)]},
      {"program_meet": ("โปรแกรม Google Meet", [229.6, 93.2, 16.4, 14.2]), "program_webex": ("โปรแกรม Cisco Webex", [366.0, 93.2, 16.4, 14.2]), "link_email": ("ให้ศาลส่งลิงก์ทาง E-mail", [311.4, 334.6, 16.4, 14.4]),
       "link_line": ("ให้ศาลส่งลิงก์ทาง Line", [387.6, 335.4, 16.4, 14.4])})
x.add("drafter", "คำร้องฉบับนี้ ข้าพเจ้า … เป็นผู้เรียง/พิมพ์", [[201.0, 453.0, y(17)]], 2, align="center")
strike(x, "strike_p1_plaintiff", "ขีดฆ่า โจทก์ ท้ายช่อง ข้าพเจ้า (ใช้เมื่อจำเลยเป็นผู้ยื่น)", [485.0, 508.5, 384.0])
strike(x, "strike_p1_defendant", "ขีดฆ่า จำเลย ท้ายช่อง ข้าพเจ้า (ใช้เมื่อโจทก์เป็นผู้ยื่น)", [513.0, 538.5, 384.0])
strike(x, "strike_p2_plaintiff", "ขีดฆ่า โจทก์ ในข้อ ๒ (ใช้เมื่อจำเลยเป็นผู้ยื่น)", [171.5, 195.0, 75.0], 2)
strike(x, "strike_p2_defendant", "ขีดฆ่า จำเลย ในข้อ ๒ (ใช้เมื่อโจทก์เป็นผู้ยื่น)", [202.5, 228.5, 75.0], 2)
strike(x, "strike_p3_plaintiff", "ขีดฆ่า โจทก์ ในข้อ ๓ (ใช้เมื่อจำเลยเป็นผู้ยื่น)", [246.5, 271.5, 292.0], 2)
strike(x, "strike_p3_defendant", "ขีดฆ่า จำเลย ในข้อ ๓ (ใช้เมื่อโจทก์เป็นผู้ยื่น)", [282.0, 308.5, 292.0], 2)
x.unfilled = [SIGN + " (ผู้ร้อง/ผู้แถลง/ผู้ขอ หน้า ๑ · ผู้ร้องและผู้เรียง/พิมพ์ หน้า ๒)", ASK, FIXED1, "ศาลพิมพ์อักษร ร หน้าเลขคดีดำ และคำว่า แพ่ง ไว้แล้ว"]
x.write()

rp = os.path.join(OUT, "registry.json"); raw = open(rp, encoding="utf-8").read(); TAIL = "\n" if raw.endswith("\n") else ""; R = json.loads(raw)
sha = lambda p: hashlib.sha256(open(os.path.join(ROOT, p), "rb").read()).hexdigest()
D = "originals/labor-regions/"
for fid, ct, tt, f, url, fu, dt in (
        ("lb3_ehearing", "ศาลแรงงานภาค ๓", "(๗) คำร้องขอใช้วิธีพิจารณาคดีทางอิเล็กทรอนิกส์", "r3_ehearing.pdf", "https://lbnksc.coj.go.th/th/content/category/detail/id/8974/iid/156803",
         "https://lbnksc.coj.go.th/th/file/get/file/20221107d41d8cd98f00b204e9800998ecf8427e135710.pdf", "ไฟล์ของศาลลงวันที่ 7 พ.ย. 2565"),
        ("lb5_ehearing", "ศาลแรงงานภาค ๕", "(๗) คำร้องขอใช้วิธีพิจารณาคดีทางอิเล็กทรอนิกส์", "r5_ehearing.doc", "https://lbcmic.coj.go.th/th/content/category/detail/id/6232/iid/437082",
         "https://lbcmic.coj.go.th/th/file/get/file/20240813d41d8cd98f00b204e9800998ecf8427e145733.doc", "ศาลลงรายการ 13 ส.ค. 2567"),
        ("lb7_ehearing", "ศาลแรงงานภาค ๗", "(๗) คำร้องขอใช้วิธีพิจารณาคดีทางอิเล็กทรอนิกส์", "r7_ehearing.pdf", "https://lbkcbc.coj.go.th/th/content/category/detail/id/35/iid/250836",
         "https://lbkcbc.coj.go.th/th/file/get/file/20230809d41d8cd98f00b204e9800998ecf8427e090409.pdf", "ศาลลงรายการ 30 มิ.ย. 2564 ไฟล์ลงวันที่ 9 ส.ค. 2566")):
    e = {"id": fid, "court": ct, "title": tt, "status": "fill", "note": f"ฉบับของ{ct} ({dt}) · แผนที่ช่อง 1 ม.ค. 2570 (tools/build_maps_ehearing.py) · คนละแบบกับของภาคอื่นและของศาลแรงงานกลาง ใช้เฉพาะศาลนี้",
         "original": {"url": url, "file_url": fu, "fetched": "2027-01-01", "file": D + f, "sha256": sha(D + f)}, "map": fid + ".json"}
    if f.endswith(".doc"):
        w = D + f[:-4] + ".word2016.pdf"
        e["render"] = {"file": w, "sha256": sha(w), "made": "แปลงจากไฟล์ .doc ของศาลด้วย Microsoft Word 2016 (Save As PDF) 1 ม.ค. 2570 ไม่แก้เนื้อหา · ฟอนต์ฝังครบ (pdffonts ตรวจแล้ว) · ๘ หน้า ใช้สองหน้าแรก"}
    if fid == "lb3_ehearing":
        w = D + "r3_ehearing.title.pdf"
        e["render"] = {"file": w, "sha256": sha(w), "adjusted": True, "made": "จากไฟล์ PDF ของศาล ชื่อแบบซึ่งศาลพิมพ์ว่า คำร้อง (ขอใช้วิธีพิจารณาคดีทางอิเล็กทรอนิกส์) ตัวเล็กในวงเล็บ ปรับเป็นสองบรรทัด ไม่ใส่วงเล็บ (tools/fix_r3_ehearing_title.py · ผู้ใช้สั่ง 1 ม.ค. 2570) ใช้ตัวอักษรเดิมของไฟล์ศาล ส่วนอื่นเหมือนต้นฉบับทุกจุด"}
    R["forms"] = [z for z in R["forms"] if z["id"] != fid] + [e]
open(rp, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False, indent=1) + TAIL)
