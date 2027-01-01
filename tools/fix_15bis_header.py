#!/usr/bin/env python3
"""(๑๕ ทวิ) บัญชีพยาน ใบต่อ: หัวตารางและสองแถวแรกของหน้า ๒ ตกอยู่ท้ายหน้า ๑ ในไฟล์ของศาล
ย้ายไปไว้บนตารางหน้า ๒ และเลื่อนตารางหน้า ๒ ลงให้มีที่ (ผู้ใช้สั่ง 1 ม.ค. 2570 หลักเดียวกับ fix_15_header.py)
ย้ายคำสั่งวาดเดิมของไฟล์ศาล ไม่วาดใหม่ ไม่ปิดทับ ไม่แตะถ้อยคำ · ไฟล์ต้นฉบับเก็บไว้ไม่แก้
ใช้: fix_15bis_header.py → originals/coj/15bis_witness_list_cont.header_p2.pdf และปรับ forms/coj_witness_list.json (table.cont)"""
import os, json, hashlib
import pikepdf
from pikepdf import Name, Operator
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
REL = "originals/coj/15bis_witness_list_cont.header_p2.pdf"
SRC, OUT = os.path.join(ROOT, "originals/coj/15bis_witness_list_cont.pdf"), os.path.join(ROOT, REL)
SHA = "f78dbb9800a49cc4066af119e41329f2f40ca83495c0e7d5add1f9317a05103b"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
assert sha(SRC) == SHA, "ไฟล์ต้นฉบับไม่ตรงทะเบียน"
CUT = 125.0                    # ก้อนท้ายหน้า ๑ (หัวตาราง + สองแถว) อยู่ต่ำกว่าระดับนี้จากขอบล่าง
SHIFT = 78.0                   # เลื่อนตารางหน้า ๒ ลง (pt)
pdf = pikepdf.open(SRC)
p1, p2 = pdf.pages[0], pdf.pages[1]
ops = list(pikepdf.parse_content_stream(p1))
name = [str(o[1]) for o in ops]
TEXT, MARK = ("Tj", "TJ", "'", '"'), ("BDC", "BMC", "EMC")


def part(low):
    """คำสั่งวาดเฉพาะส่วนล่าง (low) หรือส่วนบนของหน้า ๑ — คงคำสั่งตั้งสถานะไว้ครบ"""
    out, i, ty, cy, moved = [], 0, 0.0, [0.0], 0
    while i < len(ops):
        o, n = ops[i], name[i]
        if n == "q":
            cy.append(cy[-1])
        elif n == "Q":
            cy.pop()
        elif n == "cm":
            cy[-1] = float(o[0][5])
        elif n == "Tm":
            ty = float(o[0][5])
        elif n in ("Td", "TD"):
            ty += float(o[0][1])
        y = None
        if n == "re" and name[i + 1] in ("f", "f*"):
            y, step = float(o[0][1]), 2
        elif n in TEXT:
            y, step = ty, 1
        elif n == "Do":
            y, step = cy[-1], 1
        if y is not None and (y < CUT) != low:
            i += step; continue
        if y is not None:
            moved += 1
            out += ops[i:i + step]; i += step; continue
        if not (low and n in MARK):
            out.append(o)
        i += 1
    # ตัดกลุ่ม q … Q ที่ไม่เหลือคำสั่งวาด (เส้นประของศาลเป็นภาพเล็ก ๆ ทีละชิ้น)
    res = []
    for o in out:
        res.append(o)
        if str(o[1]) == "Q":
            j = len(res) - 1
            while j >= 0 and str(res[j][1]) != "q":
                j -= 1
            if j >= 0 and not any(str(x[1]) in TEXT + ("Do", "f", "f*", "S", "W", "W*", "n", "BT", "ET") + MARK for x in res[j:]):
                del res[j:]
    return res, moved


low, nl = part(True)
top, nt = part(False)
assert nl and nt
form = pdf.make_stream(pikepdf.unparse_content_stream(low))
form.Type, form.Subtype, form.BBox = Name.XObject, Name.Form, pikepdf.Array([0, 0, 596, CUT])
form.Resources = p1.Resources
p1.Contents = pdf.make_stream(pikepdf.unparse_content_stream(top))
nm = p2.add_resource(form, Name.XObject, Name("/HdrP2"))
# เส้นล่างของแถวที่สองท้ายหน้า ๑ ต้องทับเส้นบนสุดของตารางหน้า ๒
M = json.load(open(os.path.join(ROOT, "forms/coj_witness_list.json"), encoding="utf-8"))
C = M["table"]["cont"]
ims = [float(o[0][5]) for o in low if str(o[1]) == "cm"]
b1 = min(ims)                                 # เส้นประล่างสุด = เส้นล่างของแถวที่สอง
ops2 = [(float(o[0][5])) for o in pikepdf.parse_content_stream(p2) if str(o[1]) == "cm"]
t2 = max(ops2)                                # เส้นประบนสุดของหน้า ๒
DY = (t2 - SHIFT) - b1
p2.contents_add(f"q 1 0 0 1 0 {-SHIFT:.2f} cm".encode(), prepend=True)
p2.contents_add(f"Q q 1 0 0 1 0 {DY:.2f} cm {nm} Do Q".encode())
pdf.save(OUT, deterministic_id=True)
print("เส้นล่างแถวสอง", b1, "เส้นบนหน้า ๒", t2, "ย้ายขึ้น", round(DY, 2), "ก้อนที่ย้าย", nl)
if C["file"] != REL:
    g1, g2, g3 = C["groups"]
    C["groups"] = [g1, {"p": 2, "ys": [round(y - DY, 1) for y in g2["ys"]] + [round(y + SHIFT, 1) for y in g3["ys"]], "cols": g3["cols"]}]
    C["original"] = {"file": C["file"], "sha256": C["sha256"]}
    C["made"] = "จากไฟล์ PDF ของศาล ย้ายหัวตารางและสองแถวแรกของหน้า ๒ ที่ตกอยู่ท้ายหน้า ๑ ไปไว้บนตารางหน้า ๒ (tools/fix_15bis_header.py · ผู้ใช้สั่ง 1 ม.ค. 2570) ใช้คำสั่งวาดเดิมของไฟล์ศาล"
C["file"], C["sha256"] = REL, sha(OUT)
json.dump(M, open(os.path.join(ROOT, "forms/coj_witness_list.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(OUT, C["sha256"])
