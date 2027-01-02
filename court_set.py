#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""จัดชุดยื่นศาล: รวมแบบพิมพ์หลายฉบับกับเอกสารท้ายคำคู่ความเป็น PDF ไฟล์เดียว พร้อมพิมพ์

    python3 court_set.py set.json ชุดยื่นศาล.pdf
    python3 court_set.py --example [answer|complaint|witness]        # ตัวอย่างชุด (ข้อมูลสมมติทั้งหมด)

set.json
  case       ข้อมูลร่วมของคดี (court case_kind black_no black_year plaintiffs defendants drafter …) เติมให้ทุกฉบับที่ไม่ได้ตั้งเอง
  certifier  {"name", "role"} ผู้รับรองสำเนาเอกสารท้าย เช่น {"name": "นายทนาย ตัวอย่าง", "role": "ทนายความจำเลยที่ ๒"}
  parts      เรียงตามลำดับยื่น แต่ละรายการเป็นอย่างใดอย่างหนึ่ง
     {"title", "spec": {…} หรือ "ไฟล์.json"}      แบบพิมพ์ศาล (ส่งต่อ court_form.py หรือ court_original.py)
     {"title", "pdf": "ไฟล์.pdf"}                   ไฟล์ที่ทำเสร็จแล้ว
     {"exhibits": [{"no", "title", "files": [ไฟล์ภาพหรือ PDF], "pages": [หน้า]}], "of": "คำให้การ"}   เอกสารท้าย
                                                     (ใส่ "certifier" ในรายการนี้ได้ เมื่อชุดเดียวมีเอกสารของทั้งสองฝ่าย)
  duplex     true (ค่าปกติ) แทรกหน้าว่างให้พิมพ์สองหน้าแล้วทุกฉบับขึ้นต้นด้านหน้ากระดาษ และเอกสารท้ายหนึ่งแผ่นอยู่บนกระดาษหนึ่งแผ่น
             (ตรงกับจำนวนแผ่นที่พิมพ์ไว้มุมขวาบน) · false = ไม่แทรก ใช้เมื่อพิมพ์หน้าเดียวหรือยื่นทางระบบออนไลน์

