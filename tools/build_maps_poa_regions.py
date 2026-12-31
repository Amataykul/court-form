#!/usr/bin/env python3
"""แผนที่ช่องหนังสือมอบอำนาจของศาลแรงงานภาค ๑ และภาค ๗ (31 ธ.ค. 2569) — เทียบแล้วเป็นคนละแบบ จึงลงแยกและใช้เฉพาะศาลของตน
ใช้: build_maps_poa_regions.py <โฟลเดอร์ผล detect: r1.json r7.json> <forms>"""
import sys, os, json, hashlib, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, SIGN
DET, OUT = sys.argv[1:3]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEN = {"day", "month", "year", "age", "grantee_age", "moo", "grantee_moo", "black_no", "grantor_sign_name", "grantee_sign_name", "witness1_name", "witness2_name"}
for r in ("r1", "r7"):
    if not os.path.exists(os.path.join(DET, r + "_1.json")):
        shutil.copy(os.path.join(DET, r + ".json"), os.path.join(DET, r + "_1.json"))
AL = {"age": "อายุ (ปี)", "id": "บัตรประจำตัวประชาชนเลขที่", "id_expiry": "บัตรหมดอายุวันที่", "race": "เชื้อชาติ", "nationality": "สัญชาติ", "house_no": "อยู่บ้านเลขที่", "moo": "หมู่ที่",
      "soi": "ตรอก/ซอย", "road": "ถนน", "subdistrict": "ตำบล/แขวง", "district": "อำเภอ/เขต", "province": "จังหวัด", "phone": "โทรศัพท์"}


def who(x, pre, w, keys, ids, **kw):
    for k, i in zip(keys, ids):
        x.add(pre + k, f"{w} {AL[k]}", [i], **kw)


def names(x, segs, **kw):
    for k, l, s in zip(("grantor_sign_name", "grantee_sign_name", "witness1_name", "witness2_name"), ("ผู้มอบอำนาจ", "ผู้รับมอบอำนาจ", "พยานคนที่หนึ่ง", "พยานคนที่สอง"), segs):
        x.add(k, l + " (ชื่อในวงเล็บใต้เส้นลงชื่อ)", [s], **kw)


P = dict(pt=14)
x = Form(DET, OUT, "ศาลแรงงานภาค ๑", "lb1_poa", "r1", "originals/labor-regions/r1_poa.pdf", "หนังสือมอบอำนาจในการดำเนินคดี", 1, [595.3, 842.0], CEN)
y5 = x.seg(1, 5)[2]
x.add("written_at", "เขียนที่", [3], **P).add("day", "วันที่", [4], **P).add("month", "เดือน", [[287.4, 343.0, y5]], **P).add("year", "พ.ศ. (สี่หลัก)", [[357.0, 391.0, y5]], **P)
x.add("grantor", "โดยหนังสือฉบับนี้ข้าพเจ้า (ผู้มอบอำนาจ สองบรรทัด)", [6, 7], **P)
K = ["age", "id", "id_expiry", "house_no", "moo", "subdistrict", "district", "province", "phone"]
a8, a18 = x.seg(1, 8), x.seg(1, 18)      # เส้นอายุติดหางสระอุ วัดต่ำกว่าแนวจริง ใช้แนวของเส้นถัดไป
who(x, "", "ผู้มอบอำนาจ", K, [[a8[0] + 3, a8[1], x.seg(1, 9)[2]]] + list(range(9, 17)), **P)
x.add("grantee", "ขอมอบอำนาจให้ (ผู้รับมอบอำนาจ)", [17], **P)
who(x, "grantee_", "ผู้รับมอบอำนาจ", K, [[a18[0] + 3, a18[1], x.seg(1, 17)[2]]] + list(range(19, 27)), **P)
names(x, (29, 30, 33, 34), **P)
x.unfilled = [SIGN + " (ผู้มอบอำนาจ ผู้รับมอบอำนาจ พยานสองคน)", "ช่องติดอากรแสตมป์มุมขวาบน ผู้ใช้ติดเอง",
              "ศาลพิมพ์ขอบเขตอำนาจไว้หกข้อ ใช้ได้ทุกประเภทคดี (รวมแจ้งความ ถอนคำร้องทุกข์ รับเงิน บังคับคดี ตั้งตัวแทนช่วง) ไม่มีช่องเลขคดีและชื่อคู่ความ — ข้อใดไม่ประสงค์จะมอบ ต้องให้ผู้มอบขีดฆ่าและลงชื่อกำกับ ต้องบอกผู้ใช้",
              "แบบไม่มีช่องถนนและตรอก/ซอย ให้ใส่ต่อท้ายบ้านเลขที่หรือช่องหมู่ถ้าจำเป็น"]
