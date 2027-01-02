#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""กรอกข้อความคดีลงบนแบบพิมพ์ต้นฉบับของศาล (ไม่วาดแบบขึ้นใหม่)

หลัก: แบบของศาลใดต้องใช้ไฟล์ของศาลนั้น — สคริปต์นี้เปิดไฟล์ PDF ที่ศาลเผยแพร่ (ตรวจ sha256 กับทะเบียน)
แล้วพิมพ์ข้อความทับเฉพาะในช่องกรอกตามแผนที่ช่องของแบบนั้น หน้าแบบเดิมไม่ถูกแตะ

ใช้:
  python3 court_original.py --list                       รายการแบบในทะเบียน แยกตามศาล
  python3 court_original.py --fields <รหัสแบบ>            ชื่อช่องของแบบ
  python3 court_original.py <spec.json> <out.pdf>         กรอกและตรวจ (ได้ <out>.png ไว้เปิดดูด้วย)

spec: {"form": "<รหัสแบบ>", "court": "<ชื่อศาล>", "fields": {"<ชื่อช่อง>": "<ข้อความ>", ...}}

ด่านตรวจหลังกรอก (ไม่ผ่านข้อใด ไม่เขียนไฟล์ผล):
  ๑ ไฟล์ต้นฉบับตรง sha256 ในทะเบียน      ๒ ชื่อศาลใน spec ตรงกับศาลเจ้าของแบบ
  ๓ ทุกช่องใน spec มีในแผนที่ช่อง          ๔ ข้อความไม่ล้นช่อง (ย่อได้ถึง ๑๑ pt)
  ๕ ข้อความทุกช่องอ่านกลับได้จากชั้นที่พิมพ์ทับ   ๖ ภาพนอกช่องกรอกเหมือนต้นฉบับทุกจุด
  ๗ ข้อความที่กรอกไม่ทับตัวพิมพ์เดิมของแบบ
  ๘ ตัวเลขที่กรอกเป็นเลขไทยทุกตัว เว้นอีเมล ที่อยู่เว็บ ชื่อบัญชีผู้ใช้ เลขหนังสือเดินทาง และเลขคดีของแบบที่พิมพ์ /25 เป็นเลขอารบิก
