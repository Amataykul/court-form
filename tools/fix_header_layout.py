#!/usr/bin/env python3
"""ปรับฐานกรอกของแบบที่ไฟล์ PDF ของศาลจัดหน้าเพี้ยนจากการแปลงไฟล์ (พบตอนตรวจตัวอย่างทีละหน้า 1 ม.ค. 2570)
  (๙)  ใบแต่งทนายความ       กรอบตารางตัดหัวตัวอักษรของ คดีหมายเลขแดงที่ และเครื่องหมาย / หน้า ๒๕ ในช่องเลขคดี
  (๑๓) หมายเรียกคดีแพ่งสามัญ  ภาพครุฑและกรอบตัดหัวตัวอักษร ค ของ คดีหมายเลขดำที่ · บรรทัด จำเลยอยู่บ้านเลขที่ … ถนน ของหลังหมายตกไปท้ายหน้าหมาย
วิธี: วาดภาพครุฑของศาลก่อนตัวอักษร (ภาพเดิม ตำแหน่งเดิม) ขยายกรอบตัดของช่องเลขคดี และย้ายคำสั่งวาดเดิมของบรรทัดที่ตกหน้าไปไว้บนหน้าหลัง
ไม่พิมพ์คำขึ้นเอง ไม่วาดหรือเปลี่ยนตราครุฑ ไม่แก้ถ้อยคำ · ไฟล์ต้นฉบับของศาลเก็บไว้ไม่แก้
ใช้: fix_header_layout.py → originals/coj/09_lawyer_appointment.layout.pdf และ 13_summons_civil.layout.pdf พร้อมแก้ registry.json และแผนที่ช่องของ (๑๓)"""
import hashlib, json, os
import pikepdf
from pikepdf import Name, Operator
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
SHOW = ("Tj", "TJ")
STATE = ("gs", "cs", "scn", "sc", "g", "rg", "Tf", "Tc", "Tw", "Tz", "Tr", "Ts")


def lines(ops):
    """ตำแหน่งบรรทัด (x, y) ณ คำสั่งแต่ละตัว"""
    m, out = None, []
    for a, o in ops:
        s = str(o)
        if s == "BT": m = [1, 0, 0, 1, 0, 0]
        elif s == "Tm": m = [float(v) for v in a]
        elif s in ("Td", "TD"):
            x, y = (float(v) for v in a)
            m = m[:4] + [m[4] + x * m[0] + y * m[2], m[5] + x * m[1] + y * m[3]]
        out.append(m)
    return out


def garuda_first(ops):
    """ภาพของศาลบังหัวตัวอักษรที่อยู่ข้าง ๆ เพราะวาดทีหลัง — ย้ายคำสั่งวาดภาพชุดเดิมไปไว้ก่อนตัวอักษร"""
    i = [k for k, (a, o) in enumerate(ops) if str(o) == "Do"]
    assert len(i) == 1 and [str(ops[k][1]) for k in range(i[0] - 3, i[0] + 2)] == ["q", "gs", "cm", "Do", "Q"], "โครงคำสั่งวาดภาพไม่ตรงที่คาด"
    a, b = i[0] - 3, i[0] + 2
    return ops[a:b] + ops[:a] + ops[b:]


def unclip(ops, box):
    """กรอบตัดของช่องเลขคดี: ขยายเป็นทั้งหน้า"""
    n = 0
    for k, (a, o) in enumerate(ops):
        if str(o) == "re" and str(ops[k + 1][1]) in ("W", "W*"):
            x, y, w, h = (float(v) for v in a)
            if x >= box[0] and y >= box[1] and y + h <= box[2]:
                ops[k] = ([0, 0, 596, 843], o); n += 1
    assert n, "ไม่พบกรอบช่องเลขคดี"
    return ops


