#!/usr/bin/env python3
"""ตรวจแผนที่ช่อง: เส้นกรอกยาวที่จริงเป็นเส้นคั่นทึบ (ไม่ใช่ไข่ปลา) — detect_fields จับเส้นทึบมาด้วย ต้องไม่ใช้เป็นช่องกรอก
ใช้: check_rules.py [รูปแบบชื่อแผนที่ เช่น 'cbc_*']   พิมพ์รายการที่สงสัย (ไม่มีรายการ = ผ่าน)"""
import json, subprocess, cv2, tempfile, os, glob, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
R = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "forms/registry.json"), encoding="utf-8"))["forms"]}
cache = {}
def dark(pdf, p, sg):
    if (pdf, p) not in cache:
        t = tempfile.mkdtemp(); subprocess.run(["pdftoppm", "-r", "200", "-f", str(p), "-l", str(p), "-gray", "-png", pdf, t + "/p"], check=True)
        cache[(pdf, p)] = cv2.imread(os.path.join(t, os.listdir(t)[0]), 0)
    img = cache[(pdf, p)]; s = 200 / 72; x0, x1, y = int(sg[0] * s), int(sg[1] * s), int(sg[2] * s)
    band = img[max(0, y - 4):y + 5, x0 + 10:x1 - 10]
    return float((band < 140).mean(axis=1).max()) if band.size else 0
bad = 0
for f in sorted(glob.glob(os.path.join(ROOT, "forms", (sys.argv[1] if len(sys.argv) > 1 else "*") + ".json"))):
    M = json.load(open(f, encoding="utf-8"))
    if "fields" not in M or M.get("form") not in R: continue
    e = R[M["form"]]; pdf = os.path.join(ROOT, (e.get("render") or e["original"])["file"])
    if not pdf.lower().endswith(".pdf") or not os.path.exists(pdf): continue
    for n, fl in M["fields"].items():
        segs = fl.get("segs", [])
        if len(segs) < 2: continue          # ช่องบรรทัดเดียวบนเส้นทึบ (เช่น ชื่อบนเส้นขีด) เป็นเรื่องปกติของบางแบบ
        ds = [dark(pdf, fl["p"], sg) for sg in segs]
        for sg, d in zip(segs, ds):
            if sg[1] - sg[0] > 300 and d > 0.9 and min(ds) < 0.8:
                bad += 1; print(M["form"], n, "หน้า", fl["p"], sg, "เส้นทึบปนในช่องไข่ปลา")
print("สงสัย", bad, "รายการ")
