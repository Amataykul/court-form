#!/usr/bin/env python3
"""บรรทัดของหน้า ๒ ที่ตกอยู่ท้ายหน้า ๑ (ใต้คำว่า พลิก) ในไฟล์ PDF ของศาล: ย้ายกลับไปไว้ต้นหน้า ๒ (1 ม.ค. 2570 หลักเดียวกับ fix_15bis_header.py)
  (๑๙)     หมายนัด             บรรทัด ผู้รับหมายอยู่บ้านเลขที่ … หมู่ที่ … ถนน
  (๒๑)     คำเบิกความพยาน        บรรทัดเนื้อความสองบรรทัด
  (๒๑ ทวิ)  บันทึกถ้อยคำ          บรรทัดเนื้อความสองบรรทัด
  (๒๙)     สัญญาประนีประนอมฯ      บรรทัดเนื้อความสองบรรทัด
ย้ายคำสั่งวาดเดิมของไฟล์ศาล แล้วเลื่อนหน้า ๒ ลงให้มีที่ ไม่แก้ถ้อยคำ ไม่แตะตราครุฑ · ไฟล์ต้นฉบับเก็บไว้ไม่แก้
ใช้: fix_fallen_lines.py → originals/coj/<ชื่อ>.layout.pdf พร้อมแก้ registry.json และแผนที่ช่อง (รันซ้ำได้ แผนที่แก้ครั้งเดียว)"""
import hashlib, json, os
import pikepdf
from pikepdf import Name
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
SHOW, MARK, H = ("Tj", "TJ", "'", '"'), ("BDC", "BMC", "EMC"), 842.04


def levels(ops):
    """ระดับ y ของข้อความ ณ คำสั่งแต่ละตัว (นับ Tm Td TD T* TL ครบ)"""
    m, tl, out = [1, 0, 0, 1, 0, 0], 0.0, []
    for a, o in ops:
        s = str(o)
        if s == "BT": m = [1, 0, 0, 1, 0, 0]
        elif s == "Tm": m = [float(v) for v in a]
        elif s == "TL": tl = float(a[0])
        elif s in ("Td", "TD", "T*"):
            x, y = (0.0, -tl) if s == "T*" else (float(v) for v in a)
            if s == "TD": tl = -y
            m = m[:4] + [m[4] + x * m[0] + y * m[2], m[5] + x * m[1] + y * m[3]]
        out.append(m[5])
    return out


def part(ops, cut, low):
    L, out, n, i, cy = levels(ops), [], 0, 0, [0.0]
    while i < len(ops):
        a, s = ops[i][0], str(ops[i][1])
        y, step = None, 1
        if s == "q": cy.append(cy[-1])
        elif s == "Q" and len(cy) > 1: cy.pop()
        elif s == "cm": cy[-1] += float(a[5])
        if s in SHOW: y = L[i]
        elif s == "Do": y = cy[-1]
        elif s == "re" and str(ops[i + 1][1]) in ("f", "f*"): y, step = float(a[1]), 2
        elif s == "m":
            y = float(a[1]) + cy[-1]
            while str(ops[i + step - 1][1]) not in ("S", "s", "f", "f*", "B", "n"): step += 1
        if y is None:
            if not (low and s in MARK): out.append(ops[i])
        elif (y < cut) == low:
            out += ops[i:i + step]; n += 1
        i += step
    return out, n


