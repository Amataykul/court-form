#!/usr/bin/env python3
"""ปรับแผนที่ช่องตามผลตรวจรอบ ๔ (25 ธ.ค. 2569) — รันทับ forms/*.json หลังสคริปต์ build_maps_* ตัวอื่นทุกครั้ง (รันซ้ำได้ ผลเท่าเดิม)
ใช้: build_maps_fix_eval4.py [โฟลเดอร์ forms]

สิ่งที่สคริปต์นี้ตั้ง (ค่าพิกัดวัดจากภาพหน้าแบบ 200 dpi: ช่วงที่เหนือเส้นไม่มีตัวพิมพ์ และไม่เกินปลายเส้นไข่ปลาจริง)
  ๑ ช่องแคบที่เดิมเว้นขอบในเกินจำเป็น → ขยายถึงขอบจริงของเส้น จัดกลาง (ไม่มีระยะกันขอบ ๓ pt)
  ๒ cccm5_report_return: ข้อ ๒–๓ และผู้เรียง เส้นไข่ปลาอยู่ต่ำกว่าบรรทัดตัวพิมพ์ครึ่งบรรทัด → ยกฐานข้อความขึ้นเท่าตัวพิมพ์ของบรรทัดนั้น
  ๓ mil_witness_list: ช่องที่อยู่ บรรทัดเดียวไม่พอ (ต่ำกว่า 14 pt) ลงสองบรรทัดในช่องตารางเดียวกัน (alt_segs)
  ๔ cccm3_bail_request หน้า ๓: ศาลพิมพ์ อท./๒๕ ติดกันไม่มีที่ว่าง เดิมระบบพิมพ์เลขคดีเต็มต่อท้ายจนอ่านซ้ำ → เลิกกรอก ให้ผู้ใช้เขียนเอง
  ๕ cccm5_bail_trial: ช่องถนน/ซอยของห้องชุดที่ศาลพิมพ์ขีด - ค้างไว้ → ช่อง fixed (ต้องยืนยันว่าไม่มีถนน/ซอย เมื่อใช้ส่วนห้องชุด)
  ๖ ช่องชื่อที่แบบพิมพ์ นาย/นาง/นางสาว ไว้หน้าช่อง → after_title (สคริปต์ตัดคำนำหน้าที่ซ้ำ)
  ๗ ช่องเนื้อความที่มีช่องต่อหน้าถัดไป → next (ข้อความยาวเกินไหลต่อเอง ไม่ย่อต่ำกว่า 14 pt)
  ๘ คำเตือนเรื่องไฟล์ฐานของศาล (warnings) ที่สคริปต์กรอกพิมพ์ให้ผู้ใช้ทุกครั้ง
"""
import json, os, re, sys

FORMS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "forms")