เอกสารท้ายทุกแผ่นมีหัวมุมขวา "เอกสารท้าย<คำคู่ความ>หมายเลข … จำนวน … แผ่น / แผ่นที่ …" และคำรับรองสำเนาท้ายแผ่น
ด่านตรวจ: หมายเลขที่อ้างในเนื้อความต้องมีเอกสารแนบครบ แนบแล้วต้องมีที่อ้าง และหมายเลขเรียงตามลำดับที่อ้างครั้งแรก
"""
import copy, html, io, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import court_form as cf                                                     # noqa: E402

A4 = (595.28, 841.89)
BOX = (56.0, 78.0, 539.0, 722.0)            # กรอบวางภาพเอกสาร (ซ้าย บน ขวา ล่าง) หน่วย pt จากมุมบนซ้าย
IMG = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp")
TO_AR = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
RAW = "https://raw.githubusercontent.com/Amataykul/court-form/main/examples/sets/"


def th(n):
    return cf.th_text(str(n))


def num(s):
    return int(str(s).translate(TO_AR))


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


NUMS = r"[๐-๙0-9]+"
CITE = r"เอกสารท้าย(?:\[\[)?%s(?:\]\])?\s*หมายเลข\s*(" + NUMS + r"(?:(?:\s*,\s*|\s*และ\s*|\s*ถึง\s*|\s+)(?:หมายเลข\s*)?" + NUMS + r")*)"


def cited(text, of):
    """หมายเลขเอกสารท้ายที่อ้าง ตามลำดับที่พบ — รับ หมายเลข ๓ และ ๔ · หมายเลข ๕ และหมายเลข ๖ · หมายเลข ๑ ถึง ๓"""
    out, text = [], re.sub(r"\[\[|\]\]", "", text)                 # มาร์กอัปห้ามตัดบรรทัด เช่น [[หมายเลข ๑ ๒ และ ๓]]
    for m in re.finditer(CITE % re.escape(of), text):
        seq = re.findall(r"ถึง|" + NUMS, m.group(1))
        for i, t in enumerate(seq):
            if t == "ถึง":
                continue
            if i and seq[i - 1] == "ถึง" and out:
                out += range(out[-1] + 1, num(t) + 1)
            else:
                out.append(num(t))
    return list(dict.fromkeys(out))


def load_spec(v, base):
    if isinstance(v, str):
        with open(os.path.join(base, v), encoding="utf-8") as f:
            return json.load(f)
    return copy.deepcopy(v)


def make_form(spec, tmp, i):
    """ทำแบบพิมพ์หนึ่งฉบับด้วยสคริปต์เดิม — สคริปต์ไม่ผ่านด่านตรวจ ทั้งชุดหยุด"""
    sp, out = os.path.join(tmp, f"{i}.json"), os.path.join(tmp, f"{i}.pdf")
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False)
    tool = "court_original.py" if "fields" in spec else "court_form.py"
    r = subprocess.run([sys.executable, os.path.join(HERE, tool), sp, out], capture_output=True, text=True)
    log = (r.stdout + r.stderr).strip()
    if r.returncode or not os.path.exists(out):
        raise SystemExit(f"ทำแบบ {spec.get('form')} ไม่ผ่าน — ยังไม่ทำชุด\n{log}")
    return out, log


def image_pages(ex, base, tmp, tag):
    """แตกไฟล์ของเอกสารท้ายหนึ่งหมายเลขเป็นรายการหน้า: ('img', ไฟล์) · ('pdf', ไฟล์, หน้า) · ('none', ข้อความ)"""
    from pypdf import PdfReader
    res = []
    for f in ex.get("files") or []:
        p = os.path.join(base, f)
        if not os.path.exists(p):
            raise SystemExit(f"ไม่พบไฟล์เอกสารท้ายหมายเลข {th(ex['no'])}: {f}")
        if p.lower().endswith(".pdf"):
            n = len(PdfReader(p).pages)
            want = [num(x) for x in ex.get("pages") or range(1, n + 1)]
            bad = [x for x in want if not 1 <= x <= n]
            if bad:
                raise SystemExit(f"เอกสารท้ายหมายเลข {th(ex['no'])}: {f} มี {th(n)} หน้า ไม่มีหน้า {th(bad[0])}")
            res += [("pdf", p, x) for x in want]
        elif p.lower().endswith(IMG):
            from PIL import Image, ImageOps
            im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")     # ภาพถ่ายจากโทรศัพท์: หมุนตามที่กล้องบันทึก
            im.thumbnail((2000, 2700))
            q = os.path.join(tmp, f"{tag}-{len(res)}.jpg")
            im.save(q, quality=88)
            res.append(("img", q))
        else:
            raise SystemExit(f"เอกสารท้ายหมายเลข {th(ex['no'])}: ใช้ได้เฉพาะไฟล์ภาพหรือ PDF ({f})")
    return res or [("none", ex.get("title", ""))]


def sheets(exhibits, of, cert, base, tmp, tag):
    """พิมพ์เอกสารท้ายทุกแผ่น → (ไฟล์ PDF, [(หมายเลข, ชื่อ, จำนวนแผ่น)], หมายเลขที่ยังไม่มีไฟล์)"""
    from pypdf import PdfReader, PdfWriter, Transformation
    from playwright.sync_api import sync_playwright
    import court_original as co
    rows, place, info, miss = [], [], [], []
    x0, y0, x1, y1 = BOX
    for k, ex in enumerate(exhibits):
        pgs = image_pages(ex, base, tmp, f"{tag}x{k}")
        info.append((num(ex["no"]), re.sub(r"\[\[|\]\]", "", ex.get("title", "")), len(pgs)))
        for j, pg in enumerate(pgs, 1):
            head = f"เอกสารท้าย{of}หมายเลข {th(num(ex['no']))} จำนวน {th(len(pgs))} แผ่น / แผ่นที่ {th(j)}"
            mid = ""
            if pg[0] == "img":
                mid = f'<img src="{cf.data_uri(pg[1], "image/jpeg")}">'
            elif pg[0] == "none":
                miss.append(num(ex["no"]))
                mid = f'<div class="none">[แนบ{html.escape(pg[1]) or "สำเนาเอกสาร"}]</div>'
            place.append(pg)
            rows.append(f'<section><div class="h">{head}</div><div class="b">{mid}</div><div class="c">รับรองสำเนาถูกต้อง</div>'
                        f'<div class="s">ลงชื่อ ........................................................ {html.escape(cert.get("role", ""))}</div>'
                        f'<div class="n">({html.escape(cert.get("name") or "." * 50)})</div></section>')
    fam = cf.font_dir()
    reg = next(f for f in ("THSarabunNew.ttf", "THSarabunPSK-Regular.ttf") if os.path.exists(os.path.join(fam, f)))
    doc = f"""<meta charset="utf-8"><style>
