#!/usr/bin/env python3
"""แผนที่ช่องบันทึกถ้อยคำพยานบุคคลของศาลแรงงานภาค ๙ (1 ม.ค. 2570) — ศาลให้เป็นไฟล์ Word สำหรับพิมพ์ต่อ จึงกรอกลงไฟล์ .docx โดยตรง
p = ลำดับย่อหน้าในไฟล์ของศาล · dots/tabs = ช่องว่างลำดับที่เท่าใดในย่อหน้า · after = ต่อท้ายคำที่ศาลพิมพ์ (ศาลไม่ได้เว้นช่องไว้)
ใช้: build_map_ws9.py <forms>"""
import sys, os, json, hashlib
OUT = sys.argv[1]; ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = {}
def f(k, label, p, **kw): F[k] = dict(label=label, p=p, **kw)
f("black_no", "คดีหมายเลขดำที่", 1, dots=0); f("black_year", "คดีดำ ปี (สองหลักท้าย หลัง 25)", 1, dots=1); f("written_at", "ทำที่", 2, dots=0)
f("day", "วันที่", 3, dots=0); f("month", "เดือน", 3, dots=1); f("year", "พ.ศ. (สองหลักท้าย หลัง ๒๕)", 3, dots=2)
f("plaintiff", "โจทก์", 4, tabs=0); f("defendant", "จำเลย", 6, tabs=0)
f("witness", "ข้าพเจ้า (ชื่อพยานผู้ให้ถ้อยคำ)", 7, tabs=0); f("age", "อายุ (ปี)", 7, tabs=1)
f("house_no", "อยู่บ้านเลขที่", 8, tabs=0); f("moo", "หมู่ที่ (ศาลไม่ได้เว้นช่องไว้ แทรกต่อท้ายคำ)", 8, after="หมู่ที่"); f("soi", "ตรอก/ซอย", 8, tabs=1); f("road", "ถนน", 8, tabs=2)
f("subdistrict", "ตำบล", 9, tabs=0); f("district", "อำเภอ", 9, tabs=1); f("province", "จังหวัด", 9, tabs=2)
f("relation", "ผู้ให้ถ้อยคำมีความเกี่ยวพันกับคู่ความ", 10, tabs=0)
f("drafter", "บันทึกฉบับนี้ ข้าพเจ้า … เป็นผู้สอบถามบันทึกและพิมพ์ (ชื่อทนายความ)", 16, dots=0)
f("lawyer_for", "ทนายฝ่ายใด: โจทก์ หรือ จำเลย (สคริปต์ขีดฆ่าอีกคำให้)", 16)
M = dict(form="lb9_witness_statement", title="บันทึกถ้อยคำพยานบุคคล", court="ศาลแรงงานภาค ๙", text_width=451.0, issues_p=[12, 13], role_p=16, keep_next=[14, 15, 16], fields=F, unfilled=[
    "ช่องลงชื่อผู้ให้ถ้อยคำและผู้สอบถาม เว้นไว้ให้ลงลายมือชื่อจริง",
    "บรรทัด ประเด็นที่ ๑ ประเด็นที่ ๒ และ ประเด็นที่ ฯลฯ ของศาล ถูกแทนด้วยประเด็นจริงตาม issues",
    "ถ้อยคำต้องมาจากพยานหรือผู้ใช้ ห้ามแต่ง · ประเด็นต้องเป็นประเด็นที่ศาลกำหนด",
    "ไฟล์ของศาลใช้ตัวอักษร TH SarabunIT๙ เครื่องที่ไม่มีตัวอักษรนี้ระยะบรรทัดจะเปลี่ยน"])
json.dump(M, open(os.path.join(OUT, "lb9_witness_statement.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
rp = os.path.join(OUT, "registry.json"); raw = open(rp, encoding="utf-8").read(); R = json.loads(raw)
p = "originals/labor-regions/r9_witness_statement.docx"
R["forms"] = [z for z in R["forms"] if z["id"] != M["form"]] + [{"id": M["form"], "court": M["court"], "title": M["title"], "status": "fill_docx",
    "note": "ฉบับของศาลแรงงานภาค ๙ (ไฟล์ของศาลลงวันที่ 11 ก.พ. 2565) · เป็นไฟล์ Word สำหรับพิมพ์ต่อ ผลลัพธ์เป็น .docx · แผนที่ช่อง 1 ม.ค. 2570 (tools/build_map_ws9.py) · ใช้เฉพาะศาลนี้",
    "original": {"url": "https://lbsklc.coj.go.th/th/content/category/detail/id/35/iid/280145", "file_url": "https://lbsklc.coj.go.th/th/file/get/file/20220211d41d8cd98f00b204e9800998ecf8427e100025.docx",
                 "fetched": "2027-01-01", "file": p, "sha256": hashlib.sha256(open(os.path.join(ROOT, p), "rb").read()).hexdigest()}, "map": M["form"] + ".json"}]
open(rp, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