# ๑ (แบบ, ช่อง, [x0, x1, y]) — จัดกลางทั้งหมด
WIDEN = [
    ("cbc_complaint", "drafter_license", [198.2, 258.3, 148.9]),
    ("cbc_complaint_related_civil", "drafter_license", [210.8, 271.3, 426.4]),
    ("cbc_reorg_debtor", "drafter_license", [198.2, 258.3, 779.9]),
    ("cbc_reorg_creditor", "drafter_license", [198.2, 258.3, 155.7]),
    ("cbc_sme_reorg_creditor", "composer_license", [198.2, 258.3, 745.7]),
    ("cbc_sme_reorg_debtor", "composer_license", [198.2, 258.3, 125.8]),
    ("cbc_asset_list", "black_no", [454.5, 482.9, 126.9]),
    ("cbc_asset_list", "red_no", [460.9, 482.9, 156.1]),
    ("cccm4_extend_appeal", "judgment_date", [476.3, 545.0, 573.7]),
    ("cccm7_44_1_join_prosecutor", "join_hearing_date", [384.4, 461.1, 491.8]),
    ("cccm2_appeal_bail_order", "order_date", [467.7, 532.8, 339.3]),
    ("lbc_submit_witness_statement", "witness_side", [287.0, 305.4, 616.7]),
    ("lbc_submit_witness_statement", "hearing_date", [339.6, 388.2, 616.7]),
    ("ipitc_return_passport", "birth_year", [494.0, 526.3, 354.8]),
    ("ipitc_submit_documents", "birth_year", [520.2, 550.4, 355.9]),
    ("ipitc_request_copy", "birth_year", [505.1, 537.1, 423.4]),
    ("cccm3_bail_request", "house_no", [287.1, 310.9, 406.1]),
    ("cccm3_bail_request", "district", [251.8, 310.9, 428.2]),
    ("crimsb_receive_damages_relief", "case_black_no", [428.6, 472.2, 81.0]),
    ("crimsb_receive_damages_relief", "case_red_no", [436.7, 471.0, 100.4]),
    ("crimsb_receive_bail_money", "case_black_no", [429.3, 475.1, 65.2]),
    ("crimsb_receive_bail_money", "case_red_no", [437.8, 473.9, 85.0]),
    ("lbc_consolidation_request", "main_black_no", [68.8, 100.9, 634.0]),
    ("cbc_objection_branch", "nationality", [474.2, 492.3, 387.2]),
    ("cbc_answer_related_civil", "phone", [170.3, 235.2, 489.6]),
    ("ipitc_lawyer_appointment", "office_phone", [497.0, 560.5, 422.5]),
    ("lbc_rg7_poa", "phone", [471.3, 534.6, 446.0]),
    ("lbc_rg7_poa", "work_phone", [471.7, 535.0, 486.5]),
    ("cccm2_bail_no_security", "phone", [473.9, 546.8, 410.8]),
    ("ipitc_bail_same_security", "red_no", [469.6, 508.9, 116.6]),
]
# ช่องวันที่ที่เส้นของแบบสั้นกว่าวันที่เขียนเต็ม — บอกในป้ายช่องให้ใช้เดือนย่อ
DATE_HINT = " (ช่องของแบบแคบ ใช้เดือนย่อ เช่น ๑ ธ.ค. ๒๕๖๙)"
DATE_FIELDS = [("cccm4_extend_appeal", "judgment_date"), ("cccm7_44_1_join_prosecutor", "join_hearing_date"), ("cccm2_appeal_bail_order", "order_date")]

# ๒ ยก y ให้ฐานข้อความเท่าตัวพิมพ์ของบรรทัด (ฐานตัวพิมพ์ + 1.4)
RAISE_Y = {"cccm5_report_return": {"order_date": 656.6, "country": 685.4, "travel_from": 729.0, "travel_to": 729.0,
                                   "residence_province": 209.8, "local_court": 209.8, "drafter": 440.6}}

# ๓ เส้นแนวนอนของตาราง ธน.๑๐๗ (pt) หน้า ๑ และหน้า ๒ — สองบรรทัดในช่อง: บรรทัดล่างเหนือเส้นล่าง 3 pt บรรทัดบนเหนือขึ้นไป 15.5 pt
MIL_RULES = {1: [376.6, 414.0, 450.0, 486.0, 522.0, 557.3, 593.3, 629.3, 665.3, 701.3, 737.3, 772.6],
             2: [32.4, 69.8, 105.8, 141.1, 177.1, 213.1, 249.1, 285.1, 321.1, 356.4, 392.4, 428.4, 464.4, 500.4, 536.4, 571.7,
                 607.7, 643.7, 679.7, 715.7, 751.7]}