@font-face{{font-family:S;src:url({cf.data_uri(os.path.join(fam, reg), 'font/ttf')})}}
@page{{size:A4;margin:0}} *{{margin:0;padding:0;box-sizing:border-box}} body{{font:16pt/1.2 S}}
section{{position:relative;width:{A4[0]}pt;height:{A4[1] - .5}pt;page-break-after:always;overflow:hidden}}
.h{{position:absolute;top:36pt;left:{x0}pt;right:{A4[0] - x1}pt;text-align:right;border-bottom:.8pt solid #000;padding-bottom:6pt}}
.b{{position:absolute;left:{x0}pt;top:{y0}pt;width:{x1 - x0}pt;height:{y1 - y0}pt;display:flex;justify-content:center;align-items:flex-start}}
.b img{{max-width:100%;max-height:100%;object-fit:contain}} .none{{align-self:center;color:#777}}
.c{{position:absolute;top:734pt;left:0;width:100%;text-align:center}} .s{{position:absolute;top:768pt;left:200pt;white-space:nowrap}}
.n{{position:absolute;top:788pt;left:226pt;width:168pt;text-align:center;white-space:nowrap}}</style>{''.join(rows)}"""
    ov = os.path.join(tmp, f"{tag}-sheets.pdf")
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page(); pg.set_content(doc); pg.evaluate("document.fonts.ready")
        pg.pdf(path=ov, prefer_css_page_size=True, print_background=True); br.close()
    co.full_fonts(ov)
    w = PdfWriter(clone_from=PdfReader(ov))
    if len(w.pages) != len(place):
        raise SystemExit("จำนวนแผ่นเอกสารท้ายไม่ตรง — ไม่ทำไฟล์")
    for sheet, pg in zip(w.pages, place):
        if pg[0] != "pdf":
            continue
        src = PdfReader(pg[1]).pages[pg[2] - 1]
        src.transfer_rotation_to_content()
        b = src.mediabox
        bw, bh = float(b.width), float(b.height)
        s = min((x1 - x0) / bw, (y1 - y0) / bh, 1.0)
        tx, ty = x0 + ((x1 - x0) - bw * s) / 2 - float(b.left) * s, A4[1] - y0 - bh * s - float(b.bottom) * s
        sheet.merge_transformed_page(src, Transformation().scale(s).translate(tx, ty))
    with open(ov, "wb") as f:
        w.write(f)
    return ov, info, miss


def build(S, out, base):
    from pypdf import PdfReader, PdfWriter
    case, cert, parts = S.get("case") or {}, S.get("certifier") or {}, S.get("parts") or []
    warn, notes, errs, toc, body_text = [], [], [], [], ""
    made = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, p in enumerate(parts, 1):
            if "exhibits" in p:
                of = p.get("of") or "คำฟ้อง"
                nos = [num(e["no"]) for e in p["exhibits"]]
                if nos != list(range(1, len(nos) + 1)):
                    errs.append(f"เอกสารท้าย{of}ต้องเรียงหมายเลข ๑ ถึง {th(len(nos))} ไม่ข้าม ไม่ซ้ำ (พบ {' '.join(th(n) for n in nos)})")
                ref = cited(body_text, of)
                lack, idle = [n for n in ref if n not in nos], [n for n in nos if n not in ref]
                if lack:
                    errs.append(f"เนื้อความอ้างเอกสารท้าย{of}หมายเลข {' '.join(th(n) for n in lack)} แต่ไม่ได้แนบ")
                if idle:
                    errs.append(f"แนบเอกสารท้าย{of}หมายเลข {' '.join(th(n) for n in idle)} แต่เนื้อความไม่ได้อ้างถึง")
                if not lack and not idle and ref != nos:
                    warn.append(f"หมายเลขเอกสารท้าย{of}ไม่เรียงตามลำดับที่อ้างครั้งแรกในเนื้อความ (ลำดับที่อ้าง: {' '.join(th(n) for n in ref)})")
                if not (p.get("certifier") or cert).get("role"):
                    warn.append("ไม่ได้ระบุฐานะผู้รับรองสำเนา (certifier.role)")
                made.append((p, of))
                continue
            if "pdf" in p:
                made.append((p, None)); continue
            spec = load_spec(p["spec"], base)
            if "fields" not in spec:
                spec = {**{k: v for k, v in case.items()}, **spec}
            p = {**p, "spec": spec}
            if str(spec.get("form", "")).startswith(("witness_list", "lbc_witness_list")):
                p["_wl"] = True
            else:
                body_text += "\n".join(strings({k: v for k, v in spec.items() if k in ("body", "prayer", "fields")})) + "\n"
            made.append((p, None))
        # บันทึกถ้อยคำแทนการซักถามพยานต้องมีคำแถลงขอส่งนำหน้าทุกครั้ง (ผู้ใช้กำหนด 2 ม.ค. 2570)
        forms = [(p.get("spec") or {}) for p, _ in made]
        ws = [i for i, x in enumerate(forms) if re.search(r"(?<!submit_)witness_statement$", str(x.get("form", "")))]
        ask = [i for i, x in enumerate(forms) if x.get("form") == "lbc_submit_witness_statement"
               or (x.get("form") == "request" and "บันทึกถ้อยคำ" in " ".join(strings(x.get("subject") or "")))]
        pdfs = [i for i, (p, _) in enumerate(made) if "pdf" in p and "บันทึกถ้อยคำ" in p.get("title", "") and "แถลง" in p.get("title", "")]
        if ws:
            for i in ws:
                forms[i]["_paired"] = True
            if not ask + pdfs:
                warn.append("ชุดนี้มีบันทึกถ้อยคำแทนการซักถามพยาน แต่ไม่มีคำแถลงขอส่งบันทึกถ้อยคำ แบบ (๗) — ต้องทำคู่กันทุกครั้ง ดูตัวอย่าง --example witness")
            elif min(ask + pdfs) > ws[0]:
                warn.append("คำแถลงขอส่งบันทึกถ้อยคำอยู่หลังบันทึกถ้อยคำ — ย้ายคำแถลงมาไว้หน้า")
        kinds = {of: [num(e["no"]) for e in p["exhibits"]] for p, of in made if of}
        for of in kinds:                        # บัญชีพยานอ้างหมายเลขที่ไม่มีอยู่
            for p, _ in made:
                if p.get("_wl"):
                    bad = [n for n in cited("\n".join(strings(p["spec"])), of) if n not in kinds[of]]
                    if bad:
                        errs.append(f"บัญชีพยานอ้างเอกสารท้าย{of}หมายเลข {' '.join(th(n) for n in bad)} ซึ่งไม่มีในชุด")
        if errs:
            raise SystemExit("ชุดเอกสารไม่ผ่าน — ยังไม่ทำไฟล์\n- " + "\n- ".join(errs))
        w = PdfWriter()
        for i, (p, of) in enumerate(made, 1):
            if of:
                f, info, miss = sheets(p["exhibits"], of, p.get("certifier") or cert, base, tmp, f"e{i}")
                if miss:
                    warn.append(f"เอกสารท้าย{of}หมายเลข {' '.join(th(n) for n in dict.fromkeys(miss))} ยังไม่มีไฟล์ พิมพ์เป็นแผ่นเปล่าไว้ให้แทรกสำเนา")
            elif "pdf" in p:
                f, info = os.path.join(base, p["pdf"]), None
            else:
                f, log = make_form(p["spec"], tmp, i)
                info = None
                notes.append((p.get("title") or p["spec"].get("form"), log))
            if S.get("duplex", True) and len(w.pages) % 2:
                w.add_blank_page(*A4)
            start, rd = len(w.pages), PdfReader(f)
            step = 2 if info and S.get("duplex", True) else 1      # เอกสารท้าย: หลังแผ่นเว้นว่าง
            if step == 2:
                for j in range(len(rd.pages)):
                    w.append(rd, pages=(j, j + 1), import_outline=False)
                    if j < len(rd.pages) - 1:
                        w.add_blank_page(*A4)
            else:
                w.append(rd, import_outline=False)
            if info:
                top = w.add_outline_item(f"เอกสารท้าย{of}", start)
                at = start
                for no, title, n in info:
                    w.add_outline_item(f"หมายเลข {th(no)} {title}".strip(), at, parent=top)
                    toc.append((f"เอกสารท้าย{of}หมายเลข {th(no)} {title}".strip(), at + 1, n * step - (step - 1))); at += n * step
            else:
                t = p.get("title") or (p.get("spec") or {}).get("form") or os.path.basename(f)
                w.add_outline_item(t, start)
                toc.append((t, start + 1, len(rd.pages)))
        w.compress_identical_objects()
        with open(out, "wb") as fh:
            w.write(fh)
        total = len(w.pages)
    for t, log in notes:
        print(f"== {t}")
        for ln in log.splitlines():
            if ln.strip() and not ln.startswith("เขียน"):
                print("   " + ln)
    print(f"\nชุดยื่นศาล {th(total)} หน้า: {out}")
    for t, a, n in toc:
        print(f"  หน้า {th(a)}" + (f"–{th(a + n - 1)}" if n > 1 else "") + f"  {t}")
    for x in warn:
        print("คำเตือน (ต้องบอกผู้ใช้): " + x)


def main():
    a = sys.argv[1:]
    if a and a[0] == "--example":
        k = a[1] if len(a) > 1 else "answer"
        nm = "set-witness-statement.json" if k == "witness" else f"set-labor-{k}.json"
        for d in (os.path.join(HERE, "examples", "sets"), os.path.join(HERE, "..", "assets", "court-forms", "examples", "sets")):
            if os.path.exists(os.path.join(d, nm)):
                print(open(os.path.join(d, nm), encoding="utf-8").read()); return
        import urllib.request
        print(urllib.request.urlopen(RAW + nm, timeout=60).read().decode("utf-8")); return
    if len(a) != 2:
        raise SystemExit(__doc__)
    with open(a[0], encoding="utf-8") as f:
        S = json.load(f)
    build(S, a[1], os.path.dirname(os.path.abspath(a[0])))


if __name__ == "__main__":
    main()
