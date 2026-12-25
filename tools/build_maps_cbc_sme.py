#!/usr/bin/env python3
"""แผนที่ช่อง คำร้องขอฟื้นฟูกิจการของลูกหนี้ที่เป็นวิสาหกิจขนาดกลางและขนาดย่อม (ฟว) ศาลล้มละลายกลาง
แบบ ๔.๖/๕.๕ (ลูกหนี้ยื่น) และ ๔.๕/๕.๔ (เจ้าหนี้ยื่น) — ไฟล์ Word ของศาล แปลงด้วย Word 2016 · สองแบบถ้อยคำเดียวกันแต่ตัดหน้าต่างกัน
จึงหาช่องจากข้อความข้างเส้น (seg_context) ไม่ใช้เลขเส้นตายตัว   ใช้: build_maps_cbc_sme.py <โฟลเดอร์ผล detect> <forms>"""
import sys, os, subprocess, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mapkit import Form, ROOT
DET, OUT = sys.argv[1:3]
CEN = {"case_year", "day", "year", "p_moo", "p_postcode", "d_moo", "d_postcode", "d_age", "copies", "composer_moo", "composer_postcode", "typist_moo", "typist_postcode"}
ADDR = (("house_no", "บ้านเลขที่"), ("moo", "หมู่ที่"), ("road", "ถนน"), ("soi", "ตรอก/ซอย"), ("subdistrict", "ตำบล/แขวง"), ("district", "อำเภอ/เขต"),
        ("province", "จังหวัด"), ("postcode", "รหัสไปรษณีย์"), ("phone", "โทรศัพท์"), ("fax", "โทรสาร"), ("email", "ไปรษณีย์อิเล็กทรอนิกส์"))
RAW = {"email"}   # เลขไทยทุกช่อง เว้นอีเมล (กติกาเจ้าของ 25 ธ.ค. 2569) — โทรศัพท์ โทรสาร เลขทะเบียน เลขใบอนุญาต ห้ามตั้ง raw
def ctx(pdf, det, p):
    o = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "seg_context.py"), os.path.join(ROOT, pdf), str(p),
                        os.path.join(DET, f"{det}_{p}.json")], capture_output=True, text=True).stdout
    return {int(m.group(1)): m.group(2) for m in re.finditer(r"^s(\d+)\s[^|]*\|(.*)$", o, re.M)}
def addr(f, pre, who, ids, p=1, flat=None):
    for (n, l), i in zip(ADDR, ids):
        pg, sid = (flat[i] if flat else (p, i))
        f.add(pre + n, f"{who}: {l}", [sid], pg, **({"raw": True} if n in RAW else {}))