# ๖ ช่องชื่อที่อยู่หลังคำ นาย/นาง/นางสาว ที่แบบพิมพ์ไว้ (ตรวจจากชั้นข้อความของไฟล์และภาพ)
AFTER_TITLE = {
    "ipitc_return_passport": ["drafter"], "ipitc_poa_mediation": ["grantor_name", "attorney_name"],
    "cccm1_damages_44_1": ["medical_for", "funeral_for", "drafter"], "cccm7_damages_44_1": ["medical_for", "funeral_for", "drafter"],
    "cccm7_44_1_join_prosecutor": ["medical_for", "funeral_for", "drafter"], "cccm2_bail_request": ["d_name", "c1_name", "c2_name"],
    "cccm4_bail_em": ["defendant_name", "defendant_name_p2", "defendant_name_p4", "first_name", "contact1_first_name", "contact2_first_name"],
    "cccm4_postpone_docs": ["first_name"], "cccm4_submit_docs": ["first_name"], "cccm4_copy_request": ["first_name"],
    "crimsb_bribe_reward_request": ["fugitive"], "crimsb_capture_reward_request": ["fugitive"],
}

# ๗ ช่องต่อของเนื้อความ (ชื่อช่องก่อนหน้า → ช่องต่อ) นอกจากที่ตั้งชื่อ <ช่อง>_p<เลขหน้า> ซึ่งหาเองด้านล่าง
NEXT_EXTRA = {"ipitc_receipt_66": {"items": "items_cont"},
              "lbchnc_complaint_consolidated_main": {"facts": "facts_cont", "facts_cont": "facts_cont_2"},
              "lbchnc_complaint_consolidated_joined": {"facts": "facts_cont", "facts_cont": "facts_cont_2"}}

# ๘ คำเตือนเรื่องไฟล์ฐาน
QR = "รูป QR ท้ายหน้าในไฟล์ของสถาบันล้นขอบล่างของหน้า ภาพ QR จึงถูกตัด (เป็นที่ไฟล์ของสถาบัน ไม่ใช่ช่องกรอก ไม่กระทบข้อความในแบบ) — บอกผู้ใช้"
TB = "ตารางบัญชีทรัพย์ในไฟล์ฐาน: กรอบสองชั้นด้านขวาเหลือเส้นบางเส้นเดียว (ด้านซ้ายเป็นเส้นคู่) — เป็นผลจากไฟล์ Word ของศาล ไม่กระทบช่องกรอก บอกผู้ใช้"
WARN = {
    "tai_proxy": [QR], "tai_statement_of_claim": [QR],
    "ipitc_judgment_by_consent": ["ไฟล์ของศาลจัดหน้าไว้เอง: ช่องลงชื่อ ผู้ร้อง / ผู้แถลง / ผู้ขอ อยู่ต้นหน้า ๒ (ไม่อยู่ท้ายหน้า ๑) และคำว่า ผู้ขอ ถูกแยกห่างเป็น ผู้ … ขอ — ใช้ยื่นได้ แต่ต้องบอกผู้ใช้ให้ลงชื่อที่ต้นหน้า ๒ และขีดฆ่าคำที่ไม่ใช้เอง"],
    "cbc_asset_list": [TB],
    "cccm3_bail_request": [TB + " (หน้า ๓)", "หน้า ๑: กรอบ อนุญาตให้ปล่อยชั่วคราว ของศาล (สำหรับศาลใช้) ลอยทับมุมซ้ายใต้หัวเรื่องตามไฟล์ของศาล — บอกผู้ใช้",
                           "หน้า ๓ (บัญชีทรัพย์): ไฟล์ของศาลพิมพ์ คดีหมายเลขดำที่ อท./๒๕ และ คดีหมายเลขแดงที่ /๒๕ ติดกันไม่เว้นที่ให้กรอก ระบบไม่กรอกเลขคดีในหน้า ๓ — ให้ผู้ใช้เขียนเลขคดีหน้า ๓ เอง"],
    "cbc_complaint_related_civil": ["ท้ายหน้า ๓: กรอบ คำสั่งศาล ในไฟล์ของศาลล้นขอบล่างของหน้าและบังบรรทัด คำฟ้องฉบับนี้ข้าพเจ้า … ทนายความของโจทก์ — บล็อกทนายความของโจทก์ (ต้นหน้า ๔) จึงไม่มีบรรทัดนำ ระบบไม่กรอกบล็อกนี้ ต้องบอกผู้ใช้ให้เขียนเองหรือใช้ไฟล์ Word ของศาล"],
    "cccm3_bail_request_p1": ["หน้า ๑ มุมซ้ายล่าง: กรอบ ตรวจบัตรประจำตัวประชาชนแล้ว (สำหรับเจ้าหน้าที่) ในไฟล์ของศาลลอยทับต้นบรรทัดลงชื่อและชิดขอบล่างของหน้า — บอกผู้ใช้"],
    "cbc_objection_branch": ["บรรทัด ขอยื่นคำคัดค้านคำร้องคดีสาขาในคดีหมายเลขดำที่ … / ๒๕: แบบของศาลพิมพ์ ๒๕ ติดกับคำว่า คดีหมายเลขแดงที่ ไม่เว้นที่ให้ปีของคดีหมายเลขดำ ระบบกรอกได้เฉพาะเลขคดี — ให้ผู้ใช้เขียนปี (สองหลักท้าย) ต่อจาก ๒๕ เอง"],
    "cccm5_bail_trial": ["ข้อ ๙ (๒) ห้องชุด: ไฟล์ของศาลพิมพ์ขีด - ค้างไว้ในช่อง ถนน และ ซอย — ห้องชุดที่มีถนนหรือซอย กรอกลงแบบนี้ไม่ได้ (สคริปต์ไม่ทำไฟล์) ให้ผู้ใช้เขียนเองหรือใช้บัญชีทรัพย์แนบ"],
    "lbc_submit_witness_statement": ["ข้อ ๑ ช่อง ศาลนัดสืบพยาน … และ ในวันที่ … ของแบบแคบมาก (ประมาณ ๑๘ และ ๔๘ pt) ตัวอักษรที่กรอกจะเล็กกว่าส่วนอื่น วันที่ต้องเขียนย่อ — บอกผู้ใช้"],
}
CONDO = ["condo_no", "condo_building", "condo_project", "condo_subdistrict", "condo_district", "condo_province", "condo_area", "condo_value_baht"]


