#!/usr/bin/env python3
"""(๑๕) บัญชีพยาน: ย้ายหัวตารางของหน้า ๒ ที่ตกอยู่ท้ายหน้า ๑ ในไฟล์ของศาล ไปไว้บนตารางหน้า ๒ (ผู้ใช้สั่ง 28 ธ.ค. 2569)
ย้ายคำสั่งวาดเดิมของไฟล์ศาลทั้งก้อน (ตัวอักษรและเส้น) ไม่วาดใหม่ ไม่ปิดทับ ไม่แตะตราครุฑหรือถ้อยคำอื่น · ไฟล์ต้นฉบับของศาลเก็บไว้ไม่แก้
ใช้: fix_15_header.py  → originals/coj/15_witness_list.header_p2.pdf"""
import os, hashlib
import pikepdf
from pikepdf import Name, Dictionary, Operator
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC, OUT = (os.path.join(ROOT, "originals/coj/" + n) for n in ("15_witness_list.pdf", "15_witness_list.header_p2.pdf"))
SHA = "c1ead36da9278c64d1bffad1dc7bdc156fa66290f525021e7be23e2aa2043dab"
assert hashlib.sha256(open(SRC, "rb").read()).hexdigest() == SHA, "ไฟล์ต้นฉบับไม่ตรงทะเบียน"
DY = 783.84 - 29.16                       # เส้นล่างของหัวตาราง → เส้นบนของตารางหน้า ๒
pdf = pikepdf.open(SRC)
p1, p2 = pdf.pages[0], pdf.pages[1]
ops = list(pikepdf.parse_content_stream(p1))
mcid = lambda i: int(ops[i][0][1].get("/MCID", -1)) if str(ops[i][1]) == "BDC" and isinstance(ops[i][0][1], Dictionary) else None
a = next(i for i in range(len(ops)) if mcid(i) == 69)          # คำว่า อันดับ ของหัวตาราง
b = next(i for i in range(len(ops)) if mcid(i) == 74)          # เส้นคั่นเหนือ หมายเหตุ (ถัดจากหัวตาราง)
names = [str(o) for _, o in ops]
rects = [[float(x) for x in ops[i][0]] for i in range(a, b) if names[i] == "re" and names[i + 1] == "f"]
assert rects and all(29 <= r[1] <= 69 and r[1] + r[3] <= 69 for r in rects), "ช่วงคำสั่งไม่ใช่หัวตาราง"
# สถานะข้อความและสีที่ใช้อยู่ก่อนถึงหัวตาราง
STATE = ("Tc", "Tw", "Tz", "TL", "Tr", "Ts", "Tf", "cs", "scn", "sc", "g", "rg", "gs")
state = {}
for i in range(a):
    if names[i] in STATE:
        state[names[i]] = ops[i]
order = [k for k in ("gs", "cs", "scn", "sc", "g", "rg", "Tf", "Tc", "Tw", "Tz", "TL", "Tr", "Ts") if k in state]
body = [ops[i] for i in range(a, b) if names[i] not in ("BDC", "BMC", "EMC")]
form = pdf.make_stream(pikepdf.unparse_content_stream([state[k] for k in order] + [([], Operator("BT"))] + body))
form.Type, form.Subtype, form.BBox = Name.XObject, Name.Form, pikepdf.Array([50, 28.5, 554, 70])
form.Resources = p1.Resources
# หน้า ๑: ตัดเฉพาะคำสั่งวาดของหัวตาราง คงคำสั่งตั้งสถานะไว้
keep, i = [], 0
while i < len(ops):
    if a <= i < b:
        if names[i] in ("Tj", "TJ", "'", '"'):
            i += 1; continue
        if names[i] == "re" and names[i + 1] == "f":
            i += 2; continue
    keep.append(ops[i]); i += 1
p1.Contents = pdf.make_stream(pikepdf.unparse_content_stream(keep))
nm = p2.add_resource(form, Name.XObject, Name("/HdrP2"))
p2.contents_add(b"q", prepend=True)
p2.contents_add(f"Q q 1 0 0 1 0 {DY:.2f} cm {nm} Do Q".encode())
pdf.save(OUT, deterministic_id=True)
print(OUT, hashlib.sha256(open(OUT, "rb").read()).hexdigest())
