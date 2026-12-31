#!/usr/bin/env python3
"""(๑๔) หมายเรียกคดีอาญา: ไฟล์ที่ศาลเผยแพร่พิมพ์หัวหมายขาด เหลือ "ในพระปรมาภิไธยพร" (ผู้ใช้แจ้งว่าผิด 31 ธ.ค. 2569)
นำบรรทัด "ในพระปรมาภิไธยพระมหากษัตริย์" จาก (๑๓) หมายเรียกคดีแพ่งสามัญ ชุดแบบพิมพ์เดียวกันของศาล (คำสั่งวาดเดิม ฟอนต์เดิม) มาวางที่จุดเริ่มเดิม
แทนบรรทัดที่ขาด — ไฟล์ Word ของแบบ (๑๔) มีคำเต็มแต่มีช่องว่างเกินคั่นอยู่ จึงยืนยันได้ว่าคำที่ขาดคือคำนี้
ไม่พิมพ์คำขึ้นเอง ไม่แตะตราครุฑหรือส่วนอื่น · ไฟล์ต้นฉบับของศาลเก็บไว้ไม่แก้
ใช้: fix_14_header.py → originals/coj/14_summons_criminal.header.pdf"""
import os, hashlib
import pikepdf
from pikepdf import Name
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
P = lambda n: os.path.join(ROOT, "originals/coj/" + n)
SHA = {"14_summons_criminal.pdf": "303fd7536b70d03aabcfd79127e509f4273d03cb3c758a6a6f8c87953dd44c99", "13_summons_civil.pdf": None}
SRC, REF, OUT = P("14_summons_criminal.pdf"), P("13_summons_civil.pdf"), P("14_summons_criminal.header.pdf")
assert hashlib.sha256(open(SRC, "rb").read()).hexdigest() == SHA["14_summons_criminal.pdf"], "ไฟล์ต้นฉบับไม่ตรงทะเบียน"


def head(page):
    """ลำดับคำสั่ง TJ ของบรรทัดหัวหมาย (ตัวหนา ๒๑.๙๖ pt) และพิกัดเริ่ม"""
    ops, tm, hits = list(pikepdf.parse_content_stream(page)), None, []
    for i, (a, o) in enumerate(ops):
        if str(o) == "Tm": tm = [float(v) for v in a]
        elif str(o) in ("TJ", "Tj") and tm and abs(tm[0] - 21.96) < .01 and 600 < tm[5] < 700:
            raw = b"".join(bytes(x) for x in (a[0] if str(o) == "TJ" else [a[0]]) if isinstance(x, pikepdf.String))
            if raw.strip(b" \x00\x03"): hits.append((i, tm))
    return ops, hits


pdf, ref = pikepdf.open(SRC), pikepdf.open(REF)
p, q = pdf.pages[0], ref.pages[0]
ops, h14 = head(p); rops, h13 = head(q)
x14, y14 = min(t[4] for _, t in h14), h14[0][1][5]
x13, y13 = min(t[4] for _, t in h13), h13[0][1][5]
assert all(t[5] == y14 for _, t in h14) and all(t[5] == y13 for _, t in h13)
# เก็บเฉพาะคำสั่งวาดบรรทัดหัวหมาย (ฟอนต์ ตำแหน่ง ตัวอักษร) ไม่เอาข้อความอื่นของ (๑๓) ติดมา
STATE, last, body = ("Tc", "Tw", "Tz", "Tr", "Ts", "Tf"), {}, []
want = {i for i, _ in h13}
for i, (a, o) in enumerate(rops):
    if str(o) in STATE: last[str(o)] = (a, o)
    elif str(o) == "Tm": last["Tm"] = (a, o)
    elif i in want: body += [([], pikepdf.Operator("BT"))] + [last[k] for k in STATE + ("Tm",) if k in last] + [(a, o), ([], pikepdf.Operator("ET"))]
fonts = {str(last_f[0][0]) for last_f in body if str(last_f[1]) == "Tf"}
form = pdf.make_stream(pikepdf.unparse_content_stream([([0], pikepdf.Operator("g"))] + body))
form.Type, form.Subtype, form.BBox = Name.XObject, Name.Form, pikepdf.Array([x13 - 2, y13 - 8, x13 + 206, y13 + 24])
form.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary({f: pdf.copy_foreign(q.Resources.Font[f]) for f in fonts}))
drop = {i for i, _ in h14}
p.Contents = pdf.make_stream(pikepdf.unparse_content_stream([o for i, o in enumerate(ops) if i not in drop]))
nm = p.add_resource(form, Name.XObject, Name("/Head14"))
p.contents_add(b"q", prepend=True)
p.contents_add(f"Q q 1 0 0 1 {x14 - x13:.2f} {y14 - y13:.2f} cm {nm} Do Q".encode())
pdf.save(OUT, deterministic_id=True)
print(OUT, (x13, y13), (x14, y14), hashlib.sha256(open(OUT, "rb").read()).hexdigest())
