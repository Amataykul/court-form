#!/usr/bin/env python3
"""ช่องว่างระหว่างคำบนเส้นจุดที่มีตัวพิมพ์แทรก (เช่น ข้อ ๑. คดีนี้ศาลอนุญาต… จำเลยที่ ____ ระหว่าง …)
ใช้: line_gaps.py <pdf> <page> <detect.json> <seg_id> [<seg_id> ...]
พิมพ์ช่องว่าง [x0, x1, y] (pt) ที่กว้างอย่างน้อย 18 pt พร้อมคำก่อนและหลังช่อง"""
import sys, json, subprocess, re, html
pdf, page, det = sys.argv[1], int(sys.argv[2]), json.load(open(sys.argv[3]))
x = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), pdf, "-"], capture_output=True, text=True).stdout
W = [(float(a), float(b), float(c), float(d), html.unescape(t)) for a, b, c, d, t in
     re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', x)]
for sid in map(int, sys.argv[4:]):
    s = next(v for v in det["segs"] if v[0] == sid); x0, x1, y = s[1], s[2], s[3]
    ws = sorted([w for w in W if w[1] < y + 2 and w[3] > y - 16 and w[2] > x0 - 2 and w[0] < x1 + 2], key=lambda w: w[0])
    pts, cur, prev = [], x0, "(ต้นเส้น)"
    for w in ws:
        if w[0] - cur >= 18: pts.append((round(cur + 2, 1), round(w[0] - 2, 1), prev, w[4]))
        cur, prev = max(cur, w[2]), w[4]
    if x1 - cur >= 18: pts.append((round(cur + 2, 1), round(x1, 1), prev, "(ท้ายเส้น)"))
    print(f"seg {sid} y={y}:", " | ".join(f"[{a},{b},{y}] {p}→{n}" for a, b, p, n in pts))