rp = os.path.join(ROOT, "forms", "registry.json")
raw = open(rp, encoding="utf-8").read(); R = json.loads(raw)
E = {e["id"]: e for e in R["forms"]}
for fid, cut, n_low, shift, what in (("coj_notice", 25, 1, 20.5, "บรรทัด ผู้รับหมายอยู่บ้านเลขที่ หมู่ที่ ถนน"),
                                     ("coj_testimony", 100, 2, 61.0, "บรรทัดเนื้อความสองบรรทัด"),
                                     ("coj_witness_statement", 100, 2, 61.0, "บรรทัดเนื้อความสองบรรทัด"),
                                     ("coj_settlement", 100, 2, 61.0, "บรรทัดเนื้อความสองบรรทัด")):
    e = E[fid]; src = os.path.join(ROOT, e["original"]["file"])
    assert sha(src) == e["original"]["sha256"], "ไฟล์ต้นฉบับไม่ตรงทะเบียน"
    rel = e["original"]["file"].replace(".pdf", ".layout.pdf"); out = os.path.join(ROOT, rel)
    mp = os.path.join(ROOT, "forms", e["map"]); M = json.load(open(mp, encoding="utf-8")); B = M.get("body")
    pdf = pikepdf.open(src); p1, p2 = pdf.pages[0], pdf.pages[1]
    ops = list(pikepdf.parse_content_stream(p1)); LV = levels(ops)
    low, n = part(ops, cut, True); top, _ = part(ops, cut, False)
    ys = sorted({round(LV[i], 0) for i, o in enumerate(ops) if str(o[1]) in SHOW and LV[i] < cut}, reverse=True)
    assert n, fid
    first = {"coj_notice": 72.5}.get(fid) or 93.1      # ระดับบรรทัดแรกของหน้า ๒ เดิม (แผนที่ช่อง)
    done = "fallen" in M
    old = M.get("fallen", {}).get("y") or ([830.3] if fid == "coj_notice" else [l[3] for l in B["lines"][-n_low:]])
    dy = old[0] - (first)      # บรรทัดแรกที่ย้ายอยู่ที่ระดับบรรทัดแรกเดิมของหน้า ๒
    form = pdf.make_stream(pikepdf.unparse_content_stream(low))
    form.Type, form.Subtype, form.BBox = Name.XObject, Name.Form, pikepdf.Array([0, 0, 596, cut + 20]); form.Resources = p1.Resources
    p1.Contents = pdf.make_stream(pikepdf.unparse_content_stream(top))
    nm = p2.add_resource(form, Name.XObject, Name("/FallenP2"))
    p2.contents_add(f"q 1 0 0 1 0 {-shift:.2f} cm".encode(), prepend=True)
    p2.contents_add(f"Q q 1 0 0 1 0 {dy:.2f} cm {nm} Do Q".encode())
    pdf.save(out, deterministic_id=True)
    print(fid, "ย้าย", n, "คำสั่ง ระดับ", ys, "ขึ้น", round(dy, 1))
    if not done:
        for f in M["fields"].values():
            if f.get("p") == 2:
                f["segs"] = [[a, b, round(y + shift, 1)] for a, b, y in f["segs"]]
        if B:
            mv = B["lines"][-n_low:]; B["lines"] = B["lines"][:-n_low]
            B["tail_lines"] = [[a, b, round(y - dy, 1)] for _, a, b, y in mv] + [[a, b, round(y + shift, 1)] for a, b, y in B["tail_lines"]]
        else:
            for k in ("house_no", "moo", "road"):
                f = M["fields"][k]; f["p"] = 2; f["segs"] = [[a, b, round(y - dy, 1)] for a, b, y in f["segs"]]
        M["fallen"] = {"y": old, "shift": shift}
        json.dump(M, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    e["render"] = {"file": rel, "sha256": sha(out), "adjusted": True,
                   "made": f"จากไฟล์ PDF ของศาล ซึ่ง{what}ของหน้า ๒ ตกอยู่ท้ายหน้า ๑ — ย้ายไปไว้ต้นหน้า ๒ และเลื่อนหน้า ๒ ลงให้มีที่ (tools/fix_fallen_lines.py · 1 ม.ค. 2570) "
                           "ใช้คำสั่งวาดเดิมของไฟล์ศาล ไม่แก้ถ้อยคำและไม่เปลี่ยนตราครุฑ · ใช้เป็นฐานกรอกเท่านั้น แบบเปล่าใช้ไฟล์ต้นฉบับ"}
ind = len(raw.split("\n")[1]) - len(raw.split("\n")[1].lstrip())
open(rp, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False, indent=ind) + ("\n" if raw.endswith("\n") else ""))
