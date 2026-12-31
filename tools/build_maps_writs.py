#!/usr/bin/env python3
"""แผนที่ช่องแบบหมายและคำเบิกความที่ทนายความทำไปพร้อมคำร้อง (31 ธ.ค. 2569 · ผู้ใช้แจ้งทางปฏิบัติของศาล)
(๑๒) (๑๓) (๑๔) หมายเรียกจำเลย · (๑๖) หมายเรียกพยานบุคคล · (๑๗) (๑๘) เรียกพยานเอกสาร · (๑๙) หมายนัด · (๑๙ ตรี) หมายนัดไต่สวนมูลฟ้อง · (๒๑) คำเบิกความพยาน
ใช้: build_maps_writs.py <โฟลเดอร์ผล detect: <ชื่อไฟล์ใน originals/coj>_<หน้า>.json> <forms>  (เขียนแผนที่ แล้วเพิ่มหรือแทนรายการใน registry.json)"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN
DET, OUT = sys.argv[1:3]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YR2 = " ปี (สองหลักท้าย หลัง ๒๕)"
CEN = {"day", "month", "moo", "postcode", "black_no", "red_no", "age", "court_name", "case_type", "plaintiff", "defendant", "claim_satang",
       "hearing_day", "hearing_month", "hearing_time", "deadline_day", "deadline_month", "cited_by", "lawyer", "lawyer_of", "birth_day", "birth_month", "birth_year"}
AL = {"house_no": "อยู่บ้านเลขที่", "moo": "หมู่ที่", "road": "ถนน", "soi": "ตรอก/ซอย", "subdistrict": "ตำบล/แขวง", "district": "อำเภอ/เขต",
      "province": "จังหวัด", "postcode": "รหัสไปรษณีย์", "phone": "โทรศัพท์"}
STD = list(AL)
DONE = []
COURT = "ผู้พิพากษา"


def form(fid, f, title):
    x = Form(DET, OUT, "ศาล", fid, f, f"originals/coj/{f}.pdf", title, 2, [595.3, 842.0], CEN)
    DONE.append((fid, f, title))
    return x


def head(x, ids):
    """เลขดำ ปีดำ เลขแดง ปีแดง ศาล วัน เดือน ปี ความ(None = ศาลพิมพ์ไว้) โจทก์ จำเลย"""
    i = list(ids)
    x.add("black_no", "คดีหมายเลขดำที่ (เลข)", [i[0]]).add("black_year", "คดีหมายเลขดำ" + YR2, [i[1]], align="left")
    x.add("red_no", "คดีหมายเลขแดงที่ (เลข)", [i[2]]).add("red_year", "คดีหมายเลขแดง" + YR2, [i[3]], align="left")
    x.add("court_name", "ศาล (สคริปต์เติมจากชื่อศาลใน spec)", [i[4]]).add("day", "วันที่ออกหมาย (เว้นไว้ได้)", [i[5]]).add("month", "เดือน", [i[6]])
    x.add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [i[7]], align="left")
    if i[8] is not None:
        x.add("case_type", "ความ (เช่น แพ่ง อาญา)", [i[8]])
    x.add("plaintiff", "โจทก์", [i[9]]).add("defendant", "จำเลย", [i[10]])


def addr(x, ids, p, keys=STD):
    for k, i in zip(keys, ids):
        x.add(k, "ผู้รับหมาย " + AL[k], [i], p)


def when(x, pre, lab, ids, p=1):
    x.add(pre + "_day", lab + " วันที่", [ids[0]], p).add(pre + "_month", lab + " เดือน", [ids[1]], p).add(pre + "_year", lab + " พ.ศ." + YR2, [ids[2]], p)
    if len(ids) > 3:
        x.add(pre + "_time", lab + " เวลา (นาฬิกา)", [ids[3]], p)


def receipt(x, m):
    """ใบรับหมายท้ายหน้า ๑: เติมซ้ำจากช่องบนของหมาย · วันที่รับและลายมือชื่อเว้นว่าง"""
    for k, (master, ids) in m.items():
        x.same("r_" + k, master, ids, 1, min_pt=11, or_blank=True)


def contact(x, a, b):
    x.add("contact_court", "ศาล (ช่องติดต่อท้ายหมาย)", [a]).add("contact_phone", "โทรศัพท์ของศาล", [b])


def end(x, *notes, receipt_=False):
    x.unfilled = [SIGN + " (ผู้พิพากษา" + (" · ผู้รับหมาย · ผู้ส่งหมาย" if receipt_ else "") + ")"]
    if receipt_:
        x.unfilled.append("ใบรับหมาย: วันที่รับหมายเว้นว่างให้ผู้รับเขียน ช่องอื่นเติมซ้ำจากช่องบนของหมาย")
    x.unfilled += list(notes)
    x.write()


TO2 = "หมายถึง (จำเลยผู้รับหมาย สองบรรทัด)"
# ---- (๑๒) (๑๓) (๑๔) หมายเรียกจำเลย
x = form("coj_summons_minor", "12_summons_minor", "(๑๒) หมายเรียกคดีมโนสาเร่หรือคดีไม่มีข้อยุ่งยาก")
head(x, (9, 10, 11, 12, 13, 14, 15, 16, None, 17, 18)); x.add("to", TO2, [19, 20])
x.add("charge_summary", "ข้อหาเป็นใจความว่า (สี่บรรทัด)", [21, 22, 23, 24]).add("claim_baht", "จำนวนทุนทรัพย์หรือราคาที่เรียกร้อง (บาท)", [25]).add("claim_satang", "สตางค์", [26])
when(x, "hearing", "นัด", (27, 28, 29, 30)); addr(x, range(0, 9), 2); x.add("mediation_phone", "โทรศัพท์หน่วยงานไกล่เกลี่ยประจำศาล", [10], 2); end(x)

x = form("coj_summons_civil", "13_summons_civil", "(๑๓) หมายเรียกคดีแพ่งสามัญ")
head(x, (7, 8, 9, 10, 11, 12, 13, 14, None, 15, 16)); x.add("to", TO2, [17, 18]); when(x, "hearing", "นัดชี้สองสถานหรือสืบพยานโจทก์", (19, 20, 21, 22))
addr(x, (27, 28, 29), 1); addr(x, range(0, 6), 2, STD[3:]); x.add("mediation_phone", "โทรศัพท์หน่วยงานไกล่เกลี่ยประจำศาล", [7], 2)
end(x, "รับหมายวันที่ ปิดหมายวันที่ และผู้ส่ง เป็นช่องของเจ้าหน้าที่ส่งหมาย เว้นว่าง")

x = form("coj_summons_criminal", "14_summons_criminal", "(๑๔) หมายเรียกคดีอาญา")
head(x, (9, 10, 11, 12, 13, 14, 15, 16, None, 17, 18)); x.add("to", TO2, [19, 20]).add("counts", "ศาลมีคำสั่งประทับฟ้องในกระทงความผิด (สี่บรรทัด)", [21, 22, 23, 24])
when(x, "hearing", "นัดให้การและสืบพยานโจทก์", (25, 26, 27, 28)); contact(x, 30, 31); addr(x, range(0, 9), 2)
end(x)

# ---- (๑๖) (๑๗) (๑๘) เรียกพยาน
CITE = lambda x, a, b, c: x.add("cited_by", "ด้วย (ฝ่ายที่อ้างพยาน เช่น โจทก์ จำเลยที่ ๑)", [a]).add("lawyer", "โดย (ชื่อทนายความ)", [b]).add("lawyer_of", "ทนายความ (ของฝ่ายใด เช่น โจทก์)", [c])
x = form("coj_witness_summons", "16_witness_summons", "(๑๖) หมายเรียกพยานบุคคล")
head(x, range(7, 18)); x.add("to", "หมายถึง (พยาน)", [18]); addr(x, range(19, 28), 1); CITE(x, 28, 29, 30); when(x, "hearing", "ศาลนัดนั่งพิจารณา", (31, 32, 33, 34))
contact(x, 36, 37)
receipt(x, {"to": ("to", [43]), "court": ("court_name", [44]), "plaintiff": ("plaintiff", [45]), "defendant": ("defendant", [46]), "hearing_day": ("hearing_day", [47]),
            "hearing_month": ("hearing_month", [48]), "hearing_year": ("hearing_year", [49]), "hearing_time": ("hearing_time", [50])})
x.add("facts", "หลังหมาย: ข้อเท็จจริงซึ่งพยานอาจถูกซักถาม (สิบเก้าบรรทัด เว้นได้)", list(range(2, 21)), 2)
end(x, receipt_=True)

for fid, f, title, h, to, ad, ct, it, sd, st, dl, cc, rc in (
        ("coj_doc_summons_criminal", "17_doc_summons_criminal", "(๑๗) หมายเรียกพยานเอกสารหรือพยานวัตถุ (คดีอาญา)", (12, 13, 15, 16, 17, 18, 19, 20, None, 21, 22), 23,
         range(24, 33), (33, 34, 35), [36], 37, 38, (39, 40, 41), (43, 44), (50, 51, [52, 53], 54, 55, 56, 57, 58)),
        ("coj_doc_order_civil", "18_doc_order_civil", "(๑๘) คำสั่งเรียกพยานเอกสารหรือพยานวัตถุ (คดีแพ่ง)", (4, 5, 11, 12, 14, 15, 16, 17, None, 18, 19), 20,
         range(21, 30), (30, 31, 32), [33, 34], 35, 36, (37, 38, 39), (41, 42), (48, 49, [50, 51], 52, 53, 54, 55, 56))):
    x = form(fid, f, title); head(x, h); x.add("to", "ถึง (ผู้ครอบครองเอกสารหรือวัตถุ)", [to]); addr(x, ad, 1); CITE(x, *ct)
    x.add("items", "อ้าง (เอกสารหรือวัตถุที่เรียก) ซึ่งมีอยู่ที่ท่านเป็นพยาน", it).add("send_text", "ให้ท่านจัดการส่ง (ชื่อเรียกย่อของสิ่งที่ให้ส่ง)", [sd])
    x.add("send_to", "ส่งไปยังศาล", [st]); when(x, "deadline", "ก่อน", dl); contact(x, *cc)
    receipt(x, {"to": ("to", [rc[0]]), "court": ("court_name", [rc[1]]), "send_text": ("send_text", rc[2]), "plaintiff": ("plaintiff", [rc[3]]), "defendant": ("defendant", [rc[4]]),
                "deadline_day": ("deadline_day", [rc[5]]), "deadline_month": ("deadline_month", [rc[6]]), "deadline_year": ("deadline_year", [rc[7]])})
    end(x, receipt_=True)

# ---- (๑๙) (๑๙ ตรี) หมายนัด
x = form("coj_notice", "19_notice", "(๑๙) หมายนัด")
head(x, range(7, 18)); x.add("to", "หมายถึง (สองบรรทัด)", [18, 19]).add("purpose", "ศาลได้นัด (เช่น สืบพยานโจทก์ ไต่สวนคำร้อง)", [20]); when(x, "hearing", "นัด", (21, 22, 23, 24)); contact(x, 26, 27)
receipt(x, {"to": ("to", [33]), "court": ("court_name", [34]), "purpose": ("purpose", [35]), "plaintiff": ("plaintiff", [36]), "defendant": ("defendant", [37]),
            "hearing_day": ("hearing_day", [38]), "hearing_month": ("hearing_month", [39]), "hearing_year": ("hearing_year", [40]), "hearing_time": ("hearing_time", [41])})
addr(x, (44, 45, 46), 1); addr(x, range(0, 6), 2, STD[3:]); end(x, receipt_=True)

x = form("coj_inquiry_notice", "19ter_inquiry_notice", "(๑๙ ตรี) หมายนัดไต่สวนมูลฟ้อง")
yb, yr = x.seg(1, 5)[2], x.seg(1, 10)[2]        # ช่องปีพิมพ์จุดไว้ห้าจุด เครื่องหาเส้นไม่พบ วัดจากภาพ
head(x, (5, [524.5, 543.0, yb], 10, [524.5, 543.0, yr], 11, 12, 13, 14, None, 15, 16)); x.add("to", "หมายถึง (จำเลย)", [17]); when(x, "hearing", "นัดไต่สวนมูลฟ้อง", (18, 19, 20, 21)); contact(x, 23, 24)
receipt(x, {"to": ("to", [30]), "court": ("court_name", [31]), "plaintiff": ("plaintiff", [32]), "defendant": ("defendant", [33]), "hearing_day": ("hearing_day", [34]),
            "hearing_month": ("hearing_month", [35]), "hearing_year": ("hearing_year", [36]), "hearing_time": ("hearing_time", [37])})
addr(x, range(0, 9), 2); end(x, receipt_=True)

# ---- (๒๑) คำเบิกความพยาน — หน้าสุดท้ายมีทั้งเนื้อความและช่องลงชื่อ เกินแล้วแทรกใบต่อ (๔๐ ก.) ไว้ก่อนหน้าสุดท้าย
x = form("coj_testimony", "21_testimony", "(๒๑) คำเบิกความพยาน")
head(x, range(12, 23)); x.add("witness_name", "๑. ข้าพเจ้าชื่อ", [23]).add("birth_day", "๒. เกิดวันที่", [24]).add("birth_month", "เกิดเดือน", [25])
x.add("birth_year", "เกิด พ.ศ. (สี่หลัก)", [[347.0, 415.0, x.seg(1, 26)[2]]]).add("age", "อายุ (ปี)", [27]).add("occupation", "๓. ตำแหน่งหรืออาชีพ", [28])
x.add("domicile", "๔. ภูมิลำเนา", [29]).add("relation", "๕. เกี่ยวพันกับคู่ความ", [30])
x.extra["body"] = {"lines": [[1] + x.seg(1, i) for i in range(31, 42)], "indent": 72.0, "sign_x": 300.0,
                   "cont": json.load(open(os.path.join(ROOT, "forms", "coj_request.json")))["body"]["cont"],
                   "pageno": {"x0": 270.0, "x1": 326.0, "y_base": 62.0, "y_cont": [74.0, 62.0]},
                   "tail_lines": [x.seg(2, i) for i in range(0, 17)], "tail_pages": 1, "min_pages": 1}
x.unfilled = [SIGN + " (พยาน โจทก์ จำเลย หน้าสุดท้าย)", "เนื้อความ: หน้า ๑ มี ๑๑ บรรทัด หน้าสุดท้ายมี ๑๗ บรรทัด ยาวกว่านั้นแทรกใบต่อ (๔๐ ก.) ของศาลไว้ก่อนหน้าสุดท้าย",
              "ถ้อยคำที่แบบพิมพ์ไว้: และขอให้คำเบิกความต่อไปว่า · สองบรรทัดท้ายหน้า ๑ อยู่ใต้คำว่า (พลิก) ตามไฟล์ของศาล"]
x.write()

# ---- ทะเบียน
rp = os.path.join(OUT, "registry.json"); raw = open(rp, encoding="utf-8").read(); R = json.loads(raw)
src = {f["file"]: f for f in json.load(open(os.path.join(OUT, "sources_coj.json"), encoding="utf-8"))["files"]}
tmpl = next(f for f in R["forms"] if f["id"] == "coj_witness_statement")
for fid, f, title in DONE:
    s = src[f"originals/coj/{f}.pdf"]
    e = dict(tmpl, id=fid, title=title, map=fid + ".json",
             note=("ไฟล์ที่ศาลจังหวัดพัทยาเผยแพร่" if "ptyc" in s["url"] else "ไฟล์ในชุดแบบพิมพ์ที่สำนักงานศาลยุติธรรมเผยแพร่")
             + " · แผนที่ช่อง 31 ธ.ค. 2569 (tools/build_maps_writs.py) · แบบทั่วไปของศาลยุติธรรม ศาลหรือคดีที่มีแบบของตัวเองต้องใช้แบบของศาลนั้น (ด่านศาลอยู่ใน court_form.py)",
             original={k: s[k] for k in ("url", "file_url", "fetched", "file", "sha256")})
    R["forms"] = [y for y in R["forms"] if y["id"] != fid]
    R["forms"].insert(next(i for i, y in enumerate(R["forms"]) if y["id"] == "coj_bail_request") + 1, e)
ind = 1 if raw.startswith('{\n "') else 2
for e in R["forms"]:                    # หัวหมาย (๑๔) ที่ศาลพิมพ์ขาด (ผู้ใช้แจ้ง 31 ธ.ค. 2569)
    if e["id"] == "coj_summons_criminal":
        w = "originals/coj/14_summons_criminal.header.pdf"
        e["render"] = {"file": w, "sha256": __import__("hashlib").sha256(open(os.path.join(ROOT, w), "rb").read()).hexdigest(), "adjusted": True,
                       "made": "จากไฟล์ PDF ของศาล ซึ่งพิมพ์หัวหมายขาดเหลือ ในพระปรมาภิไธยพร — นำบรรทัด ในพระปรมาภิไธยพระมหากษัตริย์ จาก (๑๓) หมายเรียกคดีแพ่งสามัญ ชุดแบบพิมพ์เดียวกันของศาลมาวางแทน (tools/fix_14_header.py · ผู้ใช้แจ้งว่าผิด 31 ธ.ค. 2569) ส่วนอื่นเหมือนต้นฉบับทุกจุด · แบบเปล่าจาก --original ยังเป็นไฟล์ต้นฉบับที่หัวขาด"}
open(rp, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False, indent=ind) + ("\n" if raw.endswith("\n") else ""))
