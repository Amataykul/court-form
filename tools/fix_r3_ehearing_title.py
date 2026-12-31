#!/usr/bin/env python3
"""คำร้องขอพิจารณาทางอิเล็กทรอนิกส์ของศาลแรงงานภาค ๓: ชื่อแบบพิมพ์เป็น "คำร้อง (ขอใช้วิธีพิจารณาคดีทางอิเล็กทรอนิกส์)" ตัวเล็กในวงเล็บ
ผู้ใช้สั่ง 1 ม.ค. 2570: ชื่อเรื่องยาวให้เป็นสองบรรทัด ไม่ใส่วงเล็บ → "คำร้องขอใช้วิธีพิจารณาคดี" / "ทางอิเล็กทรอนิกส์" ขนาดเท่าคำว่า คำร้อง
ใช้ตัวอักษรและฟอนต์เดิมในไฟล์ของศาล ส่วนอื่นคงเดิม · ไฟล์ต้นฉบับของศาลเก็บไว้ไม่แก้
ใช้: fix_r3_ehearing_title.py → originals/labor-regions/r3_ehearing.title.pdf"""
import os, hashlib
import pikepdf
from pikepdf import Operator as Op
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "originals/labor-regions/")
SRC, OUT = ROOT + "r3_ehearing.pdf", ROOT + "r3_ehearing.title.pdf"
assert hashlib.sha256(open(SRC, "rb").read()).hexdigest() == "0d92b6d840b16a87b5a2b88b6a6f46d4882387dd2d63eb57f73efdb33267c431", "ไฟล์ต้นฉบับไม่ตรงทะเบียน"
pdf = pikepdf.open(SRC); p = pdf.pages[0]; p.contents_coalesce()
ops = list(pikepdf.parse_content_stream(p))
raw = lambda a: b"".join(bytes(x) for x in a[0] if isinstance(x, pikepdf.String))
hit = [i for i, (a, o) in enumerate(ops) if str(o) == "TJ" and raw(a).startswith(bytes.fromhex("000900d70102")) and raw(a).endswith(bytes.fromhex("000a"))]
assert len(hit) == 1
i = hit[0]; g = raw(ops[i][0]); g = [g[k:k + 2] for k in range(0, len(g), 2)][1:-1]      # ตัดวงเล็บเปิดและปิด
cut = next(k for k in range(len(g)) if b"".join(g[k:k + 3]) == bytes.fromhex("00ec010700dc"))   # ทาง
assert str(ops[i - 1][1]) == "Td" and str(ops[i - 2][1]) == "Tf"
y, X1, X2, LEAD = 751.06, 135.5, 106.22, 19.4
S = lambda c: [pikepdf.String(b"".join(c))]
ops[i - 2:i + 1] = [([ops[i - 2][0][0], 17.04], Op("Tf")), ([X1, y], Op("Td")), (S(g[:cut]), Op("Tj")), ([X2 - X1, -LEAD], Op("Td")), (S(g[cut:]), Op("Tj"))]
p.Contents = pdf.make_stream(pikepdf.unparse_content_stream(ops))
pdf.save(OUT, deterministic_id=True)
print(OUT, hashlib.sha256(open(OUT, "rb").read()).hexdigest())
