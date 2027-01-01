#!/usr/bin/env python3
"""(๗) และ (๑๑): ไฟล์ PDF ของศาลวางเส้นเนื้อความสองเส้นแรกของหน้า ๒ ไว้ท้ายหน้า ๑ ใต้ช่องลงชื่อ → ย้ายไปต้นหน้า ๒ และใช้เป็นบรรทัดเนื้อความ
(1 ม.ค. 2570 หลักเดียวกับ fix_fallen_lines.py) ใช้คำสั่งวาดเดิมของศาล ไม่แก้ถ้อยคำ ไม่แตะตราครุฑ · รันซ้ำได้ แผนที่แก้ครั้งเดียว"""
import json, os
import pikepdf, pdfplumber
from pikepdf import Name
here = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(here, "..")
ns = {"__file__": __file__}
exec(open(os.path.join(here, "fix_fallen_lines.py"), encoding="utf-8").read().split("rp = os.path")[0], ns)
levels, part, sha = ns["levels"], ns["part"], ns["sha"]
rp = os.path.join(ROOT, "forms", "registry.json")
raw = open(rp, encoding="utf-8").read(); R = json.loads(raw); E = {e["id"]: e for e in R["forms"]}
for fid, cut in (("coj_request", 70), ("coj_answer", 70)):
    e = E[fid]; rel0 = e["original"]["file"]; src = os.path.join(ROOT, rel0)
    assert sha(src) == e["original"]["sha256"]
    rel = rel0.replace(".pdf", ".layout.pdf"); out = os.path.join(ROOT, rel)
    mp = os.path.join(ROOT, "forms", e["map"]); mraw = open(mp, encoding="utf-8").read(); M = json.loads(mraw); B = M["body"]
    pdf = pikepdf.open(src); p1, p2 = pdf.pages[0], pdf.pages[1]
    ops = list(pikepdf.parse_content_stream(p1)); LV = levels(ops)
    low, n = part(ops, cut, True); top, _ = part(ops, cut, False)
    ys = sorted({round(LV[i], 2) for i, o in enumerate(ops) if str(o[1]) in ("Tj", "TJ") and LV[i] < cut}, reverse=True)
    assert len(ys) == 2, (fid, ys)
    fl = M.get("fallen")
    l2 = [l for l in B["lines"] if l[0] == 2]
    pitch = fl["pitch"] if fl else round(l2[1][3] - l2[0][3], 2)
    first = fl["first"] if fl else l2[0][3]            # ระดับเส้นแรกของหน้า ๒ เดิม (แผนที่ช่อง)
    with pdfplumber.open(src) as q:
        w1 = [w for w in q.pages[0].extract_words() if w["bottom"] > 842 - cut and "." * 20 in w["text"]]
        w2 = [w for w in q.pages[1].extract_words() if "." * 20 in w["text"]]
    d = w1[0]["bottom"] - w2[0]["bottom"]              # ระยะยก ให้เส้นแรกที่ย้ายอยู่ระดับเส้นแรกเดิม
    gap = w1[1]["bottom"] - w1[0]["bottom"]
    shift = gap + pitch
    form = pdf.make_stream(pikepdf.unparse_content_stream(low))
    form.Type, form.Subtype, form.BBox, form.Resources = Name.XObject, Name.Form, pikepdf.Array([0, 0, 596, cut + 10]), p1.Resources
    p1.Contents = pdf.make_stream(pikepdf.unparse_content_stream(top))
    nm = p2.add_resource(form, Name.XObject, Name("/FallenP2"))
    p2.contents_add(f"q 1 0 0 1 0 {-shift:.2f} cm".encode(), prepend=True)
    p2.contents_add(f"Q q 1 0 0 1 0 {d:.2f} cm {nm} Do Q".encode())
    pdf.save(out, deterministic_id=True)
    print(fid, "ย้าย", n, "คำสั่ง", ys, "ยก", round(d, 1), "ระยะ", round(gap, 1), "เลื่อนหน้า ๒", round(shift, 1))
    if not fl:
        i = next(k for k, l in enumerate(B["lines"]) if l[0] == 2)
        new = [[2, l2[0][1], round(w["x1"] - 1, 1), round(first + (0 if k == 0 else gap), 1)] for k, w in enumerate(w1)]
        B["lines"] = B["lines"][:i] + new + [[p, a, b, round(y + shift, 1)] for p, a, b, y in B["lines"][i:]]
        M["fallen"] = {"first": first, "pitch": pitch, "shift": round(shift, 2)}
        open(mp, "w", encoding="utf-8").write(json.dumps(M, ensure_ascii=False, indent=1) + ("\n" if mraw.endswith("\n") else ""))
    e["render"] = {"file": rel, "sha256": sha(out), "adjusted": True,
                   "made": "จากไฟล์ PDF ของศาล ซึ่งเส้นเนื้อความสองเส้นแรกของหน้า ๒ ตกอยู่ท้ายหน้า ๑ ใต้ช่องลงชื่อ — ย้ายไปไว้ต้นหน้า ๒ และเลื่อนหน้า ๒ ลงให้มีที่ (tools/fix_fallen_body.py · 1 ม.ค. 2570) "
                           "ใช้คำสั่งวาดเดิมของไฟล์ศาล ไม่แก้ถ้อยคำและไม่เปลี่ยนตราครุฑ · ใช้เป็นฐานกรอกเท่านั้น แบบเปล่าใช้ไฟล์ต้นฉบับ"}
ind = len(raw.split("\n")[1]) - len(raw.split("\n")[1].lstrip())
open(rp, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False, indent=ind) + ("\n" if raw.endswith("\n") else ""))
