#!/usr/bin/env python3
"""แผนที่ช่องหมายวิธีการชั่วคราวก่อนพิพากษา (1 ม.ค. 2570)
(๒๔) หมายยึดทรัพย์ชั่วคราว · (๒๕) หมายอายัดทรัพย์ชั่วคราว (ถึงลูกหนี้ของจำเลย) · (๒๖) (ถึงจำเลย) · (๒๗) (ถึงเจ้าพนักงานบังคับคดี)
ก่อนรัน: fix_26_address.py แล้ว detect_fields.py ทีละหน้าเป็น <ชื่อไฟล์ใน originals/coj>_<หน้า>.json — (๒๖) ใช้ฉบับปรับหน้า 26_garnish_defendant.layout.pdf บันทึกผลชื่อ 26_garnish_defendant_1.json
ใช้: build_maps_writs_c.py <โฟลเดอร์ผล detect> <forms>  (เขียนแผนที่ แล้วเพิ่มหรือแทนรายการใน registry.json)
ชื่อช่องของข้อมูลเดียวกันใช้ชื่อเดียวกันทั้งสี่แบบ"""
import hashlib, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN
DET, OUT = sys.argv[1:3]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YR2 = " พ.ศ. (สองหลักท้าย หลัง ๒๕)"
CEN = {"day", "month", "moo", "postcode", "black_no", "red_no", "court_name", "plaintiff", "defendant", "claim_satang", "debt_satang", "case_ref",
       "order_day", "order_month", "contract_day", "contract_month", "within_days", "applicant", "defendant_name", "deliver_to", "forbid_to"}
AL = {"house_no": "อยู่บ้านเลขที่", "moo": "หมู่ที่", "road": "ถนน", "soi": "ตรอก/ซอย", "subdistrict": "ตำบล/แขวง", "district": "อำเภอ/เขต",
      "province": "จังหวัด", "postcode": "รหัสไปรษณีย์", "phone": "โทรศัพท์"}
DONE = []
LAYOUT = "originals/coj/26_garnish_defendant.layout.pdf"


def form(fid, f, title, pages, pdf=None):
    x = Form(DET, OUT, "ศาล", fid, f, pdf or f"originals/coj/{f}.pdf", title, pages, [595.3, 842.0], CEN)
    DONE.append((fid, f, title)); return x


def head(x, a):
    """เส้นหัวแบบเรียงเลขติดกัน เริ่มที่ a: เลขดำ ปี เลขแดง ปี ศาล วัน เดือน ปี โจทก์ จำเลย (ความแพ่ง ศาลพิมพ์ไว้)"""
    x.add("black_no", "คดีหมายเลขดำที่ (เลข)", [a]).add("black_year", "คดีหมายเลขดำ ปี (สองหลักท้าย หลัง ๒๕)", [a + 1], align="left")
    x.add("red_no", "คดีหมายเลขแดงที่ (เลข)", [a + 2]).add("red_year", "คดีหมายเลขแดง ปี (สองหลักท้าย หลัง ๒๕)", [a + 3], align="left")
    x.add("court_name", "ศาล (สคริปต์เติมจากชื่อศาลใน spec)", [a + 4]).add("day", "วันที่ออกหมาย (เว้นไว้ได้)", [a + 5]).add("month", "เดือน", [a + 6])
    x.add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [a + 7], align="left").add("plaintiff", "โจทก์", [a + 8]).add("defendant", "จำเลย", [a + 9])


def claim(x, i):
    """สิทธิเรียกร้อง: ของ…จำเลย · อันมีต่อ…(สองท่อน) · บาท · สตางค์ · ส่งมอบ · แก่…จำเลย · สัญญา · วัน เดือน ปี — เส้นเรียงเลขติดกัน เริ่มที่ i"""
    x.add("defendant_name", "อายัดสิทธิเรียกร้องของ (จำเลย)", [i]).add("third_party", "อันมีต่อ (ลูกหนี้ของจำเลย สองท่อน)", [i + 1, i + 2], whole_words=True)
    x.add("debt_baht", "ซึ่งจะต้องชำระเงินจำนวน (บาท)", [i + 3]).add("debt_satang", "สตางค์", [i + 4])
    x.add("deliver", "หรือส่งมอบ (ทรัพย์สิน)", [i + 5]).add("deliver_to", "แก่ (จำเลย)", [i + 6]).add("contract_name", "ตามสัญญา (ชื่อสัญญา)", [i + 7])
    x.add("contract_day", "สัญญาลงวันที่", [i + 8]).add("contract_month", "สัญญาลงเดือน", [i + 9]).add("contract_year", "สัญญาลง" + YR2, [i + 10])


def addr(x, a, p, who):
    for n, (k, v) in enumerate(AL.items()):
        x.add(k, f"{who} {v}", [a + n], p)


def end(x, *notes):
    x.unfilled = [SIGN + " (ผู้พิพากษา)", *notes]; x.write()


