#!/usr/bin/env python3
"""(๒๘) หมายห้ามชั่วคราว: ไฟล์ของศาลวางที่อยู่ผู้รับหมายค่อมสองหน้า (สองบรรทัดท้ายหน้าแรก สองบรรทัดต้นหน้าหลัง) และเส้นของช่องรหัสไปรษณีย์ตกไปบรรทัดถัดไป
→ ย้ายสองบรรทัดหลังมาต่อท้ายหน้าแรก เลื่อนช่องผู้พิพากษาและที่อยู่ขึ้นสองบรรทัดให้มีที่ และต่อเส้นรหัสไปรษณีย์ในบรรทัดเดิม หน้าหลังจึงไม่มีข้อความ ตัดออก (1 ม.ค. 2570)
ใช้คำสั่งวาดเดิมของไฟล์ศาล ไม่แก้ถ้อยคำ ไม่แตะตราครุฑ · ไฟล์ต้นฉบับเก็บไว้ไม่แก้ · รันซ้ำได้ → originals/coj/28_injunction.layout.pdf"""
import os
from decimal import Decimal
import pikepdf
from pikepdf import Name, Operator
here = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(here, "..")
ns = {"__file__": __file__}
exec(open(os.path.join(here, "fix_fallen_lines.py"), encoding="utf-8").read().split("rp = os.path")[0], ns)
levels, part, sha = ns["levels"], ns["part"], ns["sha"]
SRC, OUT = "originals/coj/28_injunction.pdf", "originals/coj/28_injunction.layout.pdf"
SHA = "96a90637b653e90d511694aaee57b6a0fb0b993be59006d0f5bf3b36ab25cbbc"
ROW, UP, EM, X0 = 20.34, 40.68, 18.0, 85.08      # ระยะบรรทัด ระยะเลื่อนขึ้น ขนาดอักษร ขอบซ้าย (pt)
PROV, PC = 280.0, 470.0                          # จุดเริ่มเส้นจังหวัด และเส้นรหัสไปรษณีย์
N = lambda v: Decimal(str(round(v, 4)))

assert sha(os.path.join(ROOT, SRC)) == SHA, "ไฟล์ต้นฉบับไม่ตรงทะเบียน"
pdf = pikepdf.open(os.path.join(ROOT, SRC)); p1, p2 = pdf.pages[0], pdf.pages[1]


def xobj(ops, page, name):
    f = pdf.make_stream(pikepdf.unparse_content_stream(ops))
    f.Type, f.Subtype, f.BBox, f.Resources = Name.XObject, Name.Form, pikepdf.Array([0, 0, 596, 843]), page.Resources
    return p1.add_resource(f, Name.XObject, Name(name))


# หน้าหลัง: เฉพาะสองบรรทัดที่มีข้อความ จัดเส้นจังหวัดและรหัสไปรษณีย์ให้อยู่ในบรรทัดของตัวเอง
ops, _ = part(list(pikepdf.parse_content_stream(p2)), 740, False)      # บรรทัดล่างกว่านี้มีแต่เว้นวรรค
L = levels(ops); td = [i for i, (a, o) in enumerate(ops) if str(o) == "Td"]
show = lambda i: next(j for j in range(i, len(ops)) if str(ops[j][1]) in ("Tj", "TJ"))
prov = next(i for i in td if abs(L[i] - 768.7) < 1)
label = [i for i in td if abs(L[i] - 768.7) < 1][-1]                   # คำว่า รหัสไปรษณีย์
dots = next(i for i in td if abs(L[i] - 748.3) < 1); phone = [i for i in td if abs(L[i] - 748.3) < 1][1]
xl = PROV + sum(float(ops[i][0][0]) for i in td if prov < i <= label) * EM
new = []
for i, (a, o) in enumerate(ops):
    if i == prov: a = [N((PROV - X0) / EM), 0]
    elif i == dots: a = [N((PC - xl) / EM), 0]
    elif i == phone: a = [N((X0 - PC) / EM), N(-ROW / EM)]
    new.append((a, o))
back = xobj(new, p2, "/BackLines")

# หน้าแรก: ช่องผู้พิพากษาและที่อยู่สองบรรทัดแรก เลื่อนขึ้นสองบรรทัด
o1 = list(pikepdf.parse_content_stream(p1)); CUT = 140
low, n = part(o1, CUT, True); top, _ = part(o1, CUT, False)
assert n
res = p1.Resources
foot = xobj(low, p1, "/FootLines")
p1.Contents = pdf.make_stream(pikepdf.unparse_content_stream(top))
p1.contents_add(b"q", prepend=True)
p1.contents_add(f"Q q 1 0 0 1 0 {UP:.2f} cm {foot} Do Q q 1 0 0 1 0 {68.4 + UP - ROW - 768.72:.2f} cm {back} Do Q".encode())
del pdf.pages[1]
pdf.save(os.path.join(ROOT, OUT), deterministic_id=True)
print("ย้าย", n, "คำสั่ง →", OUT, sha(os.path.join(ROOT, OUT)))