ต้องมี: playwright (chromium) · pypdf · poppler (pdftoppm pdftotext) · Pillow
"""
import sys, os, json, hashlib, subprocess, tempfile, argparse, unicodedata, re, html as _html

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import court_form as cf  # ฟอนต์ เลขไทย และชื่อศาล ใช้ชุดเดียวกับ court_form.py

# ที่เก็บทะเบียน แผนที่ช่อง และไฟล์ต้นฉบับ: ข้างสคริปต์ (repo) หรือ ../assets/court-forms (โครงของ skill) มิฉะนั้นดึงจากคลังมาเก็บแคช
ROOT = next((p for p in (HERE, os.path.join(HERE, "..", "assets", "court-forms"))
             if os.path.exists(os.path.join(p, "forms", "registry.json"))), HERE)
FORMS = os.path.join(ROOT, "forms")
RAW = "https://raw.githubusercontent.com/Amataykul/court-form/main/"
CACHE = cf.CACHE
MIN_PT = 11          # ต่ำกว่านี้อ่านยาก — ล้นแล้วให้ผู้ใช้ย่อข้อความหรือทำเอกสารแนบ
BODY_MIN_PT = 14     # ช่องเนื้อความหลายบรรทัด (สามบรรทัดขึ้นไป หรือมีช่องต่อ "next"): ไม่ย่อต่ำกว่านี้ — ไม่พอให้ไหลไปช่องต่อ หรือไม่ผ่าน
SMALL_NOTE_PT = 14   # ช่องบรรทัดเดียวที่ถูกย่อต่ำกว่านี้ พิมพ์คำแนะนำให้ใช้คำย่อ
BASE_UP = 2.0        # ฐานตัวอักษรอยู่เหนือเส้นไข่ปลา (pt)
PAD_ABOVE, PAD_BELOW, PAD_X = 19.0, 7.0, 4.0   # กรอบที่ยอมให้ภาพต่างจากต้นฉบับรอบช่องที่กรอก (pt)
# เลขไทยเท่านั้น (กติกาเจ้าของ 25 ธ.ค. 2569): ตัวเลขทุกตัวที่ระบบกรอกเป็นเลขไทย เว้น อีเมล ที่อยู่เว็บ ชื่อบัญชีผู้ใช้ (ไลน์ไอดี)
# และเลขหนังสือเดินทาง (คงตามเล่ม) · "raw" ในแผนที่ช่องตั้งได้เฉพาะช่องอีเมลและไลน์ไอดี — โทรศัพท์ โทรสาร เลขบัตร เลขทะเบียน เลขใบอนุญาต ห้ามตั้ง
RAW_OK = re.compile(r"(^|_)(email|line_id|email_addr)$")
TH2AR = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
# คำนำหน้าที่แบบพิมพ์ไว้หน้าช่องชื่อ ("after_title" ในแผนที่ช่อง): ตัดออกเมื่อตามด้วยเว้นวรรค พยัญชนะ หรือสระหน้า (ไม่ตัดคำอย่าง นายิกา)
TITLE_RE = re.compile(r"(นางสาว|น\.ส\.|นาย|นาง)\s*(?=[ก-ฮเแโใไ])")
TITLE_FULL = {"น.ส.": "นางสาว"}


def registry():
    p = os.path.join(FORMS, "registry.json")
    if not os.path.exists(p):            # รันจากสคริปต์ที่ดึงมาเดี่ยว ๆ — ดึงทะเบียนจากคลัง
        import urllib.request
        p = os.path.join(CACHE, "forms", "registry.json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        urllib.request.urlretrieve(RAW + "forms/registry.json", p)
    return json.load(open(p, encoding="utf-8"))


def _src_line(o):
    """บรรทัดที่มาของไฟล์ต้นฉบับหนึ่งไฟล์ + รายการที่ขาด"""
    lack = [k for k in ("fetched", "sha256") if not o.get(k)]
    if not (o.get("url") or o.get("source")):
        lack.append("ที่มา")
    where = o.get("file_url") or o.get("url") or o.get("source")
    return (f'{o.get("file", "")} · ที่มา: {where} · ดึงเมื่อ {o.get("fetched", "-")} · sha256 {o.get("sha256", "-")}', lack)


def list_sources():
    """ทะเบียนที่มาของไฟล์ต้นฉบับทุกไฟล์ในระบบ — ตรวจ sha256 กับไฟล์จริงเมื่อมีไฟล์ในเครื่อง"""
    bad = []
    seen = set()

    def check(label, o):
        line, lack = _src_line(o)
        fp = os.path.join(ROOT, o.get("file", ""))
        if o.get("file"):
            seen.add(o["file"])
            if os.path.exists(fp) and o.get("sha256") and hashlib.sha256(open(fp, "rb").read()).hexdigest() != o["sha256"]:
                lack.append("sha256 ไม่ตรงกับไฟล์")
        print(f'  {label:34s} {line}' + (f'  ** ขาด: {", ".join(lack)}' if lack else ""))
        if lack:
            bad.append(label)

    for e in registry()["forms"]:
        o = e.get("original", {})
        if not o.get("file"):
            print(f'  {e["id"]:34s} (ไม่เก็บไฟล์ในคลัง) · ที่มา: {o.get("url") or o.get("source") or "-"} · ตรวจเมื่อ {o.get("fetched", "-")}')
            if not (o.get("url") or o.get("source")):
                bad.append(e["id"])
            continue
        check(e["id"], o)
        for x in o.get("also", []):
            seen.add(x)
        r = e.get("render")
        if r and r.get("file"):
            seen.add(r["file"])
            print(f'  {"":34s} ↳ {"PDF ที่ปรับจากไฟล์ข้างบน" if r.get("adjusted") else "PDF ที่แปลงจากไฟล์ข้างบน"}: {r["file"]} · sha256 {r.get("sha256", "-")} · {r.get("made", "")[:60]}')
    sp = os.path.join(FORMS, "sources_coj.json")
    if os.path.exists(sp):
        J = json.load(open(sp, encoding="utf-8"))
        print("แบบทั่วไปของศาลยุติธรรม (ฐานของ court_form.py)")
        for f in J["files"]:
            check(f["no"] + " " + ",".join(f["used_by"]), f)
        for q in J.get("pending", []):
            print(f'  {q["no"]} [{",".join(q["used_by"])}] ยังไม่มีไฟล์ของศาล — {q["reason"]}')
    odir = os.path.join(ROOT, "originals")
    if os.path.isdir(odir):
        for d, _, fs in os.walk(odir):
            for x in fs:
                rel = os.path.relpath(os.path.join(d, x), ROOT).replace(os.sep, "/")
                if rel not in seen:
                    print(f'  ** ไฟล์ไม่มีในทะเบียน: {rel}')
                    bad.append(rel)
    print(f'ไฟล์ที่ไม่มีที่มาหรือข้อมูลไม่ครบ: {len(bad)}')
    return 1 if bad else 0


def entry(form_id):
    for e in registry()["forms"]:
        if e["id"] == form_id:
            return e
    return None


# แบบของศาลแรงงานที่แต่ละภาคพิมพ์ไม่เหมือนกัน (ผู้ใช้กำหนด 31 ธ.ค. 2569: มีหลายแบบ ต้องเรียกให้ถูกศาล) — ใช้รหัสกลางแล้วสคริปต์เลือกจาก court
LABOR_PICK = {
    "labor_poa": {"name": "หนังสือมอบอำนาจ", "map": {1: "lb1_poa", 2: "lb2_poa", 5: "lb5_poa", 6: "lb6_poa", 7: "lb7_poa", 8: "lb8_poa"}, "other": "lbc_power_of_attorney"},
    # ศาลแรงงานกลางมีไฟล์ แต่พิมพ์เหตุโควิดไว้ (original_only) · ภาคอื่นไม่พบว่าลงฉบับของตน (1 ม.ค. 2570)
    "labor_ehearing": {"name": "คำร้องขอพิจารณาคดีทางอิเล็กทรอนิกส์", "map": {3: "lb3_ehearing", 5: "lb5_ehearing", 7: "lb7_ehearing"}, "other": None,
                       "none": 'ใช้ court_form.py "form": "request" แบบ (๗) เขียนเหตุจริง โปรแกรม อุปกรณ์ เครือข่ายอินเทอร์เน็ต สถานที่ และช่องทางติดต่อ ลงในเนื้อความ (ไฟล์ของศาลแรงงานกลางพิมพ์เหตุการแพร่ระบาดของโควิดไว้ ไม่ตรงเหตุปัจจุบัน)'},
    # ถ้อยคำเดียวกันในกลาง ๒ ๕ ๗ ๘ แต่แต่ละศาลพิมพ์ชื่อศาลหรือตราครุฑต่างกัน · ภาค ๙ คนละแบบ (ไฟล์ Word) · ภาค ๑ ลง (๒๑ ทวิ) ภาค ๓ ๔ ๖ ไม่พบว่าลง (1 ม.ค. 2570)
    "labor_witness_statement": {"name": "บันทึกถ้อยคำพยานบุคคล", "map": {0: "lbc_witness_statement", 2: "lb2_witness_statement", 5: "lb5_witness_statement", 7: "lb7_witness_statement", 8: "lb8_witness_statement", 9: "lb9_witness_statement"}, "other": None,
                                "none": 'ใช้ court_form.py "form": "witness_statement" แบบ (๒๑ ทวิ) ฉบับทั่วไป'},
    # ศาลแรงงานกลางฉบับเดียว · ภาค ๒ แยกสองฉบับ (สำนวนหลัก สำนวนพ่วง) จึงเลือกแทนผู้ใช้ไม่ได้ ไม่อยู่ในตารางนี้
}
LABOR_FAMILY = {f: g for g, d in LABOR_PICK.items() for f in [g, d["other"], *d["map"].values()] if f}


def labor_pick(form, court):
    """(รหัสแบบ, ชื่อศาลเต็ม) ตามศาลแรงงานที่จะยื่น — ระบุรหัสของศาลอื่นมา ให้หยุดและบอกรหัสที่ถูก"""
    g = LABOR_FAMILY[form]
    d = LABOR_PICK[g]
    c = cf.th_text(re.sub(r"\s+", " ", str(court or "")).strip())
    m = re.search(r"แรงงานภาค\s*([๑-๙])(?![๐-๙])", c)
    if not m and not re.search(r"แรงงานกลาง", c):
        raise SystemExit(f'{d["name"]}ของศาลแรงงานมีหลายแบบ ต้องระบุ "court" ให้ชัด เช่น ศาลแรงงานกลาง หรือ ศาลแรงงานภาค ๕ — spec ระบุ "{court or ""}" · ไม่รู้ว่ายื่นศาลใด ให้ถามผู้ใช้ ห้ามเดา')
    n = "๐๑๒๓๔๕๖๗๘๙".index(m.group(1)) if m else 0
    full = f"ศาลแรงงานภาค {m.group(1)}" if m else "ศาลแรงงานกลาง"
    want = d["map"].get(n, d["other"])
    if want is None:
        raise SystemExit(f'{full} ไม่มี{d["name"]}ฉบับที่กรอกได้ — {d["none"]}')
    if form not in (g, want):
        raise SystemExit(f'แบบ {form} ไม่ใช่{d["name"]}ของ{full} — ต้องใช้ {want} (หรือใส่ "form": "{g}" ให้สคริปต์เลือกจาก court เอง)')
    return want, full


# ---------- แบบที่ศาลให้เป็นไฟล์ Word สำหรับพิมพ์ต่อ (status fill_docx) — กรอกลงไฟล์ .docx ของศาลโดยตรง ผลเป็น .docx ----------
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_w = lambda t: "{%s}%s" % (W_NS, t)


def _ptext(p):
    """[(อักษร, run, ลูกของ run, ตำแหน่ง)] ของย่อหน้า — นับเฉพาะ w:t และ w:tab ไม่แตะรูปวาด"""
    out = []
    for r in p.findall(_w("r")):
        for c in r:
            if c.tag == _w("t"):
                out += [(ch, r, c, i) for i, ch in enumerate(c.text or "")]
            elif c.tag == _w("tab"):
                out.append(("\t", r, c, 0))
    return out


def _mk_run(like, text, strike=False, dotted=True):
    import copy
    from lxml import etree
    r = etree.Element(_w("r"))
    rp = like.find(_w("rPr"))
    rp = copy.deepcopy(rp) if rp is not None else etree.Element(_w("rPr"))
    r.append(rp)
    for t in ("u", "strike"):
        for x in rp.findall(_w(t)): rp.remove(x)
    def put(tag, before, **kw):
        el = etree.Element(_w(tag))
        for k, v in kw.items(): el.set(_w(k), v)
        i = next((n for n, x in enumerate(rp) if etree.QName(x).localname in before), len(rp))
        rp.insert(i, el)
    if strike: put("strike", ("dstrike", "outline", "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "color", "spacing", "w", "kern", "position", "sz", "szCs", "highlight", "u", "cs", "lang"))
    if dotted: put("u", ("effect", "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath"), val="dotted")
    for part in re.split(r"(\t)", text):
        if part == "\t":
            r.append(etree.Element(_w("tab")))
        elif part:
            t = etree.SubElement(r, _w("t")); t.text = part
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    return r


def _replace(p, a, b, new):
    """แทนอักษรช่วง [a, b) ของย่อหน้าด้วย run ใหม่ (รายการ) โดยไม่แตะข้อความนอกช่วง"""
    import copy
    ch = _ptext(p)
    first = ch[a][1] if a < len(ch) else ch[-1][1]
    if a == b:                       # แทรกหน้าอักษรตัวที่ a
        first = ch[a - 1][1]
    # แบ่ง run ที่คร่อมขอบช่วงให้ขาดพอดี
    def split(at):
        c = _ptext(p)
        if at <= 0 or at >= len(c) or c[at][1] is not c[at - 1][1]: return
        r, node, i = c[at][1], c[at][2], c[at][3]
        r2 = copy.deepcopy(r)
        k = list(r).index(node)
        kids, kids2 = list(r), list(r2)
        for x in kids2[:k]:
            if x.tag != _w("rPr"): r2.remove(x)
        for x in kids[k + 1:]: r.remove(x)
        if node.tag == _w("t") and i:
            kids2[k].text = node.text[i:]; node.text = node.text[:i]
            for t in (node, kids2[k]): t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        else:
            r.remove(node)
        r.addnext(r2)
    split(b); split(a)
    c = _ptext(p)
    if a == b:
        anchor = c[a - 1][1]
        for n in reversed(new): anchor.addnext(n)
        return
    runs = []
    for x in c[a:b]:
        if x[1] not in runs: runs.append(x[1])
    prev = runs[0]
    for n in new: prev.addprevious(n)
    for r in runs:
        for x in list(r):
            if x.tag in (_w("t"), _w("tab")): r.remove(x)
        if all(x.tag == _w("rPr") for x in r): r.getparent().remove(r)


# ช่องที่ไม่มีข้อมูลใส่ - ทุกแบบ (ผู้ใช้กำหนด 1 ม.ค. 2570): ที่อยู่ ข้อมูลบุคคล บรรทัดที่สองของชื่อ และรายการเงินหรือคำขอที่ไม่ได้ใช้
# คงว่างไว้: ช่องลายมือชื่อ ช่องที่เขียนด้วยมือ ช่องที่ศาลหรือเจ้าหน้าที่กรอก (วันที่ยื่น เลขคดีแดง วันนัด กำหนดส่ง ใบรับหมาย) ช่องกา ช่องตัวเลข ๑๓ หลัก
# และช่องสาระสำคัญที่ขาดแล้วต้องถามผู้ใช้ (ชื่อคู่ความ อำนาจทนายความ วงเงินประกัน ข้อหา คำขอหลัก) — ใส่ - แทนไม่ได้ ระบบรายงานเป็นช่องที่ยังว่าง
DASH_RE = re.compile(r"(.*?_)?(house_no|moo|road|soi|near|subdistrict|district|province|postcode|phone|fax|email|line_id|race|nationality|"
                     r"occupation|age|birth_date|birth_day|birth_month|birth_year|birth|work|workplace|work_phone|workplace_phone|id_expiry|position|unit|education)")
DASH_SKIP = re.compile(r"(contact|mediation|court|program|link|composer)_")
DASH_CLAIM = re.compile(r"(annual_leave|holiday_ot|holiday_pay|overtime|deposit|notice_pay|provident|severance|unfair_damages|wage|tort)_baht|pay_\w+|"
                        r"cut_wage|contract|dismiss|punish|employment|homework|lra|ssa|wca|revoke|revoke_and|revoke_more|tort_more|lpa_more|other|law_other_text|req_\w+_(text|more)")
DASH_KEEP_LABEL = re.compile(r"ลงชื่อ|ลายมือ|ศาลใช้|เขียนเอง|ผู้พิพากษา|เจ้าหน้าที่|เจ้าพนักงาน|เว้นว่าง|ใช้เมื่อ|กรอกเมื่อ|ขีดฆ่า|ของศาล")


DASH_WHOLE = []                                  # ชุดข้อมูลบุคคลที่ไม่มีข้อมูลเลย (ป้ายช่องแรกของชุด)


def dash_empty(M, raw, leave, drop_pages=()):
    """เติม - ในช่องที่ไม่มีข้อมูล คืนรายชื่อช่องที่เติม · leave = "leave_blank" ใน spec (ช่องที่ผู้ใช้จะเขียนเอง)
    ข้อมูลบุคคลที่ขาดทั้งชุดก็ใส่ - (ผู้ใช้กำหนด 2 ม.ค. 2570) แล้วเตือนให้ถามผู้ใช้ · รายการเงินหรือคำขอที่ไม่ได้กรอกเลยสักช่อง คงว่างไว้และรายงาน เพราะเป็นคำขอหลัก"""
    F, full = M["fields"], lambda k: str(raw.get(k) or "").strip() not in ("", "-")
    group, todo = {}, []
    for k, f in F.items():
        m = DASH_RE.fullmatch(k)
        if f.get("dash"):
            todo.append(k)
        elif DASH_KEEP_LABEL.search(f.get("label", "")) and k != "court_province":
            continue
        elif DASH_CLAIM.fullmatch(k):
            group.setdefault("*claim", []).append(k)
        elif m and not DASH_SKIP.match(k):
            group.setdefault(re.sub(r"workplace_$", "", m.group(1) or ""), []).append(k)
        elif k.endswith("_count") and "กับพวก" in f.get("label", "") and any(full(k[:-6] + x) for x in ("_name", "")):
            todo.append(k)                                     # คู่ความคนเดียว: กับพวก รวม - คน
        elif k == "court_province":
            todo.append(k)                                     # ไม่ได้ยื่นผ่านศาลจังหวัด
        elif k.endswith("_2") and k[:-2] in F and "บรรทัดที่สอง" in f.get("label", "") and full(k[:-2]):
            todo.append(k)
        elif re.fullmatch(r"prayer_[2-9]", k) and full("prayer_1"):
            todo.append(k)                                     # คำขอท้ายคำฟ้อง: ข้อที่ไม่ได้ใช้
        elif k in ("cash_baht", "cash_text") and full("collateral") and not full("cash_baht"):
            todo.append(k)                                     # (๕๘) ข้อ ๓ วางหลักทรัพย์อย่างเดียว ไม่มีเงินสด
        elif k == "collateral" and full("cash_baht"):
            todo.append(k)
        elif k.endswith("_satang") and full(k[:-7] + "_baht"):
            todo.append(k)
    live = {g for g, ks in group.items() if g != "*claim" or any(full(k) for k in ks)}
    DASH_WHOLE[:] = [(F[ks[0]].get("label") or ks[0]) for g, ks in group.items() if g != "*claim" and len(ks) > 2 and not any(full(k) or k in leave for k in ks)]
    done = []
    for k in [k for g, ks in group.items() if g in live for k in ks] + todo:
        f = F[k]
        if str(raw.get(k) or "").strip() or k in leave or f.get("p", 1) in drop_pages or f.get("kind", "text") != "text" \
                or any(x in f for x in ("same", "default", "auto", "compose", "fixed", "copy")) or f.get("court_use"):
            continue
        raw[k] = "-"
        done.append(k)
    for k, f in F.items():
        if str(raw.get(k) or "").strip() == "-" and f.get("segs") and "_body" not in k:
            f["segs"], f["align"] = f["segs"][:1], "center"       # ช่องหลายบรรทัดใส่ - บรรทัดแรก
    return done


NAME_TWO = re.compile(r"client|to|name|[pd]_name|grantor|grantee|third_party|guide")


TIGHTENED = []


def tight_phone(M, raw):
    """เลขโทรศัพท์ในช่องที่แคบจนต้องย่อต่ำกว่า ๑๔ pt: เขียนติดกัน ไม่เว้นวรรค ให้ตัวเลขใหญ่ขึ้น"""
    from PIL import ImageFont
    font, pt = ImageFont.truetype(os.path.join(cf.font_dir(), "THSarabunNew.ttf"), 160), float(M.get("font_pt", 16))
    for k, f in M["fields"].items():
        v = str(raw.get(k) or "").strip()
        if k.endswith("phone") and f.get("segs") and re.fullmatch(r"[๐-๙0-9][๐-๙0-9 \-]+", v):
            x0, x1, _ = f["segs"][0]
            if font.getlength(cf.th_text(v)) * 14 / 160 > x1 - x0 - 6:
                raw[k] = re.sub(r"[ \-]", "", v)
                if raw[k] != v:
                    TIGHTENED.append(f"{f.get('label', k)} {cf.th_text(v)} → {cf.th_text(raw[k])}")


def dash_name_line2(M, raw):
    """ช่องชื่อที่ศาลเว้นไว้สองบรรทัดเป็นช่องเดียวกัน ชื่อลงบรรทัดแรกพอ → บรรทัดที่สองใส่ - (ผู้ใช้กำหนด 1 ม.ค. 2570)"""
    from PIL import ImageFont
    font, pt = ImageFont.truetype(os.path.join(cf.font_dir(), "THSarabunNew.ttf"), 160), float(M.get("font_pt", 16))
    for k, f in list(M["fields"].items()):
        v = str(raw.get(k) or "").strip()
        if not NAME_TWO.fullmatch(k) or len(f.get("segs") or []) != 2 or v in ("", "-") or "\n" in v or k + "_line2" in M["fields"] \
                or any(x in f for x in ("same", "alt_segs", "court_use")):
            continue
        x0, x1, _ = f["segs"][0]
        if font.getlength(cf.th_text(v)) * pt / 160 <= x1 - x0 - 6:
            M["fields"][k + "_line2"] = dict(label=f.get("label", "") + " บรรทัดที่สอง", p=f.get("p", 1), segs=f["segs"][1:], align="center")
            f["segs"] = f["segs"][:1]
            raw[k + "_line2"] = "-"


def fill_docx(e, S, out):
    """กรอกลงไฟล์ .docx ของศาล: แผนที่ช่องบอกย่อหน้า (p) และช่องว่างลำดับที่ k (dots = จุดไข่ปลา · tabs = เส้นประจากแท็บ · after = ต่อท้ายคำที่ศาลพิมพ์)"""
    import zipfile, copy
    try:
        from lxml import etree
    except ImportError:
        raise SystemExit("แบบนี้เป็นไฟล์ Word ต้องมี lxml — ติดตั้งด้วย pip install lxml --break-system-packages แล้วรันใหม่")
    from PIL import ImageFont
    if not out.lower().endswith(".docx"):
        raise SystemExit(f'แบบ {e["id"]} ศาลให้เป็นไฟล์ Word สำหรับพิมพ์ต่อ ผลลัพธ์ต้องเป็น .docx — เปลี่ยนชื่อไฟล์ผลเป็นนามสกุล .docx')
    M, src = load_map(e), original_path(e)
    F, raw, errors = M["fields"], dict(S.get("fields", {})), []
    issues = S.get("issues") or []
    if not isinstance(issues, list) or not issues or not all(isinstance(x, str) and x.strip() for x in issues):
        errors.append('ต้องมี "issues": ["ถ้อยคำประเด็นที่ ๑", "ถ้อยคำประเด็นที่ ๒", …] — ประเด็นต้องเป็นประเด็นที่ศาลกำหนด ได้จากผู้ใช้หรือรายงานกระบวนพิจารณา ห้ามคิดเอง')
        issues = []
    dashed = dash_empty(M, raw, S.get("leave_blank") or [])
    vals = {}
    for k, v in raw.items():
        if k not in F: errors.append(f'ไม่มีช่อง "{k}" ในแบบ {e["id"]} (ดูชื่อช่องด้วย --fields {e["id"]})')
        elif str(v or "").strip(): vals[k] = re.sub(r"\s+", " ", cf.th_text(v).translate(cf.UNPUA)).strip()
    role = vals.pop("lawyer_for", "")
    if role and role not in ("โจทก์", "จำเลย"): errors.append('"lawyer_for" ต้องเป็น โจทก์ หรือ จำเลย (ผู้สอบถามเป็นทนายฝ่ายใด)')
    issues = [cf.th_text(x).translate(cf.UNPUA).strip() for x in issues]
    for k, v in list(vals.items()) + [(f"issues[{i}]", x) for i, x in enumerate(issues)]:
        if re.search(r"[0-9]", cf.KEEP_ARABIC.sub("", v)): errors.append(f'"{k}" ยังมีเลขอารบิก')
    if errors: raise SystemExit("คำเตือน — ต้องแก้ก่อน:\n  - " + "\n  - ".join(errors))
    zin = zipfile.ZipFile(src)
    root = etree.fromstring(zin.read("word/document.xml"))
    body = root.find(_w("body"))
    P = body.findall(_w("p"))
    before = ["".join(c[0] for c in _ptext(p)) for p in P]
    font = ImageFont.truetype(os.path.join(cf.font_dir(), "THSarabunNew.ttf"), 170)       # ๑๗ pt ตามไฟล์ของศาล
    tw = lambda t: font.getlength(t) / 10.0
    TAB = 36.0
    def adv(x, t):
        for part in re.split(r"(\t)", t):
            x = (int(x / TAB + 1e-6) + 1) * TAB if part == "\t" else x + tw(part)
        return x
    def ind(p):
        i = p.find(_w("pPr")).find(_w("ind")) if p.find(_w("pPr")) is not None else None
        g = lambda k: int(i.get(_w(k), 0)) / 20.0 if i is not None else 0.0
        return g("left") + g("firstLine"), M["text_width"] - g("right")
    # กรอกจากช่องท้ายย่อหน้าขึ้นมา ตำแหน่งช่องก่อนหน้าจึงไม่เลื่อน
    jobs = {}
    for k, f in F.items():
        if k in vals: jobs.setdefault(f["p"], []).append((k, f))
    PAT = {"dots": r"\.{4,}", "tabs": r"[ \t]*\t[ \t]*"}
    for pi, js in jobs.items():
        p, t = P[pi], before[pi]
        spans = []
        for k, f in js:
            if "after" in f:
                i = t.index(f["after"]) + len(f["after"]); spans.append((i, i, k, "after"))
            else:
                kind = "dots" if "dots" in f else "tabs"
                m = list(re.finditer(PAT[kind], t))[f[kind]]; a = m.start()
                if kind == "tabs":                            # ช่องว่างจัดระยะที่ไม่ขีดเส้นใต้ ไม่ใช่ช่องกรอก
                    ch = _ptext(p)
                    while a < m.end() - 1 and ch[a][1].find(_w("rPr") + "/" + _w("u")) is None: a += 1
                spans.append((a, m.end(), k, kind))
        spans.sort()
        x0, right = ind(p)
        x, new, pos = x0, [], 0
        for a, b, k, kind in spans:                       # คำนวณแท็บให้คำถัดไปอยู่แนวเดิมของศาล
            x = adv(x, t[pos:a]); v = " " + vals[k] + " "
            if kind == "tabs":
                end = adv(adv(x0, t[:a]), t[a:b])
                x = adv(x, v)
                while x < end - 0.5: v += "\t"; x = adv(x, "\t")
            else:
                x += tw(v)
            new.append((a, b, k, v)); pos = b
        x = adv(x, t[pos:].rstrip())
        if "dots" not in {s[3] for s in spans} and x > right + 1:
            errors.append(f'บรรทัดที่มีช่อง {" · ".join(s[2] for s in spans)} ยาวเกินหน้ากระดาษราว {x - right:.0f} pt — ย่อข้อความในช่องเหล่านี้')
        for a, b, k, v in reversed(new):
            like = _ptext(p)[a if a < b else a - 1][1]
            _replace(p, a, b, [_mk_run(like, v)])
    if errors: raise SystemExit("คำเตือน — ต้องแก้ก่อน:\n  - " + "\n  - ".join(errors))
    if role:
        p = P[M["role_p"]]; w_ = "ทนายจำเลย" if role == "โจทก์" else "ทนายโจทก์"
        t = "".join(c[0] for c in _ptext(p)); i = t.index(w_)
        _replace(p, i, i + len(w_), [_mk_run(_ptext(p)[i][1], w_, strike=True, dotted=False)])
    # ประเด็น: แทนบรรทัดประเด็นเปล่าของศาลด้วยประเด็นจริง ใช้ย่อหน้าและตัวอักษรเดียวกับของศาล
    q = P[M["issues_p"][0]]
    like = _ptext(q)[0][1]
    made = []
    for i, x in enumerate(issues):
        for j, ln in enumerate(l.strip() for l in x.split("\n") if l.strip()):
            n = etree.Element(_w("p")); pp = copy.deepcopy(q.find(_w("pPr"))); n.append(pp)
            jc = pp.find(_w("jc"))
            if jc is not None: jc.set(_w("val"), "both")    # thaiDistribute ยืดบรรทัดสุดท้ายใน Word
            n.append(_mk_run(like, (f"ประเด็นที่ {cf.th_text(i + 1)}. " if j == 0 else "") + ln))
            q.addprevious(n); made.append(n)
    for i in M["issues_p"]: P[i].getparent().remove(P[i])
    for n in [made[-1]] + [P[i] for i in M["keep_next"]]:    # ถ้อยคำท้ายสุด คำรับรอง และลายมือชื่ออยู่หน้าเดียวกัน
        pp = n.find(_w("pPr"))
        if pp.find(_w("keepNext")) is None:
            pp.insert(1 if pp.find(_w("pStyle")) is not None else 0, etree.Element(_w("keepNext")))
    data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    tmp = out + ".part"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n in zin.namelist(): z.writestr(n, data if n == "word/document.xml" else zin.read(n))
    # ด่านตรวจ: อ่านกลับ — ค่าทุกช่องอยู่ครบ · ข้อความที่ศาลพิมพ์ไว้ไม่หายไม่เปลี่ยน · ส่วนอื่นของไฟล์เหมือนต้นฉบับทุกไบต์
    zc = zipfile.ZipFile(tmp)
    PP = etree.fromstring(zc.read("word/document.xml")).find(_w("body")).findall(_w("p"))
    lo, hi = M["issues_p"][0], M["issues_p"][-1] + 1
    keep_new = PP[:lo] + PP[lo + len(made):]
    keep_old = before[:lo] + before[hi:]
    sq = lambda t: re.sub(r"\s+|\.{3,}", "", t)
    bad = [] if len(keep_new) == len(keep_old) else ["จำนวนย่อหน้าไม่ตรง"]
    for i, (n, o) in enumerate(zip(keep_new, keep_old)):
        oi = i if i < lo else i + hi - lo
        t = "".join(c[0] for c in _ptext(n))
        for k, f in sorted(((k, f) for k, f in F.items() if f["p"] == oi and k in vals), key=lambda y: -len(vals[y[0]])):
            if " " + vals[k] + " " not in t: bad.append(f"ช่อง {k} อ่านกลับไม่พบ")
            t = t.replace(" " + vals[k] + " ", " ", 1)
        if sq(t) != sq(o): bad.append(f'ข้อความที่ศาลพิมพ์ไว้เปลี่ยน: "{o.strip()[:40]}"')
    txt = ["".join(c[0] for c in _ptext(p)) for p in PP[lo:lo + len(made)]]
    want = [(f"ประเด็นที่ {cf.th_text(i + 1)}. " if j == 0 else "") + l for i, x in enumerate(issues) for j, l in enumerate(y.strip() for y in x.split("\n") if y.strip())]
    if txt != want: bad.append("ถ้อยคำในประเด็นอ่านกลับไม่ตรง")
    bad += [f"ส่วนประกอบ {n} เปลี่ยน" for n in zin.namelist() if n != "word/document.xml" and zin.read(n) != zc.read(n)]
    zc.close()
    if bad:
        os.remove(tmp); raise SystemExit("ด่านตรวจไม่ผ่าน ไม่เขียนไฟล์:\n  - " + "\n  - ".join(bad))
    os.replace(tmp, out)
    print(f'แบบ: {e["title"]} · {e["court"]}\nต้นฉบับ: {e["original"]["file"]} · ดึงจากเว็บไซต์ศาลเมื่อ {thai_date(e["original"]["fetched"])} · sha256 {e["original"]["sha256"][:16]}… ตรงทะเบียน')
    print(f"กรอก {len(vals) + bool(role)} ช่อง · {len(issues)} ประเด็น · ด่านตรวจผ่านครบ (อ่านกลับได้ทุกช่อง · ข้อความที่ศาลพิมพ์ไว้คงเดิม · ส่วนอื่นของไฟล์เหมือนต้นฉบับ)")
    empty = [f'{k} ({f["label"]})' for k, f in F.items() if k not in vals and k != "lawyer_for"] + ([] if role else ["lawyer_for (ทนายฝ่ายใด)"])
    if dashed:
        if DASH_WHOLE: print("คำเตือน (ต้องบอกผู้ใช้): ข้อมูลบุคคลต่อไปนี้ไม่มีเลยทั้งชุด จึงใส่ - ทุกช่อง: " + " · ".join(DASH_WHOLE) + " — ให้ผู้ใช้ตรวจว่ามีข้อมูลจริงหรือไม่ โดยเฉพาะที่อยู่ของจำเลยซึ่งใช้ส่งหมาย")
        print(f"หมายเหตุ: ไม่มีข้อมูล ใส่ - แล้ว {len(dashed)} ช่อง: " + " · ".join(f'{k} ({F[k]["label"]})' for k in dashed) + " — ต้องบอกผู้ใช้ ช่องใดมีข้อมูลจริงให้ใส่แทน")
    if empty: print("ช่องที่ยังว่าง: " + " · ".join(empty))
    print("ส่วนที่ระบบไม่กรอก/ข้อควรรู้ของแบบ: " + " · ".join(M["unfilled"]))
    print(f"เขียน {out} — เป็นไฟล์ Word ให้ผู้ใช้เปิดตรวจและพิมพ์แก้ต่อได้ (แปลงเป็นภาพตรวจด้วย soffice ได้ แต่ระยะบรรทัดอาจต่างจาก Word)")
    return 0


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def original_path(e, key="original"):
    """ไฟล์ต้นฉบับ: ข้างสคริปต์ → แคช → ดึงจากคลัง แล้วตรวจ sha256 ทุกครั้ง
    key="render" = PDF ที่แปลงจากไฟล์ Word ของศาลด้วย Microsoft Word (แบบที่ศาลเผยแพร่เป็น .doc) ใช้เป็นฐานกรอก
    ส่วน --original ยังคัดไฟล์ .doc ของศาลเสมอ"""
    rel = e[key]["file"]
    cands = [os.path.join(ROOT, rel), os.path.join(CACHE, rel)]
    p = next((c for c in cands if os.path.exists(c)), None)
    if p is None:
        import urllib.request, urllib.parse
        p = cands[1]
        os.makedirs(os.path.dirname(p), exist_ok=True)
        urllib.request.urlretrieve(RAW + urllib.parse.quote(rel), p)
    got = sha256(p)
    if got != e[key]["sha256"]:
        raise SystemExit(f"ไฟล์ต้นฉบับ {rel} ไม่ตรงกับทะเบียน (sha256 {got[:12]}… ≠ {e['original']['sha256'][:12]}…) — ห้ามใช้ ให้ดึงใหม่จากเว็บไซต์ศาล")
    return p


def load_map(e):
    p = os.path.join(FORMS, e["map"])
    if not os.path.exists(p):
        import urllib.request
        p2 = os.path.join(CACHE, "forms", e["map"])
        os.makedirs(os.path.dirname(p2), exist_ok=True)
        urllib.request.urlretrieve(RAW + "forms/" + e["map"], p2)
        p = p2
    return json.load(open(p, encoding="utf-8"))


def thai_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    mo = "ม.ค. ก.พ. มี.ค. เม.ย. พ.ค. มิ.ย. ก.ค. ส.ค. ก.ย. ต.ค. พ.ย. ธ.ค.".split()[m - 1]
    return cf.th_text(f"{d} {mo} {y + 543}")


def norm(s):
    s = unicodedata.normalize("NFC", s).replace("ํา", "ำ")
    return "".join(ch for ch in s if not ch.isspace())


# ช่องหลายบรรทัด: ห้ามตัดกลางคำประสมกฎหมาย (keep_words ของ court_form) ชื่อสถานที่หลังคำบอกที่ตั้ง และชื่อบุคคล
_TH = "[\u0E01-\u0E4E]"
_KW = "ตำบล|อำเภอ|จังหวัด|แขวง|ถนน|ซอย|หมู่บ้าน|ต\\.|อ\\.|จ\\."
CASENO_RE = re.compile(r"(?:[ก-ฮ]{1,4}\.?\s?)?[๐-๙0-9]+/[๐-๙0-9]+")      # เลขคดี เลขที่/ปี เช่น พ.๑๒๓/๒๕๖๙ ห้ามตัดกลาง
PLACE_RE = re.compile(rf"(?:{_KW})\s?(?:(?!{_KW}){_TH}){{1,30}}(?=[^\u0E01-\u0E4E]|$|{_KW})")
PERSON_RE = re.compile(rf"(?:นางสาว|นาย|นาง|ด\.ช\.|ด\.ญ\.)\s?{_TH}{{1,25}}\s{_TH}{{1,25}}(?=[^\u0E01-\u0E4E]|$)")


HOLD = {}            # ช่องกรอก → ข้อความที่ spec ครอบด้วย [[…]] (ห้ามตัดกลาง)
MARK_IN = re.compile(r"\[\[(.+?)\]\]")


def protect_field(name, val, words=False):
    """ช่องกรอกหลายบรรทัด: กลุ่มห้ามตัดจากกติกากลางรวมกับ [[…]] ของ spec — คืนกลุ่มชั้นเดียว (FILL_JS ไม่อ่านกลุ่มซ้อน)"""
    for h in HOLD.get(name, []):
        val = val.replace(h, "\uE001" + h + "\uE002")
    val = re.sub(r"[^\s]+", "\uE001\\g<0>\uE002", val) if words else protect(val)
    out, d = [], 0
    for ch in val:
        if ch == "\uE001":
            d += 1
            if d > 1: continue
        elif ch == "\uE002":
            d -= 1
            if d > 0: continue
        out.append(ch)
    return "".join(out)


def protect(val):
    """ใส่เครื่องหมาย \uE001…\uE002 รอบช่วงที่ห้ามตัดบรรทัดกลางช่วง"""
    val = MARK_IN.sub("\uE001\\1\uE002", val)
    rng = [(m.start(), m.end()) for pat in (PLACE_RE, PERSON_RE, CASENO_RE) for m in pat.finditer(val)]
    kr = cf.protect_ranges(val)  # ใช้กติกาเดียวกับ court_form (คำประสม เลขที่ วันที่ จำนวน)
    i = j = 0
    while i < len(kr):
        if kr[i] == "\x01":
            k = kr.index("\x02", i)
            seg_ = kr[i + 1:k].replace("\x01", "").replace("\x02", "")
            rng.append((j, j + len(seg_)))
            j += len(seg_); i = k + 1
        else:
            j += 1; i += 1
    rng.sort()
    merged = []
    for a, b in rng:
        if merged and a < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    for a, b in reversed(merged):
        val = val[:a] + "\uE001" + val[a:b] + "\uE002" + val[b:]
    return val


FILL_JS = r"""
(args) => {
  const [STEP] = args, out = {};
  const seg = new Intl.Segmenter('th', {granularity: 'word'});
  const meas = document.createElement('span');
  meas.style.cssText = 'position:absolute;visibility:hidden;white-space:pre;left:0;top:0';
  document.body.appendChild(meas);
  const width = (t, pt) => { meas.style.fontSize = pt + 'pt'; meas.textContent = t; return meas.getBoundingClientRect().width; };
  // ช่วงที่ห้ามตัดกลาง (\uE001…\uE002) มาจาก protect_ranges ฝั่ง Python — ลองแบบคงช่วงก่อนจนถึงขนาดต่ำสุด แล้วจึงยอมตัดตามคำ
  const toks = (t, keep) => {
    // การขึ้นบรรทัดที่ผู้ใช้พิมพ์มา (\n) เป็นคำสั่งขึ้นบรรทัดใหม่ของช่อง — แยกเป็นโทเคน '\n' ตัวเดียว ไม่ปล่อยให้ตัวอักษร \n ไปอยู่ในบรรทัด (จะกลายเป็นสองบรรทัดซ้อนล้นช่อง)
    const cut = x => x.split(/[ \t]*\n[ \t\n]*/).flatMap((para, k) => (k ? ['\n'] : []).concat([...seg.segment(para)].map(s => s.segment)));
    if (!keep) return cut(t.replace(/[\uE001\uE002]/g, ''));
    const out = [], re = /\uE001([^\uE002]*)\uE002/g; let last = 0, m;
    while ((m = re.exec(t))) { out.push(...cut(t.slice(last, m.index)), m[1]); last = re.lastIndex; }
    out.push(...cut(t.slice(last)));
    return out.filter(x => x !== '');
  };
  const groups = {};
  for (const g of document.querySelectorAll('[data-field]')) groups[g.dataset.field] = g;
  const fit = (lines, words, pt) => {          // วางคำลงทีละบรรทัด คืนข้อความรายบรรทัดและจำนวนคำที่ลงได้
    const parts = []; let i = 0;
    for (const ln of lines) {
      const w = ln.getBoundingClientRect().width;
      let cur = '';
      while (i < words.length) {
        if (words[i] === '\n') { i++; if (cur.trim() !== '') break; continue; }   // ขึ้นบรรทัดใหม่ · ต้นบรรทัดอยู่แล้วไม่เว้นบรรทัดเปล่า
        if (width((cur + words[i]).trimEnd(), pt) > w) break;
        cur += words[i]; i++;
      }
      while (i < words.length && words[i] === '\n') i++;                          // \n ท้ายข้อความหรือตรงรอยตัดบรรทัดพอดี ไม่กินบรรทัดเพิ่ม
      parts.push(cur.trim());
    }
    return {parts, i};
  };
  const put = (lines, parts, pt) => lines.forEach((ln, k) => { const t = ln.querySelector('.tx'); t.style.fontSize = pt + 'pt'; t.textContent = parts[k] || ''; });
  const rec = (name, pt, parts, extra) => { out[name] = Object.assign({ok: true, pt: Math.round(pt * 10) / 10, lines: parts.filter(x => x).length, parts: parts.filter(x => x)}, extra || {}); };
  const main = g => [...g.querySelectorAll('.ln:not(.alt)')], alts = g => [...g.querySelectorAll('.ln.alt')];
  // ช่องที่ต่อกันข้ามหน้า (data-next): ย่อได้ถึงขั้นต่ำของช่องเนื้อความ ไม่พอแล้วไหลส่วนที่เหลือไปช่องถัดไป (เฉพาะช่องถัดไปที่ผู้ใช้ไม่ได้กรอกเอง)
  const chain = (name, words, split, head) => {
    const g = groups[name], lines = main(g), base = parseFloat(g.dataset.pt), floor = parseFloat(g.dataset.min);
    for (let pt = base; pt >= floor - 1e-6; pt -= STEP) {
      const r = fit(lines, words, pt);
      if (r.i >= words.length) { put(lines, r.parts, pt); rec(name, pt, r.parts, {split, from: head}); return true; }
    }
    const nx = g.dataset.next;
    if (!nx || !groups[nx] || groups[nx].dataset.own === '1') return false;
    const r = fit(lines, words, base);
    if (r.i === 0) return false;
    put(lines, r.parts, base); rec(name, base, r.parts, {split, from: head, flow: nx});
    return chain(nx, words.slice(r.i), split, head || name);
  };
  for (const name of Object.keys(groups)) {
    const g = groups[name];
    if (g.dataset.own !== '1') continue;            // ช่องต่อที่ผู้ใช้ไม่ได้กรอก — รับข้อความไหลจากช่องก่อนหน้าเท่านั้น
    const multi = main(g).length > 1;
    // ช่องบรรทัดเดียว: การขึ้นบรรทัดในค่าที่ส่งมาถือเป็นช่องว่าง (ช่องมีบรรทัดเดียว)
    const text = multi ? g.dataset.text : g.dataset.text.replace(/\s*\n\s*/g, ' '), prot = g.dataset.prot || text, base = parseFloat(g.dataset.pt), floor = parseFloat(g.dataset.min);
    let lines = main(g);
    if (lines.length === 1) {
      const al = alts(g), lim = al.length ? parseFloat(g.dataset.altmin) : floor;
      let done = false;
      for (let pt = base; pt >= lim - 1e-6; pt -= STEP) {
        if (width(text, pt) <= lines[0].getBoundingClientRect().width) { put(lines, [text], pt); rec(name, pt, [text], {split: false}); done = true; break; }
      }
      if (done) continue;
      if (!al.length) { out[name] = {ok: false}; continue; }
      // ช่องตารางที่บรรทัดเดียวไม่พอ: ใช้ชุดบรรทัดสำรอง (สองบรรทัดในช่องเดียวกัน)
      let ok = false;
      for (const keep of [true, false]) {
        const words = toks(g.dataset.prot2 || text, keep);
        for (let pt = parseFloat(g.dataset.altpt); pt >= floor - 1e-6; pt -= STEP) {
          const r = fit(al, words, pt);
          if (r.i >= words.length) { put(al, r.parts, pt); rec(name, pt, r.parts, {split: !keep, alt: true}); ok = true; break; }
        }
        if (ok) break;
      }
      if (!ok) out[name] = {ok: false};
      continue;
    }
    let ok = false;
    for (const keep of [true, false]) {
      // ล้างผลรอบก่อน (กรณีไหลข้ามช่องแล้วไม่สำเร็จ)
      let n = name; const seen = [];
      while (n && groups[n] && !seen.includes(n)) { seen.push(n); if (n === name || groups[n].dataset.own !== '1') { put(main(groups[n]), [], base); delete out[n]; } n = groups[n].dataset.next; }
      if (chain(name, toks(prot, keep), !keep, null)) { ok = true; break; }
    }
    if (!ok) {
      let n = name; const seen = [];
      while (n && groups[n] && !seen.includes(n)) { seen.push(n); if (n === name || groups[n].dataset.own !== '1') { put(main(groups[n]), [], base); delete out[n]; } n = groups[n].dataset.next; }
      const nx = g.dataset.next;
      out[name] = {ok: false, next: nx || null, next_own: !!(nx && groups[nx] && groups[nx].dataset.own === '1')};
    }
  }
  meas.remove();
  return out;
}
"""


def field_floor(f):
    """ขนาดอักษรต่ำสุดของช่อง: ช่องเนื้อความ (สามบรรทัดขึ้นไป หรือมีช่องต่อ) 14 pt · ช่องอื่น 11 pt"""
    return BODY_MIN_PT if (len(f.get("segs", [])) >= 3 or f.get("next")) else MIN_PT


def build_html(M, values, css_font, flow_only=()):
    W, H = M["page_size"]
    base_pt = float(M.get("font_pt", 16))
    pages = {}
    used = {}   # ชื่อช่อง → [(หน้า, x0, x1, y)] ที่ยอมให้ภาพต่าง
    for name, val in values.items():
        f = M["fields"][name]
        p = f.get("p", 1)
        pt = float(f.get("pt", base_pt))
        esc = _html.escape(val, quote=True)
        if f.get("kind") == "boxes":
            chars = [c for c in val if not c.isspace() and c != "-"]
            if len(chars) != len(f["boxes"]):
                raise SystemExit(f"ช่อง {name} ({f.get('label','')}) ต้องมี {len(f['boxes'])} ตัว ได้ {len(chars)} ตัว")
            cells = ""
            for c, (x, y, w, h) in zip(chars, f["boxes"]):
                cells += (f'<div class="bx" style="left:{x}pt;top:{y}pt;width:{w}pt;height:{h}pt;'
                          f'font-size:{min(pt, h * 0.95)}pt;line-height:{h}pt">{_html.escape(c)}</div>')
                used.setdefault(name, []).append((p, x, x + w, y + h - PAD_BELOW + 1, h + 2))
            pages.setdefault(p, []).append(cells)
            continue
        if f.get("kind") == "strike":
            # ขีดฆ่าคำที่แบบพิมพ์ไว้ให้เลือก (เช่น คำร้อง / คำแถลง / คำขอ) — เส้นเดียวกลางตัวอักษร ไม่ลบตัวพิมพ์เดิม
            x0, x1, y = f["rect"]
            if val.strip() not in ("", "0", "false", "ไม่"):
                pages.setdefault(p, []).append(f'<div class="bx" style="left:{x0}pt;top:{y - 0.45}pt;width:{x1 - x0}pt;height:0;border-top:.9pt solid #000"></div>')
                used.setdefault(name, []).append((p, x0 - 1, x1 + 1, y + 3, 6))
            continue
        if f.get("kind") == "check":
            x, y, w, h = f["box"]
            if val.strip() not in ("", "0", "false", "ไม่"):
                pages.setdefault(p, []).append(
                    f'<svg class="bx" style="left:{x - 1}pt;top:{y - 4}pt;width:{w + 4}pt;height:{h + 4}pt" viewBox="0 0 12 12">'
                    f'<path d="M2 6.5 L5 10 L11 1" fill="none" stroke="#000" stroke-width="1.4"/></svg>')
                used.setdefault(name, []).append((p, x, x + w, y + h - PAD_BELOW + 3, h + 6))
            continue
        lns = ""
        sp = (f';word-spacing:{f["ws"]}pt' if f.get("ws") else "") + (";font-weight:700" if f.get("b") else "")

        for cls, segs in (("ln", f["segs"]), ("ln alt", f.get("alt_segs", []))):
            for (x0, x1, y) in segs:
                al = f.get("align", "left")
                pad = 0 if al == "center" else 3
                lns += (f'<div class="{cls}" style="left:{x0 + pad}pt;width:{x1 - x0 - 2 * pad}pt;'
                        f'top:{y - BASE_UP - 40}pt;text-align:{al}{sp}"><i class="st"></i><span class="tx"></span></div>')
                used.setdefault(name, []).append((p, x0, x1, y, None))
        multi = len(f["segs"]) > 1
        prot = _html.escape(protect_field(name, val, f.get("whole_words")), quote=True) if multi else esc      # whole_words = ช่องชื่อ ตัดบรรทัดได้เฉพาะที่เว้นวรรค
        floor = float(f.get("min_pt", field_floor(f)))
        attrs = (f'data-pt="{pt}" data-min="{floor}" data-own="{0 if name in flow_only else 1}"'
                 + (f' data-next="{_html.escape(f["next"])}"' if f.get("next") else "")
                 + (f' data-altmin="{float(f.get("alt_min_pt", BODY_MIN_PT))}" data-altpt="{float(f.get("alt_pt", BODY_MIN_PT))}" '
                    f'data-prot2="{_html.escape(protect_field(name, val), quote=True)}"' if f.get("alt_segs") else ""))
        pages.setdefault(p, []).append(f'<div data-field="{_html.escape(name)}" data-text="{esc}" data-prot="{prot}" {attrs}>{lns}</div>')
    body = ""
    for p in range(1, M["pages"] + 1):
        body += f'<section class="pg">{"".join(pages.get(p, []))}</section>'
    css = (css_font + f"@page{{size:{W}pt {H}pt;margin:0}}*{{margin:0;padding:0;box-sizing:border-box}}"
           f"body{{font-family:{cf.FONT_FAMILY};color:#000}}"
           f".pg{{position:relative;width:{W}pt;height:{H}pt;overflow:hidden;page-break-after:always}}"
           # เสาสูง 40pt (inline-block ว่าง ฐานอยู่ที่ขอบล่าง) ตรึงฐานตัวอักษรไว้ที่ y ของเส้นไข่ปลา ไม่ขึ้นกับขนาดอักษร
           ".ln{position:absolute;height:40pt;white-space:pre;overflow:visible;line-height:1}"
           ".st{display:inline-block;width:0;height:40pt}"
           ".bx{position:absolute;text-align:center;white-space:pre}")
    return f'<!doctype html><html lang="th"><head><meta charset="utf-8"><style>{css}</style></head><body>{body}</body></html>', used


def font_css():
    fdir = cf.font_dir()
    fset = next((fs for fs in cf.FONT_SETS if os.path.exists(os.path.join(fdir, fs[0][0]))), None)
    if fset is None:
        raise SystemExit(f"ไม่พบไฟล์ฟอนต์ TH Sarabun ใน {fdir}")
    return "".join(
        f"@font-face{{font-family:'CourtThai';src:url('{cf.data_uri(os.path.join(fdir, fn), 'font/ttf')}');"
        f"font-weight:{w};font-style:{st}}}" for fn, w, st in fset if os.path.exists(os.path.join(fdir, fn)))


def full_fonts(path):
    """ฝังฟอนต์ไทยเต็มชุดแทนชุดย่อยที่ Chromium ตัดให้ (1 ม.ค. 2570) — ชุดย่อยทุกไฟล์ใช้ชื่อ AAAAAA+THSarabunNew ซ้ำกันแต่อักษรข้างในไม่เท่ากัน
    โปรแกรมอ่าน PDF บางตัวจำฟอนต์ตามชื่อ พอรวมหลายฉบับเป็นไฟล์เดียวจึงขึ้นเป็นกรอบสี่เหลี่ยม · เลขอักษร (GID) เท่าเดิม ข้อความและตำแหน่งไม่เปลี่ยน"""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import DecodedStreamObject, NameObject, NumberObject
    fdir, w, done = cf.font_dir(), PdfWriter(clone_from=PdfReader(path)), {}
    for pg in w.pages:
        for ft in ((pg.get("/Resources") or {}).get("/Font") or {}).values():
            ft = ft.get_object()
            name = str(ft.get("/BaseFont", "")).lstrip("/")
            m = re.fullmatch(r"[A-Z]{6}\+(THSarabun\S*)", name)
            if not m or ft.get("/Subtype") != "/Type0":
                continue
            src = os.path.join(fdir, m.group(1) + ".ttf")
            df = ft["/DescendantFonts"][0].get_object()
            fd = df["/FontDescriptor"].get_object()
            if not os.path.exists(src) or "/FontFile2" not in fd:
                continue
            if src not in done:
                raw = open(src, "rb").read()
                st = DecodedStreamObject(); st.set_data(raw)
                st = st.flate_encode(); st[NameObject("/Length1")] = NumberObject(len(raw))
                done[src] = w._add_object(st)
            fd[NameObject("/FontFile2")] = done[src]
            for o, k in ((ft, "/BaseFont"), (df, "/BaseFont"), (fd, "/FontName")):
                o[NameObject(k)] = NameObject("/" + m.group(1))
    if done:
        with open(path, "wb") as fh:
            w.write(fh)
    return len(done)


def raster(pdf, dpi, d, tag):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", pdf, os.path.join(d, tag)], check=True)
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.startswith(tag + "-") and f.endswith(".png")]


# ---------------------------------------------------------------- เนื้อความยาวบนเส้นบรรทัดของไฟล์ศาล + ใบต่อ
# แผนที่ช่องตั้ง "body": {"lines": [[หน้า, x0, x1, y], …], "indent": pt, "sign_x": pt,
#                         "cont": {"file", "sha256", "pages": [[[x0, x1, y], …], …]}, "pageno": {...}}
# spec ตั้ง "body": [ย่อหน้า | {"text", "align"} | {"sign", "name", "prefix"} | {"blank": n} | {"keep": [...]}]
# วางคำทีละบรรทัดบนเส้นไข่ปลาของศาล (ระยะบรรทัดตามไฟล์ศาล) หมดหน้าแล้วต่อใบต่อของศาลไม่จำกัดจำนวน
BODY_JS = r"""
(args) => {
  const [lines, blocks, PT, PAD, RUNIN, BASEP, TIGHT] = args;
  const seg = new Intl.Segmenter('th', {granularity: 'word'});
  const meas = document.createElement('span');
  meas.style.cssText = 'position:absolute;visibility:hidden;white-space:pre;left:0;top:0;font-size:' + PT + 'pt';
  document.body.appendChild(meas);
  const width = (t, b) => { meas.style.fontWeight = b ? 700 : 400; meas.textContent = t; return meas.getBoundingClientRect().width * 72 / 96; };
  const toks = (t, keep) => {                    // → [{t, b}] · \uE001…\uE002 ห้ามตัดกลางช่วง (ซ้อนกันได้) · \uE003…\uE004 ตัวหนา
    const out = []; let depth = 0, buf = '', bold = false;
    const cut = () => {                          // วงเล็บเปิดไปกับคำหลัง วงเล็บปิดไปกับคำหน้า (2 ม.ค. 2570)
      if (buf) { let pre = ''; const ws = [...seg.segment(buf)].map(s => s.segment);
        for (const w of ws) {
          if (/^[(\[“]+$/.test(w)) { pre += w; continue; }
          if (/^[)\]”]+$/.test(w) && !pre && out.length && out[out.length - 1].b === bold && out[out.length - 1].t.trim() !== '') { out[out.length - 1] = {t: out[out.length - 1].t + w, b: bold}; continue; }
          out.push({t: pre + w, b: bold}); pre = '';
        }
        if (pre) out.push({t: pre, b: bold}); }
      buf = ''; };
    const whole = () => { if (buf) out.push({t: buf, b: bold}); buf = ''; };
    for (const ch of t) {
      if (ch === '\uE003' || ch === '\uE004') { if (depth > 0) whole(); else cut(); bold = ch === '\uE003'; }
      else if (ch === '\uE001') { if (keep) { if (depth === 0) cut(); depth++; } }
      else if (ch === '\uE002') { if (keep) { depth = Math.max(0, depth - 1); if (depth === 0) whole(); } }
      else buf += ch;
    }
    cut();
    return out;
  };
  const W = i => lines[i].x1 - lines[i].x0 - 2 * PAD;
  const GAP = 24, MINRUN = 40, WSMAX = 6;       // ช่องไฟคั่นย่อหน้าที่ขึ้นต่อท้ายบรรทัด · เพดานการกระจายต่อวรรค (pt) เกินเพดานปล่อยท้ายบรรทัดไม่ชิดขวา (ผู้ใช้กำหนด 2 ม.ค. 2570 เดิม 14) — ไม่ใช้ letter-spacing เพราะวรรณยุกต์เลื่อน
  const nsp = t => (t.match(/ /g) || []).length;
  // เนื้อความต่อเนื่องหลายย่อหน้า: กระจายเต็มบรรทัด และย่อหน้าถัดไปขึ้นต่อท้ายบรรทัดสุดท้ายของย่อหน้าก่อน (ไม่ทิ้งท้ายบรรทัดว่าง)
  // ใช้เฉพาะแผนที่ที่ตั้ง run_in: true · ค่าปกติทุกแบบ: ทุกข้อ ข้อย่อย และย่อหน้าขึ้นบรรทัดใหม่ (ผู้ใช้กำหนด 1 ม.ค. 2570)
  // ท่อน (piece) = ข้อความติดกันแบบอักษรเดียว · ท่อนตัวหนา (ประโยคอ้างเอกสารท้าย) ไม่ถ่างช่องไฟ
  const flow = (rs, i, first, keep) => {
    const T = [];
    rs.forEach((r, q) => { if (q > 0) T.push({brk: true, ind: r.noindent ? 0 : r.indent}); T.push(...toks(r.text, keep)); });
    const rows = []; let k = 0, pieces = [], cur = '', curB = false, off = (first || rs[0].noindent) ? 0 : rs[0].indent;
    const commit = () => {
      if (cur !== '') { const t = cur.trimEnd(); pieces.push({off, text: t, b: curB, w: width(t, curB), tail: cur.length - t.length}); off += width(cur, curB); }
      cur = '';
    };
    const flush = just => {
      commit();
      if (pieces.length) {
        const n = pieces.length, L = pieces[n - 1], extra = W(i) - (L.off + L.w) - 0.6;
        const free = (p, q) => (p.b ? 0 : nsp(p.text)) + (q < n - 1 ? p.tail : 0);
        const S = pieces.reduce((a, p, q) => a + free(p, q), 0), ws = just && extra > 0 && S ? Math.min(extra / S, WSMAX) : 0;
        let add = 0;
        pieces.forEach((p, q) => {
          rows.push({li: i, text: p.text, align: 'left', off: p.off + add, w: p.w + (p.b ? 0 : ws * nsp(p.text)), ws: p.b ? 0 : ws, b: p.b, lastp: q === n - 1}); add += ws * free(p, q); });
      }
      i++; pieces = []; cur = ''; off = 0;
    };
    while (k < T.length) {
      if (i >= lines.length) return 'LINES';
      const tk = T[k];
      if (tk.brk) {
        commit();
        const L = pieces[pieces.length - 1], endX = L ? L.off + L.w : 0;
        let look = 0, m = k + 1;
        while (m < T.length && !T[m].brk && look < MINRUN) { look += width(T[m].t, T[m].b); m++; }
        if (L && endX + GAP + look <= W(i)) { L.tail = 0; off = endX + GAP; }
        else { if (L) flush(false); off = tk.ind; }
        k++; continue;
      }
      if (cur === '' && tk.t.trim() === '') {      // ช่องว่างต้นท่อน: นับเป็นท้ายท่อนก่อน · ต้นบรรทัดหรือหลังช่องไฟคั่นย่อหน้าให้ทิ้ง
        const L = pieces[pieces.length - 1];
        if (L && off < L.off + L.w + GAP - 1) { L.tail += tk.t.length; off += width(tk.t, L.b); }
        k++; continue;
      }
      if (cur !== '' && tk.b !== curB) commit();
      if (off + width((cur + tk.t).trimEnd(), tk.b) <= W(i)) { cur += tk.t; curB = tk.b; k++; continue; }
      if (cur.trim() === '' && pieces.length === 0) { if (off > 0) { off = 0; continue; } return null; }
      flush(rs[0].align !== 'ragged');
    }
    if (i >= lines.length && (cur.trim() !== '' || pieces.length)) return 'LINES';
    if (cur !== '' || pieces.length) flush(false);
    return [rows, i];
  };
  const row = (r, i, first) => {
    if (i >= lines.length) return 'LINES';
    if (r.t === 'blank') return [Array.from({length: r.n}, (_, k) => ({li: i + k, text: ''})), i + r.n];
    if (r.t === 'sign') {
      const at = TIGHT ? i : i + 1;            // TIGHT = ไม่เว้นบรรทัดว่างเหนือเส้นลงชื่อ ใช้เมื่อช่วยให้จบในหน้าเดียวกัน
      const out = TIGHT ? [] : [{li: i, text: ''}];
      out.push({li: at, sign: r.label, prefix: r.prefix, lw: width(r.label), pw: width(r.prefix)});
      if (r.name) out.push({li: at + 1, name: '(' + r.name + ')'});
      return [out, i + out.length];
    }
    const plain = r.text.replace(/[\uE001-\uE004]/g, '');
    if ((r.align === 'center' || r.align === 'right') && width(plain) <= W(i)) return [[{li: i, text: plain, align: r.align, dx: 0}], i + 1];
    const rs = r.flow || [r];
    return flow(rs, i, first, true) || flow(rs, i, first, false) || 'WORD';
  };
  const plainP = b => !b.keep && b.rows.length === 1 && b.rows[0].t === 'p' && !b.rows[0].align;
  const merged = [];
  for (const b of blocks) {                    // ย่อหน้าธรรมดาที่ติดกันรวมเป็นสายเดียว
    const last = merged[merged.length - 1];
    if (RUNIN && plainP(b) && last && last.run) last.rows[0].flow.push(b.rows[0]);
    else if (plainP(b)) merged.push({keep: false, run: true, rows: [{t: 'p', text: '', align: '', flow: [b.rows[0]]}]});
    else merged.push(b);
  }
  const out = []; let i = 0, firstRow = true;
  for (const b of merged) {
    if (b.rows[0].t === 'page') {              // ขึ้นหน้าใหม่บนใบต่อ (รายละเอียดคู่ความแนบท้าย)
      const lp = Math.max(BASEP, ...out.map(r => lines[r.li].p));
      i = lines.findIndex(l => l.p > lp); if (i < 0) return {error: 'LINES', at: out.length};
      continue;
    }
    let start = i, tries = 0, got;
    for (;;) {
      got = []; let j = start, fr = firstRow, bad = null;
      for (const r of b.rows) { const x = row(r, j, fr); if (typeof x === 'string') { bad = x; break; } got.push(...x[0]); j = x[1]; fr = false; }
      if (bad) return {error: bad, at: out.length};
      const used = got.filter(g => g.li < lines.length);
      if (got.some(g => g.li >= lines.length)) return {error: 'LINES', at: out.length};
      const p0 = lines[used[0].li].p, p1 = lines[used[used.length - 1].li].p;
      if (b.keep && p0 !== p1 && tries === 0) { start = lines.findIndex((l, k) => k > start && l.p !== p0); tries = 1; if (start < 0) return {error: 'LINES', at: out.length}; continue; }
      i = j; break;
    }
    got.forEach(g => { g.k = !!b.keep; });       // k = แถวของก้อนลงชื่อหรือก้อนที่ห้ามแยกหน้า
    out.push(...got); firstRow = false;
  }
  meas.remove();
  return {rows: out};
}
"""

EXHIBIT_RE = re.compile(r"เอกสารท้าย(?:\[\[)?(คำฟ้องแย้ง|คำฟ้อง|คำให้การ|คำร้อง|คำแถลง|คำขอ|คำคัดค้าน|คำแก้อุทธรณ์|คำแก้ฎีกา|อุทธรณ์|ฎีกา|ฟ้องแย้ง)(?:\]\])?\s*"
                        r"(?:\[\[)?หมายเลข\s*([๐-๙0-9]+(?:(?:\s+|\s*และ\s*|\s*ถึง\s*)[๐-๙0-9]+(?![๐-๙0-9]*\s*(?:บาท|วัน|เดือน|ปี|คน)))*)(?:\]\])?")
_MARK = re.compile(r"\*\*(.+?)\*\*|__(.+?)__|~~(.+?)~~|\{\{(.+?)\}\}")


def _body_blocks(items, indent, notes, keep=False):
    """รายการเนื้อความของ spec → ก้อนสำหรับ BODY_JS (ก้อน keep ไม่แยกข้ามหน้า)"""
    out = []
    for it in items:
        if isinstance(it, str):
            it = {"text": it}
        if "keep" in it:
            rows = [r for b in _body_blocks(it["keep"], indent, notes, True) for r in b["rows"]]
            out.append({"keep": True, "rows": rows}); continue
        if "page" in it:                            # {"page": "cont"} = เริ่มหน้าใหม่บนใบต่อ (๔๐ ก.)
            out.append({"keep": False, "rows": [{"t": "page"}]}); continue
        if "sign" in it:
            row = {"t": "sign", "label": cf.th_text(str(it["sign"])), "prefix": it.get("prefix", "ลงชื่อ") or "", "name": cf.th_text(str(it["name"])) if it.get("name") else ""}
            out.append({"keep": True, "rows": [row]}); continue
        if "blank" in it and "text" not in it:
            out.append({"keep": False, "rows": [{"t": "blank", "n": int(it["blank"])}]}); continue
        if "text" not in it:
            raise SystemExit(f'เนื้อความมีรายการที่การกรอกลงไฟล์ของศาลยังไม่รองรับ: {list(it)[:3]} — รองรับ ย่อหน้า text/align sign blank keep')
        t = str(it["text"])
        t = re.sub(r"\{\{(.+?)\}\}|\*\*(.+?)\*\*", lambda m: "\uE003" + (m.group(1) or m.group(2)) + "\uE004", t)   # ตัวหนา
        if _MARK.search(t):
            notes.append("เนื้อความมีมาร์กอัปขีดเส้นใต้/ขีดฆ่า — การกรอกลงไฟล์ของศาลยังพิมพ์เป็นตัวธรรมดา ต้องบอกผู้ใช้")
            t = _MARK.sub(lambda m: next(g for g in m.groups() if g), t)
        t = cf.th_text(t)
        t = EXHIBIT_RE.sub(lambda m: f"เอกสารท้าย[[{m.group(1)}หมายเลข {m.group(2)}]]", t)          # ตัดบรรทัดได้ที่เดียวคือหลังคำว่า เอกสารท้าย
        t = protect(re.sub(r"\[\[(.+?)\]\]", "\uE001\\1\uE002", t)) if "[[" in t else protect(t)
        al = it.get("align", "")
        out.append({"keep": False, "rows": [{"t": "p", "text": t, "align": al, "indent": float(it.get("indent", indent)), "noindent": al in ("none",)}]})
    return out


def _need_40k(cpath, name):
    """ด้านหน้าของใบต่อต้องมีป้าย (๔๐ ก.) — ไม่มีให้หยุด ไม่ทำไฟล์ที่ป้ายขาด"""
    from pypdf import PdfReader
    t = re.sub(r"\s", "", PdfReader(cpath).pages[0].extract_text() or "")
    if not re.search(r"[๔4][๐0]ก", t):
        raise SystemExit(f"หน้าแรกของใบต่อ {name} ไม่มีป้าย (๔๐ ก.) — ไม่ทำไฟล์ (หน้า ๓ เป็นต้นไปต้องเป็นแบบ (๔๐ ก.) ทุกหน้า)")


def expand_body(e, M, src, items, notes):
    """จัดเนื้อความลงเส้นบรรทัดของไฟล์ศาล ต่อใบต่อของศาลตามจำนวนที่ต้องใช้ — คืน (แผนที่ช่องที่ขยายแล้ว, ไฟล์ฐานที่ต่อใบต่อแล้ว, ค่าของช่องเนื้อความ)"""
    import copy
    B = M["body"]
    C = B["cont"]
    cpath = original_path({"original": C})       # ข้างสคริปต์ → แคช → ดึงจากคลัง · sha256 ไม่ตรงให้หยุด (ระบบไม่วาดใบต่อขึ้นเอง)
    items = list(items)
    if B.get("first_label") and items:
        t0 = items[0] if isinstance(items[0], str) else items[0].get("text")
        lab = B["first_label"]
        lre = re.escape(lab).replace(r"\ ", r"\s*") + r"\s*\.?\s*"
        pat = re.compile(r"^\s*(?:\*\*" + lre + r"\*\*\s*|" + lre + ")")
        norm0 = cf.th_text(t0) if isinstance(t0, str) else ""
        if isinstance(t0, str) and pat.match(norm0):
            if isinstance(items[0], str):
                items[0] = pat.sub("", norm0, 1)
            else:
                items[0] = dict(items[0], text=pat.sub("", norm0, 1))
        else:
            notes.append(f'ไฟล์ของศาลพิมพ์คำว่า {lab} ไว้ต้นบรรทัดแรกของเนื้อความ แต่เนื้อความที่ให้มาไม่ได้ขึ้นต้นด้วย {lab} — ข้อความจะต่อท้ายคำนั้น ต้องบอกผู้ใช้')
    isb = lambda x: isinstance(x, dict) and "blank" in x and "text" not in x
    ist = lambda x: (isinstance(x, str) and x.strip()) or (isinstance(x, dict) and str(x.get("text") or "").strip() and not x.get("align"))
    kept = [x for q, x in enumerate(items) if not (isb(x) and any(ist(y) for y in items[q + 1:]))]
    if len(kept) < len(items):                   # เว้นบรรทัดคั่นเนื้อความไม่ได้ (ผู้ใช้กำหนด 2 ม.ค. 2570)
        notes.append(f"ตัดบรรทัดว่างที่คั่นเนื้อความ {cf.th_text(str(len(items) - len(kept)))} แห่ง — เนื้อความต้องพิมพ์ต่อลงมาทุกบรรทัด")
        items = kept
    blocks = _body_blocks(items, float(B.get("indent", 72)), notes)
    # แบบที่ไฟล์เดียวรวมใบอื่นไว้ด้วย (31 ธ.ค. 2569): "file_pages" = จำนวนหน้าทั้งไฟล์ของศาล ใช้เฉพาะ "pages" หน้าแรก ·
    # body.tail_pages = หน้าท้ายแบบที่ต้องอยู่หลังใบต่อ (เช่น (๓๓) ท้ายอุทธรณ์) · body.min_pages = หน้าเนื้อความที่คงไว้เสมอ เกินนั้นตัดหน้าที่ไม่ได้ใช้
    tail = int(B.get("tail_pages", 0))
    # กติกาหน้าต่อ (ผู้ใช้กำหนด 24 พ.ย. 2569 ย้ำ 31 ธ.ค. 2569): หน้า ๓ เป็นต้นไปเป็นแบบ (๔๐ ก.) ทุกหน้า
    # ใบ (๔๐ ก.) ของศาลพิมพ์มาสองหน้า ป้ายมีเฉพาะด้านหน้า จึงใช้ด้านหน้าซ้ำทุกหน้า ไม่ใช้ด้านหลัง และไม่ใช้หน้าเปล่าหน้า ๓ ของไฟล์แบบ
    form_pages = M["pages"] - tail              # หน้าเนื้อความในไฟล์ของศาล (ก่อนหน้าท้ายแบบ)
    base_pages = min(form_pages, 2)
    front = C["pages"][0]
    _need_40k(cpath, C["file"])
    base = [dict(p=p, x0=x0, x1=x1, y=y) for p, x0, x1, y in B["lines"] if p <= base_pages]
    MAXS = 60                                   # ใบต่อสูงสุด (หน้า) ที่ลองจัด
    pt = float(M.get("font_pt", 16))
    cont_lines = lambda n: [dict(p=base_pages + k + 1, x0=x0, x1=x1, y=y) for k in range(n) for (x0, x1, y) in front]
    fit = lambda ls, tight=False: _measure(BODY_JS, [ls, blocks, pt, 3, bool(B.get("run_in", False)), base_pages, tight], pt)
    force = None
    if B.get("tail_lines"):
        # เนื้อความช่วงท้ายอยู่บนหน้าเดียวกับช่องลงชื่อของแบบ (เช่น (๒๙) (๒๑ ทวิ) หน้า ๒): ใบต่อแทรกก่อนหน้านั้นเท่าที่จำเป็น
        need = fit(base + cont_lines(MAXS))
        for k in range(MAXS):
            lines = base + cont_lines(k) + [dict(p=base_pages + k + 1, x0=x0, x1=x1, y=y) for (x0, x1, y) in B["tail_lines"]]
            res = need if need.get("error") == "WORD" else fit(lines)
            if res.get("error") != "LINES":
                force = k
                # เนื้อความพิมพ์ต่อลงมาทุกเส้น ห้ามทิ้งเส้นว่างท้ายหน้าเพื่อดึงข้อความไปหน้าลงชื่อ (ผู้ใช้กำหนด 2 ม.ค. 2570 · เดิมดึงอย่างน้อย ๓ บรรทัด)
                tail0 = len(lines) - len(B["tail_lines"])
                if not res.get("error") and not any(r["li"] >= tail0 and (r.get("text") or r.get("sign") or r.get("name")) for r in res.get("rows", [])):
                    notes.append(f"หน้า {cf.th_text(str(base_pages + k + 1))} ซึ่งศาลพิมพ์ช่องลงชื่อไว้ ไม่มีเนื้อความ เพราะเนื้อความจบในหน้าก่อน — ต้องบอกผู้ใช้")
                break
    else:
        lines = base + cont_lines(MAXS)
        res = fit(lines)
        # เนื้อความพิมพ์ต่อลงมาทุกเส้น ห้ามทิ้งเส้นว่างท้ายหน้าเพื่อดึงข้อความไปหน้าลงชื่อ (ผู้ใช้กำหนด 2 ม.ค. 2570 · เดิมดึงอย่างน้อย ๓ บรรทัด)
        # หน้าสุดท้ายเหลือแต่ช่องลงชื่อ: ตัดบรรทัดว่างเหนือเส้นลงชื่อก่อน ถ้ายังไม่พอ แจ้งให้ย่อถ้อยคำ
        def lonely(ls, rs):
            sp = sorted({ls[r["li"]]["p"] for r in rs if r.get("sign")})
            return next((p for p in sp if p > 1 and not any(ls[r["li"]]["p"] == p and r.get("text") and not r.get("k") for r in rs)), None)
        short1 = sum(1 for l in base if l["p"] == 1) <= 6      # แบบ (๗) หน้า ๑ มี ๔ บรรทัด ช่องลงชื่ออยู่หน้า ๒ เป็นปกติ
        p = None if res.get("error") else lonely(lines, res["rows"])
        if p and not (p == 2 and short1):
            r2 = fit(lines, True)
            if not r2.get("error") and lonely(lines, r2["rows"]) is None:
                res = r2
            else:
                notes.append(f"หน้า {cf.th_text(str(p))} มีแต่ช่องลงชื่อ ไม่มีเนื้อความ — ย่อถ้อยคำให้ช่องลงชื่ออยู่หน้าเดียวกับเนื้อความ หรือบอกผู้ใช้ ห้ามเว้นบรรทัดเพื่อดันข้อความ")
    if res.get("error"):
        raise SystemExit({"LINES": f"เนื้อความยาวเกิน {MAXS} หน้าใบต่อ — ไม่ทำไฟล์", "WORD": "เนื้อความมีคำที่ยาวเกินหนึ่งบรรทัดของแบบ (เช่น ที่อยู่เว็บยาว) — ไม่ทำไฟล์"}.get(res["error"], res["error"]))
    # ด่านตรวจ: เส้นว่างกลางเนื้อความ (ผู้ใช้กำหนด 2 ม.ค. 2570) — เว้นเฉพาะรายการที่สั่งขึ้นหน้าใหม่
    used = {r["li"] for r in res["rows"] if r.get("text") and not r.get("k")}
    gaps = [] if any(isinstance(x, dict) and "page" in x for x in items) else [i for i in range(min(used, default=0), max(used, default=-1)) if i not in {r["li"] for r in res["rows"] if r.get("text") or r.get("sign") or r.get("name")}]
    if gaps:
        notes.append("มีเส้นว่างกลางเนื้อความ หน้า " + " ".join(sorted({cf.th_text(str(lines[i]["p"])) for i in gaps})) + " — ต้องแก้ก่อนส่งไฟล์ เนื้อความต้องพิมพ์ต่อลงมาทุกบรรทัด")
    M2 = copy.deepcopy(M)
    vals = {}
    sx = float(B.get("sign_x", 300))
    n = 0
    last_p = min(int(B.get("min_pages", base_pages)), base_pages) if force is None else base_pages + force
    for r in res["rows"]:
        ln = lines[r["li"]]
        if not (r.get("text") or r.get("sign") or r.get("name")):
            continue
        if force is None:
            last_p = max(last_p, ln["p"])
        n += 1
        if r.get("sign"):
            lw = r["lw"] + 8
            if r.get("prefix"):
                M2["fields"][f"body_{n:03d}a"] = dict(label="เนื้อความ: " + r["prefix"], p=ln["p"], segs=[[sx - r["pw"] - 8, sx, ln["y"]]], align="right")
                vals[f"body_{n:03d}a"] = r["prefix"]
            M2["fields"][f"body_{n:03d}b"] = dict(label="เนื้อความ: ป้ายลงชื่อ", p=ln["p"], segs=[[round(ln["x1"] - lw, 1), ln["x1"], ln["y"]]], align="right")
            vals[f"body_{n:03d}b"] = r["sign"]
            sign_right = round(ln["x1"] - lw, 1)
            continue
        if r.get("name"):
            M2["fields"][f"body_{n:03d}"] = dict(label="เนื้อความ: ชื่อใต้ช่องลงชื่อ", p=ln["p"], segs=[[sx, sign_right, ln["y"]]], align="center")
            vals[f"body_{n:03d}"] = r["name"]
            continue
        if "off" in r:
            xs = ln["x0"] + r["off"]
            xe = ln["x1"] if r["lastp"] else min(ln["x1"], xs + r["w"] + 7)
            M2["fields"][f"body_{n:03d}"] = dict(label=f'เนื้อความ ท่อนที่ {n}', p=ln["p"], segs=[[round(xs, 2), round(xe, 2), ln["y"]]], align="left", ws=round(r["ws"], 3), b=bool(r.get("b")))
        else:
            M2["fields"][f"body_{n:03d}"] = dict(label=f'เนื้อความ ท่อนที่ {n}', p=ln["p"], segs=[[round(ln["x0"] + r.get("dx", 0), 1), ln["x1"], ln["y"]]], align=r.get("align") or "left")
        vals[f"body_{n:03d}"] = r["text"]
    # เลขหน้ากลางหัวหน้า ตั้งแต่หน้า ๒ (ผู้ใช้กำหนด 24 พ.ย. 2569)
    PN = B.get("pageno")
    if PN and last_p + (force is not None) > 1:
        for p in range(2, last_p + 1 + (force is not None)):
            y = PN["y_base"] if p <= base_pages or p > last_p else PN["y_cont"][0]
            M2["fields"][f"pageno_{p}"] = dict(label=f"เลขหน้า {p}", p=p, segs=[[PN["x0"], PN["x1"], y]], align="center")
            vals[f"pageno_{p}"] = cf.th_text(str(p))
    # ไฟล์ฐาน = ไฟล์แบบของศาล + ใบต่อของศาลตามจำนวนหน้าที่ใช้
    kept = min(base_pages, last_p)
    TF = B.get("tail_file")                     # หน้าท้ายแบบที่ศาลแยกเป็นอีกไฟล์ (เช่น (๕) คำขอท้ายคำฟ้องแพ่ง (๓๓) ท้ายอุทธรณ์)
    out = _compose(src, cpath, max(0, last_p - base_pages), 1, kept, range(tail) if TF else range(form_pages, M["pages"]),
                   tail_src=original_path({"original": TF}) if TF else None)
    if tail:                                    # ช่องของหน้าท้ายแบบเลื่อนไปอยู่หลังหน้าเนื้อความสุดท้าย
        for k, f in M["fields"].items():
            if f.get("p", 1) > form_pages:
                M2["fields"][k]["p"] = last_p + f["p"] - form_pages
    M2["pages"] = last_p + tail
    if tail and TF and TF.get("made"):
        notes.append(f'ฐานที่กรอก: {os.path.basename(TF["file"])} · {TF["made"]} — ต้องบอกผู้ใช้')
    if last_p > base_pages:
        notes.append(f'เนื้อความต่อใบต่อของศาล ({os.path.basename(C["file"])}) {cf.th_text(str(last_p - base_pages))} หน้า — เปิดภาพตรวจรอยต่อทุกหน้า')
    M2.pop("body")
    return M2, out, vals


# ---------------------------------------------------------------- ตารางหลายแถวบนไฟล์ของศาล + ใบต่อ (บัญชีพยาน)
# แผนที่ตั้ง "table": {"groups": [{"p", "ys": [เส้นล่างของแต่ละแถว], "cols": [[x0, x1], …]}, …], "cont": {file, sha256, page_count, groups, head: {ช่องหัวใบต่อ: [x0, x1, y]}}}
# spec ตั้ง "rows": [{"no", "name", "address": [บรรทัดบน, บรรทัดล่าง], "note", "summary": true|false}]
TABLE_JS = r"""
(args) => {
  const [cells, PT] = args;                    // cells: [[บรรทัดบังคับ, …], กว้าง]
  const seg = new Intl.Segmenter('th', {granularity: 'word'});
  const meas = document.createElement('span');
  meas.style.cssText = 'position:absolute;visibility:hidden;white-space:pre;left:0;top:0;font-size:' + PT + 'pt';
  document.body.appendChild(meas);
  const width = t => { meas.textContent = t; return meas.getBoundingClientRect().width * 72 / 96; };
  const cut = t => [...seg.segment(t)].map(s => s.segment);
  const toks = (t, w) => {                     // ช่วง \uE001…\uE002 ห้ามตัด เว้นช่วงที่ยาวกว่าช่องจริง
    const out = []; let depth = 0, buf = '';
    const put = keep => {
      if (buf && keep && width(buf) > w)           // ช่วงยาวกว่าช่อง เช่น วันที่ … และวันที่ … : แบ่งที่คำเชื่อมก่อน ไม่ตัดกลางวันที่
        buf.split(/(?=(?:และ|ถึง)(?:วันที่|ที่|ลงวันที่))/).forEach(x => { if (width(x.trimEnd()) <= w) out.push(x); else out.push(...cut(x)); });
      else if (buf) { if (keep) out.push(buf); else out.push(...cut(buf)); }
      buf = ''; };
    for (const ch of t) {
      if (ch === '\uE001') { if (depth === 0) put(false); depth++; }
      else if (ch === '\uE002') { depth = Math.max(0, depth - 1); if (depth === 0) put(true); }
      else buf += ch;
    }
    put(false); return out;
  };
  const wrap = (t, w) => {
    const lines = []; let cur = '';
    for (const x of toks(t, w)) {
      if (width((cur + x).trimEnd()) <= w) { cur += x; continue; }
      if (cur.trim()) lines.push(cur.trim());
      if (width(x.trim()) > w) return null;
      cur = x.trimStart();
    }
    if (cur.trim()) lines.push(cur.trim());
    return lines;
  };
  const out = cells.map(([ts, w]) => { const r = []; for (const t of ts) { const x = wrap(t, w); if (!x) return null; r.push(...x); } return r; });
  meas.remove(); return out;
}
"""


def _measure(js, args, pt):
    """วัดความกว้างด้วยฟอนต์ของแบบ — โหลดฟอนต์ก่อนเสมอ ไม่เช่นนั้นวัดด้วยฟอนต์สำรอง"""
    from playwright.sync_api import sync_playwright
    html = f'<!doctype html><html lang="th"><head><meta charset="utf-8"><style>{font_css()}body{{font-family:{cf.FONT_FAMILY}}}</style></head><body></body></html>'
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page()
        pg.set_content(html)
        pg.evaluate(f"async () => {{ await document.fonts.load('{pt}pt CourtThai', 'กขค ๑๒๓ abc'); await document.fonts.load('bold {pt}pt CourtThai', 'กขค ๑๒๓ abc'); await document.fonts.ready; }}")
        if not pg.evaluate("document.fonts.check('16pt CourtThai', 'ก')"):
            raise SystemExit("โหลดฟอนต์ TH Sarabun สำหรับวัดความกว้างบรรทัดไม่ได้ — ไม่ทำไฟล์")
        res = pg.evaluate(js, args)
        br.close()
    return res


def _compose(src, cpath, extra, cont_pages, base_n=None, tail=(), cont_first=0, tail_src=None):
    """ไฟล์ฐาน = ไฟล์แบบของศาล (base_n หน้าแรก ไม่ระบุ = ทั้งไฟล์) + ใบต่อของศาล extra หน้า + หน้าท้ายแบบ (ลำดับหน้าในไฟล์แบบ นับจาก ๐)
    cont_first = หน้าแรกของใบต่อในไฟล์ใบต่อ (นับจาก ๐) ใช้เมื่อศาลรวมใบต่อไว้ในไฟล์เดียวกับแบบ"""
    import atexit, shutil
    from pypdf import PdfReader, PdfWriter
    tmp = tempfile.mkdtemp(prefix="court_body_")
    atexit.register(shutil.rmtree, tmp, True)
    w = PdfWriter()
    for page in list(PdfReader(src).pages)[:base_n]:
        w.add_page(page)
    for k in range(extra):
        w.add_page(PdfReader(cpath).pages[cont_first + k % cont_pages])
    for i in tail:
        w.add_page(PdfReader(tail_src or src).pages[i])
    out = os.path.join(tmp, "base.pdf")
    with open(out, "wb") as fh:
        w.write(fh)
    return out


def expand_table(e, M, src, rows, raw, notes):
    """จัดรายการลงแถวของตารางในไฟล์ศาล หนึ่งบรรทัดต่อหนึ่งแถว รายการเดียวไม่แยกข้ามตาราง — เกินแล้วต่อใบต่อของศาลทั้งใบ (หน้าและหลัง)"""
    # บัญชีพยาน: ช่องที่อยู่ของเอกสารและวัตถุขึ้นต้นว่า อยู่ที่… ทุกอันดับ ไม่เขียนชื่อฝ่ายเฉย ๆ (ผู้ใช้กำหนด 1 ม.ค. 2570)
    bare = []
    for r in rows if isinstance(rows, list) else []:
        ad = r.get("address") if isinstance(r, dict) else None
        ad = str((ad[0] if isinstance(ad, list) and ad else ad) or "").strip()
        if re.fullmatch(r"(โจทก์|จำเลย|ผู้ร้อง|ผู้คัดค้าน|ผู้ถูกร้อง)(ที่\s*[๐-๙0-9]+)?.{0,3}", ad):
            bare.append(str(r.get("no", "")))
    if bare:
        notes.append(f'บัญชีพยานอันดับ {" ".join(bare)}: ช่องที่อยู่เขียนชื่อฝ่ายเฉย ๆ — แก้ให้ขึ้นต้นว่า อยู่ที่ เช่น อยู่ที่โจทก์ อยู่ที่จำเลยที่ ๒ แล้วทำไฟล์ใหม่ก่อนส่ง')
    import copy
    T, C = M["table"], M["table"]["cont"]
    base_pages, pt = M["pages"], float(M.get("font_pt", 16))
    PADC, TIGHT = 3.0, 15.0        # TIGHT: ข้อความที่ล้นช่องเล็กน้อยยอมย่อได้ถึง ๑๕ pt แทนการขึ้นแถวใหม่
    def groups():
        for g in T["groups"]:
            yield dict(g, p=g["p"])
        for k in range(30):
            for g in C["groups"]:
                yield dict(g, p=base_pages + k * C["page_count"] + g["p"])
    # ความกว้างช่องของแต่ละตารางต่างกัน — จัดบรรทัดแยกตามชุดความกว้าง
    allg = T["groups"] + C["groups"]
    sets = sorted({json.dumps(g["cols"]) for g in allg})
    cells = []
    keys = T.get("keys")            # ตารางที่ไม่ใช่บัญชีพยาน (เช่น (๘) บัญชีทรัพย์): ชื่อคีย์ของแต่ละช่อง เรียงซ้ายไปขวา
    nc = len(keys) if keys else 4
    for r in rows:
        if keys:
            cells += [[t] if t.strip() else [] for t in (protect(cf.th_text(str(r.get(k, "")))) for k in keys)]
            continue
        nm = cf.th_text(str(r.get("name", "")))
        keep = "[[" in nm
        nm = re.sub(r"\[\[(.+?)\]\]", "\uE001\\1\uE002", nm)       # [[ห้ามตัดกลาง]] ใช้ในช่องพยานได้เหมือนเนื้อความ
        tk = nm.split()
        if not keep and not r.get("summary") and 2 <= len(tk) <= 4 and not re.search(r"[0-9๐-๙/]", nm):      # ชื่อบุคคล: ตัดได้เฉพาะช่องว่าง
            nm = " ".join(f"\uE001{x}\uE002" for x in tk)
        else:
            nm = protect(nm)
        for j, ts in enumerate(([cf.th_text(str(r.get("no", "")))], [nm], [protect(cf.th_text(str(a))) for a in r.get("address", []) if str(a).strip()],
                                [protect(cf.th_text(str(r.get("note", ""))))])):
            cells.append([t for t in ts if t.strip()])
    args = [[c, round((json.loads(k)[i % nc][1] - json.loads(k)[i % nc][0] - 2 * PADC) * pt / TIGHT - 0.5, 2)] for k in sets for i, c in enumerate(cells)]
    flat = _measure(TABLE_JS, [args, pt], pt)
    res = {k: flat[n * len(cells):(n + 1) * len(cells)] for n, k in enumerate(sets)}
    M2, vals = copy.deepcopy(M), {}
    lab = T.get("labels") or ("อันดับ", "ชื่อและสกุลพยาน", "ที่อยู่", "หมายเหตุ")
    al = T.get("aligns") or ("center", "left", "left", "left")
    gi = groups(); g = next(gi); at = 0; last_p = base_pages
    big = max(len(x["ys"]) for x in allg)
    sub = int(T.get("sub", 1))      # บรรทัดข้อความต่อหนึ่งแถวของตาราง (แถวสูงพอสองบรรทัด = 2) — แต่ละรายการเริ่มต้นแถวใหม่เสมอ
    for i, r in enumerate(rows):
        who = r.get("name") or f"รายการที่ {i + 1}"
        while True:
            cs = res[json.dumps(g["cols"])][nc * i:nc * i + nc]
            if any(c is None for c in cs):
                raise SystemExit(f'ตาราง: "{who}" มีคำที่ยาวกว่าความกว้างช่อง — ไม่ทำไฟล์ ให้ย่อหรือเว้นวรรค')
            h = -(-max(1, max(len(c) for c in cs)) // sub) * sub
            if h > big:
                raise SystemExit(f'ตาราง: "{who}" ยาว {h} แถว เกินตารางหนึ่งหน้า ({big} แถว) — ไม่ทำไฟล์ ให้ย่อข้อความ')
            if at + h <= len(g["ys"]):
                break
            g = next(gi, None); at = 0
            if g is None:
                raise SystemExit("ตาราง: รายการเกินจำนวนใบต่อที่รองรับ — ไม่ทำไฟล์")
        last_p = max(last_p, g["p"])
        for j, c in enumerate(cs):
            x0, x1 = g["cols"][j]
            for k, t in enumerate(c):
                n = f"row_{i + 1:03d}_{j}_{k}"
                M2["fields"][n] = dict(label=f"ตาราง รายการที่ {i + 1} {lab[j]}", p=g["p"], segs=[[round(x0 + PADC - 3, 2), round(x1, 2), g["ys"][at + k]]],
                                       align=al[j], min_pt=TIGHT - 0.5)
                vals[n] = t
        at += h
    sheets = -(-(last_p - base_pages) // C["page_count"]) if last_p > base_pages else 0
    for k in range(sheets):
        for key, sg in C["head"].items():
            if str(raw.get(key) or "").strip():
                n = f"{key}_cont{k + 1}"
                M2["fields"][n] = dict(M["fields"][key], p=base_pages + k * C["page_count"] + 1, segs=[sg])
                vals[n] = raw[key]
    extra = sheets * C["page_count"]
    for k, f in M["fields"].items():            # ช่องที่ลงเฉพาะแผ่นสุดท้าย (เช่น ยอดรวมของบัญชีทรัพย์)
        if f.get("last_sheet"):
            M2["fields"][k]["p"] = f.get("p", 1) + extra
    if extra or M.get("file_pages", base_pages) > base_pages:
        cpath = original_path({"original": C})      # sha256 ไม่ตรงหรือไม่มีไฟล์ให้หยุด ห้ามวาดใบต่อขึ้นเอง
        src = _compose(src, cpath, extra, C["page_count"], base_pages, cont_first=int(C.get("first_page", 0)))
    if extra:
        notes.append(f'รายการต่อใบต่อของศาล ({os.path.basename(C["file"])}) {cf.th_text(str(sheets))} ใบ — เปิดภาพตรวจทุกหน้า')
    M2["pages"] = base_pages + extra
    M2.pop("table")
    return M2, src, vals


def fill(spec_path, out_pdf):
    from PIL import Image, ImageChops
    S = cf.plain_order(json.load(open(spec_path, encoding="utf-8")))
    errors = []
    HOLD.clear()
    cf.NAMES[:] = [x for x in S.get("keep_words") or [] if str(x).strip()]      # ชื่อคู่ความและคำที่ spec สั่งห้ามตัดกลาง
    if S.get("form") in LABOR_FAMILY:
        nm = LABOR_PICK[LABOR_FAMILY[S["form"]]]["name"]
        S["form"], S["court"] = labor_pick(S["form"], S.get("court"))
        print(f'{nm}ของ{S["court"]}: ใช้แบบ {S["form"]}')
    e = entry(S.get("form", ""))
    if e is None:
        raise SystemExit(f'ไม่พบแบบ "{S.get("form")}" ในทะเบียน — ดูรายการด้วย --list')
    if e["status"] not in ("fill", "fill_docx"):
        raise SystemExit(f'แบบ {e["id"]} สถานะ "{e["status"]}": {e.get("note", "")} — ต้นฉบับ: {e["original"].get("url", "")}'
                         + (f' · คัดไฟล์ต้นฉบับด้วย court_original.py --original {e["id"]} <โฟลเดอร์>' if "file" in e.get("original", {}) else ""))
    court = (S.get("court") or "").strip()
    if court and not court.startswith("ศาล") and court != e["court"]:   # หน่วยงานที่ไม่ใช่ศาล (สถาบันอนุญาโตตุลาการ) ใช้ชื่อตามทะเบียน
        court = "ศาล" + court            # court_form.py รับชื่อศาลแบบไม่มีคำว่า ศาล — รับได้ทั้งสองแบบ
    # แบบที่พิมพ์ชื่อศาลเว้นช่อง (เช่น "ศาลปกครอง……") ใช้ได้ทุกศาลที่ขึ้นต้นด้วยชื่อนั้น
    # ทะเบียนตั้ง court_prefix: true และแผนที่มีช่อง court_suffix ซึ่งสคริปต์เติมจากชื่อศาลใน spec เอง
    prefix = e.get("court_prefix")
    # แบบที่ไม่พิมพ์ชื่อศาลเจ้าของแบบ (เว้นช่องชื่อศาลหรือไม่มีชื่อศาลเลย) ใช้ได้ทุกศาลในกลุ่มเดียวกัน
    # ทะเบียนตั้ง court_family: "<ชื่อกลุ่มศาล>" (ผู้ใช้กำหนด 18 ธ.ค. 2569: ศาลอาญาคดีทุจริตฯ ทุกภาคใช้แบบชุดเดียวกัน)
    # แบบที่พิมพ์ชื่อศาลไว้ในตัวแบบ ใช้ได้เฉพาะศาลนั้น เพราะชื่อศาลที่พิมพ์ไว้จะผิด
    own = e.get("not_for", {}).get(cf.th_text(court))     # ศาลที่มีฉบับของตนเอง (31 ธ.ค. 2569)
    if own:
        raise SystemExit(f'{court} มีแบบนี้ฉบับของศาลเอง — ใช้ "form": "{own}" แทน {e["id"]} (ชื่อช่องดู --fields {own})')
    family = e.get("court_family")
    if prefix and court.startswith(e["court"]) and len(court) > len(e["court"]):
        pass
    elif family and any(court.startswith(fm) and len(court) > len(fm) for fm in [family] + list(e.get("court_family_also", []))):
        pass
    elif court != e["court"]:
        want = f'{e["court"]}… (เช่น {e["court"]}กลาง)' if prefix else e["court"]
        if family:
            eg = e.get("court_family_example") or f'{family}ภาค ๓ หรือ {family}กลาง'
            also = "".join(f' {x}…' for x in e.get("court_family_also", []))
            raise SystemExit(f'แบบ {e["id"]} ใช้ได้กับศาลที่ชื่อขึ้นต้นด้วย {family}…{also} (ระบุชื่อเต็ม เช่น {eg}) แต่ spec ระบุศาล "{court}"')
        raise SystemExit(f'แบบ {e["id"]} เป็นแบบของ{want} แต่ spec ระบุศาล "{court}" — แบบนี้พิมพ์ชื่อศาลเจ้าของแบบไว้ ใช้กับศาลอื่นไม่ได้')
    if e["status"] == "fill_docx":
        return fill_docx(e, S, out_pdf)
    M = load_map(e)
    src = original_path(e, "render" if "render" in e else "original")
    raw = dict(S.get("fields", {}))
    if e["id"] == "lbc_rg4_summons" and raw.get("to"):      # ศาลพิมพ์คำว่า จำเลย ไว้ท้ายช่องแล้ว (จำเลยที่ ๑ ยังคงไว้)
        raw["to"] = re.sub(r"\s+จำเลย$", "", str(raw["to"]).strip())
    body_notes = []
    if M.get("body"):
        if not S.get("body"):
            raise SystemExit(f'แบบ {e["id"]} ต้องมี "body" (รายการเนื้อความ) ใน spec')
        M, src, body_vals = expand_body(e, M, src, S["body"], body_notes)
        raw.update(body_vals)
    elif S.get("body"):
        raise SystemExit(f'แบบ {e["id"]} ไม่มีส่วนเนื้อความ — ไม่ต้องใส่ "body"')
    if M.get("table"):
        if not S.get("rows"):
            raise SystemExit(f'แบบ {e["id"]} ต้องมี "rows" (รายการในตาราง) ใน spec')
        M, src, tvals = expand_table(e, M, src, S["rows"], raw, body_notes)
        raw.update(tvals)
    elif S.get("rows"):
        raise SystemExit(f'แบบ {e["id"]} ไม่มีตาราง — ไม่ต้องใส่ "rows"')
    # แบบที่ไฟล์เดียวรวมเอกสารหลายฉบับ (เช่น คำร้อง ๔๔/๑ กับคำร้องขอเข้าร่วมเป็นโจทก์): แผนที่ตั้ง "parts": [{"label", "pages"}]
    # ฉบับใดผู้ใช้ไม่ได้กรอกช่องใดเลย ตัดหน้าของฉบับนั้นออกจากผลลัพธ์ทั้งฉบับ ไม่ปล่อยหน้าที่มีแต่ชื่อศาลที่ระบบเติมเองติดออกไป
    drop_pages, run_warnings = set(), []
    run_warnings += body_notes
    if M.get("parts"):
        user_pages = {M["fields"][k].get("p", 1) for k, v in raw.items() if k in M["fields"] and str(v or "").strip()}
        live = [pt for pt in M["parts"] if user_pages & set(pt["pages"])]
        if not live:
            raise SystemExit(f'แบบ {e["id"]} รวมเอกสาร {len(M["parts"])} ฉบับ ({" · ".join(pt["label"] for pt in M["parts"])}) แต่ spec ไม่ได้กรอกฉบับใดเลย')
        for pt in M["parts"]:
            if pt not in live:
                drop_pages |= set(pt["pages"])
                run_warnings.append(f'ไฟล์ของศาลรวมเอกสารหลายฉบับ — spec ไม่ได้กรอกช่องใดของ "{pt["label"]}" (หน้า {cf.th_text("–".join(str(x) for x in (pt["pages"][0], pt["pages"][-1])))}) '
                                    f'จึงตัดหน้าดังกล่าวออกจากผลลัพธ์ ถ้าจะยื่นฉบับนั้นด้วยต้องกรอกช่องของฉบับนั้นมาใน spec')
    if prefix:
        if raw.get("court_suffix"):
            raise SystemExit('ช่อง court_suffix สคริปต์เติมจากชื่อศาลใน spec เอง — ไม่ต้องใส่ใน fields')
        raw["court_suffix"] = court[len(e["court"]):].strip()
    for ck in [k for k in M["fields"] if (k == "court_name" or k.endswith("_court_name"))]:
        if M["fields"][ck].get("p", 1) in drop_pages:
            continue
        # ช่อง "ศาล……" ของแบบ (ทุกหน้า): เติมจากชื่อศาลใน spec (ตัดคำว่า ศาล ที่แบบพิมพ์ไว้แล้ว) ถ้าใส่เองต้องตรงกัน
        want_name = court[len("ศาล"):]
        given = (raw.get(ck) or "").strip()
        if given and given.removeprefix("ศาล") != want_name:
            raise SystemExit(f'ช่อง {ck} "{given}" ไม่ตรงกับศาลใน spec "{court}" — เว้นช่องนี้ไว้ สคริปต์เติมให้เอง')
        raw[ck] = want_name
    dashed = dash_empty(M, raw, S.get("leave_blank") or [], drop_pages)
    dash_name_line2(M, raw)
    tight_phone(M, raw)
    for k, f in M["fields"].items():
        if f.get("p", 1) in drop_pages:
            continue
        # ช่องที่แบบให้กรอกซ้ำ (เช่น ชื่อ เลขคดี ในหลายหน้า) ตั้ง "same": <ช่องหลัก> ในแผนที่ — เติมจากช่องหลัก ห้ามใส่เอง
        if f.get("same"):
            if k in raw:
                errors.append(f'ช่อง "{k}" เติมจากช่อง "{f["same"]}" เอง — ไม่ต้องใส่ใน fields')
                raw.pop(k)
            if raw.get(f["same"]):
                raw[k] = raw[f["same"]]
        # ถ้อยคำมาตรฐานของช่อง ("default": "<ข้อความ>") — ใช้เมื่อ spec ไม่มีคีย์นี้เลย ใส่ค่าเองเมื่อข้อมูลจริงต่างไป ใส่ "" เพื่อเว้นว่าง
        elif "default" in f and k not in raw:
            raw[k] = f["default"]
            run_warnings.append(f'ช่อง "{k}" ({f.get("label", "")[:40]}) ใช้ถ้อยคำมาตรฐานของแบบ เพราะ spec ไม่ได้ระบุ — ต้องบอกผู้ใช้ให้ตรวจว่าตรงกับที่ตกลงกับลูกความ')
        # ช่องที่ปกติใช้ค่าเดียวกับช่องอื่น ("copy": <ช่อง>) เช่น ข้าพเจ้ายอมรับผิดชอบตามที่ = ชื่อทนายความ (ผู้ใช้กำหนด 1 ม.ค. 2570) — ใส่ค่าเองได้
        elif f.get("copy"):
            if k not in raw and str(raw.get(f["copy"]) or "").strip():
                raw[k] = raw[f["copy"]]
        # คำที่ผู้ใช้กำหนดให้พิมพ์ประจำในช่อง ("auto": "<คำ>", "auto_when": <ช่องที่ต้องมีค่า>) เช่น คำว่า ทนายความ ชิดขวาบรรทัด ขอแต่งให้
        # (ผู้ใช้กำหนด 15 ธ.ค. 2569 ยืนยัน 25 ธ.ค. 2569) — เติมเมื่อช่องที่อ้างมีค่า ห้ามใส่เอง
        elif f.get("auto"):
            if k in raw:
                errors.append(f'ช่อง "{k}" สคริปต์พิมพ์คำว่า {f["auto"]} ให้เอง — ไม่ต้องใส่ใน fields')
                raw.pop(k)
            if str(raw.get(f.get("auto_when", "")) or "").strip():
                raw[k] = f["auto"]
        # ช่องที่ประกอบจากหลายช่อง (เช่น เลขคดีเต็มบนหัวหน้าที่แบบพิมพ์ อท กับ /๒๕ ติดกันจนไม่มีที่ว่าง)
        # "compose": "อท {black_no}/๒๕{black_year}" — เติมเมื่อช่องที่อ้างมีค่าครบ ห้ามใส่เอง
        elif f.get("compose"):
            if k in raw:
                errors.append(f'ช่อง "{k}" สคริปต์ประกอบจากช่องอื่นเอง ({f["compose"]}) — ไม่ต้องใส่ใน fields')
                raw.pop(k)
            names = re.findall(r"\{(\w+)\}", f["compose"])
            if names and all(str(raw.get(n) or "").strip() for n in names):
                raw[k] = re.sub(r"\{(\w+)\}", lambda m: str(raw[m.group(1)]).strip(), f["compose"])
    # ช่องที่ไฟล์ของศาลพิมพ์ข้อความค้างไว้ ("fixed": "<ข้อความ>") — ต้องใส่ค่ามายืนยันว่าตรงกับที่พิมพ์ไว้ ตรงแล้วไม่พิมพ์ซ้ำ ไม่ตรงไม่ทำไฟล์
    for k, f in M["fields"].items():
        if "fixed" not in f or f.get("p", 1) in drop_pages:
            continue
        v = str(raw.pop(k, "") or "").strip()
        if not v and f.get("fixed_when") and not any(str(raw.get(x) or "").strip() for x in f["fixed_when"]):
            continue        # ส่วนของแบบที่ผู้ใช้ไม่ได้ใช้ (เช่น หลักประกันห้องชุด) — ไม่ต้องยืนยันข้อความที่ศาลพิมพ์ค้างในส่วนนั้น
        if not v:
            errors.append(f'ช่อง "{k}" ({f.get("label", "")}): ไฟล์ของศาลพิมพ์คำว่า {f["fixed"]} ค้างไว้ในช่องนี้ ต้องใส่ค่าจริงมายืนยันว่าตรงกัน')
        elif cf.th_text(v) != cf.th_text(f["fixed"]):
            errors.append(f'ช่อง "{k}" ({f.get("label", "")}): ไฟล์ของศาลพิมพ์คำว่า {f["fixed"]} ค้างไว้ แต่ข้อมูลจริงคือ {v} — กรอกลงแบบนี้แล้วจะผิด '
                          f'ไม่ทำไฟล์ และห้ามแก้ข้อความที่ศาลพิมพ์ไว้ — แจ้งผู้ใช้ว่าแบบฉบับนี้ใช้กับข้อมูลนี้ไม่ได้ ให้ขอแบบฉบับที่ตรงจากศาล '
                          f'(คัดไฟล์ต้นฉบับเปล่าให้ดูได้เมื่อผู้ใช้ขอ: --original {e["id"]})')
    values, arabic_ok, kept_marks = {}, {}, {}
    passport_fields = set(S.get("passport_fields", []))
    for k in passport_fields:
        if M["fields"].get(k, {}).get("digits") != "id_or_passport":
            errors.append(f'"passport_fields" ระบุช่อง "{k}" ซึ่งไม่ใช่ช่องเลขหนังสือเดินทางของแบบนี้')
    for k, v in raw.items():
        if k not in M["fields"]:
            errors.append(f'ไม่มีช่อง "{k}" ในแบบ {e["id"]} (ดูชื่อช่องด้วย --fields {e["id"]})')
            continue
        if v is None or str(v).strip() == "":
            continue
        v = str(v)
        fk = M["fields"][k]
        # มาร์กอัปของเนื้อความที่ติดมาในช่องกรอก: [[…]] ใช้ได้ (ห้ามตัดกลาง) · ตัวหนาใช้ไม่ได้ พิมพ์ธรรมดา — เดิมพิมพ์วงเล็บติดลงแบบ (2 ม.ค. 2570)
        if "[[" in v:
            HOLD[k] = [cf.th_text(x).translate(cf.UNPUA) for x in MARK_IN.findall(v)]
            v = MARK_IN.sub("\\1", v)
        if re.search(r"\{\{.+?\}\}|\*\*.+?\*\*", v):
            v = re.sub(r"\{\{(.+?)\}\}|\*\*(.+?)\*\*", lambda m: m.group(1) or m.group(2), v)
            run_warnings.append(f'ช่อง "{k}" พิมพ์ตัวหนาไม่ได้ จึงพิมพ์เป็นตัวธรรมดา')
        if "[[" in v or "]]" in v:
            errors.append(f'ช่อง "{k}" มีเครื่องหมาย [[ หรือ ]] ไม่ครบคู่ — แก้ใน spec ก่อน')
        if fk.get("after_title"):
            # แบบพิมพ์คำนำหน้า นาย/นาง/นางสาว ไว้หน้าช่องแล้ว — ตัดคำนำหน้าที่ซ้ำออกจากค่าที่กรอก ไม่ให้ออกเป็น "นาย/นาง/นางสาว นาย…"
            m_t = TITLE_RE.match(v.strip())
            if m_t:
                v = v.strip()[m_t.end():].strip()
                run_warnings.append(f'ช่อง "{k}": แบบพิมพ์คำนำหน้า นาย/นาง/นางสาว ไว้หน้าช่องแล้ว จึงตัดคำว่า {m_t.group(1)} ออกจากชื่อที่กรอก (ลงเฉพาะ {v}) — '
                                    f'ให้ผู้ใช้ขีดฆ่าคำนำหน้าที่ไม่ใช้ในแบบด้วยมือ ให้เหลือ {TITLE_FULL.get(m_t.group(1), m_t.group(1))}')
                if not v:
                    continue
            else:
                run_warnings.append(f'ช่อง "{k}": แบบพิมพ์คำนำหน้า นาย/นาง/นางสาว ไว้หน้าช่อง แต่ชื่อที่กรอก ({v}) ไม่ได้ขึ้นต้นด้วยคำนำหน้าสามคำนี้ — '
                                    f'ลงชื่อตามที่กรอก ให้ผู้ใช้ขีดฆ่าคำนำหน้าที่ไม่ใช้ในแบบด้วยมือ')
        if fk.get("raw"):
            if not RAW_OK.search(k):
                raise SystemExit(f'แผนที่ช่องของแบบ {e["id"]} ตั้ง raw ที่ช่อง "{k}" ซึ่งไม่ใช่ช่องอีเมลหรือไลน์ไอดี — แผนที่ผิด (ตัวเลขทุกช่องต้องเป็นเลขไทย) แจ้งผู้ดูแลระบบ')
            values[k] = v
            arabic_ok[k] = "อีเมล/ชื่อบัญชีผู้ใช้"
        elif fk.get("digits") == "id_or_passport":
            # ช่องที่แบบให้ใส่ได้ทั้งเลขประจำตัวประชาชนและเลขหนังสือเดินทาง: เลขบัตร ๑๓ หลักเป็นเลขไทย · เลขหนังสือเดินทางคงตามเล่ม (อารบิก)
            core = re.sub(r"[\s\-]", "", v).translate(TH2AR)
            if k in passport_fields or re.search(r"[A-Za-z]", core):
                values[k] = v.translate(TH2AR)
                arabic_ok[k] = "เลขหนังสือเดินทาง คงตามเล่ม"
            elif core.isdigit() and len(core) == 13:
                values[k] = cf.th_text(v)
            else:
                errors.append(f'ช่อง "{k}" ({fk.get("label", "")}): ค่า "{v}" ไม่ใช่เลขประจำตัวประชาชน ๑๓ หลัก และไม่มีอักษรละตินแบบเลขหนังสือเดินทาง '
                              f'ระบบจึงไม่รู้ว่าต้องเป็นเลขไทยหรือคงเลขอารบิก — ถ้าเป็นเลขหนังสือเดินทางให้เพิ่ม "passport_fields": ["{k}"] ใน spec (นอก fields) ถ้าเป็นเลขบัตรให้ตรวจจำนวนหลัก')
                continue
        else:
            kept = cf.KEEP_MARK.findall(v)
            values[k] = cf.th_text(v).translate(cf.UNPUA)     # {=…=} = ชื่อบัญชีผู้ใช้ที่ต้องคงตามพิมพ์ (กติกาเดียวกับ court_form.py)
            if kept:
                kept_marks[k] = kept
        if e.get("case_digits") == "arabic" and re.fullmatch(r"(black|red)_(no|year)", k):
            # แบบที่พิมพ์ /25 เป็นเลขอารบิกไว้ — เลขคดีและปีกรอกเป็นเลขอารบิกให้ไปทางเดียวกับตัวพิมพ์ของแบบ ไม่ให้ออกเป็น /25๖๙
            values[k] = values[k].translate(TH2AR)
            arabic_ok[k] = "แบบพิมพ์ /25 เป็นเลขอารบิก"
    # ด่าน ๘ เลขไทย: ค่าที่จะกรอกต้องไม่มีเลขอารบิกนอกข้อยกเว้น (อีเมล ที่อยู่เว็บ ชื่อบัญชีผู้ใช้ เลขหนังสือเดินทาง เลขคดีของแบบที่พิมพ์ /25)
    for k, v in values.items():
        if k in arabic_ok:
            continue
        t = cf.KEEP_ARABIC.sub("", v)
        for kp in kept_marks.get(k, []):
            t = t.replace(kp, "", 1)
        if re.search(r"[0-9]", t):
            errors.append(f'ช่อง "{k}" ({M["fields"][k].get("label", "")}) ยังมีเลขอารบิกในค่าที่จะกรอก "{v}" — ตัวเลขในแบบต้องเป็นเลขไทย')
    if errors:
        raise SystemExit("คำเตือน — ต้องแก้ก่อน:\n  - " + "\n  - ".join(errors))
    # ช่องต่อ (next) ที่ผู้ใช้ไม่ได้กรอกเอง: ส่งเป็นช่องว่างไปด้วย ให้ข้อความของช่องก่อนหน้าไหลต่อได้เมื่อยาวเกิน
    flow_only = {}
    for k in list(values):
        n, seen = M["fields"][k].get("next"), set()
        while n and n in M["fields"] and n not in seen and n not in values and M["fields"][n].get("p", 1) not in drop_pages:
            seen.add(n); flow_only[n] = k
            n = M["fields"][n].get("next")
    keep_n = int(M.get("output_pages", M["pages"]))
    for k in list(values) + list(flow_only):
        pk = M["fields"][k].get("p", 1)
        if k in values and (pk > keep_n or pk in drop_pages):
            raise SystemExit(f'ช่อง "{k}" อยู่หน้า {pk} ซึ่งไม่อยู่ในผลลัพธ์ (ผลลัพธ์เก็บ {keep_n} หน้า) — แผนที่ช่องผิด แจ้งผู้ดูแลระบบ')
    flow_only = {k: v for k, v in flow_only.items() if M["fields"][k].get("p", 1) <= keep_n}
    html, used = build_html(M, {**values, **{k: "" for k in flow_only}}, font_css(), flow_only)

    from playwright.sync_api import sync_playwright
    from pypdf import PdfReader, PdfWriter
    with tempfile.TemporaryDirectory() as d:
        ov = os.path.join(d, "overlay.pdf")
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page()
            # ช่องเติมซ้ำในใบรับหมาย ("or_blank" ในแผนที่): ลงไม่พอ ย่อชื่อคู่ความเป็น กับพวก ก่อน ยังไม่พอเว้นว่างให้เขียนด้วยมือ (31 ธ.ค. 2569)
            for _ in range(4):
                pg.set_content(html)
                pg.evaluate("document.fonts.ready")
                res = pg.evaluate(FILL_JS, [0.5])
                over = [k for k, r in res.items() if not r["ok"] and M["fields"][k].get("or_blank")]
                if not over:
                    break
                for k in over:
                    short = re.sub(r"(?: กับพวกรวม .+ คน| ที่ ๑ .+ ที่ ๒)$", " กับพวก", values[k])
                    if short == values[k]:             # ยังไม่พอ ตัดฐานะที่ต่อท้ายชื่อ (ในฐานะ… หรือ โดย…ผู้แทน) เหลือชื่อ (1 ม.ค. 2570)
                        short = re.sub(r"\s+(?:ในฐานะ|โดย(?=นาย|นาง|ร้อย|พัน|พล|ว่าที่)).*?(?=(?: กับพวก)?$)", "", values[k])
                    if short != values[k]:
                        values[k] = short
                    else:
                        run_warnings.append(f'ช่อง "{k}" ({M["fields"][k].get("label", "")}): ช่องของศาลแคบ ข้อความ {values[k]} ลงไม่พอ จึงเว้นว่างไว้ ให้เขียนด้วยมือ')
                        del values[k]
                html, used = build_html(M, {**values, **{k: "" for k in flow_only}}, font_css(), flow_only)
            pg.pdf(path=ov, prefer_css_page_size=True, print_background=False)
            br.close()
        full_fonts(ov)
        notes = []
        for k, r in res.items():
            fk = M["fields"][k]
            lab = fk.get("label", "")
            floor = float(fk.get("min_pt", field_floor(fk)))
            if not r["ok"]:
                if r.get("next") and r.get("next_own"):
                    errors.append(f'ช่อง "{k}" ({lab}) ข้อความยาวเกินที่ว่าง (เนื้อความไม่ย่อต่ำกว่า {floor:g} pt) และช่องต่อ "{r["next"]}" มีข้อความที่กรอกมาเองอยู่แล้ว ระบบจึงไหลต่อให้ไม่ได้ — '
                                  f'ย้ายข้อความส่วนเกินไปไว้ต้นช่อง "{r["next"]}" เอง หรือรวมข้อความทั้งหมดไว้ในช่อง "{k}" ช่องเดียวแล้วให้ระบบไหลต่อเอง')
                elif r.get("next"):
                    errors.append(f'ช่อง "{k}" ({lab}) ข้อความยาวเกินที่ว่างของแบบแม้ไหลต่อไปช่องต่อจนสุดแล้ว (เนื้อความไม่ย่อต่ำกว่า {floor:g} pt) — ย่อข้อความ หรือทำเป็นเอกสารแนบท้ายแล้วอ้างในช่อง')
                elif len(fk.get("segs", [])) >= 3:
                    errors.append(f'ช่อง "{k}" ({lab}) ข้อความยาวเกินที่ว่าง {len(fk["segs"])} บรรทัดของช่อง (เนื้อความไม่ย่อต่ำกว่า {floor:g} pt และช่องนี้ไม่มีช่องต่อให้ไหล) — '
                                  f'ย่อข้อความ แบ่งไปกรอกข้อถัดไปของแบบถ้ามี (ดู --fields) หรือทำเป็นเอกสารแนบท้ายแล้วอ้างในช่อง')
                else:
                    errors.append(f'ช่อง "{k}" ({lab}) ข้อความยาวเกินช่องแม้ย่อถึง {floor:g} pt — ย่อข้อความ หรือทำเป็นเอกสารแนบท้ายแล้วอ้างในช่อง')
                continue
            if r.get("flow"):
                nf = M["fields"][r["flow"]]
                notes.append(f'ช่อง "{k}" ยาวเกินที่ว่าง ข้อความส่วนที่เหลือไหลต่อไปช่อง "{r["flow"]}" (หน้า {nf.get("p", 1)}) — เปิดภาพตรวจรอยต่อ และต้องบอกผู้ใช้')
            if k in HOLD and any(all(h not in t for t in r["parts"]) for h in HOLD[k]) and not r.get("flow"):
                notes.append(f'ช่อง "{k}" ({lab}) ช่องของศาลแคบ จึงตัดบรรทัดกลางข้อความที่ครอบด้วย [[…]]')
            if r.get("alt"):
                notes.append(f'ช่อง "{k}" ยาวเกินบรรทัดเดียว ลงเป็น {r["lines"]} บรรทัดในช่องเดียวกัน ขนาด {r["pt"]:g} pt')
            elif r["pt"] < float(fk.get("pt", M.get("font_pt", 16))):
                small = (len(fk.get("segs", [])) == 1 and r["pt"] < SMALL_NOTE_PT and not fk.get("raw"))
                notes.append(f'ช่อง "{k}" ย่อเป็น {r["pt"]:g} pt ให้พอดีช่อง' + (' — ช่องของแบบแคบ ตัวอักษรเล็ก ถ้าย่อคำได้ (เช่น เดือนย่อ ม.ค.) ให้ใช้คำย่อ หรือให้ผู้ใช้เขียนเอง' if small else ''))
        # ๕ อ่านกลับจากชั้นที่พิมพ์ทับ
        txt = norm(subprocess.run(["pdftotext", "-layout", ov, "-"], capture_output=True, text=True).stdout)
        for k, v in values.items():
            f = M["fields"][k]
            if f.get("kind") in ("check", "strike") or (k in res and not res[k]["ok"]):
                continue        # ช่องที่ลงไม่ได้รายงานไว้แล้วข้างบน
            want = norm(v.replace("-", "")) if f.get("kind") == "boxes" else norm(v)
            if f.get("kind") == "boxes":
                if not all(ch in txt for ch in want):
                    errors.append(f'ช่อง "{k}" อ่านกลับไม่ครบ')
            else:
                # ข้อความที่ลงจริงของช่อง (รวมส่วนที่ไหลต่อไปช่องถัดไป) ต่อกันต้องได้ข้อความเดิมครบทุกตัวอักษร
                parts, n, flowed = [], k, False
                while n and res.get(n, {}).get("ok"):
                    parts += res[n]["parts"]
                    n = res[n].get("flow")
                    flowed = flowed or bool(n)
                parts_ok = bool(parts) and all(norm(x) in txt for x in parts) and norm("".join(parts)) == want
                if flowed or res.get(k, {}).get("alt"):
                    good = parts_ok
                else:
                    # ช่องหลายบรรทัดในคอลัมน์แคบ (เช่น ช่องตาราง) คำถูกตัดข้ามบรรทัด — ตรวจทีละบรรทัดและต่อกันต้องได้ข้อความเดิม
                    good = want in txt or all(norm(w) in txt for w in v.split()) or parts_ok
                if not good:
                    errors.append(f'ช่อง "{k}" ({f.get("label","")}) อ่านกลับจากไฟล์ไม่ตรงกับที่สั่งกรอก')
        # ๘ (ซ้ำที่ชั้นพิมพ์ทับ) เลขอารบิกที่พิมพ์ออกจริงต้องมาจากช่องข้อยกเว้นเท่านั้น
        n_ok = sum(len(re.findall(r"[0-9]", v)) for k, v in values.items() if k in arabic_ok) \
            + sum(len(re.findall(r"[0-9]", m.group(0))) for k, v in values.items() if k not in arabic_ok for m in cf.KEEP_ARABIC.finditer(v)) \
            + sum(len(re.findall(r"[0-9]", x)) for xs in kept_marks.values() for x in xs)
        n_ar = len(re.findall(r"[0-9]", txt))
        if n_ar > n_ok:
            errors.append(f"ชั้นข้อความที่กรอกมีเลขอารบิก {n_ar} ตัว เกินกว่าที่ข้อยกเว้นยอม ({n_ok} ตัว) — ตัวเลขในแบบต้องเป็นเลขไทย")
        # รวมชั้นข้อความกับหน้าต้นฉบับ
        ro, rv = PdfReader(src), PdfReader(ov)
        if len(ro.pages) != M["pages"]:
            errors.append(f"ต้นฉบับมี {len(ro.pages)} หน้า แผนที่ช่องระบุ {M['pages']} หน้า")
        w = PdfWriter()
        # output_pages: ต้นฉบับบางแบบต่อท้ายด้วยใบต่อเปล่าหลายหน้า (เช่น cccm3_salary_deduction ๓๑ หน้า) — ผลลัพธ์เก็บเฉพาะหน้าแรก N หน้า
        keep = int(M.get("output_pages", len(ro.pages)))
        kept_idx = []
        for i, page in enumerate(ro.pages):
            if i >= keep:
                break
            if (i + 1) in drop_pages:
                continue
            kept_idx.append(i)
            if i < len(rv.pages) and page.rotation % 360:
                # หน้าที่ต้นฉบับตั้งค่าหมุนไว้ (เช่น ภาพสแกนของภาค ๕ หมุน 270) — แผนที่ช่องวัดจากหน้าที่หมุนแล้ว (หน้าตั้งตามที่เห็น)
                # หมุนชั้นข้อความกลับเข้าพิกัดเดิมของหน้า ไม่แตะเนื้อหน้าต้นฉบับ (ย้ายการหมุนเข้าเนื้อหน้าทำให้ภาพสแกนถูกวาดใหม่ ด่านตรวจ ๖ ไม่ผ่าน)
                from pypdf import Transformation
                mb = page.mediabox
                bx, by, bw, bh = float(mb.left), float(mb.bottom), float(mb.width), float(mb.height)
                rot = page.rotation % 360
                t = {90: Transformation().rotate(90).translate(bw, 0),
                     180: Transformation().rotate(180).translate(bw, bh),
                     270: Transformation().rotate(-90).translate(0, bh)}[rot].translate(bx, by)
                page.merge_transformed_page(rv.pages[i], t)
            elif i < len(rv.pages):
                page.merge_page(rv.pages[i])
            w.add_page(page)
        merged = os.path.join(d, "merged.pdf")
        with open(merged, "wb") as fh:
            w.write(fh)
        # ๖ ภาพนอกช่องกรอกต้องเหมือนต้นฉบับ
        DPI = 100
        k = DPI / 72
        a = raster(src, DPI, d, "cmp_a")
        b = raster(merged, DPI, d, "cmp_b")
        if len(b) != len(kept_idx):
            errors.append(f"ผลลัพธ์มี {len(b)} หน้า ไม่ตรงกับที่ควรเป็น {len(kept_idx)} หน้า")
        for i, pa, pb in [(i0 + 1, a[i0], pb_) for i0, pb_ in zip(kept_idx, b)]:
            ia, ib = Image.open(pa).convert("L"), Image.open(pb).convert("L")
            if ia.size != ib.size:
                errors.append(f"หน้า {i}: ขนาดหน้าหลังกรอกไม่เท่าต้นฉบับ")
                continue
            diff = ImageChops.difference(ia, ib).point(lambda v: 255 if v > 48 else 0)
            # ๗ ข้อความที่กรอกต้องไม่ทับตัวพิมพ์เดิมของแบบ: ในแถบเหนือเส้นไข่ปลา ตรงคอลัมน์ที่มีหมึกใหม่ ต้นฉบับต้องว่าง
            dark = ia.point(lambda v: 255 if v < 110 else 0)
            for name, rects in used.items():
                if M["fields"][name].get("kind") or M["fields"][name].get("over_text"):
                    continue
                for (p, x0, x1, y, hh) in rects:
                    if p != i:
                        continue
                    band = (int(x0 * k), int((y - 14) * k), int(x1 * k) + 1, int((y - 4.5) * k))
                    ink = diff.crop(band)
                    bb = ink.getbbox()
                    if not bb:
                        continue
                    cols = (band[0] + bb[0], band[1], band[0] + bb[2], band[3])
                    n = dark.crop(cols).histogram()[255]
                    if n > 8:
                        errors.append(f'ช่อง "{name}" ({M["fields"][name].get("label", "")}) ทับตัวพิมพ์เดิมของแบบ (หน้า {i} x {cols[0]/k:.0f}–{cols[2]/k:.0f} pt) — แผนที่ช่องผิดหรือข้อความยาวเกิน')
            for name, rects in used.items():
                for (p, x0, x1, y, hh) in rects:
                    if p != i:
                        continue
                    up = (hh if hh else PAD_ABOVE)
                    box = (int((x0 - PAD_X) * k), int((y - up) * k), int((x1 + PAD_X) * k) + 1, int((y + PAD_BELOW) * k) + 1)
                    diff.paste(0, box)
            bb = diff.getbbox()
            if bb:
                errors.append(f"หน้า {i}: มีจุดที่ต่างจากต้นฉบับนอกช่องกรอก บริเวณ x {bb[0]/k:.0f}–{bb[2]/k:.0f} pt, y {bb[1]/k:.0f}–{bb[3]/k:.0f} pt (ข้อความล้นออกนอกช่อง)")
        if errors:
            print("คำเตือน — ต้องแก้ก่อนส่งไฟล์:")
            for x in errors:
                print("  - " + x)
            return 2
        os.replace(merged, out_pdf) if os.path.dirname(os.path.abspath(out_pdf)) == d else __import__("shutil").copyfile(merged, out_pdf)
        # ภาพตรวจแยกไว้ในโฟลเดอร์ย่อย ไม่ปนกับไฟล์ที่จะส่งผู้ใช้ (2 ม.ค. 2570)
        pv = os.path.join(os.path.dirname(os.path.abspath(out_pdf)), "_ภาพตรวจ")
        os.makedirs(pv, exist_ok=True)
        base = os.path.join(pv, os.path.splitext(os.path.basename(out_pdf))[0])
        subprocess.run(["pdftoppm", "-r", "110", "-png", out_pdf, base], check=True)
    flowed_into = {k for k in flow_only if res.get(k, {}).get("ok")}
    blank = [f'{k} ({M["fields"][k].get("label", "")})' for k in M["fields"] if k not in values and k not in flowed_into and not M["fields"][k].get("court_use") and "fixed" not in M["fields"][k] and M["fields"][k].get("p", 1) not in drop_pages]
    at = ("" if court.startswith("ศาล") else "ศาล") + court if court else "ยังไม่ระบุศาล"      # แบบทั่วไปไม่พิมพ์ชื่อศาลในทะเบียน บอกศาลที่ยื่นแทน (2 ม.ค. 2570)
    print(f'แบบ: {e["title"]} · ' + (e["court"] if e["court"].strip() != "ศาล" else f"แบบทั่วไปของสำนักงานศาลยุติธรรม · ยื่น{cf.th_text(at)}"))
    print(f'ต้นฉบับ: {e["original"]["file"]} · {("ที่มา: " + e["original"]["source"]) if e["original"].get("source") else ("ดึงจากเว็บไซต์ศาลเมื่อ " + thai_date(e["original"]["fetched"]))} · sha256 {e["original"]["sha256"][:16]}… ตรงทะเบียน')
    if "render" in e:
        r = e["render"]
        print(f'ฐานที่กรอก: {r["file"]} · {r["made"]} · sha256 {r["sha256"][:16]}… ตรงทะเบียน — '
              + ('ต้องบอกผู้ใช้ว่าฐานที่กรอกปรับตำแหน่งจากไฟล์ของศาลตามที่ระบุ' if r.get("adjusted") else
                 'ศาลเผยแพร่แบบนี้เป็นไฟล์ Word ต้องบอกผู้ใช้ว่า PDF ฐานแปลงจากไฟล์ของศาลโดยไม่แก้เนื้อหา'))
    print(f'กรอก {len(values)} ช่อง · ด่านตรวจผ่านครบ (อ่านกลับได้ทุกช่อง · ภาพนอกช่องกรอกเหมือนต้นฉบับ · ไม่ทับตัวพิมพ์เดิม)')
    for n in notes:
        print("หมายเหตุ: " + n)
    for n in TIGHTENED:
        print("หมายเหตุ: ช่องแคบ พิมพ์เลขโทรศัพท์ติดกันไม่มีขีด — " + n)
    for k, why in arabic_ok.items():
        if re.search(r"[0-9]", values.get(k, "")):
            print(f'หมายเหตุ: ช่อง "{k}" คงเลขอารบิก ({why})')
    for k, xs in kept_marks.items():
        print(f'หมายเหตุ: ช่อง "{k}" คงตามที่พิมพ์ใน {{=…=}}: {" ".join(xs)} — ใช้ได้เฉพาะชื่อบัญชีผู้ใช้ (เช่น ไลน์ไอดี)')
    for k, f in M["fields"].items():
        if "fixed" in f and f.get("p", 1) not in drop_pages:
            print(f'หมายเหตุ: ช่อง "{k}" ไฟล์ของศาลพิมพ์คำว่า {f["fixed"]} ไว้แล้ว ตรงกับข้อมูลที่ให้มา จึงไม่พิมพ์ซ้ำ — ต้องบอกผู้ใช้')
    if dashed:
        if DASH_WHOLE: print("คำเตือน (ต้องบอกผู้ใช้): ข้อมูลบุคคลต่อไปนี้ไม่มีเลยทั้งชุด จึงใส่ - ทุกช่อง: " + " · ".join(DASH_WHOLE) + " — ให้ผู้ใช้ตรวจว่ามีข้อมูลจริงหรือไม่ โดยเฉพาะที่อยู่ของจำเลยซึ่งใช้ส่งหมาย")
        print(f"หมายเหตุ: ไม่มีข้อมูล ใส่ - แล้ว {len(dashed)} ช่อง: " + " · ".join(f'{k} ({M["fields"][k].get("label", "")})' for k in dashed) + " — ต้องบอกผู้ใช้ ช่องใดมีข้อมูลจริงให้ใส่แทน")
    if blank and any(M["fields"][b.split(" (")[0]].get("kind") != "strike" for b in blank):
        keys = [k for k in M["fields"] if M["fields"][k].get("kind") != "strike" and k not in values and k not in flowed_into and not M["fields"][k].get("court_use") and "fixed" not in M["fields"][k] and M["fields"][k].get("p", 1) not in drop_pages]
        checks = [k for k in keys if M["fields"][k].get("kind") == "check"]
        series, single = {}, []
        for k in keys:
            if k in checks:
                continue
            m_ = re.fullmatch(r"([a-z_]*?[a-z])_?(\d+)(_[a-z_]+)?", k)
            (series.setdefault((m_.group(1), m_.group(3) or ""), []).append(int(m_.group(2))) if m_ else single.append(k))
        for (a_, b_), ns in list(series.items()):
            if len(ns) < 4:
                single += [k for k in keys if re.fullmatch(rf"{a_}_?(\d+){b_}", k) and k not in checks]
                series.pop((a_, b_))
        print(f"ช่องที่ยังว่าง {len(keys)} ช่อง —")
        if single:
            print("  ช่องข้อความ: " + " · ".join(f'{k} ({M["fields"][k].get("label", "")})' for k in keys if k in single))
        if series:
            print("  ช่องชุดลำดับ (แถว/รายการที่ไม่ได้ใช้): " + " · ".join(f"{a_}{min(ns)}–{max(ns)}{b_} ({len(ns)} ช่อง)" for (a_, b_), ns in series.items()))
        if checks:
            print("  ช่องกาที่ไม่ได้กา (กาได้เมื่อผู้ใช้บอกข้อเท็จจริงที่เข้าได้ตัวเลือกเดียว ห้ามเติมข้อเท็จจริงหรือจัดประเภททางกฎหมายเอง — ช่องที่น่าจะต้องกาให้รายงานผู้ใช้ตัดสิน): " + " · ".join(f'{k} ({M["fields"][k].get("label", "")})' for k in checks))
    for wmsg in M.get("warnings", []):
        print("คำเตือนของแบบ (ต้องบอกผู้ใช้): " + wmsg)
    for wmsg in run_warnings:
        print("คำเตือน (ต้องบอกผู้ใช้): " + wmsg)
    if M.get("unfilled"):
        print("ส่วนที่ระบบไม่กรอก/ข้อควรรู้ของแบบ: " + " · ".join(M["unfilled"]))
    print(f"เขียน {out_pdf} และภาพ {base}-*.png — เปิดภาพตรวจด้วยตาก่อนส่ง")
    return 0


def main():
    import signal
    if hasattr(signal, "SIGPIPE"):   # ต่อท่อไป head แล้วท่อปิดก่อน — อย่าให้ล้มก่อนเขียนไฟล์ (eval รอบ 4)
        signal.signal(signal.SIGPIPE, signal.SIG_IGN)
    ap = argparse.ArgumentParser(description="กรอกข้อความลงบนแบบพิมพ์ต้นฉบับของศาล")
    ap.add_argument("spec", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--sources", action="store_true",
                    help="ใช้คู่กับ --list: แสดงที่มา วันที่ดึง และ sha256 ของไฟล์ต้นฉบับทุกไฟล์ (รวมแบบทั่วไปใน forms/sources_coj.json) · คืนค่า 1 ถ้ามีไฟล์ที่ไม่มีที่มา")
    ap.add_argument("--fields")
    ap.add_argument("--court", help="ใช้คู่กับ --fields/--example/--original ของรหัสกลาง labor_poa labor_ehearing labor_witness_statement: ชื่อศาลแรงงานที่จะยื่น สคริปต์เลือกแบบให้")
    ap.add_argument("--example", metavar="ID", help="พิมพ์ตัวอย่าง spec ของแบบ (จากข้างสคริปต์ หรือดึงจากคลัง)")
    ap.add_argument("--original", nargs=2, metavar=("ID", "OUTDIR"),
                    help="คัดไฟล์ต้นฉบับของศาล (ดึงจากคลังถ้าไม่มีในเครื่อง ตรวจ sha256) ไปไว้ที่ OUTDIR — ใช้ส่งแบบที่สถานะ ส่งต้นฉบับให้กรอกเอง")
    a = ap.parse_args()
    for k in ("fields", "example", "original"):
        v = getattr(a, k)
        g = v and (v[0] if k == "original" else v)
        if g in LABOR_PICK:
            fid, full = labor_pick(g, a.court)
            print(f'{LABOR_PICK[g]["name"]}ของ{full}: แบบ {fid}')
            setattr(a, k, [fid, v[1]] if k == "original" else fid)
    if a.original:
        e = entry(a.original[0])
        if e is None or "file" not in e.get("original", {}):
            raise SystemExit(f"ไม่พบแบบ {a.original[0]} ในทะเบียน (ดู --list)")
        import shutil
        src = original_path(e)
        os.makedirs(a.original[1], exist_ok=True)
        import re as _re
        import unicodedata as _ud
        keep = "".join(c if (_ud.category(c)[0] in "LMN" or c in " .-") else " " for c in e["title"].replace("/", "-"))
        name = _re.sub(r"\s+", " ", keep).strip()[:80]
        dst = os.path.join(a.original[1], name + os.path.splitext(src)[1])
        shutil.copy(src, dst)
        print(f'คัดต้นฉบับแล้ว: {dst}\nศาล: {e["court"]} · ที่มา: {e["original"].get("url", "")} · ดึงเมื่อ {e["original"].get("fetched", "")} · sha256 ตรงทะเบียน')
        if e.get("render", {}).get("adjusted"):          # ไฟล์ของศาลพิมพ์ผิดตำแหน่งหรือหัวขาด — ส่งฉบับที่ปรับแล้วไปด้วย
            fx = os.path.splitext(dst)[0] + " ฉบับปรับแล้ว.pdf"
            shutil.copy(original_path(e, "render"), fx)
            print(f'ฉบับปรับแล้ว: {fx}\n{e["render"]["made"]}\nต้องบอกผู้ใช้ว่าไฟล์ต้นฉบับของศาลผิดตรงใด และให้ใช้ฉบับปรับแล้ว')
        return 0
    if a.example:
        fn = a.example.replace("_", "-") + ".json"
        cands = [os.path.join(ROOT, "examples", "original", fn), os.path.join(CACHE, "examples", "original", fn)]
        p = next((c for c in cands if os.path.exists(c)), None)
        if p is None:
            import urllib.request
            p = cands[1]
            os.makedirs(os.path.dirname(p), exist_ok=True)
            try:
                urllib.request.urlretrieve(RAW + "examples/original/" + fn, p)
            except Exception as ex:
                raise SystemExit(f"ไม่พบตัวอย่างของแบบ {a.example} ({ex}) — ดูชื่อช่องด้วย --fields {a.example}")
        print(open(p, encoding="utf-8").read())
        print("\n(ตัวอย่างเป็นข้อมูลสมมติ ใช้ดูรูป spec เท่านั้น ห้ามคัดค่าไปใช้)")
        return 0
    if a.list and a.sources:
        return list_sources()
    if a.list:
        R = registry()
        by = {}
        for e in R["forms"]:
            by.setdefault(e["court"], []).append(e)
        for c, es in by.items():
            print(c)
            for e in es:
                st = {"fill": "กรอกลงต้นฉบับได้", "fill_docx": "กรอกลงไฟล์ Word ของศาลได้", "original_only": "ส่งต้นฉบับให้กรอกเอง", "court_form": "ใช้ court_form.py"}.get(e["status"], e["status"])
                fam = (f' · ใช้ได้กับศาลที่ชื่อขึ้นต้นด้วย {e["court_family"]}' + "".join(f" / {x}" for x in e.get("court_family_also", []))) if e.get("court_family") else ""
                if any("fixed" in f_ for f_ in (json.load(open(os.path.join(FORMS, e["map"]), encoding="utf-8"))["fields"].values()
                                                 if e.get("map") and os.path.exists(os.path.join(FORMS, e["map"])) else [])):
                    fam += " · มีข้อความที่ศาลพิมพ์ค้าง ใช้ได้เฉพาะข้อมูลที่ตรง (ดู --fields)"
                print(f'  {e["id"]:34s} {e["title"]}  [{st}{fam}]')
        return 0
    if a.fields:
        e = entry(a.fields)
        if e is None or e["status"] not in ("fill", "fill_docx"):
            raise SystemExit("ไม่พบแบบนี้ในกลุ่มที่กรอกลงต้นฉบับได้")
        M = load_map(e)
        if e["status"] == "fill_docx":
            print(f'{e["title"]} · {e["court"]} · ไฟล์ Word ของศาล ผลลัพธ์เป็น .docx')
            for k, f in M["fields"].items():
                print(f'  {k:22s} {f["label"]}')
            print('  นอก fields: "issues": ["ถ้อยคำประเด็นที่ ๑", …] (จำเป็น · ขึ้นย่อหน้าใหม่ในประเด็นเดียวกันใช้ \\n)')
            return 0
        print(f'{e["title"]} · {e["court"]} · {M["pages"]} หน้า')
        for wmsg in M.get("warnings", []):
            print("  คำเตือนของแบบ: " + wmsg)
        for k, f in M["fields"].items():
            kind = {"boxes": f'ช่องตัวเลข {len(f.get("boxes", []))} ช่อง', "check": "ช่องกา (ใส่ ✓ เมื่อค่าไม่ว่าง)"}.get(f.get("kind")) or f'{len(f.get("segs", []))} บรรทัด'
            print(f'  {k:22s} หน้า {f.get("p", 1)} · {f.get("label", "")} · {kind}' + (" · สำหรับศาลใช้" if f.get("court_use") else "") + (f' · เติมจากช่อง {f["same"]} เอง ไม่ต้องใส่' if f.get("same") else "") + (f' · สคริปต์ประกอบเอง ({f["compose"]}) ไม่ต้องใส่' if f.get("compose") else ""))
        return 0
    if not (a.spec and a.out):
        ap.error("ต้องระบุ spec และไฟล์ผล")
    return fill(a.spec, a.out)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:   # ผู้เรียกปิดท่อ (เช่น | head) หลังเขียนไฟล์แล้ว
        try:
            sys.stdout = open(os.devnull, "w")
        except Exception:
            pass
        sys.exit(0)
