#!/usr/bin/env python3
"""(๒๖) หมายอายัดชั่วคราว (ถึงจำเลย): ไฟล์ PDF ของศาลวางที่อยู่จำเลยสองบรรทัดแรกไว้ท้ายหน้า ๑ อีกสองบรรทัดตกไปหน้า ๒
และเส้นของช่องรหัสไปรษณีย์ตกลงไปนำหน้าคำว่า โทรศัพท์ → เลื่อนสองบรรทัดแรกขึ้นใช้ที่ว่างใต้ช่องผู้พิพากษา นำสองบรรทัดของหน้า ๒ มาต่อ
และต่อเส้นรหัสไปรษณีย์ท้ายคำของมันในบรรทัดเดิม ที่อยู่จึงครบในหน้า ๑ หน้าเดียว (หน้า ๒ ไม่เหลือข้อความ จึงตัดออก)
ใช้คำสั่งวาดเดิมของไฟล์ศาล ไม่แก้ถ้อยคำ ไม่แตะตราครุฑ · ไฟล์ต้นฉบับเก็บไว้ไม่แก้ · รันซ้ำได้ (1 ม.ค. 2570)
ใช้: fix_26_address.py → originals/coj/26_garnish_defendant.layout.pdf  (ทะเบียนลงโดย build_maps_writs_c.py)"""
import os
from decimal import Decimal
import pikepdf
from pikepdf import Name, Operator
here = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(here, "..")
ns = {"__file__": __file__}
exec(open(os.path.join(here, "fix_fallen_lines.py"), encoding="utf-8").read().split("rp = os.path")[0], ns)
levels, part, sha, MARK = ns["levels"], ns["part"], ns["sha"], ns["MARK"]
SRC, OUT = "originals/coj/26_garnish_defendant.pdf", "originals/coj/26_garnish_defendant.layout.pdf"
SHA = "5647e54fbba8ba9022f492aa6cf43febd020edba34b15f46c643b07247259de6"
CUT, EM, X0, PC = 90, 18.0, 85.08, 490.2            # ต่ำกว่า CUT = ที่อยู่ท้ายหน้า ๑ · PC = จุดเริ่มเส้นรหัสไปรษณีย์
Y1, Y3, LIFT = 79.68, 768.72, 40.68                 # บรรทัดแรกของชุดบน · ของหน้า ๒ · เลื่อนขึ้นสองบรรทัด
N = lambda v: Decimal(str(round(v, 4)))
if __name__ == "__main__":
    assert sha(os.path.join(ROOT, SRC)) == SHA, "ไฟล์ต้นฉบับไม่ตรงทะเบียน"
    pdf = pikepdf.open(os.path.join(ROOT, SRC)); p1, p2 = pdf.pages[0], pdf.pages[1]

    def xobj(ops, res, top):
        f = pdf.make_stream(pikepdf.unparse_content_stream(ops))
        f.Type, f.Subtype, f.BBox, f.Resources = Name.XObject, Name.Form, pikepdf.Array([0, 0, 596, top]), res
        return f

    ops = list(pikepdf.parse_content_stream(p1))
    low, n = part(ops, CUT, True); top, _ = part(ops, CUT, False)
    o2 = list(pikepdf.parse_content_stream(p2)); L = levels(o2)
    td = [i for i, (a, o) in enumerate(o2) if str(o) == "Td"]
    post = next(i for i in td if abs(float(o2[i][0][0]) - 5.667) < .001)           # รหัสไปรษณีย์
    dots = next(i for i in td if i > post)                                         # เส้นที่ตกบรรทัด
    assert abs(L[dots] - 748.3) < .1
    shows = [i for i in range(dots, len(o2)) if str(o2[i][1]) in ("Tj", "TJ")]
    first, phone = shows[0], shows[3]                                              # ท่อนแรกของเส้น · โทรศัพท์……
    start = next(i for i in range(19, len(o2)) if str(o2[i][1]) == "BT")
    xp = X0 + EM * (13.307 + 5.667)
    new = []
    for i in range(start, phone + 1):
        a, o = o2[i]
        if str(o) in MARK: continue
        if i == dots: a = [N((PC - xp) / EM), 0]
        elif first < i < phone and str(o) != "Tf": continue
        if i == phone: new.append(([N((X0 - PC) / EM), N(-20.34 / EM)], Operator("Td")))
        new.append((a, o))
    new.append(([], Operator("ET")))
    a, b = xobj(low, p1.Resources, CUT + 20), xobj(new, p2.Resources, 842)
    p1.Contents = pdf.make_stream(pikepdf.unparse_content_stream(top))
    na, nb = p1.add_resource(a, Name.XObject, Name("/AddrA")), p1.add_resource(b, Name.XObject, Name("/AddrB"))
    p1.contents_add(b"q", prepend=True)
    p1.contents_add(f"Q q 1 0 0 1 0 {LIFT:.2f} cm {na} Do Q q 1 0 0 1 0 {Y1 - Y3:.2f} cm {nb} Do Q".encode())
    del pdf.pages[1]
    pdf.save(os.path.join(ROOT, OUT), deterministic_id=True)
    print("ย้าย", n, "คำสั่ง →", OUT, sha(os.path.join(ROOT, OUT)))
