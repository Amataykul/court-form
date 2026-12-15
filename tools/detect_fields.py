#!/usr/bin/env python3
"""หาเส้นไข่ปลา (ช่องกรอก) และช่องสี่เหลี่ยมในแบบพิมพ์ของศาลที่เป็นภาพสแกน — เครื่องมือตอนทำแผนที่ช่อง ไม่ใช้ตอนกรอก
ใช้: detect_fields.py <ต้นฉบับ.pdf> <หน้า> <out.json> <out.png>
ผล: รายการช่วงเส้น [id, x0, x1, y] หน่วย pt (y = แนวเส้นไข่ปลา) และภาพกำกับเลข id ไว้เปิดดูก่อนตั้งชื่อช่อง
ต้องมี pdftoppm (poppler) opencv-python numpy"""
import sys, json, subprocess, tempfile, os
import cv2, numpy as np

DPI = 200
GAP = 25


def detect(pdf, page):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-r", str(DPI), "-f", str(page), "-l", str(page), "-gray", "-png", pdf, d + "/p"], check=True)
        img = cv2.imread(os.path.join(d, sorted(os.listdir(d))[0]), cv2.IMREAD_GRAYSCALE)
    bw = (img < 200).astype(np.uint8)
    # (ก) จุดไข่ปลาโปร่ง = องค์ประกอบเล็ก เชื่อมแนวนอน  (ข) ไข่ปลาถี่จนติดเป็นเส้น = แนวนอนยาวต่อเนื่อง
    n, lab, st, _ = cv2.connectedComponentsWithStats(bw, 8)
    small = np.isin(lab, [i for i in range(1, n) if st[i][2] <= 9 and st[i][3] <= 7 and st[i][4] <= 40]).astype(np.uint8)
    dots = cv2.morphologyEx(small, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (GAP, 1)))
    fat = cv2.dilate(bw, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 5)))
    lines = cv2.morphologyEx(fat, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (70, 1)))
    solid = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 9)))   # ตัดสิ่งที่สูงเกินเส้น
    lines = lines & (1 - cv2.dilate(solid, np.ones((3, 3), np.uint8)))
    joined = cv2.morphologyEx(dots | lines, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (GAP, 3)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(joined, 8)
    k = 72 / DPI
    segs = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if w >= 40 and h <= 14:
            segs.append([round(x * k, 1), round((x + w) * k, 1), round((y + h / 2) * k, 1)])
    # ช่องสี่เหลี่ยม (เลขประจำตัวประชาชน)
    cnts, _ = cv2.findContours(bw, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if 22 <= w <= 40 and 22 <= h <= 44 and cv2.contourArea(c) > 0.7 * w * h:
            boxes.append([round(x * k, 1), round(y * k, 1), round(w * k, 1), round(h * k, 1)])
    # รวมเส้นที่อยู่แถวเดียวกัน เรียงบนลงล่าง ซ้ายไปขวา
    segs.sort(key=lambda s: (round(s[2] / 6), s[0]))
    # เส้นขอบนอกกับขอบในของช่องเดียวกันถูกพบซ้ำ — เก็บกรอบนอกอันเดียวต่อช่อง
    uniq = []
    for bx in sorted(boxes, key=lambda b: -b[2] * b[3]):
        cx, cy = bx[0] + bx[2] / 2, bx[1] + bx[3] / 2
        if not any(abs(cx - (u[0] + u[2] / 2)) < 5 and abs(cy - (u[1] + u[3] / 2)) < 5 for u in uniq):
            uniq.append(bx)
    boxes = sorted(uniq, key=lambda b: (round(b[1] / 8), b[0]))
    return img, [[i] + s for i, s in enumerate(segs)], boxes


if __name__ == "__main__":
    pdf, page, oj, op = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    img, segs, boxes = detect(pdf, page)
    vis = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    s = DPI / 72
    for i, x0, x1, y in segs:
        cv2.line(vis, (int(x0 * s), int(y * s) + 3), (int(x1 * s), int(y * s) + 3), (0, 0, 255), 2)
        cv2.putText(vis, str(i), (int(x0 * s), int(y * s) - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2)
    for j, (x, y, w, h) in enumerate(boxes):
        cv2.rectangle(vis, (int(x * s), int(y * s)), (int((x + w) * s), int((y + h) * s)), (0, 160, 0), 2)
    cv2.imwrite(op, vis)
    json.dump({"page": page, "segs": segs, "boxes": boxes}, open(oj, "w"), ensure_ascii=False)
    print(len(segs), "segs", len(boxes), "boxes")
