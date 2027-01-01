#!/usr/bin/env python3
"""(๖) คำขอท้ายคำฟ้องอาญา: ไฟล์ PDF ของศาลวางสี่บรรทัดแรกของช่องผู้เรียง (ชื่อ เลขประจำตัว ใบอนุญาต ตรอก/ซอย) ไว้ท้ายหน้าแรก ใต้คำว่า พลิก
และเส้นของช่องรหัสไปรษณีย์ตกลงไปบรรทัดใหม่ → ย้ายสี่บรรทัดไปต้นหน้าหลัง และต่อเส้นรหัสไปรษณีย์ในบรรทัดเดิม ให้ช่องผู้เรียงครบในหน้าเดียวเหมือน (๕) (ผู้ใช้สั่ง 1 ม.ค. 2570)
ใช้คำสั่งวาดเดิมของไฟล์ศาล ไม่แก้ถ้อยคำ · ไฟล์ต้นฉบับเก็บไว้ไม่แก้ · รันซ้ำได้ (แผนที่ช่องแก้ครั้งเดียว)"""
import json, os
import pikepdf
from pikepdf import Name, Operator
here = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(here, "..")
ns = {"__file__": __file__}
exec(open(os.path.join(here, "fix_fallen_lines.py"), encoding="utf-8").read().split("rp = os.path")[0], ns)
levels, part, sha = ns["levels"], ns["part"], ns["sha"]
SRC, OUT = "originals/coj/06_criminal_prayer.pdf", "originals/coj/06_criminal_prayer.layout.pdf"
SHA = "22f03448415d55e7a6712db7516f8d378d27eadd028035611fd49a45160ec273"
LIFT, DOWN, ROW, LEFT, PC = 641.1, 106.2, 20.3, 66.0, (491.5, 558.0)      # ระยะย้าย (pt) และช่องรหัสไปรษณีย์ใหม่
assert sha(os.path.join(ROOT, SRC)) == SHA, "ไฟล์ต้นฉบับไม่ตรงทะเบียน"
pdf = pikepdf.open(os.path.join(ROOT, SRC)); p1, p2 = pdf.pages[0], pdf.pages[1]
ops = list(pikepdf.parse_content_stream(p1))
low, n = part(ops, 130, True); top, _ = part(ops, 130, False)
form = pdf.make_stream(pikepdf.unparse_content_stream(low))
form.Type, form.Subtype, form.BBox, form.Resources = Name.XObject, Name.Form, pikepdf.Array([0, 0, 596, 135]), p1.Resources
p1.Contents = pdf.make_stream(pikepdf.unparse_content_stream(top))

# หน้าหลัง: เลื่อน จังหวัด…รหัสไปรษณีย์ ไปทางซ้าย ต่อเส้นรหัสไปรษณีย์ในบรรทัดเดียวกัน แล้วเลื่อนบรรทัดถัดไปขึ้นหนึ่งบรรทัด
o2 = list(pikepdf.parse_content_stream(p2)); L = levels(o2); em = 18.0
td = [i for i, (a, o) in enumerate(o2) if str(o) == "Td"]
prov = next(i for i in td if abs(float(o2[i][0][0]) - 4.047) < .01 and abs(L[i] - 768.7) < 1)
dots = next(i for i in td if abs(L[i] - 748.3) < 1)
nxt = next(i for i in td if i > dots and L[i] < 740)
last = next(i for i in range(dots, nxt) if str(o2[i][1]) in ("Tj", "TJ"))
new, N = [], lambda v: __import__("decimal").Decimal(str(round(v, 4)))
xp = 325.0 - LEFT
for i, (a, o) in enumerate(o2):
    if i == prov: a = [N(float(a[0]) - LEFT / em), a[1]]
    elif i == dots: a = [N((PC[0] - xp) / em), 0]
    elif dots < i < nxt and str(o) in ("Td", "Tj", "TJ") and i != last: continue      # เว้นวรรคท้ายเส้น
    elif i == nxt: a = [N((85.08 - PC[0]) / em), N(-ROW / em)]
    if i == last:
        new += [([N((PC[1] - PC[0]) / 72.8 * 100)], Operator("Tz")), (a, o), ([100], Operator("Tz"))]
    else:
        new.append((a, o))
p2.Contents = pdf.make_stream(pikepdf.unparse_content_stream(new))
nm = p2.add_resource(form, Name.XObject, Name("/FallenP2"))
p2.contents_add(f"q 1 0 0 1 0 {-DOWN:.2f} cm".encode(), prepend=True)
p2.contents_add(f"Q q 1 0 0 1 0 {LIFT:.2f} cm {nm} Do Q".encode())
pdf.save(os.path.join(ROOT, OUT), deterministic_id=True)
print("ย้าย", n, "คำสั่ง →", OUT)

mp = os.path.join(ROOT, "forms", "coj_complaint_criminal.json")
raw = open(mp, encoding="utf-8").read(); M = json.loads(raw); F = M["fields"]
if "fallen" not in M:
    for k, f in F.items():
        if f.get("p") == 3 and k.startswith("drafter_"):
            f["p"] = 4
            for key in ("segs", "boxes"):
                for s in f.get(key) or []:
                    j = 2 if key == "segs" else 1
                    s[j] = round(s[j] - LIFT, 1)
        elif f.get("p") == 4:
            for s in f["segs"]:
                if k == "drafter_postcode": s[:] = [PC[0] + .6, PC[1] - .6, round(72.5 + DOWN, 1)]
                elif s[2] < 80:
                    s[2] = round(s[2] + DOWN, 1)
                    if k == "drafter_province": s[0], s[1] = round(s[0] - LEFT, 1), round(s[1] - LEFT, 1)
                else: s[2] = round(s[2] + DOWN - ROW, 1)
    M["fallen"] = {"lift": LIFT, "down": DOWN}
M["body"]["tail_file"] = {"file": OUT, "sha256": sha(os.path.join(ROOT, OUT)), "adjusted_from": SRC,
                          "made": "(๖) ไฟล์ของศาลวางสี่บรรทัดแรกของช่องผู้เรียงไว้ท้ายหน้าแรก จึงย้ายไปต้นหน้าหลังให้ครบในหน้าเดียว ไม่แก้ถ้อยคำ (tools/fix_prayer_criminal.py · 1 ม.ค. 2570)"}
open(mp, "w", encoding="utf-8").write(json.dumps(M, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
