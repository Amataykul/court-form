#!/usr/bin/env python3
"""(๓๙) ท้ายคำแก้ฎีกา: ไฟล์ของศาลพิมพ์ป้ายลงชื่อว่า ผู้ฎีกา ทั้งที่เป็นท้ายคำแก้ฎีกา → เปลี่ยนเป็น ผู้แก้ฎีกา (ผู้ใช้สั่ง 1 ม.ค. 2570)
ตัวอักษร แก้ ใช้รูปอักษรในฟอนต์ของไฟล์ศาลเอง (ชุดเดียวกับหัวแบบ "ท้ายคำแก้ฎีกา") · ลดจุดของเส้นลงชื่อเท่าความกว้างที่เพิ่ม ขอบขวาของป้ายอยู่ที่เดิม
ไฟล์ต้นฉบับเก็บไว้ไม่แก้ · รันซ้ำได้"""
import hashlib, json, os
import pikepdf
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC, OUT = "originals/coj/39_dika_reply_end.pdf", "originals/coj/39_dika_reply_end.layout.pdf"
SHA = "74c2ef689556e251129e81c992e3e481027d4f6e10f416acdc01656366c7c172"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
assert sha(os.path.join(ROOT, SRC)) == SHA, "ไฟล์ต้นฉบับไม่ตรงทะเบียน"
pdf = pikepdf.open(os.path.join(ROOT, SRC)); p = pdf.pages[0]
W, w = p.Resources.Font["/C2_0"].DescendantFonts[0].W, {}
i = 0
while i < len(W):
    if isinstance(W[i + 1], pikepdf.Array):
        for k, v in enumerate(W[i + 1]): w[int(W[i]) + k] = float(v)
        i += 2
    else:
        for c in range(int(W[i]), int(W[i + 1]) + 1): w[c] = float(W[i + 2])
        i += 3
hx = lambda s: pikepdf.String(bytes.fromhex(s).decode("latin-1"))
ops = list(pikepdf.parse_content_stream(p))
DOT, PHU, KAE = "000f", ["00f1", "010e", "0161"], ["0112", "00d6", "0161"]      # จุด · ผู้ · แก้
flat = lambda a: "".join(bytes(x).hex() for x in a if isinstance(x, pikepdf.String))
hit = [n for n, (a, o) in enumerate(ops) if str(o) == "TJ" and flat(a[0]).startswith(DOT) and flat(a[0]).endswith("".join(PHU))]
assert len(hit) == 1, "หาป้าย ผู้ฎีกา ไม่พบหรือพบเกินหนึ่ง"
n = hit[0]; dots = flat(ops[n][0][0]).count(DOT)
add = sum(w[int(c, 16)] for c in KAE); cut = -(-add // w[int(DOT, 16)])           # จำนวนจุดที่ตัด ปัดขึ้น
gap = cut * w[int(DOT, 16)] - add                                               # ส่วนเหลือ เลื่อนจุดไปทางขวาให้ชิดป้าย
new = [-gap / 2, hx(DOT * int(dots - cut)), -gap / 2, hx("".join(PHU + KAE))]
ops[n] = ([pikepdf.Array([x if isinstance(x, pikepdf.String) else __import__("decimal").Decimal(str(round(x, 2))) for x in new])], ops[n][1])
p.Contents = pdf.make_stream(pikepdf.unparse_content_stream(ops))
pdf.save(os.path.join(ROOT, OUT), deterministic_id=True)
print("แก้ =", add, "ตัดจุด", cut, "จาก", dots, "→", OUT)
mp = os.path.join(ROOT, "forms", "coj_dika_reply.json")
raw = open(mp, encoding="utf-8").read(); M = json.loads(raw)
M["unfilled"] = [u for u in M["unfilled"] if "พิมพ์ป้ายลงชื่อว่า ผู้ฎีกา" not in u]
M["body"]["tail_file"] = {"file": OUT, "sha256": sha(os.path.join(ROOT, OUT)), "adjusted_from": SRC,
                          "made": "(๓๙) ไฟล์ของศาลพิมพ์ป้ายลงชื่อว่า ผู้ฎีกา ทั้งที่เป็นท้ายคำแก้ฎีกา จึงเปลี่ยนป้ายเป็น ผู้แก้ฎีกา ด้วยตัวอักษรในไฟล์ของศาลเอง ส่วนอื่นไม่แก้ (tools/fix_dika_reply_signer.py · 1 ม.ค. 2570)"}
open(mp, "w", encoding="utf-8").write(json.dumps(M, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