x.write()

x = Form(DET, OUT, "ศาลแรงงานภาค ๗", "lb7_poa", "r7", "originals/labor-regions/r7_poa.pdf", "หนังสือมอบอำนาจ", 1, [595.3, 842.0], CEN)
x.add("written_at", "ทำที่ (สามบรรทัด)", [0, 1, 2], min_pt=12).add("day", "วันที่", [3]).add("month", "เดือน", [4]).add("year", "พุทธศักราช (สี่หลัก)", [5]).add("grantor", "โดยหนังสือฉบับนี้ ข้าพเจ้า (ผู้มอบอำนาจ)", [6])
K = ["age", "race", "nationality", "house_no", "moo", "soi", "road", "subdistrict", "district", "province", "phone"]
who(x, "", "ผู้มอบอำนาจ", K, range(7, 18)); x.add("grantee", "ขอมอบอำนาจให้ (ผู้รับมอบอำนาจ)", [18]); who(x, "grantee_", "ผู้รับมอบอำนาจ", K, range(19, 30))
x.add("black_no", "คดีหมายเลขดำที่ (เลขหลังอักษร ร ซึ่งศาลพิมพ์ไว้แล้ว)", [30]).add("black_year", "คดีหมายเลขดำ ปี (สองหลักท้าย หลัง ๒๕)", [31])
names(x, [[296.0, 446.0, y] for y in (655.0, 691.0, 727.5, 764.0)], pt=15)
x.unfilled = [SIGN + " (ผู้มอบอำนาจ ผู้รับมอบอำนาจ พยานสองคน)", "ศาลพิมพ์ชื่อ ศาลแรงงานภาค ๗ และขอบเขตอำนาจสามข้อไว้ ใช้เฉพาะคดีที่ระบุเลขดำ · ทนายความที่ผู้รับมอบตั้งไม่มีอำนาจวางเงิน จ่ายเงิน หรือรับเงินคืนจากเงินที่วางศาล",
              "ข้อความส่วนที่ไม่ใช้ ศาลให้ขีดฆ่าแล้วลงลายมือชื่อกำกับ"]
x.write()

rp = os.path.join(OUT, "registry.json"); TAIL = "\n" if open(rp, encoding="utf-8").read().endswith("\n") else ""; R = json.load(open(rp, encoding="utf-8"))
for fid, ct, tt, f, url, fu, dt in (
        ("lb1_poa", "ศาลแรงงานภาค ๑", "หนังสือมอบอำนาจในการดำเนินคดี", "r1_poa", "https://lblbrc.coj.go.th/th/content/category/detail/id/35/cid/2772/iid/505404",
         "https://lblbrc.coj.go.th/th/file/get/file/2025082199e87056f90d8eb27628403cff8fdb94102902.pdf", "ศาลลงรายการ 21 ส.ค. 2568"),
        ("lb7_poa", "ศาลแรงงานภาค ๗", "หนังสือมอบอำนาจ", "r7_poa", "https://lbkcbc.coj.go.th/th/content/category/detail/id/35/cid/9717/iid/305271",
         "https://lbkcbc.coj.go.th/th/file/get/file/202404196703c66f5c7b0ee5c2d37e3823cdde65111832.pdf", "ไฟล์ของศาลลงวันที่ 18 เม.ย. 2567")):
    p = f"originals/labor-regions/{f}.pdf"
    e = {"id": fid, "court": ct, "title": tt, "status": "fill", "note": f"ฉบับของ{ct} ({dt}) · แผนที่ช่อง 31 ธ.ค. 2569 (tools/build_maps_poa_regions.py) · คนละแบบกับของอีกภาคและของศาลแรงงานกลาง ใช้เฉพาะศาลนี้",
         "original": {"url": url, "file_url": fu, "fetched": "2026-12-31", "file": p, "sha256": hashlib.sha256(open(os.path.join(ROOT, p), "rb").read()).hexdigest()}, "map": fid + ".json"}
    R["forms"] = [y for y in R["forms"] if y["id"] != fid] + [e]
for y in R["forms"]:                    # ใบมอบอำนาจของศาลแรงงานกลางไม่ใช้กับภาคที่มีฉบับของตน
    if y["id"] == "lbc_power_of_attorney":
        y["not_for"] = {"ศาลแรงงานภาค ๑": "lb1_poa", "ศาลแรงงานภาค ๗": "lb7_poa"}
open(rp, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False, indent=1) + TAIL)