x = form("coj_attach_writ", "24_attach_writ", "(๒๔) หมายยึดทรัพย์ชั่วคราว", 1)
head(x, 7); x.add("to", "หมายถึง (ผู้รับหมาย)", [17]).add("case_ref", "ด้วยคดี", [18]).add("claim_baht", "ทุนทรัพย์ (บาท)", [19]).add("claim_satang", "สตางค์", [20])
x.add("order_day", "ศาลมีคำสั่งลงวันที่", [21]).add("order_month", "ศาลมีคำสั่งลงเดือน", [22]).add("order_year", "ศาลมีคำสั่งลง" + YR2, [23], align="left")
x.add("defendant_name", "ให้ยึดทรัพย์ของ (จำเลย)", [24]).add("guide", "ในการนี้ (ผู้นำไปยึด สองท่อน)", [25, 26]); end(x)

x = form("coj_garnish_debtor", "25_garnish_debtor", "(๒๕) หมายอายัดทรัพย์ชั่วคราว (ถึงลูกหนี้ของจำเลย)", 2)
head(x, 7); x.add("to", "หมายถึง (ลูกหนี้ของจำเลยผู้รับหมาย)", [17]).add("applicant", "ด้วย (โจทก์ผู้ยื่นคำร้อง)", [18]); claim(x, 19)
x.add("forbid_to", "ห้ามชำระหรือส่งมอบให้แก่ (จำเลย)", [30]).add("payee", "ให้ชำระหรือส่งมอบให้แก่ (ตามคำสั่งศาล)", [31])
x.add("within_days", "ภายใน (วัน ตามคำสั่งศาล)", [32]); addr(x, 0, 2, "ลูกหนี้ของจำเลย"); end(x)

x = form("coj_garnish_defendant", "26_garnish_defendant", "(๒๖) หมายอายัดชั่วคราว (ถึงจำเลย)", 1, LAYOUT)
head(x, 7); x.add("to", "หมายถึง (จำเลยผู้รับหมาย สองบรรทัด)", [17, 18], whole_words=True).add("applicant", "ด้วย (โจทก์ผู้ยื่นคำร้อง)", [19]); claim(x, 20); addr(x, 32, 1, "จำเลย"); end(x)

x = form("coj_garnish_officer", "27_garnish_officer", "(๒๗) หมายอายัดชั่วคราว (ถึงเจ้าพนักงานบังคับคดี)", 1)
head(x, 9); x.add("to", "หมายถึง (ผู้รับหมาย)", [19]).add("subject", "โจทก์ได้ยื่นฟ้องจำเลยเรื่อง", [20])
x.add("claim_baht", "เรียกร้องทุนทรัพย์จำนวน (บาท)", [21]).add("claim_satang", "สตางค์", [22]); claim(x, 23); end(x)

# ---- ทะเบียน
rp = os.path.join(OUT, "registry.json"); raw = open(rp, encoding="utf-8").read(); R = json.loads(raw)
src = {f["file"]: f for f in json.load(open(os.path.join(OUT, "sources_coj.json"), encoding="utf-8"))["files"]}
tmpl = {k: v for k, v in next(f for f in R["forms"] if f["id"] == "coj_witness_statement").items() if k != "render"}
IDS = [d[0] for d in DONE]
R["forms"] = [y for y in R["forms"] if y["id"] not in IDS]
at = next(i for i, y in enumerate(R["forms"]) if y["id"] == "coj_testimony") + 1
for fid, f, title in reversed(DONE):
    s = src[f"originals/coj/{f}.pdf"]
    e = dict(tmpl, id=fid, title=title, map=fid + ".json",
             note=("ไฟล์ที่ศาลจังหวัดพัทยาเผยแพร่" if "ptyc" in s["url"] else "ไฟล์ในชุดแบบพิมพ์ที่สำนักงานศาลยุติธรรมเผยแพร่")
             + " · แผนที่ช่อง 1 ม.ค. 2570 (tools/build_maps_writs_c.py) · ใช้เมื่อศาลมีคำสั่งตามคำขอ ป.วิ.พ. มาตรา ๒๕๔ (๑) แล้ว · แบบทั่วไปของศาลยุติธรรม ศาลหรือคดีที่มีแบบของตัวเองต้องใช้แบบของศาลนั้น (ด่านศาลอยู่ใน court_form.py)",
             original={k: s[k] for k in ("url", "file_url", "fetched", "file", "sha256")})
    if fid == "coj_garnish_defendant":
        e["render"] = {"file": LAYOUT, "sha256": hashlib.sha256(open(os.path.join(ROOT, LAYOUT), "rb").read()).hexdigest(), "adjusted": True,
                       "made": "จากไฟล์ PDF ของศาล ซึ่งวางที่อยู่จำเลยค่อมสองหน้า และเส้นของช่องรหัสไปรษณีย์ตกบรรทัด — ย้ายที่อยู่มาไว้ท้ายหน้าหมายครบทั้งชุด และต่อเส้นรหัสไปรษณีย์ในบรรทัดเดิม "
                               "แบบจึงเหลือหน้าเดียวเพราะหน้า ๒ ไม่มีข้อความเหลือ (tools/fix_26_address.py · 1 ม.ค. 2570) ใช้คำสั่งวาดเดิมของไฟล์ศาล ไม่แก้ถ้อยคำและไม่เปลี่ยนตราครุฑ · "
                               "ใช้เป็นฐานกรอกเท่านั้น แบบเปล่าใช้ไฟล์ต้นฉบับ"}
    R["forms"].insert(at, e)
ind = 1 if raw.startswith('{\n "') else 2
open(rp, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False, indent=ind) + ("\n" if raw.endswith("\n") else ""))