def build(fid, stem, title, who):
    pdf = f"originals/cbc/{stem}.word2016.pdf"
    f = Form(DET, OUT, "ศาลล้มละลายกลาง", fid, stem, pdf, title, 9, [595.3, 841.9], CEN)
    C = {p: ctx(pdf, stem, p) for p in range(1, 10)}
    S = {p: {s[0]: s for s in f.det[p]["segs"]} for p in range(1, 10)}
    # ---- หน้า ๑ (ลำดับเส้นเหมือนกันทั้งสองแบบ ตรวจจากข้อความข้างเส้น)
    assert "คดีหมายเลขดำที่" in C[1][5] and "ผู้ร้องขอ" in C[1][10] and "ทะเบียนนิติบุคคล" in C[1][13] and "ทะเบียนนิติบุคคล" in C[1][30] and len(f.det[1]["boxes"]) == 26
    f.add("case_no", "คดีหมายเลขดำที่ ฟว (เลข)", [5]).add("case_year", "คดีหมายเลขดำ ปี (สองหลักท้าย หลัง ๒๕)", [6])
    f.add("day", "วันที่", [7]).add("month", "เดือน", [8], align="center").add("year", "พุทธศักราช (สองหลักท้าย หลัง ๒๕)", [9])
    f.add("petitioner", "ผู้ร้องขอ (หัวคดี)", [10], align="center").add("debtor", "ขอยื่นคำร้องขอให้ฟื้นฟูกิจการของ … ลูกหนี้", [11])
    f.check("p_is_debtor", "กา ข้อ ๑: ผู้ร้องขอเป็น ลูกหนี้", 1).check("p_is_creditor", "กา ข้อ ๑: ผู้ร้องขอเป็น เจ้าหนี้ของลูกหนี้ในหนี้ที่เกิดขึ้นจากการดำเนินกิจการ", 2)
    f.check("p_natural", "กา ข้อ ๑: โดยเป็น บุคคลธรรมดา", 3).check("p_juristic", "กา ข้อ ๑: ผู้ร้องขอเป็น นิติบุคคล (ใช้ได้ทั้งกรณีลูกหนี้และเจ้าหนี้ยื่น)", 4)
    f.add("p_business_type", "ข้อ ๑ ผู้ร้องขอ: ประเภทของธุรกิจ", [12]).add("p_reg_no", "ข้อ ๑ ผู้ร้องขอ: ทะเบียนนิติบุคคลเลขที่", [13])
    addr(f, "p_", "ข้อ ๑ ผู้ร้องขอ", range(14, 25)); f.add("p_annex", "ข้อ ๑ ปรากฏตามเอกสารท้ายคำร้องขอหมายเลข", [25], align="center")
    f.check("d_natural", "กา ข้อ ๒: ลูกหนี้เป็น บุคคลธรรมดา", 5).idboxes("d_id_no", "ข้อ ๒ ลูกหนี้: เลขประจำตัวประชาชน ๑๓ หลัก", list(range(6, 19)))
    f.add("d_race", "ข้อ ๒ ลูกหนี้: เชื้อชาติ", [26]).add("d_nationality", "ข้อ ๒ ลูกหนี้: สัญชาติ", [27]).add("d_occupation", "ข้อ ๒ ลูกหนี้: อาชีพ", [28]).add("d_age", "ข้อ ๒ ลูกหนี้: อายุ (ปี)", [29])
    for k, (n, l) in enumerate((("d_group", "คณะบุคคล"), ("d_unreg_partnership", "ห้างหุ้นส่วนสามัญไม่จดทะเบียน"), ("d_reg_partnership", "ห้างหุ้นส่วนสามัญนิติบุคคล"),
                                ("d_limited_partnership", "ห้างหุ้นส่วนจำกัด"), ("d_company", "บริษัทจำกัด"), ("d_other_juristic", "นิติบุคคลอื่นตามที่กำหนดในกฎกระทรวง"))):
        f.check(n, "กา ข้อ ๒: ลูกหนี้เป็น " + l, 19 + k)
    f.add("d_reg_no", "ข้อ ๒ ลูกหนี้: ทะเบียนนิติบุคคลเลขที่", [30])
    addr(f, "d_", "ข้อ ๒ ลูกหนี้", range(31, 42)); f.add("d_annex", "ข้อ ๒ ปรากฏตามเอกสารท้ายคำร้องขอหมายเลข", [42], align="center")
    f.check("sme_osmep", "กา: ขึ้นทะเบียนกับสำนักงานส่งเสริมวิสาหกิจขนาดกลางและขนาดย่อม", 25).add("sme_osmep_annex", "ขึ้นทะเบียนกับ สสว. — เอกสารท้ายคำร้องขอหมายเลข", [43], align="center")
    assert "ปรากฏตามเอกสาร" in C[2][0] and len(f.det[2]["boxes"]) == 1
    f.check("sme_other", "กา: จดทะเบียนกับหน่วยงานอื่นของรัฐ", 0, 2).add("sme_other_annex", "จดทะเบียนกับหน่วยงานอื่น — เอกสารท้ายคำร้องขอหมายเลข", [0], 2, align="center")
    amt = next(i for i, t in C[2].items() if "จำนวน" in t and S[2][i][2] - S[2][i][1] > 100); f.add("debt_amount", "ข้อ ๓ หนี้ที่เกิดขึ้นจากการดำเนินกิจการ จำนวน (บาท)", [amt], 2, align="center")
    # ---- ข้อ ๓–๗: เส้นเนื้อความเรียงต่อกันข้ามหน้า
    items, cur, annex7 = [], None, None
    for p in range(2, 8):
        for i in sorted(S[p], key=lambda k: (S[p][k][3], S[p][k][1])):
            _, x0, x1, y = S[p][i]; t = C[p].get(i, "")
            start = x1 > 535 and x0 > 150 and ("โดยมีรายละเอียด" in t or "สมควรที่จะฟื้นฟู" in t or "ช่องทางที่จะฟื้นฟู" in t)
            if start: cur = []; items.append(cur); cur.append((p, i))
            elif "ปรากฏตามเอกสาร" in t and x0 > 400 and items: annex7 = (p, i); cur = None
            elif cur is not None and x0 < 80 and x1 > 550: cur.append((p, i))
    assert len(items) == 5 and annex7, (len(items), annex7)
    box3 = f.det[3]["boxes"]; assert len(box3) == 5
    for k, (n, l) in enumerate((("r_insolvent", "ลูกหนี้มีทรัพย์สินไม่พอกับหนี้สิน"), ("r_demand", "ลูกหนี้ไม่ชำระหนี้ภายในกำหนด และได้รับหนังสือทวงถามแล้วยังไม่ชำระภายในสามสิบวัน"),
                                ("r_no_assets", "ลูกหนี้ไม่มีทรัพย์สินที่จะพึงบังคับคดีได้ตามคำพิพากษา"), ("r_default", "ลูกหนี้ผิดนัดชำระหนี้เจ้าหนี้รายใดรายหนึ่ง และมีพฤติการณ์ว่าจะผิดนัดรายอื่น"),
                                ("r_cashflow", "ลูกหนี้มีกระแสเงินสดไม่พอชำระหนี้"))):
        f.check(n, "กา ข้อ ๔: " + l, k, 3)
    NAMES = (("item3", "ข้อ ๓ รายละเอียดหนี้ที่เกิดขึ้นจากการดำเนินกิจการ"), ("item4", "ข้อ ๔ รายละเอียดเหตุที่ลูกหนี้ไม่อยู่ในสถานะที่จะชำระหนี้ได้"),
             ("item5", "ข้อ ๕ เหตุอันสมควรที่จะฟื้นฟูกิจการของลูกหนี้"), ("item6", "ข้อ ๖ ช่องทางที่จะฟื้นฟูกิจการของลูกหนี้"), ("item7", "ข้อ ๗ รายละเอียดแผนและความเห็นชอบของเจ้าหนี้"))
    summary = []
    for (n, l), segs in zip(NAMES, items):
        pages = sorted({p for p, _ in segs})
        for j, p in enumerate(pages):
            ids = [i for q, i in segs if q == p]
            f.add(n if j == 0 else f"{n}_p{p}", f"{l} — หน้า {p} ({len(ids)} บรรทัด{'' if j == 0 else ' ต่อจากหน้าก่อน'})", ids, p)
        summary.append(f"{l.split(' ', 2)[0]} {l.split(' ', 2)[1]} {len(segs)} บรรทัด")
    f.add("item7_annex", "ข้อ ๗ แผนและหลักฐานความเห็นชอบของเจ้าหนี้ — เอกสารท้ายคำร้องขอหมายเลข", [annex7[1]], annex7[0], align="center")
    # ---- ท้ายคำร้องขอ: ข้อ ๘ สำเนา ผู้เรียง ผู้เขียนและพิมพ์ (เรียงต่อกันข้ามหน้า ๗–๙)
    flat = [(p, i) for p in (7, 8, 9) for i in sorted(S[p], key=lambda k: (S[p][k][3], S[p][k][1]))]
    T = lambda k: C[flat[k][0]].get(flat[k][1], "")
    cp = next(k for k in range(len(flat)) if "ฉบับ และรอฟัง" in T(k))
    f.add("annex8_1", "ข้อ ๘.๑ บัญชีเจ้าหนี้ในหนี้ที่เกิดจากการดำเนินกิจการ — เอกสารท้ายคำร้องขอหมายเลข", [flat[cp - 2][1]], flat[cp - 2][0], align="center")
    f.add("annex8_2", "ข้อ ๘.๒ บัญชีเจ้าหนี้ทั้งหลาย — เอกสารท้ายคำร้องขอหมายเลข", [flat[cp - 1][1]], flat[cp - 1][0], align="center")
    f.add("copies", "สำเนาคำร้องขอ จำนวน (ฉบับ)", [flat[cp][1]], flat[cp][0])
    who2 = [k for k in range(len(flat)) if "คำร้องขอฉบับนี้ ข้าพเจ้า" in T(k)]; assert len(who2) == 2
    a, b = who2
    f.add("composer_name", "ผู้เรียง: ข้าพเจ้า (ชื่อ)", [flat[a][1]], flat[a][0])
    bp = next(p for p in (8, 9) if len(f.det[p]["boxes"]) == 13); f.idboxes("composer_id_no", "ผู้เรียง: เลขประจำตัวประชาชน ๑๓ หลัก", list(range(13)), bp)
    f.add("composer_license", "ผู้เรียง: ทนายความใบอนุญาตเลขที่", [flat[a + 1][1]], flat[a + 1][0])
    addr(f, "composer_", "ผู้เรียง", range(a + 2, a + 13), flat=flat)
    assert "ผู้เรียง" in T(a + 13), T(a + 13)
    f.add("typist_name", "ผู้เขียนและพิมพ์: ข้าพเจ้า (ชื่อ)", [flat[b][1]], flat[b][0]); addr(f, "typist_", "ผู้เขียนและพิมพ์", range(b + 1, b + 12), flat=flat)
    assert "ผู้เขียนและพิมพ์" in T(b + 12), T(b + 12)
    f.unfilled += ["ช่องลงชื่อ ผู้ร้องขอ ผู้เรียง ผู้เขียนและพิมพ์ เว้นไว้ให้ลงลายมือชื่อ", "คำสั่งศาลท้ายคำร้องขอ (เลขคดี วันนัดไต่สวน ผู้พิพากษา) เป็นส่วนที่ศาลกรอก",
                   "ช่องกาทุกช่องต้องได้จากผู้ใช้ ห้ามกาเอง", "ที่ว่างเนื้อความ: " + " · ".join(summary) + " — ยาวกว่านั้นระบบไม่ย่อให้ ต้องย่อข้อความหรือทำเอกสารแนบ",
                   f"แบบนี้สำหรับกรณี{who}ยื่นคำร้องขอ · หลายผู้ร้องขอหรือหลายลูกหนี้ แบบให้กรอกรายละเอียดของคนต่อไปเพิ่ม (ระบบไม่ทำ)"]
    f.write(); print("  ", " · ".join(summary))
build("cbc_sme_reorg_debtor", "sme_reorg_debtor", "(แบบ ๔.๖/๕.๕) คำร้องขอฟื้นฟูกิจการของลูกหนี้ที่เป็นวิสาหกิจขนาดกลางและขนาดย่อม (ฟว) กรณีลูกหนี้ยื่น", "ลูกหนี้")
build("cbc_sme_reorg_creditor", "sme_reorg_creditor", "(แบบ ๔.๕/๕.๔) คำร้องขอฟื้นฟูกิจการของลูกหนี้ที่เป็นวิสาหกิจขนาดกลางและขนาดย่อม (ฟว) กรณีเจ้าหนี้ยื่น", "เจ้าหนี้")
