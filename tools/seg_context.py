#!/usr/bin/env python3
"""พิมพ์เส้นช่องกรอกและช่องกาของผล detect พร้อมคำที่อยู่ซ้าย/ขวาบนบรรทัดเดียวกัน (จากชั้นข้อความของ PDF)
ใช้ตั้งชื่อช่องโดยไม่ต้องเปิดภาพทุกหน้า — ต้องเปิดภาพผลกรอกตรวจเสมอ   ใช้: seg_context.py <pdf> <หน้า> <det.json>"""
import sys, json, re, subprocess
pdf, p, det = sys.argv[1], int(sys.argv[2]), json.load(open(sys.argv[3]))
x = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), "-bbox", pdf, "-"], capture_output=True, text=True).stdout
W = [(float(a), float(b), float(c), float(d), t) for a, b, c, d, t in
     re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', x)]
# คำที่มีจุดไข่ปลาติดอยู่ (ไฟล์จาก Word: "ข้าพเจ้า………") แยกส่วนตัวอักษรออก ประมาณตำแหน่งตามสัดส่วนจำนวนอักขระ
_W = []
for a_, b_, c_, d_, t in W:
    if re.fullmatch(r"[.…_\-]+", t): continue
    if not re.search(r"[.…_]{3,}", t): _W.append((a_, b_, c_, d_, t)); continue
    n = len(t)
    for m in re.finditer(r"[^.…_]+", t):
        if m.group().strip("-/ "): _W.append((a_ + (c_ - a_) * m.start() / n, b_, a_ + (c_ - a_) * m.end() / n, d_, m.group()))
W = _W
def ctx(x0, x1, y, pad=9):
    line = sorted([w for w in W if w[1] - 2 <= y <= w[3] + pad], key=lambda w: w[0])
    L = " ".join(w[4] for w in line if w[2] <= x0 + 3)[-34:]
    R = " ".join(w[4] for w in line if w[0] >= x1 - 3)[:26]
    return L, R
print(f"== หน้า {p}: {len(det['segs'])} เส้น {len(det['boxes'])} ช่อง")
for s in det["segs"]:
    L, R = ctx(s[1], s[2], s[3] - 4)
    print(f"s{s[0]:<3} y{s[3]:6.1f} x{s[1]:5.0f}-{s[2]:<5.0f} | {L} ___ {R}")
for k, b in enumerate(det["boxes"]):
    L, R = ctx(b[0], b[0] + b[2], b[1] + b[3] / 2, pad=3)
    print(f"b{k:<3} y{b[1]:6.1f} x{b[0]:5.0f} {b[2]:.0f}x{b[3]:.0f} | {L[-14:]} [ ] {R}")
