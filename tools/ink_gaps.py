#!/usr/bin/env python3
"""หาช่องว่างที่ไม่มีตัวพิมพ์ในเส้นไข่ปลา จากภาพหน้า (ใช้แทน line_gaps.py เมื่อชั้นข้อความของ PDF เพี้ยน เช่น ไฟล์ของศาลภาค ๔)
ใช้: ink_gaps.py <ต้นฉบับ.pdf> <หน้า> <det.json> <id เส้น ...> [--min 6]
ผล: ต่อเส้นหนึ่งบรรทัด = ช่วง [x0, x1] หน่วย pt ที่เหนือเส้นไม่มีหมึก (เว้นเส้นไข่ปลาเอง) — เปิดภาพตรวจก่อนใช้เสมอ
ต้องมี pdftoppm opencv-python numpy"""
import sys, json, subprocess, tempfile, os
import cv2, numpy as np

DPI = 200
K = DPI / 72


def page_img(pdf, page):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-r", str(DPI), "-f", str(page), "-l", str(page), "-gray", "-png", pdf, d + "/p"], check=True)
        return cv2.imread(os.path.join(d, sorted(os.listdir(d))[0]), cv2.IMREAD_GRAYSCALE)


def gaps(img, x0, x1, y, min_pt=6.0, above=15.0, clear=2.2):
    """ช่วงที่ไม่มีหมึกในแถบ [y-above, y-clear] pt ระหว่าง x0–x1"""
    r0, r1 = int((y - above) * K), int((y - clear) * K)
    c0, c1 = int(x0 * K), int(x1 * K)
    band = (img[r0:r1, c0:c1] < 160).any(axis=0)
    out, start = [], None
    for i, ink in enumerate(list(band) + [True]):
        if not ink and start is None: start = i
        if ink and start is not None:
            if (i - start) / K >= min_pt:
                out.append([round(x0 + start / K + 1.0, 1), round(x0 + i / K - 1.0, 1)])
            start = None
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    mn = 6.0
    if "--min" in a:
        i = a.index("--min"); mn = float(a[i + 1]); del a[i:i + 2]
    pdf, page, det, ids = a[0], int(a[1]), json.load(open(a[2])), [int(x) for x in a[3:]]
    img = page_img(pdf, page)
    for s in det["segs"]:
        if s[0] in ids:
            print(s[0], s[3], gaps(img, s[1], s[2], s[3], mn))