def edit(fid, fn):
    p = os.path.join(FORMS, fid + ".json")
    M = json.load(open(p, encoding="utf-8"))
    before = json.dumps(M, ensure_ascii=False, sort_keys=True)
    fn(M)
    if "warnings" in M or "parts" in M:      # คีย์ fields อยู่ท้ายเสมอ
        M = {**{k: v for k, v in M.items() if k != "fields"}, "fields": M["fields"]}
    if json.dumps(M, ensure_ascii=False, sort_keys=True) != before:
        json.dump(M, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("แก้", fid)


def note(M, text):
    if text not in M["unfilled"]:
        M["unfilled"].append(text)


for fid, name, seg in WIDEN:
    def f(M, name=name, seg=seg):
        M["fields"][name]["segs"] = [seg]
        M["fields"][name]["align"] = "center"
        M["fields"][name].pop("pt", None)
    edit(fid, f)

for fid, name in DATE_FIELDS:
    def f(M, name=name):
        if DATE_HINT not in M["fields"][name]["label"]:
            M["fields"][name]["label"] += DATE_HINT
    edit(fid, f)

for fid, ys in RAISE_Y.items():
    def f(M, ys=ys):
        for name, y in ys.items():
            x0, x1, _ = M["fields"][name]["segs"][0]
            M["fields"][name]["segs"] = [[x0, x1, y]]
        note(M, "ข้อ ๒ ข้อ ๓ และบรรทัดผู้เรียง: เส้นไข่ปลาของแบบอยู่ต่ำกว่าบรรทัดตัวพิมพ์ ข้อความที่กรอกวางแนวเดียวกับตัวพิมพ์ของบรรทัดนั้น (อยู่เหนือเส้นไข่ปลา)")
    edit(fid, f)


def mil(M):
    for k, fl in M["fields"].items():
        if not re.fullmatch(r"r\d+_address", k):
            continue
        x0, x1, y = fl["segs"][0]
        rb = min(r for r in MIL_RULES[fl.get("p", 1)] if r > y)
        fl["alt_segs"] = [[x0, x1, round(rb - 18.5, 1)], [x0, x1, round(rb - 3.0, 1)]]
    M["unfilled"] = [("ตารางแถวละหนึ่งบรรทัด ช่องที่อยู่ยาวเกินบรรทัดเดียวลงได้สองบรรทัดในช่องเดียวกัน (14 pt) · " + x.split("กรอกได้", 1)[1].join(["กรอกได้", ""])
                      if x.startswith("ตารางแถวละหนึ่งบรรทัด กรอกได้") else x) for x in M["unfilled"]]
edit("mil_witness_list", mil)


def c3(M):
    M["fields"].pop("black_full_p3", None)
    M["fields"].pop("red_full_p3", None)
edit("cccm3_bail_request", c3)


def c5(M):
    for k in ("condo_road", "condo_soi"):
        fl = M["fields"][k]
        fl["fixed"] = "-"
        fl["fixed_when"] = CONDO
        fl["label"] = fl["label"].split(" (")[0] + " (ศาลพิมพ์ขีด - ค้างไว้ · ใช้ส่วนห้องชุดต้องใส่ - มายืนยันว่าไม่มี มีถนน/ซอยจริงสคริปต์ไม่ทำไฟล์)"
edit("cccm5_bail_trial", c5)

for fid, names in AFTER_TITLE.items():
    def f(M, names=names):
        for n in names:
            M["fields"][n]["after_title"] = True
        note(M, "ช่องชื่อที่อยู่หลังคำ นาย/นาง/นางสาว ของแบบ: ใส่ชื่อพร้อมคำนำหน้าได้ สคริปต์ตัดคำนำหน้าที่ซ้ำออกและแจ้งให้ขีดฆ่าคำที่ไม่ใช้ด้วยมือ")
    edit(fid, f)

for p in sorted(os.listdir(FORMS)):
    if not p.endswith(".json") or p == "registry.json":
        continue
    fid = p[:-5]
    def f(M, fid=fid):
        F = M["fields"]
        for k, fl in F.items():
            m = re.fullmatch(r"(.+)_p(\d+)", k)
            if not m or len(fl.get("segs", [])) < 2 or fl.get("same"):
                continue
            b, n = m.group(1), int(m.group(2))
            prev = f"{b}_p{n - 1}" if f"{b}_p{n - 1}" in F else (b if b in F else None)
            if prev and len(F[prev].get("segs", [])) >= 2:
                F[prev]["next"] = k
        for a, b in NEXT_EXTRA.get(fid, {}).items():
            F[a]["next"] = b
        if any(fl.get("next") for fl in F.values()):
            M["unfilled"] = [x for x in M["unfilled"] if "ระบบไม่ไหลข้ามหน้าเอง" not in x and "ระบบไม่ย่อให้" not in x and "เนื้อความไม่ไหลข้ามหน้า" not in x]
            note(M, "เนื้อความ: ไม่ย่อต่ำกว่า 14 pt · ยาวเกินที่ว่างของหน้า ข้อความไหลต่อไปช่องต่อของหน้าถัดไปเอง (เมื่อช่องต่อนั้นไม่ได้กรอกมาเอง) สคริปต์แจ้งทุกครั้งที่ไหล · ยาวเกินที่ว่างทั้งหมดสคริปต์ไม่ทำไฟล์ ให้ย่อหรือทำเอกสารแนบ")
    edit(fid, f)

for fid, msgs in WARN.items():
    def f(M, msgs=msgs):
        w = M.setdefault("warnings", [])
        for m in msgs:
            if m not in w:
                w.append(m)
    edit(fid, f)