def move_line(pdf, ops, y, y2):
    """ย้ายบรรทัดที่ระดับ y ท้ายหน้า ๑ ไปไว้ที่ระดับ y2 ของหน้า ๒ ด้วยคำสั่งวาดเดิม"""
    L = lines(ops)
    hit = [k for k, (a, o) in enumerate(ops) if str(o) in SHOW and L[k] and abs(L[k][5] - y) < .2]
    a, b = hit[0], hit[-1]
    assert all(str(ops[k][1]) not in SHOW or k in hit for k in range(a, b + 1)), "มีข้อความบรรทัดอื่นแทรก"
    st = {}
    for k in range(a):
        if str(ops[k][1]) in STATE: st[str(ops[k][1])] = ops[k]
    body = [o for o in ops[a:b + 1] if str(o[1]) in SHOW + STATE + ("Td",)]
    form = pdf.make_stream(pikepdf.unparse_content_stream([st[k] for k in STATE if k in st] + [([], Operator("BT")), (L[a], Operator("Tm"))] + body + [([], Operator("ET"))]))
    form.Type, form.Subtype, form.BBox = Name.XObject, Name.Form, pikepdf.Array([40, y - 8, 596, y + 19])
    form.Resources = pdf.pages[0].Resources
    p2 = pdf.pages[1]
    nm = p2.add_resource(form, Name.XObject, Name("/AddrP2"))
    p2.contents_add(b"q", prepend=True)
    p2.contents_add(f"Q q 1 0 0 1 0 {y2 - y:.2f} cm {nm} Do Q".encode())
    return [o for k, o in enumerate(ops) if k not in hit]


def make(name, src_sha, clip, move=None):
    src, out = (os.path.join(ROOT, f"originals/coj/{name}{x}.pdf") for x in ("", ".layout"))
    assert sha(src) == src_sha, "ไฟล์ต้นฉบับไม่ตรงทะเบียน"
    pdf = pikepdf.open(src)
    ops = list(pikepdf.parse_content_stream(pdf.pages[0]))
    if move: ops = move_line(pdf, ops, *move)
    ops = garuda_first(unclip(ops, clip))
    pdf.pages[0].Contents = pdf.make_stream(pikepdf.unparse_content_stream(ops))
    pdf.save(out, deterministic_id=True)
    return f"originals/coj/{name}.layout.pdf", sha(out)


rp = os.path.join(ROOT, "forms", "registry.json")
raw = open(rp, encoding="utf-8").read(); R = json.loads(raw)
E = {e["id"]: e for e in R["forms"]}
TAIL = " ใช้คำสั่งวาดเดิมของไฟล์ศาล ไม่แก้ถ้อยคำและไม่เปลี่ยนตราครุฑ ส่วนอื่นเหมือนต้นฉบับทุกจุด · ใช้เป็นฐานกรอกเท่านั้น แบบเปล่าใช้ไฟล์ต้นฉบับ"
Y, Y2 = 62.87, 782.76                     # บรรทัดที่ตก → เหนือบรรทัด ตรอก/ซอย ของหน้า ๒ หนึ่งระยะบรรทัด
for fid, name, clip, move, why in (
        ("coj_lawyer_appointment", "09_lawyer_appointment", (330, 690, 800), None,
         "จากไฟล์ PDF ของศาล ซึ่งกรอบตารางและภาพตัดหัวตัวอักษรของ คดีหมายเลขแดงที่ และ /๒๕ — จัดลำดับวาดและขยายกรอบให้ตัวอักษรของศาลขึ้นเต็ม (tools/fix_header_layout.py · 1 ม.ค. 2570)"),
        ("coj_summons_civil", "13_summons_civil", (360, 690, 800), (Y, Y2),
         "จากไฟล์ PDF ของศาล ซึ่งตัดหัวตัวอักษร ค ของ คดีหมายเลขดำที่ และบรรทัด จำเลยอยู่บ้านเลขที่ … ถนน ของหลังหมายตกอยู่ท้ายหน้าหมาย — ให้ตัวอักษรของศาลขึ้นเต็ม และย้ายบรรทัดที่อยู่ไปไว้กับที่อยู่ส่วนที่เหลือบนหลังหมาย (tools/fix_header_layout.py · 1 ม.ค. 2570)")):
    f, s = make(name, E[fid]["original"]["sha256"], clip, move)
    E[fid]["render"] = {"file": f, "sha256": s, "adjusted": True, "made": why + TAIL}
    print(f, s)
open(rp, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
mp = os.path.join(ROOT, "forms", "coj_summons_civil.json")
mraw = open(mp, encoding="utf-8").read(); M = json.loads(mraw)
for k in ("house_no", "moo", "road"):
    F = M["fields"][k]
    if F["p"] == 1:
        F["p"], F["segs"] = 2, [[a, b, round(y - (Y2 - Y), 1)] for a, b, y in F["segs"]]
open(mp, "w", encoding="utf-8").write(json.dumps(M, ensure_ascii=False, indent=1) + ("\n" if mraw.endswith("\n") else ""))
