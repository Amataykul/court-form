#!/usr/bin/env python3
"""สร้างเอกสารยื่นศาลตามแบบพิมพ์ศาลยุติธรรมเป็น PDF จากไฟล์ข้อมูล JSON

ใช้:  python3 court_form.py spec.json out.pdf [--html out.html]
      python3 court_form.py --list            (แสดงรายชื่อแบบที่รองรับ)

หลักการ
- วาดแบบพิมพ์ (หัวแบบ ตราครุฑ ช่องกรอก เส้นบรรทัด) ด้วย HTML แล้วพิมพ์เป็น PDF ด้วย Chromium
- ตัดคำไทยด้วยพจนานุกรม ICU และจัดชิดขอบแบบไทยโดยกระจายช่องไฟตามรอยต่อคำ
- เนื้อความยาวไหลต่อหน้า ๒ และใบต่อ (๔๐ ก.) อัตโนมัติ ทุกบรรทัดลงเส้นบรรทัดพอดี
- คู่ความหลายคน: หัวแบบเขียน "… กับพวกรวม … คน" และทำใบต่อรายละเอียดชื่อและที่อยู่
- ช่องใดข้อความยาวเกินช่อง สคริปต์แจ้งชื่อช่องและคืนค่า 2 ห้ามส่งไฟล์นั้นให้ผู้ใช้จนกว่าจะแก้
- ตัวเลขทุกตัวเป็นเลขไทยเท่านั้น: เลขอารบิกใน spec ถูกแปลงเป็นเลขไทยทุกช่องก่อนลงแบบ (เว้นอีเมลและที่อยู่เว็บ)
  และตรวจผลทั้ง PDF และ Word อีกชั้น พบเลขอารบิกเหลืออยู่คืนค่า 2
"""
import json, sys, os, html, re, base64, argparse, subprocess, tarfile, glob, shutil, struct

HERE = os.path.dirname(os.path.abspath(__file__))
# ที่เก็บไฟล์ประกอบ: ข้าง ๆ สคริปต์ (assets/) หรือโครงเดิมของ skill (../assets/court-forms)
ASSETS = next((p for p in (os.path.join(HERE, "assets"), os.path.join(HERE, "..", "assets", "court-forms"))
               if os.path.isdir(p)), os.path.join(HERE, "assets"))
CACHE = os.environ.get("COURT_FORM_CACHE") or os.path.join(os.path.expanduser("~"), ".cache", "court-form")
FONT_FAMILY = "'CourtThai'"
# ใช้ TH SarabunPSK ถ้ามีไฟล์ใน assets/fonts (THSarabun*.ttf) มิฉะนั้นใช้ TH Sarabun New (รูปอักษรชุดเดียวกัน)
FONT_SETS = [
    (("THSarabun.ttf", 400, "normal"), ("THSarabun Bold.ttf", 700, "normal"),
     ("THSarabun Italic.ttf", 400, "italic"), ("THSarabun BoldItalic.ttf", 700, "italic")),
    (("THSarabunNew.ttf", 400, "normal"), ("THSarabunNew-Bold.ttf", 700, "normal"),
     ("THSarabunNew-Italic.ttf", 400, "italic"), ("THSarabunNew-BoldItalic.ttf", 700, "italic")),
]
# ฟอนต์ฉบับเดียวกับที่ศาลใช้ (SIPA) เผยแพร่เป็นแพ็กเกจ npm — ไฟล์ตรงกับชุดในปลั๊กอินทุกไบต์
FONT_NPM = "@apw-pdf/fonts"
FONT_NPM_MAP = {"THSarabunNew-Regular.ttf": "THSarabunNew.ttf"}


def font_dir():
    """คืนโฟลเดอร์ฟอนต์ที่ใช้ได้จริง — ข้าง ๆ สคริปต์ · แคชในเครื่อง · มิฉะนั้นดึงจาก npm มาเก็บแคช"""
    local = os.path.join(ASSETS, "fonts")
    for d in (local, os.path.join(CACHE, "fonts")):
        if any(os.path.exists(os.path.join(d, fs[0][0])) for fs in FONT_SETS):
            return d
    return fetch_fonts(os.path.join(CACHE, "fonts"))


def fetch_fonts(dest):
    """ดึง TH Sarabun จาก npm (รีจิสทรีเป็นปลายทางที่สภาพแวดล้อมของ Claude เปิดให้เสมอ)"""
    os.makedirs(dest, exist_ok=True)
    tmp = os.path.join(CACHE, "_npm")
    os.makedirs(tmp, exist_ok=True)
    try:
        subprocess.run(["npm", "pack", FONT_NPM], cwd=tmp, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=300)
    except FileNotFoundError:
        raise SystemExit("ไม่พบคำสั่ง npm และไม่มีไฟล์ฟอนต์ในเครื่อง — วางไฟล์ THSarabunNew*.ttf ไว้ที่ "
                         + os.path.join(ASSETS, "fonts"))
    except subprocess.CalledProcessError as e:
        raise SystemExit("ดึงฟอนต์จาก npm ไม่สำเร็จ: " + (e.stderr or b"").decode()[-300:])
    tgz = max(glob.glob(os.path.join(tmp, "*.tgz")), key=os.path.getmtime)
    with tarfile.open(tgz) as tf:
        for m in tf.getmembers():
            base = os.path.basename(m.name)
            if m.isfile() and base.lower().endswith(".ttf"):
                src = tf.extractfile(m)
                if src:
                    with open(os.path.join(dest, FONT_NPM_MAP.get(base, base)), "wb") as f:
                        shutil.copyfileobj(src, f)
    shutil.rmtree(tmp, ignore_errors=True)
    if not any(os.path.exists(os.path.join(dest, fs[0][0])) for fs in FONT_SETS):
        raise SystemExit(f"แพ็กเกจ {FONT_NPM} ไม่มีไฟล์ฟอนต์ที่ต้องใช้")
    return dest

PT_W, PT_H = 595.28, 841.89
LM, RM = 85.0, 553.0          # ขอบซ้าย 3 ซม. / ปลายเส้นขวา (ขอบขวา 1.5 ซม.)
BOTTOM = 797.0                # ขอบล่างของพื้นที่บรรทัด
ROW = 25                      # ระยะแถวหัวแบบ

TH_DIG = str.maketrans("0123456789", "๐๑๒๓๔๕๖๗๘๙")
# เลขไทยเท่านั้น (ผู้ใช้กำหนด 11 ธ.ค. 2569): ข้อความทุกช่องใน spec ถูกแปลงเลขอารบิกเป็นเลขไทยก่อนลงแบบ
# เว้นเฉพาะที่อยู่อีเมลและที่อยู่เว็บ ซึ่งแปลงแล้วใช้งานไม่ได้
KEEP_ARABIC = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+"
                         r"|(?:https?://|www\.)[^\s<>\"'ก-๛]+")
AR_DIGIT = re.compile(r"[0-9]")
# คีย์ที่ค่าตัวเลขใช้คุมการจัดหน้า/ตรรกะ ไม่ใช่ข้อความในแบบ
NUM_CONTROL = {"line_pitch_pt", "row_pitch_pt", "pitch", "blank", "appointer_signatures", "answering_nos",
               "left", "right", "n"}


# {=…=} = คงข้อความในวงเล็บตามที่พิมพ์และไม่ตัดบรรทัด (ใช้กับชื่อบัญชีผู้ใช้อักษรละติน เช่น ไลน์ไอดี ที่แปลงเลขแล้วไม่ตรงบัญชีจริง)
# ระหว่างทำงานเก็บเลขในส่วนนี้เป็นอักขระพิเศษ แล้วคืนเป็นเลขเดิมตอนเขียน HTML และ Word
KEEP_MARK = re.compile(r"\{=(.+?)=\}")
PUA_DIG = str.maketrans("0123456789", "".join(chr(0xE000 + i) for i in range(10)))
UNPUA = str.maketrans("".join(chr(0xE000 + i) for i in range(10)), "0123456789")
KEPT = []


def _keep(m):
    KEPT.append(m.group(1))
    return m.group(1).translate(PUA_DIG)   # ไม่ครอบ [[…]] — ช่องบรรทัดเดียวไม่อ่านมาร์กอัป จะเหลือวงเล็บในผล


def th_text(s):
    """แปลงเลขอารบิกในข้อความเป็นเลขไทย เว้นอีเมล ที่อยู่เว็บ และข้อความใน {=…=}"""
    s = str(s)
    if "{=" in s:
        s = KEEP_MARK.sub(_keep, s)
    if not AR_DIGIT.search(s):
        return s
    out, i = [], 0
    for m in KEEP_ARABIC.finditer(s):
        out.append(s[i:m.start()].translate(TH_DIG)); out.append(m.group(0)); i = m.end()
    out.append(s[i:].translate(TH_DIG))
    return "".join(out)


def thai_spec(x, key=None):
    """แปลงเลขในค่าของ spec ทั้งก้อนเป็นเลขไทย (ไม่แตะคีย์ ค่าตรรกะ และค่าตัวเลขที่ใช้คุมการจัดหน้า)"""
    if isinstance(x, dict):
        return {k: thai_spec(v, k) for k, v in x.items()}
    if isinstance(x, list):
        return [thai_spec(v, key) for v in x]
    if isinstance(x, str):
        return x if key == "email" else th_text(x)
    if isinstance(x, (int, float)) and not isinstance(x, bool) and key not in NUM_CONTROL:
        return str(x).translate(TH_DIG)      # ค่าตัวเลขที่ลงแบบตรง ๆ เช่น อายุ จำนวนเงิน
    return x


def arabic_left(text):
    """ตัวอย่างข้อความที่ยังมีเลขอารบิก (นอกอีเมลและที่อยู่เว็บ) — ใช้ตรวจผลก่อนส่งไฟล์"""
    t = KEEP_ARABIC.sub("", text)
    for k in sorted(set(KEPT), key=len, reverse=True):
        t = t.replace(k, "")
    return [t[max(0, m.start() - 15):m.end() + 15].replace("\n", " ").strip() for m in AR_DIGIT.finditer(t)][:8]
TH_WORD = ["ศูนย์", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า", "สิบ",
           "สิบเอ็ด", "สิบสอง", "สิบสาม", "สิบสี่", "สิบห้า", "สิบหก", "สิบเจ็ด", "สิบแปด", "สิบเก้า", "ยี่สิบ"]

FORMS = {
    "complaint": "(๔) คำฟ้อง + (๕) คำขอท้ายคำฟ้องแพ่ง หรือ (๖) คำขอท้ายคำฟ้องอาญา + หลังแบบผู้เรียง/ผู้พิมพ์",
    "request": "(๗) คำร้อง / คำแถลง / คำขอ (เลือก kind)",
    "answer": "(๑๑) คำให้การจำเลย (ฟ้องแย้งเขียนในเนื้อคำให้การ)",
    "appeal": "(๓๒) อุทธรณ์ + (๓๓) ท้ายอุทธรณ์",
    "appeal_reply": "(๓๔) คำแก้อุทธรณ์ + (๓๕) ท้ายคำแก้อุทธรณ์",
    "dika": "(๓๖) ฎีกา + (๓๗) ท้ายฎีกา",
    "dika_reply": "(๓๘) คำแก้ฎีกา + (๓๙) ท้ายคำแก้ฎีกา",
    "consumer_complaint": "(แบบ ผบ. ๑) คำฟ้องคดีผู้บริโภค + คำขอท้ายฟ้องคดีผู้บริโภค",
    "consumer_answer": "(แบบ ผบ. ๓) คำให้การจำเลย คดีผู้บริโภค",
    "consumer_appeal": "(แบบ ผบ. ๗) อุทธรณ์ คดีผู้บริโภค + ท้ายอุทธรณ์",
    "consumer_appeal_reply": "(แบบ ผบ. ๘) คำแก้อุทธรณ์ คดีผู้บริโภค + ท้ายคำแก้อุทธรณ์",
    "consumer_dika": "(แบบ ผบ. ๙) ฎีกา คดีผู้บริโภค + ท้ายฎีกา",
    "consumer_dika_reply": "(แบบ ผบ. ๑๐) คำแก้ฎีกา คดีผู้บริโภค + ท้ายคำแก้ฎีกา",
    "labor_complaint": "(รง.๑) คำฟ้องคดีแรงงาน + คำขอท้ายคำฟ้องคดีแรงงาน",
    "labor_petition": "(รง.๒) คำร้องคดีแรงงาน + คำขอท้ายคำร้องคดีแรงงาน",
    "proxy": "(๑๐) ใบมอบฉันทะ",
    "witness_list": "(๑๕) บัญชีพยาน + (๑๕ ทวิ) ใบต่อบัญชีพยาน",
    "lawyer_appointment": "ใบแต่งทนายความ — สองแบบ เลือกด้วย filing: \"paper\" = (๙) ยื่นที่ศาล · \"efiling\" = แบบ E-Filing ยื่นทางระบบออนไลน์",
    "property_list": "(๘) บัญชีทรัพย์",
    "witness_statement": "(๒๑ ทวิ) บันทึกถ้อยคำแทนการซักถามพยาน",
    "ipitc_affidavit": "แบบศาลทรัพย์สินทางปัญญาฯ กลาง: บันทึกถ้อยคำยืนยันข้อเท็จจริงหรือความเห็นของพยานแทนการซักถามต่อหน้าศาล",
    "admin_complaint": "แบบศาลปกครอง (ค.๑) คำฟ้อง + คำขอของผู้ฟ้องคดี",
    "admin_request": "แบบศาลปกครอง (ค.๒) คำร้อง คำขอ คำแถลง คำชี้แจง คำคัดค้าน",
    "admin_answer": "แบบศาลปกครอง (ค.๓) คำให้การ",
    "admin_objection": "แบบศาลปกครอง (ค.๔) คำคัดค้านคำให้การ",
    "admin_answer_more": "แบบศาลปกครอง (ค.๕) คำให้การเพิ่มเติม",
    "admin_appeal": "แบบศาลปกครอง (ค.๖) คำอุทธรณ์",
    "settlement": "(๒๙) สัญญาประนีประนอมยอมความ",
    "bail_request": "(๕๗) คำร้องขอปล่อยชั่วคราว + หน้าคำสั่งศาล",
    "bail_contract": "(๕๘) สัญญาประกัน + หน้าคำสั่งศาล",
    "summons_minor": "(๑๒) หมายเรียกคดีมโนสาเร่หรือคดีไม่มีข้อยุ่งยาก",
    "summons_civil": "(๑๓) หมายเรียกคดีแพ่งสามัญ",
    "summons_criminal": "(๑๔) หมายเรียกคดีอาญา",
    "witness_summons": "(๑๖) หมายเรียกพยานบุคคล + ใบรับ + คำเตือนพยาน",
    "doc_summons_criminal": "(๑๗) หมายเรียกพยานเอกสารหรือพยานวัตถุ (คดีอาญา) + ใบรับ",
    "doc_order_civil": "(๑๘) คำสั่งเรียกพยานเอกสารหรือพยานวัตถุ (คดีแพ่ง) + ใบรับ",
    "notice": "(๑๙) หมายนัด + ใบรับหมายนัด",
    "inquiry_notice": "(๑๙ ตรี) หมายนัดไต่สวนมูลฟ้อง + ใบรับ",
    "testimony": "(๒๑) คำเบิกความพยาน",
    "attach_writ": "(๒๔) หมายยึดทรัพย์ชั่วคราว",
    "garnish_debtor": "(๒๕) หมายอายัดทรัพย์ชั่วคราว (ถึงลูกหนี้ของจำเลย)",
    "garnish_defendant": "(๒๖) หมายอายัดชั่วคราว (ถึงจำเลย)",
    "garnish_officer": "(๒๗) หมายอายัดชั่วคราว (ถึงเจ้าพนักงานบังคับคดี)",
    "injunction": "(๒๘) หมายห้ามชั่วคราว",
    "enforcement_notice": "(๔๑) คำบังคับ",
    "execution_writ": "(๔๒) หมายบังคับคดี",
    "peace_bond": "(๕๙) ทัณฑ์บน (ตามมาตรา ๔๖ แห่งประมวลกฎหมายอาญา)",
    "peace_surety": "(๖๐) สัญญาประกัน (ตามมาตรา ๔๖ แห่งประมวลกฎหมายอาญา) + คำสั่ง",
    "child_bond": "(๖๑) สัญญาวางข้อกำหนดให้ระวังเด็ก (ตามมาตรา ๗๔ (๒) แห่งประมวลกฎหมายอาญา)",
}


# ---------------------------------------------------------------- ด่านศาลและแบบ (ผู้ใช้กำหนด 15 ธ.ค. 2569)
# แต่ละศาลใช้แบบพิมพ์ต่างกัน — ทะเบียนนี้ทำจากไฟล์แบบพิมพ์ในโฟลเดอร์ ฟอร์มศาลรวม ของผู้ใช้ (เปิดอ่านหัวแบบ 15 ธ.ค. 2569)
# ปรับ 15 ธ.ค. 2569 (ดึงจากเว็บศาล): ศาลภาษีอากร ศาลเยาวชนและครอบครัว ศาลทหาร — ดูทะเบียนใน court-forms.md
# own = ศาล/คดีประเภทนั้นมีแบบของตัวเองซึ่งระบบนี้ยังไม่ได้ทำ → ไม่ยอมสร้างด้วยแบบทั่วไป เว้นผู้ใช้ยืนยันเอง
# own เป็น dict = ศาล/คดีนั้นใช้แบบของตัวเองเฉพาะบางแบบ {แบบทั่วไป: แบบที่ต้องใช้แทน หรือ None = ระบบยังไม่มีแม่แบบ}
#   แบบทั่วไปที่ไม่อยู่ใน dict ใช้ได้ (ตามรายการแบบพิมพ์ที่ศาลเผยแพร่ — เทียบ 15 ธ.ค. 2569:
#   คดีผู้บริโภค หน้าแบบฟอร์มคดีผู้บริโภคของศาลจังหวัดลพบุรี ลง (๗) (๑๕) ใบแต่งทนาย ใบมอบฉันทะ (๒๙) (๔๐ ก.) คู่กับแบบ ผบ.
#   คดีแรงงาน หน้าแบบฟอร์มของศาลแรงงานภาค ๓ ลง (๗) (๑๑) (๑๕) (๓๒)–(๓๕) (๔๐ ก.) คู่กับ รง.๑–รง.๗)
CONSUMER_OWN = {"complaint": "consumer_complaint", "answer": "consumer_answer", "appeal": "consumer_appeal",
                "appeal_reply": "consumer_appeal_reply", "dika": "consumer_dika", "dika_reply": "consumer_dika_reply"}
LBC_FORMS = ("request", "lawyer_appointment", "answer", "witness_list", "appeal", "appeal_reply")   # ศาลแรงงานกลางลงฉบับของตนเอง (31 ธ.ค. 2569)
LABOR_OWN = {"complaint": "labor_complaint"}      # รง.๑ คำฟ้องคดีแรงงาน · รง.๒ ใช้เมื่อเริ่มคดีด้วยคำร้อง (ผู้ใช้เลือกเอง)
# ศาลภาษีอากร (เว็บศาลภาษีอากรกลาง taxc.coj.go.th ดึง 15 ธ.ค. 2569): ลงแบบทั่วไป (๔) (๕) (๗) (๑๑) (๑๕) (๑๕ ทวิ) ใบแต่งทนาย ใบมอบฉันทะ
#   คู่กับแบบ ภษ. ของศาลเอง (ลง 13 พ.ย. 2566) — ภษ.๗ บันทึกถ้อยคำพยานที่บันทึกไว้ล่วงหน้า ใช้แทน (๒๑ ทวิ) กรอกลงต้นฉบับด้วย court_original.py (23 ธ.ค. 2569)
#   (ภษ.๒–๕ เป็นแบบที่ศาลออกเอง · ภษ.๑ ภษ.๖ และคำแถลงขอวางเงินค่าส่งคำคู่ความ ตรวจจากเรื่องของ (๗) ใน TAX_OWN_SUBJECTS)
TAX_OWN = {"witness_statement": None}
OWN_FORM_NAME = {("corruption", "bail_request"): "คำร้องขอปล่อยชั่วคราวฉบับของศาลอาญาคดีทุจริตฯ — กรอกลงไฟล์ต้นฉบับด้วย court_original.py: ศาลกลาง แบบ ป.๑ "
                                                  "cccm_bail_p1_inquiry / cccm_bail_p1_trial / cccm_bail_p1_appeal / cccm_bail_p1_dika ตามชั้น · ศาลภาค ๑ cccm1_bail_request "
                                                  "· ศาลภาค ๒ (cccm2_bail_*) และภาค ๕ (cccm5_bail_*) มีคำร้องฉบับของศาลเอง ส่งไฟล์ต้นฉบับ (court_original.py --list) · ภาค ๓ ๔ ๖ ๗ ๘ ๙ ไม่พบคำร้องขอปล่อยชั่วคราวฉบับของศาลจากเว็บ (18 ธ.ค. 2569) ระบบไม่สร้าง (๕๗) ให้ศาลอาญาคดีทุจริตฯ — ถามผู้ใช้หรือศาลว่าใช้คำร้องแบบใด",
                 ("tax", "witness_statement"): "(ภษ.๗) บันทึกถ้อยคำพยานที่บันทึกไว้ล่วงหน้า ของศาลภาษีอากร — กรอกลงไฟล์ต้นฉบับด้วย court_original.py แบบ taxc_ps7_witness_statement"}
# เรื่องที่ศาลภาษีอากรมีแบบของศาลเอง — ห้ามทำด้วย (๗) ทั่วไป (กรอกลงไฟล์ต้นฉบับของศาลด้วย court_original.py)
TAX_OWN_SUBJECTS = [
    ("บอกกล่าวข้อเท็จจริง", "(ภษ.๖) คำบอกกล่าวข้อเท็จจริงของคู่ความ (ข้อกำหนดคดีภาษีอากร ข้อ ๒๐) — court_original.py แบบ taxc_ps6_notice_of_facts"),
    ("รับคำคู่ความ", "(ภษ.๑) หนังสือแต่งตั้งบุคคลเพื่อรับคำคู่ความหรือเอกสารแทน — court_original.py แบบ taxc_ps1_appoint_receiver"),
    ("ค่าส่งคำคู่ความ", "(๗) คำแถลงขอวางเงินค่าส่งคำคู่ความ ฉบับของศาลภาษีอากรกลาง — court_original.py แบบ taxc_statement_service_fee"),
]
# ศาลอาญาคดีทุจริตและประพฤติมิชอบ (ตรวจเว็บศาล 16 ธ.ค. 2569): กลาง cccm.coj.go.th · ภาค ๑ cccm1.coj.go.th
#   ไม่มีชุดแบบคำคู่ความของตัวเอง (ภาค ๑ ลงชุดแบบพิมพ์ศาลทั่วไปทั้งชุด) — แบบของศาลเองมีเฉพาะเรื่องขอปล่อยชั่วคราว (ป.๑ / คำร้องฉบับของศาล)
#   คำร้องขอเดินทางออกนอกราชอาณาจักร คำร้องขอรายงานตัวกลับจากต่างประเทศ (กลาง) คำร้องเรียกค่าเสียหายตาม ป.วิ.อ. มาตรา ๔๔/๑ (ภาค ๑)
#   ภาค ๒–๘ ดึงไฟล์ผ่าน Chrome 18 ธ.ค. 2569 (ทะเบียน court_original.py) · ภาค ๘ มีเพียงแบบทั่วไป · ภาค ๙ หมวดแบบฟอร์มว่าง
CORRUPT_OWN = {"bail_request": None}
CORRUPT_OWN_SUBJECTS = [
    ("เดินทางออกนอกราชอาณาจักร", "คำร้องขอเดินทางออกนอกราชอาณาจักร ฉบับของศาลนั้น — ภาค ๖ court_original.py แบบ cccm6_travel_abroad · ศาลกลางส่งไฟล์ต้นฉบับ"),
    ("รายงานตัวกลับ", "คำร้องขอรายงานตัวกลับจากต่างประเทศ ฉบับของศาลนั้น — ภาค ๕ cccm5_report_return · ภาค ๖ cccm6_report_return (court_original.py) · ศาลกลางส่งไฟล์ต้นฉบับ"),
    ("ปล่อยชั่วคราว", "คำร้องขอปล่อยชั่วคราว — court_original.py แบบ cccm_bail_p1_* (ศาลกลาง ป.๑ ตามชั้น) หรือ cccm1_bail_request (ศาลภาค ๑) · ภาคอื่นใช้ cccm2_bail_request (ไม่พิมพ์ชื่อศาล ใช้ได้ทุกภาค กรอกได้) · อุทธรณ์คำสั่งไม่ให้ประกัน cccm2_appeal_bail_order (ทุกภาค) · เอกสารประกอบใช้ไฟล์ของศาล"),
    ("เข้าร่วมเป็นโจทก์", "(๗) คำร้องขอเข้าร่วมเป็นโจทก์กับพนักงานอัยการ ฉบับของศาล — court_original.py แบบ cccm7_44_1_join_prosecutor (ทุกภาค · หน้า ๓–๔)"),
    ("๔๔/๑", "(๗) คำร้องเรียกค่าเสียหายตาม ป.วิ.อาญา มาตรา ๔๔/๑ ฉบับของศาล — court_original.py แบบ cccm7_damages_44_1 ใช้ได้ทุกศาลอาญาคดีทุจริตฯ (พิมพ์ดอกเบี้ยร้อยละ ๗.๕ ไว้ ต้องตรวจตัวบท) หรือ cccm1_damages_44_1 (เฉพาะภาค ๑)"),
    ("ค่าสินไหมทดแทน", "(๗) คำร้องเรียกค่าเสียหายตาม ป.วิ.อาญา มาตรา ๔๔/๑ ฉบับของศาล — court_original.py แบบ cccm7_damages_44_1 (ทุกภาค) หรือ cccm1_damages_44_1 (เฉพาะภาค ๑)"),
]
# ศาลปกครอง: แบบทั่วไปของศาลยุติธรรม → แบบ ค. ของศาลปกครอง (16 ธ.ค. 2569)
ADMIN_OWN = {"complaint": "admin_complaint", "answer": "admin_answer", "request": "admin_request", "appeal": "admin_appeal",
             "appeal_reply": "admin_request"}
# แบบของศาลปกครองที่กรอกลงไฟล์ต้นฉบับด้วย court_original.py (ทะเบียน forms/registry.json · ดึง 15 ธ.ค. 2569)
ADMIN_ORIGINAL = {"proxy": "admin_poa (ใบมอบอำนาจ/ใบมอบฉันทะ — แบบพิมพ์ชื่อ ศาลปกครองกลาง)",
                  "lawyer_appointment": "admin_rep_appointment (ใบแต่งตั้งผู้แทน — ศาลปกครองไม่มีแบบใบแต่งทนายความ ตรวจกับศาลว่าตั้งทนายด้วยแบบนี้ได้หรือไม่)"}
# ศาลล้มละลายกลาง (เว็บ cbc.coj.go.th ดึง 15 ธ.ค. 2569): แบบของศาลกรอกลงไฟล์ต้นฉบับด้วย court_original.py (แผนที่ช่อง 23 ธ.ค. 2569)
CBC_ORIGINAL = {"complaint": "cbc_complaint (แบบ ๔ คำฟ้องคดีล้มละลาย) · ขอฟื้นฟูกิจการ ใช้ cbc_reorg_creditor (๔.๑ เจ้าหนี้ยื่น) หรือ cbc_reorg_debtor (๔.๒ ลูกหนี้ยื่น) · "
                             "คดีแพ่งเกี่ยวพัน ใช้ cbc_complaint_related_civil (๔.๓) · คดีสาขา ใช้ cbc_request_branch (๔.๔)",
                "answer": "cbc_answer (แบบ ๑๑ คำให้การ) · คดีแพ่งเกี่ยวพัน ใช้ cbc_answer_related_civil (๑๑.๑) · คัดค้านในคดีสาขา ใช้ cbc_objection_branch (๑๑.๒)",
                "request": "cbc_request (แบบ ๗ คำร้อง/คำแถลง/คำขอ) · ขอส่งหมายหรือคำคู่ความ ใช้ cbc_statement_service (๗.๑) · "
                           "วางเงินค่าส่ง ใช้ cbc_statement_service_fee (๗.๔) · ขอคัดถ่ายเอกสาร ใช้ cbc_statement_copy (๗.๒)"}
# ศาลรัฐธรรมนูญ (แบบ (๑)–(๑๒) ศาลลงรายการ 19 เม.ย. 2569 · ดึง 15 ธ.ค. 2569): กรอกลงไฟล์ต้นฉบับด้วย court_original.py (แผนที่ช่อง 24 ธ.ค. 2569)
CCOURT_ORIGINAL = {"complaint": "ccourt_petition ((๑) คำร้องขอให้พิจารณาวินิจฉัย)",
                   "answer": "ccourt_reply_to_accusation ((๒) คำชี้แจงแก้ข้อกล่าวหา) · ผู้เกี่ยวข้องอื่นชี้แจง ใช้ ccourt_statement ((๔) คำชี้แจง)",
                   "request": "ccourt_general_request ((๓) คำร้องทั่วไป / คำขออื่น) · คัดค้านบันทึกถ้อยคำ ใช้ ccourt_objection (๖) · "
                              "แถลงการณ์เปิดคดี ปิดคดี ใช้ ccourt_opening_statement (๗) ccourt_closing_statement (๘)",
                   "witness_statement": "ccourt_affidavit ((๕) บันทึกถ้อยคำยืนยันข้อเท็จจริงหรือความเห็น)",
                   "proxy": "ccourt_proxy ((๙) ใบมอบฉันทะ)",
                   "witness_list": "ccourt_witness_list_persons (๑๐) · ccourt_witness_list_documents (๑๑) · ccourt_witness_list_objects (๑๒)"}
# สถาบันอนุญาโตตุลาการ สำนักงานศาลยุติธรรม (แบบ อต. · ไฟล์ Word ของสถาบันแปลงเป็น PDF ด้วย Word 2016 · แผนที่ช่อง 24 ธ.ค. 2569)
TAI_ORIGINAL = {"complaint": "tai_statement_of_claim (อต.7 คำเสนอข้อพิพาท)",
                "answer": "tai_defence_counterclaim (อต.17 คำคัดค้าน/ข้อเรียกร้องแย้ง) · แก้ข้อเรียกร้องแย้ง ใช้ tai_answer_to_counterclaim (อต.18)",
                "request": "tai_request (อต.14 คำร้อง — ไฟล์ฐานของสถาบันเพี้ยน ระบบส่งไฟล์ต้นฉบับให้กรอกเอง: court_original.py --original tai_request)", "witness_statement": "tai_witness_statement (อต.11 คำให้การพยาน)",
                "proxy": "tai_proxy (อต.6 ใบมอบฉันทะ)", "witness_list": "tai_witness_list (อต.19 บัญชีระบุพยาน)"}
# ศาลทหาร (แบบ ธน. · ไฟล์ Word ที่ผู้ใช้ได้รับจากศาลทหารโดยตรง ยืนยัน 24 ธ.ค. 2569 · แปลงด้วย Word 2016): กรอกลงไฟล์ของศาลด้วย court_original.py
MIL_ORIGINAL = {"request": "mil_request (ธน.๑๐๕ คำร้อง — ไฟล์ของศาลพิมพ์ ศาลทหารกรุงเทพ และคำว่า คำร้อง ไว้ ใช้ได้เฉพาะคำร้องที่ศาลทหารกรุงเทพ)",
                "witness_list": "mil_witness_list (ธน.๑๐๗ บัญชีระบุพยาน)", "lawyer_appointment": "mil_lawyer_appointment (ธน.๑๑๓ ใบแต่งทนาย)",
                "appeal": "mil_appeal (ธน.๑๒๐ อุทธรณ์)", "appeal_reply": "mil_reply (ธน.๑๒๒ คำแก้) + mil_reply_end (ธน.๑๒๓ ท้ายคำแก้)",
                "dika": "mil_dika (ธน.๑๒๕ ฎีกา) + mil_dika_end (ธน.๑๒๖ ท้ายฎีกา)", "dika_reply": "mil_reply (ธน.๑๒๒ คำแก้) + mil_reply_end (ธน.๑๒๓ ท้ายคำแก้)",
                "proxy": "mil_proxy (ธน.๑๓๖ ใบมอบฉันทะ)"}
# ศาลที่ลงแบบทั่วไปฉบับของตนเองบนเว็บศาล (ไล่ตรวจเว็บศาลและเทียบ sha256 เมื่อ 31 ธ.ค. 2569 ไฟล์ไม่ตรงกับแบบทั่วไปที่สำนักงานศาลยุติธรรมเผยแพร่)
# ผู้ใช้กำหนด: แบบของศาลใดใช้กับศาลนั้น — ยังไม่มีแผนที่ช่องของฉบับเหล่านี้ จึงห้ามทำด้วยแบบทั่วไป ให้ส่งไฟล์เปล่าของศาลนั้น
# (คำที่ใช้จับชื่อศาล, ชื่อเรียก, หน้ารวมแบบของศาล, แบบที่ศาลลงฉบับของตนเอง)
OWN_PUBLISHED = [
    (r"ภาษีอากร", "ศาลภาษีอากรกลาง", "https://taxc.coj.go.th/th/content/category/index/id/35",
     ("complaint", "request", "answer", "witness_list", "proxy", "lawyer_appointment", "summons_civil", "notice", "witness_summons", "doc_summons_criminal", "doc_order_civil")),
    (r"ทรัพย์สินทางปัญญา", "ศาลทรัพย์สินทางปัญญาและการค้าระหว่างประเทศกลาง", "https://ipitc.coj.go.th/th/content/category/index/id/2704",
     ("complaint", "request", "answer", "witness_list", "proxy", "property_list", "settlement", "appeal", "appeal_reply", "dika", "dika_reply", "testimony",
      "summons_minor", "summons_civil", "summons_criminal", "witness_summons", "doc_summons_criminal", "doc_order_civil", "inquiry_notice")),
    (r"แรงงานภาค\s*(๒|2)(?![๐-๙0-9])", "ศาลแรงงานภาค ๒", "https://lbchnc.coj.go.th/th/content/category/articles/id/8/cid/2782",
     ("request", "answer", "witness_list", "proxy", "lawyer_appointment", "appeal", "appeal_reply", "witness_statement")),
    (r"ทุจริต.*ภาค\s*(๒|2)(?![๐-๙0-9])", "ศาลอาญาคดีทุจริตและประพฤติมิชอบภาค ๒", "https://cccm2.coj.go.th/th/content/page/index/id/229843",
     ("request", "proxy", "lawyer_appointment", "property_list", "bail_contract")),
    (r"ทุจริต.*ภาค\s*(๔|4)(?![๐-๙0-9])", "ศาลอาญาคดีทุจริตและประพฤติมิชอบภาค ๔", "https://cccm4.coj.go.th/th/content/category/articles/id/35/cid/4252",
     ("complaint", "request", "lawyer_appointment")),
    (r"ทุจริต.*ภาค\s*(๕|5)(?![๐-๙0-9])", "ศาลอาญาคดีทุจริตและประพฤติมิชอบภาค ๕", "https://cccm5.coj.go.th/th/content/category/index/id/8000", ("property_list",)),
    (r"ทุจริต.*กลาง", "ศาลอาญาคดีทุจริตและประพฤติมิชอบกลาง", "https://cccm.coj.go.th/th/content/category/index/id/35",
     ("request", "witness_summons", "doc_summons_criminal")),
    (r"อาญากรุงเทพใต้", "ศาลอาญากรุงเทพใต้", "https://crimsb.coj.go.th/th/content/category/index/id/35", ("request",)),
]
COURT_CLASSES = [
    # (รหัส, คำที่ใช้จับในชื่อศาล/ประเภทคดี, แบบของศาลนั้น, own)
    ("corruption", ("ทุจริต",), "แบบทั่วไปของสำนักงานศาลยุติธรรม ร่วมกับแบบของศาลเองเฉพาะเรื่องปล่อยชั่วคราว เดินทางออกนอกราชอาณาจักร และค่าสินไหมทดแทน",
     CORRUPT_OWN),
    ("consumer", ("ผู้บริโภค",), "แบบ ผบ. (คำฟ้องคดีผู้บริโภค แบบ ผบ. ๑ คำให้การ แบบ ผบ. ๓ อุทธรณ์ ฎีกา แบบ ผบ. ๗–๑๐)", CONSUMER_OWN),
    ("labor", ("แรงงาน",), "แบบ รง. (คำฟ้องคดีแรงงาน รง.๑ คำร้องคดีแรงงาน รง.๒)", LABOR_OWN),
    ("bankruptcy", ("ล้มละลาย",), "แบบคดีล้มละลายและฟื้นฟูกิจการ (แบบ ๔ ๔.๑ ๗ ๗.๑ ๗.๒ ๗.๔ ๑๑ ๑๑.๑ ๑๑.๒ กรอกด้วย court_original.py รหัส cbc_*)", True),
    ("admin", ("ปกครอง",), "แบบของศาลปกครอง (ค.๑ คำฟ้อง ค.๒ คำร้อง/คำขอ ค.๓ คำให้การ ค.๔ คำคัดค้านคำให้การ ค.๕ คำให้การเพิ่มเติม ค.๖ คำอุทธรณ์)", True),
    ("military", ("ทหาร",),   # court ไม่มีคำว่า ศาล นำหน้า (เช่น "ทหารกรุงเทพ" "มณฑลทหารบกที่ ๑๑") — เดิมจับ "ศาลทหาร" จึงไม่เคยตรง
     "แบบ ธน. ของศาลทหาร (ธน.๑๐๕ ๑๐๗ ๑๑๓ ๑๒๐ ๑๒๒ ๑๒๓ ๑๒๕ ๑๒๖ ๑๓๖ — ได้รับจากศาลทหารโดยตรง เว็บกรมพระธรรมนูญไม่ลงแบบพิมพ์)", True),
    ("ccourt", ("รัฐธรรมนูญ",), "แบบ (๑)–(๑๒) ของศาลรัฐธรรมนูญ (กรอกด้วย court_original.py รหัส ccourt_*)", True),
    ("arbitration", ("อนุญาโตตุลาการ",), "แบบ อต. ของสถาบัน/สำนักงานอนุญาโตตุลาการ", True),
    ("ipitc", ("ทรัพย์สินทางปัญญา",), "แบบทั่วไปของสำนักงานศาลยุติธรรม + แบบของศาล ทป. (ipitc_affidavit)", False),
    ("tax", ("ภาษีอากร",), "แบบ ภษ. ของศาลภาษีอากร (ภษ.๑ ภษ.๖ ภษ.๗) ร่วมกับแบบทั่วไปของสำนักงานศาลยุติธรรม", TAX_OWN),
    ("juvenile", ("เยาวชนและครอบครัว",), "แบบทั่วไปของสำนักงานศาลยุติธรรม", False),
]
REQUEST_KINDS = ("คำร้อง", "คำแถลง", "คำขอ")
# เรื่องที่ศาลทรัพย์สินทางปัญญาฯ กลาง มีแบบของศาลเอง (ตรงกับ forms/registry.json) — ห้ามทำด้วย (๗) ทั่วไป
IPITC_OWN = [
    ("รับเงินที่วางไว้ต่อศาล", "ipitc_receive_deposit", "(๗) คำร้องขอรับเงินที่วางไว้ต่อศาล"),
    ("หลักประกันเดิม", "ipitc_bail_same_security", "(๗) คำร้องขอปล่อยชั่วคราวโดยใช้หลักประกันเดิมและสัญญาประกันเดิม"),
    ("ถอนหลักประกัน", "ipitc_withdraw_security", "(๗) คำร้องขอถอนหลักประกัน"),
    ("คืนหนังสือเดินทาง", "ipitc_return_passport", "(๗) คำร้องขอคืนหนังสือเดินทาง"),
    ("คำนวณเงิน", "ipitc_calc_judgment_debt", "(๗) คำร้องขอให้เจ้าหน้าที่ศาลคำนวณเงินที่จะต้องวางชำระหนี้ตามคำพิพากษา"),
    ("วางเงินชำระหนี้ตามคำพิพากษา", "ipitc_deposit_judgment_debt", "(๗) คำร้องขอวางเงินชำระหนี้ตามคำพิพากษา"),
    ("วิธีการทางอิเล็กทรอนิกส์", "ipitc_e_hearing_notice", "แบบแจ้งขอพิจารณาคดีโดยวิธีการทางอิเล็กทรอนิกส์"),
    ("ยืมหนังสือเดินทาง", "ipitc_borrow_passport_visa", "(๗) คำร้องขอยืมหนังสือเดินทางเพื่อต่อวีซ่าและขอหนังสือรับรองสถานะคดี"),
    ("รับรองคดีถึงที่สุด", "ipitc_copy_final_cert", "(๗) คำร้องขอคัดถ่ายเอกสาร ขอหนังสือรับรองคดีถึงที่สุด"),
    ("คัดถ่ายเอกสาร", "ipitc_request_copy", "(๗) คำร้อง/คำแถลง/คำขอ คัดถ่ายเอกสาร (ฉบับ ๒๕๖๙)"),
    ("พิพากษาตามยอม", "ipitc_judgment_by_consent", "คำร้องขอให้พิพากษาตามยอม"),
]


def court_class(S):
    """จัดประเภทศาล/คดีจาก court case_type case_kind และเลขคดี (ผบ) — คืน (รหัส, แบบของศาลนั้น, own) หรือ None = ศาลทั่วไป"""
    hay = " ".join(str(S.get(k, "")) for k in ("court", "case_type", "case_kind"))
    nos = " ".join(str(S.get(k, "")) for k in ("black_no", "red_no"))
    if re.search(r"ผบ", nos):
        hay += " ผู้บริโภค"
    for code, keys, forms, own in COURT_CLASSES:
        if any(k in hay for k in keys):
            return code, forms, own
    return None


def court_why(S, code):
    keys = next(k for c, k, _, _ in COURT_CLASSES if c == code)
    for f, lb in (("court", "ศาล"), ("case_type", "ประเภทคดี"), ("case_kind", "ความ")):
        if any(k in str(S.get(f, "")) for k in keys):
            return f"{lb} {S[f]}"
    return "เลขคดีขึ้นต้น ผบ"


def court_gate(S):
    """ตรวจว่าแบบที่เลือกตรงกับศาล — คืนรายการข้อผิดพลาด (ต้องแก้ก่อนสร้างไฟล์) และหมายเหตุ"""
    errs, notes = [], []
    form = S.get("form")
    if not form:
        errs.append('spec ไม่มี "form" — ต้องระบุแบบเองทุกครั้ง ห้ามปล่อยให้ระบบเลือกให้ · ถามผู้ใช้ว่าเป็น คำฟ้อง คำให้การ คำร้อง '
                    'คำแถลง คำขอ หรือแบบใด (ดู --list)')
        return errs, notes
    if form == "request" and S.get("kind") not in REQUEST_KINDS:
        errs.append('แบบ (๗) ต้องระบุ "kind" เป็น คำร้อง คำแถลง หรือ คำขอ อย่างใดอย่างหนึ่ง — สามอย่างนี้ไม่ใช่เอกสารเดียวกัน '
                    'ถ้าผู้ใช้ไม่ได้บอก ให้ถาม ห้ามเลือกแทน')
    if not str(S.get("court", "")).strip() and form != "ipitc_affidavit":
        notes.append("ยังไม่ระบุศาล (court ว่าง) — ถ้าไม่ใช่แบบเปล่า ต้องถามผู้ใช้ว่ายื่นศาลใด เพราะแต่ละศาลใช้แบบต่างกัน")
    if str(S.get("court", "")).strip().startswith("ศาล") and form != "ipitc_affidavit":
        errs.append(f'court = "{S["court"]}" ขึ้นต้นด้วยคำว่า ศาล ซึ่งแบบพิมพ์ไว้แล้ว จะออกเป็น "ศาล ศาล…" — ใส่เฉพาะชื่อต่อจากคำว่า ศาล '
                    '(เช่น "แพ่ง" "จังหวัดนนทบุรี")')
    if form == "lawyer_appointment":
        # ใบแต่งทนายความมีสองแบบ (ผู้ใช้กำหนด 15 ธ.ค. 2569): ยื่นที่ศาล = แบบ (๙) ของสำนักงานศาลยุติธรรม · ยื่นทางระบบ E-Filing = แบบ E-Filing
        # สังเกตจากเลขคดีดำ: คดีที่ยื่นทาง E-Filing มีตัว E ในเลข
        fl = str(S.get("filing", "")).strip().lower()
        bn = str(S.get("black_no", "")).strip()
        by_no = ("efiling" if re.search(r"E", bn, re.I) else "paper") if bn else ""
        if fl not in ("paper", "efiling"):
            if by_no:
                S["filing"] = by_no
                notes.append(f'ใบแต่งทนายความ: ไม่ได้ระบุ filing — เลือกแบบ{" E-Filing" if by_no == "efiling" else " (๙) ยื่นที่ศาล"} '
                             f'จากเลขคดีดำ "{bn}" ({"มี" if by_no == "efiling" else "ไม่มี"}ตัว E) · บอกผู้ใช้ในคำตอบว่าใช้แบบใด')
            else:
                errs.append('ใบแต่งทนายความมีสองแบบ ต้องระบุ "filing": "paper" (ยื่นที่ศาล ใช้แบบ (๙)) หรือ "efiling" (ยื่นทางระบบ E-Filing) — '
                            'คดียังไม่มีเลขคดีดำให้ดู จึงต้องถามผู้ใช้ว่าจะยื่นที่ศาลหรือยื่นทาง E-Filing ห้ามเลือกแทน')
        elif by_no and by_no != fl:
            errs.append(f'ใบแต่งทนายความ: filing = "{fl}" แต่เลขคดีดำ "{bn}" {"มี" if by_no == "efiling" else "ไม่มี"}ตัว E '
                        f'ซึ่งชี้ว่าเป็นคดีที่ยื่น{"ทาง E-Filing" if by_no == "efiling" else "ที่ศาล"} — ถามผู้ใช้ให้แน่ก่อน แล้วแก้ให้ตรงกัน')
    cc = court_class(S)
    if form == "bail_request":
        notes.append("คำร้องขอปล่อยชั่วคราว: หลายศาลเผยแพร่คำร้องฉบับของตัวเอง (พบที่ศาลอาญาคดีทุจริตฯ กลาง ภาค ๑ และศาลเยาวชนและครอบครัวจังหวัดขอนแก่น — ตรวจ 16 ธ.ค. 2569) "
                     "แบบ (๕๗) นี้เป็นแบบทั่วไป ก่อนยื่นให้ตรวจเว็บหรือถามศาลที่ยื่นว่าใช้แบบใด และบอกผู้ใช้ข้อนี้ในคำตอบ")
    if str(form).startswith("admin_") and (not cc or cc[0] != "admin"):
        errs.append(f'{form} เป็นแบบของศาลปกครอง แต่ court = "{S.get("court", "")}" ไม่ใช่ศาลปกครอง — ใส่ชื่อศาลปกครองที่ยื่น '
                    '(เช่น "ปกครองกลาง" "ปกครองเชียงใหม่" "ปกครองสูงสุด") ถ้ายังไม่รู้ให้ถามผู้ใช้')
    if form == "labor_complaint" and labor_region2(S):
        notes.append("ศาลแรงงานภาค ๒: ใช้ รง.๑ ฉบับของศาลแรงงานภาค ๒ (Version 1.4 ทั่วไป จากเว็บศาล ดึง 16 ธ.ค. 2569) — ประโยคดอกเบี้ยร้อยละ ๑๕ และ ๕ ต่อปี "
                     "ศาลพิมพ์ไว้ในแบบ ต้องตรวจตัวบทว่ารายการที่ขอได้อัตรานั้นหรือไม่และบอกผู้ใช้ · คดีรวมพิจารณา (Version 1.5 / 1.2) ระบบยังไม่มี")
    if form == "ipitc_affidavit" and str(S.get("court", "")).strip() and (not cc or cc[0] != "ipitc"):
        errs.append(f'ipitc_affidavit เป็นแบบของศาลทรัพย์สินทางปัญญาและการค้าระหว่างประเทศเท่านั้น แต่ court = "{S.get("court")}" — '
                    'ศาลอื่นใช้ witness_statement (๒๑ ทวิ) หรือแบบของศาลนั้น')
    if cc and cc[0] == "ipitc" and form == "witness_statement":
        errs.append("ศาลทรัพย์สินทางปัญญาฯ ใช้แบบของศาล ipitc_affidavit ไม่ใช่ (๒๑ ทวิ)")
    if str(form).startswith("consumer_") and (not cc or cc[0] != "consumer"):
        notes.append("แบบ ผบ. ใช้เฉพาะคดีผู้บริโภค — spec นี้ไม่มีข้อบ่งว่าเป็นคดีผู้บริโภค (case_type หรือเลขคดี ผบ) "
                     "ยืนยันกับผู้ใช้ก่อนส่งไฟล์ และใส่ \"case_type\": \"คดีผู้บริโภค\"")
    if str(form).startswith("labor_") and (not cc or cc[0] != "labor"):
        errs.append(f'{form} เป็นแบบ รง. ของศาลแรงงาน แต่ court = "{S.get("court", "")}" ไม่ใช่ศาลแรงงาน — ใส่ชื่อศาลแรงงานที่ยื่น '
                    '(เช่น "แรงงานกลาง" "แรงงานภาค ๓") ถ้ายังไม่รู้ให้ถามผู้ใช้')
    if cc and cc[0] == "labor":   # แบบของศาลแรงงานกลางเอง (lbc.coj.go.th ดึง 24 ธ.ค. 2569 · แผนที่ช่อง 25 ธ.ค. 2569)
        central = "แรงงานกลาง" in str(S.get("court", ""))
        subj = "".join(str(x) for x in (S.get("subject") if isinstance(S.get("subject"), list) else [S.get("subject", "")]))
        if form == "witness_statement" and central:
            errs.append('ศาลแรงงานกลางลงบันทึกถ้อยคำพยานบุคคลฉบับของศาลเอง ไม่ใช้ (๒๑ ทวิ) — ใช้ court_original.py กรอกลงไฟล์ต้นฉบับของศาล: lbc_witness_statement '
                        '(ส่งพร้อมคำแถลง lbc_submit_witness_statement)')
        elif form == "request" and "ส่งบันทึกถ้อยคำ" in subj:
            errs.append(f'เรื่อง "{subj}" ศาลแรงงานกลางมีแบบของศาลเอง ((๗) คำแถลงขอส่งบันทึกถ้อยคำพยานบุคคล) — ใช้ court_original.py แบบ lbc_submit_witness_statement')
        elif form == "request" and "รวมพิจารณา" in subj and central:
            # แบบของศาลพิมพ์เหตุไว้เหตุเดียว (โจทก์ทั้งหลายเป็นลูกจ้างของจำเลยรายเดียวกัน มูลกรณีเดียวกัน) เหตุอื่นตาม ป.วิ.พ. ม.๒๘ ยังขอรวมได้
            # จึงปิดแบบ (๗) ทั่วไปเฉพาะเมื่อผู้ใช้ไม่ได้ยืนยันว่าเหตุต่างจากที่ศาลพิมพ์ (แก้ 25 ธ.ค. 2569 หลัง eval รอบ 3: เดิมปิดทุกกรณี ผู้ใช้ไม่ได้ไฟล์)
            other = str(S.get("consolidation_reason_other", "")).strip()
            if other:
                notes.append("ศาลแรงงานกลางมีแบบคำร้องขอรวมพิจารณาของศาลเอง แต่พิมพ์เหตุไว้เหตุเดียว (โจทก์ทั้งหลายเป็นลูกจ้างของจำเลยรายเดียวกัน) "
                             f"ผู้ใช้ยืนยันว่าเหตุของคดีนี้ต่างออกไป ({other}) จึงใช้แบบ (๗) — ต้องบอกผู้ใช้ว่าไม่ได้ใช้แบบคำร้องขอรวมพิจารณาสำเร็จรูปของศาลและเพราะเหตุใด")
            else:
                errs.append(f'เรื่อง "{subj}" ศาลแรงงานกลางมีแบบของศาลเอง ((๗) คำร้องขอรวมพิจารณา) ซึ่งศาลพิมพ์เหตุไว้ว่าโจทก์ทั้งหลายเป็นลูกจ้างของจำเลยรายเดียวกัน '
                            'และมูลกรณีเดียวกัน — ถ้าเหตุของคดีตรงตามนั้น ใช้ court_original.py แบบ lbc_consolidation_request · ถ้าเหตุต่างออกไป '
                            '(เช่น จำเลยคนละราย พยานหลักฐานชุดเดียวกัน) แบบของศาลใช้ไม่ได้ ให้ใส่ "consolidation_reason_other": "<เหตุตามที่ผู้ใช้บอก>" '
                            'ใน spec แล้วใช้แบบ (๗) ทั่วไปนี้ได้ ห้ามใส่เองโดยผู้ใช้ไม่ได้บอกเหตุ')
    # แบบของศาลใดใช้กับศาลนั้นเท่านั้น — ไม่มีช่องให้ยืนยันใช้แบบทั่วไปแทน (ผู้ใช้กำหนด 15 ธ.ค. 2569)
    if S.get("general_form_confirmed"):
        errs.append('คีย์ "general_form_confirmed" ยกเลิกแล้ว (15 ธ.ค. 2569) — ศาลที่มีแบบของตัวเองต้องใช้แบบของศาลนั้น '
                    'ระบบยังไม่มีแบบใด ให้แจ้งผู้ใช้และส่งไฟล์ต้นฉบับของศาล ห้ามทำแบบทั่วไปแทน')
    if "⟨" in json.dumps(S, ensure_ascii=False):
        if "_template_note" in S:
            notes.append("ไฟล์นี้ทำจากแม่แบบที่ยังมีช่อง ⟨ ⟩ — เป็นตัวอย่างโครงเนื้อความ ยังไม่ใช่ฉบับยื่นศาล")
        else:
            errs.append("ยังมีช่อง ⟨ ⟩ ของแม่แบบที่ไม่ได้แทนด้วยข้อเท็จจริง — แทนให้ครบทุกจุดจากข้อมูลของผู้ใช้หรือเอกสาร "
                        "ข้อใดไม่มีข้อมูลให้ถามผู้ใช้ ห้ามเติมเอง")
    if cc and cc[0] == "ipitc" and form == "lawyer_appointment" and S.get("filing") == "paper":
        errs.append('ใบแต่งทนายความยื่นที่ศาลทรัพย์สินทางปัญญาฯ ใช้ (๙) ฉบับที่ศาลเผยแพร่ (พิมพ์ข้อความอำนาจจำหน่ายสิทธิไว้ในแบบ) '
                    '— ผู้ใช้กำหนด 16 ธ.ค. 2569 · ใช้ court_original.py แบบ ipitc_lawyer_appointment (กรอกลงไฟล์ต้นฉบับของศาล) '
                    'ห้ามทำด้วยแบบ (๙) ทั่วไป · ยื่นทาง E-Filing ("filing": "efiling") ยังใช้แบบ E-Filing ตามเดิม')
    if cc and cc[0] == "ipitc" and form == "request":
        subj = "".join(str(x) for x in (S.get("subject") if isinstance(S.get("subject"), list) else [S.get("subject", "")]))
        for key, fid, ttl in IPITC_OWN:
            if key in subj:
                errs.append(f'เรื่อง "{subj}" ศาลทรัพย์สินทางปัญญาฯ มีแบบของศาลเอง: {ttl} — ห้ามทำด้วยแบบ (๗) ทั่วไป · '
                            f'ใช้ court_original.py แบบ {fid} (กรอกลงไฟล์ต้นฉบับของศาล) หรือถ้าทะเบียนระบุว่ายังกรอกไม่ได้ ให้ส่งไฟล์ต้นฉบับของศาลให้ผู้ใช้')
                break
    if cc and cc[0] == "corruption":
        if form == "request":
            subj = "".join(str(x) for x in (S.get("subject") if isinstance(S.get("subject"), list) else [S.get("subject", "")]))
            for key, ttl in CORRUPT_OWN_SUBJECTS:
                if key in subj.replace("44/1", "๔๔/๑"):
                    errs.append(f'เรื่อง "{subj}" ศาลอาญาคดีทุจริตฯ มีแบบของศาลเอง: {ttl} — ห้ามทำด้วยแบบ (๗) ทั่วไป · '
                                'แบบที่ระบุรหัสให้กรอกลงไฟล์ต้นฉบับของศาลด้วย court_original.py นอกนั้นส่งไฟล์ต้นฉบับของศาล (ศาลภาคอื่นให้ตรวจเว็บศาลนั้นก่อน)')
                    break
        if not re.search(r"กลาง|ภาค\s*(๑|1)(?![๐-๙0-9])", str(S.get("court", ""))):
            notes.append("ศาลอาญาคดีทุจริตฯ ภาค ๒–๙: ไม่พบชุดแบบคำคู่ความของตัวเอง ใช้แบบทั่วไป — แต่ภาค ๒–๗ มีเอกสารของศาลเอง (ขอปล่อยชั่วคราว อุทธรณ์คำสั่ง "
                         "เปลี่ยน/ถอนคืนหลักประกัน เดินทางออกนอกราชอาณาจักร รายงานตัวกลับ คำร้องมาตรา ๔๔/๑ ขอเข้าร่วมเป็นโจทก์ ผัดส่งเอกสาร ขยายระยะเวลาอุทธรณ์) ดึงไฟล์แล้ว 18 ธ.ค. 2569 อยู่ในทะเบียน court_original.py --list "
                         "(กรอกได้หรือส่งต้นฉบับ) · ทุกภาคใช้แบบชุดเดียวกัน แบบที่ไม่พิมพ์ชื่อศาลใช้ข้ามภาคได้ (--list ขึ้นว่า ใช้ได้ทุก…) แบบที่พิมพ์ชื่อศาลไว้ใช้ได้เฉพาะศาลนั้น")
    if cc and cc[0] == "tax" and form == "request":
        subj = "".join(str(x) for x in (S.get("subject") if isinstance(S.get("subject"), list) else [S.get("subject", "")]))
        for key, ttl in TAX_OWN_SUBJECTS:
            if key in subj:
                errs.append(f'เรื่อง "{subj}" ศาลภาษีอากรมีแบบของศาลเอง: {ttl} — ห้ามทำด้วยแบบ (๗) ทั่วไป · '
                            'ให้กรอกลงไฟล์ต้นฉบับของศาลด้วย court_original.py ตามรหัสแบบข้างต้น (แผนที่ช่อง 23 ธ.ค. 2569)')
                break
    if cc and isinstance(cc[2], dict):
        own = cc[2]
        if form in own and own[form]:
            errs.append(f'คดีนี้ ({court_why(S, cc[0])}) ต้องใช้ {own[form]} — {FORMS[own[form]]} ไม่ใช่ {form} ({FORMS.get(form, form)}) · '
                        f'เปลี่ยน "form" เป็น "{own[form]}" (ดูคีย์ที่ต่างกันในคู่มือ)')
        elif form in own and cc[0] == "corruption":
            errs.append(f'ศาล/คดีนี้ ({court_why(S, cc[0])}) ใช้ {OWN_FORM_NAME[(cc[0], form)]} แทน {form} ({FORMS.get(form, form)}) — ไม่สร้างไฟล์จากแบบทั่วไป')
        elif form in own and (cc[0], form) in OWN_FORM_NAME:
            errs.append(f'ศาล/คดีนี้ ({court_why(S, cc[0])}) ใช้ {OWN_FORM_NAME[(cc[0], form)]} แทน {form} ({FORMS.get(form, form)}) '
                        '— ระบบยังไม่มีแม่แบบ ไม่สร้างไฟล์ · แจ้งผู้ใช้และส่งไฟล์ต้นฉบับของศาลให้กรอก ห้ามทำแบบทั่วไปแทน')
        elif form in own:
            errs.append(f'ศาล/คดีนี้ ({court_why(S, cc[0])}) ใช้{cc[1]} ซึ่งระบบยังไม่มีแบบสำหรับ {form} — ไม่สร้างไฟล์ · '
                        'แจ้งผู้ใช้ว่ายังไม่มีแบบของศาลนี้ บอกชื่อแบบที่ถูก และส่งไฟล์ต้นฉบับของศาลให้กรอก ห้ามทำแบบทั่วไปแทน')
        elif cc[0] == "labor" and "แรงงานกลาง" in str(S.get("court", "")) and form in LBC_FORMS:
            pass            # กรอกลงไฟล์ฉบับของศาลแรงงานกลางเอง (_routed_lbc) — บรรทัด แบบ: และ ต้นฉบับ: บอกที่มาอยู่แล้ว
        elif not str(form).startswith(("consumer_", "labor_")):
            notes.append(f"{court_why(S, cc[0])}: ใช้แบบทั่วไป {form} ได้ตามรายการแบบพิมพ์ที่ศาลเผยแพร่ "
                         "(แบบเฉพาะของคดีประเภทนี้มีเพียง" + cc[1].split(" (")[0] + " ตามทะเบียนในคู่มือ) — ถ้าศาลที่ยื่นกำหนดแบบของตนเอง ให้ถือแบบของศาลนั้น")
    elif cc and cc[0] == "admin":
        if not str(form).startswith("admin_"):
            alt, orig = ADMIN_OWN.get(form), ADMIN_ORIGINAL.get(form)
            reply = ' (ศาลปกครองใช้แบบ ค.๒ เป็นคำแก้อุทธรณ์ ตั้ง "kind": "คำแก้อุทธรณ์")' if form == "appeal_reply" else ""
            errs.append(f'ศาลปกครองใช้แบบของศาลปกครอง ไม่ใช้ {form} ({FORMS.get(form, form)}) — '
                        + (f'เปลี่ยน "form" เป็น "{alt}" ({FORMS[alt]}){reply} ดูคีย์ที่ต่างกันในคู่มือ' if alt else
                           f'ใช้ court_original.py แบบ {orig} กรอกลงไฟล์ต้นฉบับของศาล' if orig else
                           'เรื่องนี้ระบบยังไม่มีแม่แบบของศาลปกครอง ไม่สร้างไฟล์ · คำขอรับเงินและคำร้องขอรับค่าธรรมเนียมศาลคืนใช้ court_original.py '
                           '(admin_receive_deposit · admin_receive_payment · admin_fee_refund) คำร้องคำขอทั่วไปใช้ admin_request'))
        else:
            notes.append("ศาลปกครอง: แบบ ค. วาดจากถ้อยคำในไฟล์ที่ศาลลงเว็บ (ดึง 15 ธ.ค. 2569) ศาลระบุว่าแบบเป็นเพียงตัวอย่าง ไม่จำเป็นต้องทำตามแบบ "
                         "— เงื่อนไขการฟ้อง ระยะเวลา และรายการที่คำฟ้องหรือคำอุทธรณ์ต้องมี ต้องเปิดตัวบทตรวจก่อนส่ง")
    elif cc and cc[0] == "military":
        orig = MIL_ORIGINAL.get(form)
        errs.append(f'ศาลทหารใช้แบบ ธน. ของศาลทหาร ไม่ใช้ {form} ({FORMS.get(form, form)}) — '
                    + (f'ใช้ court_original.py กรอกลงไฟล์ของศาล: {orig}' if orig else
                       'ชุดแบบ ธน. ที่ศาลทหารให้มาโดยตรงมีเก้าแบบเท่านี้ (ผู้ใช้ยืนยัน 25 ธ.ค. 2569) ไม่มีแบบสำหรับเอกสารนี้ (ไม่มีคำฟ้อง คำให้การ คำขอ คำแถลง) ไม่สร้างไฟล์ '
                       'และห้ามใช้แบบทั่วไปแทน — แจ้งผู้ใช้ว่าเอกสารนี้ไม่มีแบบในชุดของศาลทหาร ให้สอบถามศาลที่ยื่นว่ารับเอกสารรูปแบบใด · '
                       'รายการแบบ: court_original.py --list รหัส mil_*'))
    elif cc and cc[0] == "ccourt":
        orig = CCOURT_ORIGINAL.get(form)
        errs.append(f'ศาลรัฐธรรมนูญใช้แบบ (๑)–(๑๒) ของศาลรัฐธรรมนูญ ไม่ใช้ {form} ({FORMS.get(form, form)}) — '
                    + (f'ใช้ court_original.py กรอกลงไฟล์ต้นฉบับของศาล: {orig}' if orig else
                       'เรื่องนี้ศาลรัฐธรรมนูญไม่มีแบบพิมพ์เฉพาะ ไม่สร้างไฟล์ · คำร้องหรือคำขอที่ไม่มีแบบเฉพาะใช้ ccourt_general_request (๓) · '
                       'รายการแบบ: court_original.py --list รหัส ccourt_*'))
    elif cc and cc[0] == "arbitration":
        orig = TAI_ORIGINAL.get(form)
        errs.append(f'สถาบันอนุญาโตตุลาการใช้แบบ อต. ของสถาบัน ไม่ใช้ {form} ({FORMS.get(form, form)}) — '
                    + (f'ใช้ court_original.py กรอกลงไฟล์ของสถาบัน: {orig}' if orig else
                       'แบบนี้ระบบยังไม่มีฉบับของสถาบัน ไม่สร้างไฟล์ · รายการแบบ: court_original.py --list รหัส tai_* (บางแบบยังส่งต้นฉบับให้กรอกเอง)'))
    elif cc and cc[0] == "bankruptcy":
        orig = CBC_ORIGINAL.get(form)
        errs.append(f'ศาลล้มละลายใช้แบบของศาลล้มละลาย ไม่ใช้ {form} ({FORMS.get(form, form)}) — '
                    + (f'ใช้ court_original.py กรอกลงไฟล์ต้นฉบับของศาล: {orig}' if orig else
                       'แบบนี้ระบบยังไม่มีฉบับของศาลล้มละลาย ไม่สร้างไฟล์ · แบบที่มีแล้ว (court_original.py --list รหัส cbc_*): คำฟ้อง คำร้องขอฟื้นฟูกิจการ (เจ้าหนี้ยื่น) '
                       'คำให้การ คำคัดค้านคดีสาขา คำร้อง คำแถลงขอส่งหมาย วางเงินค่าส่ง ขอคัดถ่ายเอกสาร หนังสือมอบอำนาจ · แบบอื่นแจ้งผู้ใช้และส่งไฟล์ต้นฉบับของศาลให้กรอก'))
    elif cc and cc[2]:
        errs.append(f'ศาล/คดีนี้ ({court_why(S, cc[0])}) ใช้{cc[1]} ซึ่งระบบยังไม่มีแบบของศาลนี้ — ไม่สร้างไฟล์ · '
                    f'ห้ามใช้ {form} ({FORMS.get(form, form)}) แทน · แจ้งผู้ใช้ว่ายังไม่มี บอกชื่อแบบที่ถูก และส่งไฟล์ต้นฉบับของศาลให้กรอก')
    # ศาลเยาวชนและครอบครัวกลาง: เว็บศาล (jvnc.coj.go.th ดึง 15 ธ.ค. 2569) ไม่มีแบบคำคู่ความของศาลเอง ใช้แบบทั่วไป
    #   จังหวัดเชียงใหม่ ขอนแก่น ตรวจแล้ว 16 ธ.ค. 2569 (ใช้แบบทั่วไป) จังหวัดอื่นยังไม่ได้ตรวจ
    if cc and cc[0] == "juvenile" and not errs and not re.search("กลาง|เชียงใหม่|ขอนแก่น", str(S.get("court", ""))):
        notes.append(f"{court_why(S, cc[0])}: ยืนยันจากเว็บศาลแล้วเฉพาะศาลเยาวชนและครอบครัวกลาง จังหวัดเชียงใหม่ และจังหวัดขอนแก่น (ไม่มีแบบคำคู่ความของตัวเอง ใช้แบบทั่วไป) "
                     "— ศาลเยาวชนและครอบครัวจังหวัดอื่นยังไม่ได้ตรวจ บอกผู้ใช้ข้อนี้ในคำตอบ")
    if form == "bail_request" and "อาญากรุงเทพใต้" in str(S.get("court", "")):   # แบบของศาลเอง (crimsb.coj.go.th ดึง 24 ธ.ค. 2569)
        errs.append('ศาลอาญากรุงเทพใต้ลงคำร้องขอปล่อยชั่วคราวฉบับของศาลเอง ((๗) คำร้องขอปล่อยชั่วคราว ชั้นสอบสวน/พิจารณา) ไม่ใช้ bail_request ((๕๗)) — '
                    'ใช้ court_original.py กรอกลงไฟล์ต้นฉบับของศาล: crimsb_bail_request')
    if not errs and not (form == "lawyer_appointment" and S.get("filing") == "efiling"):
        for pat, nm, url, forms in OWN_PUBLISHED:
            if form in forms and re.search(pat, str(S.get("court", ""))):
                errs.append(f'{nm}ลงแบบนี้ฉบับของศาลเอง ({FORMS.get(form, form)}) ไม่ตรงกับไฟล์แบบทั่วไป — ไม่สร้างไฟล์จากแบบทั่วไป (ตรวจเว็บศาล 31 ธ.ค. 2569) · '
                            f'ระบบยังไม่มีแผนที่ช่องของฉบับนี้ ให้แจ้งผู้ใช้ตรง ๆ และให้กรอกลงไฟล์ของศาลจาก {url} · ร่างเนื้อความให้ผู้ใช้คัดไปลงได้ (--docx)')
                break
    return errs, notes


def th(n):
    return str(n).translate(TH_DIG)


def th_word(n):
    return TH_WORD[n] if 0 <= n < len(TH_WORD) else th(n)


def esc(s):
    return html.escape("" if s is None else str(s), quote=True)


def yy(y):
    """ปี พ.ศ. ในช่องหลัง ๒๕ — รับ '๒๕๖๙' หรือ '๖๙'"""
    return re.sub(r"^(๒๕|25)(?=\S\S$)", "", str(y or ""))


# ---------------------------------------------------------------- การตัดบรรทัด
D = r"[๐-๙0-9]"
MONTHS = "มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม"
UNITS = ("บาท|สตางค์|ปี|เดือน|วัน|ตัน|คน|ฉบับ|หลัง|ชั่วโมง|นาที|ไร่|งาน|ตารางวา|ตารางเมตร|เมตร|กิโลกรัม|"
         "ครั้ง|แปลง|เล่ม|หน้า|รายการ|ชุด|คัน|เครื่อง|ห้อง|หุ้น|ราย|อันดับ|ปาก")
# คำประสมที่ห้ามตัดกลางคำ (ICU ตัดตามคำในพจนานุกรม จึงอาจแยกคำประสมกฎหมาย) — เพิ่มได้ใน assets/keep_words.txt
KEEP_WORDS = """
ค้ำประกัน ผู้ค้ำประกัน บอกกล่าว ทวงถาม ลูกหนี้ร่วม ค่าฤชาธรรมเนียม ค่าทนายความ ค่าเสียหาย ค่าสินไหมทดแทน
สินไหมทดแทน ดอกเบี้ย ผิดนัด ผิดสัญญา นิติบุคคล กรรมสิทธิ์ ครอบครองปรปักษ์ ภาระจำยอม เจ้าพนักงาน
พนักงานสอบสวน พนักงานอัยการ เจ้าพนักงานบังคับคดี ห้างหุ้นส่วนจำกัด ห้างหุ้นส่วนสามัญ บริษัทจำกัด
ประมวลกฎหมาย พระราชบัญญัติ หนังสือรับรอง หนังสือมอบอำนาจ ศาลชั้นต้น ศาลอุทธรณ์ ศาลฎีกา คำพิพากษา
ทุนทรัพย์ เบี้ยปรับ มัดจำ เช่าซื้อ ขายฝาก ซื้อขาย จำนอง จำนำ กู้ยืม ผู้จัดการมรดก พินัยกรรม
ทายาทโดยธรรม สินสมรส ค่าอุปการะเลี้ยงดู ค่าชดเชย สินจ้างแทนการบอกกล่าวล่วงหน้า เลิกจ้าง
ประทับตรา ลายมือชื่อ ผู้มีอำนาจกระทำการแทน ตามกฎหมาย หมิ่นประมาท ฉ้อโกง ยักยอก ขายทอดตลาด
ผู้ร้อง ผู้ถูกร้อง ผู้ร้องขอ ผู้ร้องสอด ผู้คัดค้าน ผู้ถูกกล่าวหา ผู้เสียหาย ผู้ต้องหา ผู้ฟ้องคดี ผู้ถูกฟ้องคดี ผู้มอบฉันทะ ผู้รับมอบฉันทะ ผู้มอบอำนาจ ผู้รับมอบอำนาจ ผู้ตรวจการแผ่นดิน ศาลรัฐธรรมนูญ
ผู้เรียงและพิมพ์ ผู้เขียนหรือพิมพ์ ผู้เขียนหรือผู้พิมพ์ ควรมิควรแล้วแต่จะโปรด ทนายความโจทก์ ทนายความจำเลย ใบเสร็จรับเงิน ใบแต่งทนายความ ใบมอบฉันทะ บัญชีระบุพยาน ลงวันที่ เอกสารท้าย ฟ้องแย้ง ประเด็นข้อพิพาท อายุความ ขาดอายุความ ฟ้องซ้อน ฟ้องซ้ำ ดำเนินกระบวนพิจารณา
""".split()
TH_NAME = "[ก-ฮะ-ฺเ-๎]"
TITLE = ("(?:นางสาว|นาง(?!ฟ้า|งาม|แบบ|เอก|รำ)|(?<!ท)(?<!เจ้า)นาย(?!จ้าง|หน้า|ทะเบียน|ประกัน|อำเภอ|ช่าง|ทุน|ทหาร|ตำรวจ|ตรวจ|ท่า|ด่าน|สถานี|เรือ|เหนือ|เงิน"
         "|ก(?:รัฐมนตรี|เทศมนตรี|องค์การ|สมาคม|สภา|สโมสร|[ ฯ]))(?:แพทย์)?|เด็กชาย|เด็กหญิง|แพทย์หญิง|ทันตแพทย์(?:หญิง)?|เภสัชกร(?:หญิง)?"
         "|สัตวแพทย์(?:หญิง)?|ว่าที่(?:ร้อย|พัน)(?:ตรี|โท|เอก)(?:หญิง)?|(?:พล|พัน|ร้อย)(?:ตำรวจ)?(?:เอก|โท|ตรี)|(?:จ่าสิบ|สิบ)(?:ตำรวจ)?(?:เอก|โท|ตรี)"
         "|ดาบตำรวจ|หม่อมหลวง|หม่อมราชวงศ์|ดร\\. ?)")
PROTECT = [
    re.compile(rf"(?:โจทก์|จำเลย|ผู้ร้อง|ผู้คัดค้าน|ผู้ร้องสอด|ผู้ถูกกล่าวหา)?ที่\s?{D}+(?:\s?(?:และ|ถึง)\s?(?:ที่\s?)?{D}+)?"),
    re.compile(rf"(?:ข้อ|มาตรา|หมายเลข|ครั้งที่|ฉบับที่|เลขที่|หมู่ที่|ลำดับที่|อนุมาตรา|วรรค|โฉนดที่ดินเลขที่|"
               rf"คดีหมายเลข(?:ดำ|แดง)ที่)\s?{D}[๐-๙0-9/.,()\-]*"),
    re.compile(rf"(?:(?:ลง)?วันที่\s?)?{D}{{1,2}}\s(?:{MONTHS})\s(?:พ\.ศ\.\s?)?{D}{{4}}"),
    re.compile(rf"{D}[๐-๙0-9,\.]*\s?(?:{UNITS})"),
    re.compile(r"\([^()\s]{1,12}\)"),
    # จำนวนเงินตัวอักษรในวงเล็บ เช่น (หนึ่งล้านสองแสนห้าหมื่นบาทถ้วน) — ยาวไม่เกินราวครึ่งบรรทัด
    re.compile(r"\([ก-ฮะ-ฺเ-๎]{2,44}(?:บาทถ้วน|บาท|สตางค์)\)"),
    re.compile(rf"[พค]\.ศ\.\s?{D}{{4}}"),
    # ชื่อบุคคลที่ขึ้นต้นด้วยคำนำหน้า: ไม่ตัดกลางชื่อ กลางนามสกุล (คำนำหน้า+ชื่อ เว้นวรรค นามสกุล)
    re.compile(rf"{TITLE}{TH_NAME}{{2,20}}(?: {TH_NAME}{{2,25}})?(?!{TH_NAME})"),
]
NAMES = []          # ชื่อคู่ความจาก spec (ห้ามตัดกลางชื่อ)


def _keep_words():
    extra = os.path.join(ASSETS, "keep_words.txt")
    if not os.path.exists(extra):          # ดึงสคริปต์มาไฟล์เดียว — ดึงบัญชีคำห้ามตัดจากคลัง (ดึงไม่ได้ให้ใช้ชุดในสคริปต์)
        extra = os.path.join(CACHE, "keep_words.txt")
        try:
            import urllib.request
            os.makedirs(CACHE, exist_ok=True)
            urllib.request.urlretrieve("https://raw.githubusercontent.com/Amataykul/court-form/main/assets/keep_words.txt", extra)
        except Exception:
            pass
    w = list(KEEP_WORDS)
    if os.path.exists(extra):
        for ln in open(extra, encoding="utf-8"):
            if not ln.lstrip().startswith("#"):
                w += ln.split()
    return sorted(set(w), key=len, reverse=True)


KEEP_RE = None


def protect_ranges(s):
    global KEEP_RE
    if KEEP_RE is None:
        KEEP_RE = re.compile("|".join(map(re.escape, _keep_words())))
    rng = []
    pats = PROTECT + [KEEP_RE]
    if NAMES:
        pats.append(re.compile("|".join(map(re.escape, sorted(NAMES, key=len, reverse=True)))))
    for pat in pats:
        rng += [(m.start(), m.end()) for m in pat.finditer(s) if m.end() - m.start() > 1]
    rng.sort()
    merged = []
    for a, b in rng:
        if merged and a < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    for a, b in reversed(merged):
        s = s[:a] + "\x01" + s[a:b] + "\x02" + s[b:]
    return s


def rich(s):
    """มาร์กอัปในเนื้อความ: **หนา**  __ขีดเส้นใต้__  ~~ขีดฆ่า~~  [[ห้ามตัดบรรทัดในวงเล็บคู่]]
    {{ข้อความอ้างเอกสารท้ายคำฟ้อง/คำให้การ}} = ตัวหนาและไม่กระจายช่องไฟระหว่างคำ (ตัวอักษรติดกัน ยืดได้เฉพาะที่เว้นวรรคจริง)
    คุ้มกันอัตโนมัติไม่ให้ตัดบรรทัดกลาง: ชื่อคู่ความ ที่ ๑ / ข้อ ๑ / มาตรา ๑ / วันที่เต็ม / จำนวน+หน่วย / คำประสมกฎหมาย"""
    s = esc(protect_ranges("" if s is None else str(s)))
    s = s.replace("\x01", '<span class="nb">').replace("\x02", "</span>")
    s = re.sub(r"\{\{(.+?)\}\}", r'<b class="tt">\1</b>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"__(.+?)__", r"<u>\1</u>", s)
    s = re.sub(r"~~(.+?)~~", r"<s>\1</s>", s)
    s = re.sub(r"\[\[(.+?)\]\]", r'<span class="nb">\1</span>', s)
    return s


def data_uri(path, mime):
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def choose(options, chosen):
    """ข้อความเลือก เช่น คำร้อง / คำแถลง / คำขอ — ขีดฆ่าตัวที่ไม่ใช้"""
    return " / ".join(esc(o) if o == chosen else f"<s>{esc(o)}</s>" for o in options)


# ---------------------------------------------------------------- ชิ้นส่วนแบบ
class Page:
    def __init__(self, kind="p"):
        self.kind, self.parts, self.flow = kind, [], None   # flow = (fid, top, bottom, opts)

    def add(self, h):
        self.parts.append(h)
        return self

    def html(self):
        return f'<section class="page {self.kind}">' + "".join(self.parts) + "</section>"


def row(top, segs, left=LM, right=RM, cls=""):
    """แถวหัวแบบ: segs = ('t', ป้าย) | ('h', html) | ('f', ค่า, กว้าง pt หรือ None=ยืด, ชื่อช่อง) | ('id', เลข) | ('sp', pt)"""
    out = []
    for sg in segs:
        k = sg[0]
        if k == "t":
            out.append(f'<span class="lb">{esc(sg[1])}</span>')
        elif k == "h":
            out.append(f'<span class="lb">{sg[1]}</span>')
        elif k == "sp":
            out.append(f'<span style="flex:0 0 {sg[1]}pt"></span>')
        elif k == "f":
            val, w = sg[1], sg[2]
            fname = sg[3] if len(sg) > 3 else ""
            style = f"flex:0 0 {w}pt" if w else "flex:1 1 0"
            c = "f c" if (w and w <= 40) else "f"
            out.append(f'<span class="{c}" style="{style}" data-name="{esc(fname)}"><span class="v">{esc(val)}</span></span>')
        elif k == "id":
            out.append(id_boxes(sg[1]))
    return f'<div class="row {cls}" style="top:{top}pt;left:{left}pt;width:{right-left}pt">' + "".join(out) + "</div>"


def id_boxes(num):
    d = re.sub(r"\D", "", str(num or "").translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")))
    d = (d + " " * 13)[:13]
    out, i = ['<span class="ids">'], 0
    for gi, g in enumerate([1, 4, 5, 2, 1]):
        for _ in range(g):
            out.append(f'<span class="box">{esc(th(d[i].strip()))}</span>')
            i += 1
        if gi < 4:
            out.append('<span class="dash">-</span>')
    out.append("</span>")
    return "".join(out)


def text_at(top, left, s, extra=""):
    return f'<div class="tx" style="top:{top}pt;left:{left}pt;{extra}">{s}</div>'


def circle(top, left):
    return f'<div class="circ" style="top:{top}pt;left:{left}pt"></div>'


def hline(top, left=LM, right=RM, style="solid"):
    return f'<div class="hl" style="top:{top}pt;left:{left}pt;width:{right-left}pt;border-top-style:{style}"></div>'


def sigline(top, left, right, label, name=None, prefix="ลงชื่อ"):
    h = (text_at(top - 17, left - 34, esc(prefix)) if prefix else "")
    h += f'<div class="sig" style="top:{top}pt;left:{left}pt;width:{right-left}pt"></div>' + text_at(top - 17, right + 3, esc(label))
    if name:
        h += f'<div class="tx" style="top:{top + 4}pt;left:{left}pt;width:{right-left}pt;text-align:center">({esc(name)})</div>'
    return h


def window(fid, top, start, cap, used, P, left=LM, right=RM, rule="solid", cols=None, mask=None):
    """mask(i) = เส้นบรรทัดที่ i ของหน้าต่างนี้ขีดหรือไม่ (ไม่ระบุ = ขีดทุกบรรทัด)"""
    rl = "".join(f'<div class="rl" style="top:{(i + 1) * P - 1}pt;border-top-style:{rule}"></div>' for i in range(cap)
                 if mask is None or mask(i)) if rule else ""
    if cols:
        x = 0
        for w in cols[:-1]:
            x += w
            rl += f'<div class="vl" style="left:{x}pt"></div>'
    return (f'<div class="win" style="top:{top}pt;left:{left}pt;width:{right-left}pt;height:{cap*P}pt">{rl}'
            f'<div class="clip" style="height:{used*P}pt"><div class="flowcopy" data-flow="{fid}" '
            f'style="top:{-start*P}pt"></div></div></div>')


# ---------------------------------------------------------------- คู่ความ
def P_(x):
    """คู่ความรับได้ทั้ง dict และสตริงชื่อ · ไม่มีชื่อ = ช่องว่างไว้เขียนเอง ไม่ใช่ข้อผิดพลาด"""
    d = {"name": x} if isinstance(x, str) else dict(x or {})
    d.setdefault("name", "")
    return d


def bkk(p):
    return "กรุงเทพ" in (p.get("province") or "")


JURISTIC_PREFIX = ("บริษัท", "ห้างหุ้นส่วน", "ธนาคาร", "มูลนิธิ", "สมาคม", "นิติบุคคล", "สหกรณ์", "กรม", "กระทรวง",
                   "สำนักงาน", "องค์การ", "การไฟฟ้า", "การประปา", "มหาวิทยาลัย", "เทศบาล", "องค์การบริหารส่วน")


def is_juristic(p):
    if "juristic" in p:
        return bool(p["juristic"])
    return (p.get("name") or "").startswith(JURISTIC_PREFIX)


def nos_text(nos):
    """[1, 3] → 'ที่ ๑ และที่ ๓' · [1, 2, 3] → 'ที่ ๑ ที่ ๒ และที่ ๓'"""
    t = [f"ที่ {th(n)}" for n in nos]
    return t[0] if len(t) == 1 else " ".join(t[:-1]) + " และ" + t[-1]


NO_DEFAULT = ("ไม่มีข้อมูลทนายหรือผู้เรียงค่าตั้งต้น (ผู้ใช้กำหนด 25 ต.ค. 2569) — "
              "ถามผู้ใช้ในงานนั้นแล้วใส่ข้อมูลลง spec")


def with_default(x):
    """คู่ความ/ผู้ยื่น/ผู้มอบ — ต้องระบุข้อมูลใน spec ทุกครั้ง ไม่มีค่าตั้งต้น"""
    if x == "default" or (isinstance(x, dict) and x.get("base") == "default"):
        raise SystemExit(NO_DEFAULT)
    return P_(x)


SIDE_MAX = 56       # จำนวนอักษรที่กินที่ (ไม่นับสระบนล่างและวรรณยุกต์) ที่ช่องคู่ความหัวแบบรับได้โดยประมาณ


def _vis(s):
    return len(re.sub(r"[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E]", "", s))


def side_name(lst):
    """ชื่อฝ่ายในช่องคู่ความหัวแบบ (ผู้ใช้กำหนด 15 ธ.ค. 2569): คนเดียว = ชื่อ · สองคน = พิมพ์ชื่อทั้งสองพร้อมลำดับ
    (ถ้าเนื้อที่ไม่พอจริง ๆ จึงใช้ กับพวก) · เกินสองคน = ชื่อคนแรก กับพวกรวม … คน"""
    n = lst[0]["name"]
    if len(lst) == 1:
        return n
    if len(lst) == 2:
        both = f'{n} ที่ ๑ {lst[1]["name"]} ที่ ๒'
        if _vis(both) <= SIDE_MAX:
            return both
    return f"{n} กับพวกรวม {th(len(lst))} คน"


def address_html(p):
    b = bkk(p)
    bits = []
    if p.get("house_no"):
        bits.append(("สำนักงานใหญ่ตั้งอยู่เลขที่" if is_juristic(p) else "อยู่บ้านเลขที่") + f" {p['house_no']}")
    if p.get("moo"): bits.append(f"หมู่ที่ {p['moo']}")
    if p.get("soi"): bits.append(f"ซอย{p['soi']}")
    if p.get("road"): bits.append(f"ถนน{p['road']}")
    if p.get("subdistrict"): bits.append(("แขวง" if b else "ตำบล") + p["subdistrict"])
    if p.get("district"): bits.append(("เขต" if b else "อำเภอ") + p["district"])
    if p.get("province"): bits.append(p["province"] if b else "จังหวัด" + p["province"])
    if p.get("postcode"): bits.append(p["postcode"])
    return " ".join(f'<span class="nb">{esc(x)}</span>' for x in bits)


def person_text(p, role=""):
    """รายละเอียดบุคคลเป็นข้อความต่อเนื่อง สำหรับร่าง Word — พิมพ์เฉพาะช่องที่มีค่า ไม่เติมเอง"""
    p = P_(p)
    jur = is_juristic(p)
    bits = [(p.get("name", "") + " " + p.get("role_text", "")).strip()]
    if role:
        bits.append(role)
    if p.get("id"):
        bits.append(("ทะเบียนนิติบุคคลเลขที่ " if jur else "เลขประจำตัวประชาชน ") + p["id"])
    for k, lb in (("race", "เชื้อชาติ"), ("nationality", "สัญชาติ"), ("occupation", "อาชีพ")):
        if p.get(k) and not jur:
            bits.append(f"{lb} {p[k]}")
    if p.get("birth_day") or p.get("birth_year"):
        bits.append(f'เกิดวันที่ {p.get("birth_day", "")} เดือน{p.get("birth_month", "")} พ.ศ. {p.get("birth_year", "")}')
    if p.get("age") and not jur:
        bits.append(f'อายุ {p["age"]} ปี')
    if p.get("extra"):
        bits.append(p["extra"])
    al = re.sub(r"<[^>]+>", "", address_html(p))
    if al:
        bits.append(al)
    for k, lb in (("phone", "โทรศัพท์"), ("fax", "โทรสาร"), ("email", "ไปรษณีย์อิเล็กทรอนิกส์")):
        if p.get(k):
            bits.append(f"{lb} {p[k]}")
    return " ".join(x for x in bits if x)


def party_list_docx(parties, role, nos=None):
    nos = nos or list(range(1, len(parties) + 1))
    return ([{"text": f"รายละเอียดชื่อและที่อยู่ของ{role}", "align": "center"}]
            + [{"text": f"{role}ที่ {th(i)} {person_text(x)}"} for i, x in zip(nos, parties)])


def party_list_rows(parties, role, nos=None):
    """รายละเอียดชื่อและที่อยู่ของคู่ความหลายคน สำหรับลงใบต่อ (๔๐ ก.) ของศาล — หนึ่งคนหนึ่งก้อน ไม่แยกข้ามหน้า"""
    given, nos = bool(nos), nos or list(range(1, len(parties) + 1))
    out = [{"text": f"รายละเอียดชื่อและที่อยู่ของ{role}", "align": "center"}]
    for i, p in zip(nos, parties):
        jur = is_juristic(p)
        g = lambda *ks: "   ".join(f"{lb} {p[k]}{sf}" for k, lb, sf in ks if p.get(k))
        d = re.sub(r"\D", "", str(p.get("id", "")))
        pid = f"{d[0]} {d[1:5]} {d[5:10]} {d[10:12]} {d[12:]}" if len(d) == 13 else p.get("id", "")
        ls = [("ทะเบียนนิติบุคคลเลขที่ " if jur else "เลขประจำตัวประชาชน ") + pid if pid else ""]
        if not jur:
            ls += [g(("race", "เชื้อชาติ", ""), ("nationality", "สัญชาติ", ""), ("occupation", "อาชีพ", ""), ("age", "อายุ", " ปี"))]
        ls += [str(p.get("extra") or ""), re.sub(r"<[^>]+>", "", address_html(p) or "").replace("&nbsp;", " "),
               g(("phone", "โทรศัพท์", ""), ("email", "ไปรษณีย์อิเล็กทรอนิกส์", ""))]
        head = role if len(parties) == 1 and not given else f"{role}ที่ {th(i)}"
        out.append({"keep": [{"text": f"{head}  {p.get('name', '')}", "align": "none"}] + [{"text": x, "indent": 28} for x in ls if x.strip()]})
    return out


def party_list_flow(parties, role, nos=None):
    """ใบต่อ รายละเอียดชื่อและที่อยู่ของ… (แต่ละคนเป็นก้อนเดียว ไม่แยกข้ามหน้า) · nos = เลขลำดับจริงของคู่ความ"""
    h = [f'<div class="ctr">รายละเอียดชื่อและที่อยู่ของ{esc(role)}</div>']
    nos_given = bool(nos)
    nos = nos or list(range(1, len(parties) + 1))
    for i, p in zip(nos, parties):
        jur = is_juristic(p)
        lab = esc(role) if (len(parties) == 1 and not nos_given) else f"{esc(role)}ที่ {th(i)}"
        b = [f'<div class="pl"><span class="pk">{lab}</span>{rich(p.get("name",""))}</div>']
        if p.get("id"):
            d = re.sub(r"\D", "", p["id"])
            grp = f"{d[0]} {d[1:5]} {d[5:10]} {d[10:12]} {d[12:]}" if len(d) == 13 else p["id"]
            b.append(f'<div class="pd">{"ทะเบียนนิติบุคคลเลขที่" if jur else "เลขประจำตัวประชาชน"} {esc(grp)}</div>')
        if not jur:
            rc = [f"เชื้อชาติ {p['race']}"] if p.get("race") else []
            rc += [f"สัญชาติ {p['nationality']}"] if p.get("nationality") else []
            if rc: b.append(f'<div class="pd">{esc("   ".join(rc))}</div>')
            oc = [f"อาชีพ {p['occupation']}"] if p.get("occupation") else []
            oc += [f"อายุ {p['age']} ปี"] if p.get("age") else []
            if oc: b.append(f'<div class="pd">{esc("   ".join(oc))}</div>')
        if p.get("extra"): b.append(f'<div class="pd">{rich(p["extra"])}</div>')
        al = address_html(p)
        if al: b.append(f'<div class="pd">{al}</div>')
        ct = [f"โทรศัพท์ {p['phone']}"] if p.get("phone") else []
        ct += [f"ไปรษณีย์อิเล็กทรอนิกส์ {p['email']}"] if p.get("email") else []
        if ct: b.append(f'<div class="pd">{esc("   ".join(ct))}</div>')
        h.append('<div class="keep">' + "".join(b) + "</div>")
    return "".join(h)


def body_flow(items):
    """เนื้อความ: สตริง = ย่อหน้า (ย่อหน้าแรก 2.54 ซม.)
    {"text":..., "align":"center|right|none"}   {"sign": "ผู้ร้อง", "name": "ชื่อ", "prefix": "ลงชื่อ"}   {"blank": 1}
    {"sign2": ["พยาน", "ทนายความจำเลย"]} = ลงชื่อสองช่องในบรรทัดเดียว"""
    out = []
    for p in items:
        if isinstance(p, str):
            p = {"text": p}
        if "keep" in p:
            out.append('<div class="keep">' + body_flow(p["keep"]) + "</div>")
        elif "sign" in p:
            nm = f'<div class="sgn">({esc(p["name"])})</div>' if p.get("name") else ""
            out.append(f'<div class="keep"><div class="blank"></div><div class="sg"><span>{esc(p.get("prefix","ลงชื่อ"))}</span>'
                       f'<span class="sgl"></span><span>{esc(p["sign"])}</span></div>{nm}</div>')
        elif "sign2" in p:
            # ลงชื่อสองช่องในบรรทัดเดียว เช่น ลงชื่อ … พยาน  ลงชื่อ … ทนายความจำเลย (ท้ายบันทึกถ้อยคำ) · เว้นสองบรรทัดก่อน
            def slot(lab):
                return ('<span style="display:flex;align-items:flex-end;gap:4pt;white-space:nowrap"><span>ลงชื่อ</span>'
                        '<span class="sgl" style="width:130pt;min-width:130pt;flex:0 0 130pt"></span>'
                        f'<span>{esc(lab)}</span></span>')
            a, b = (list(p["sign2"]) + ["", ""])[:2]
            out.append('<div class="keep">' + '<div class="blank"></div>' * int(p.get("blank", 2))
                       + '<div class="sg" style="justify-content:space-between;padding:0 6pt 0 0">'
                       + slot(a) + slot(b) + '</div></div>')
        elif "signs" in p:
            # ลงชื่อหลายช่องในบรรทัดเดียวโดยไม่มีคำว่า "ลงชื่อ" (ท้ายคำเบิกความพยาน: … พยาน … โจทก์ … จำเลย)
            labs = list(p["signs"])
            w = {1: 190, 2: 140, 3: 105}.get(len(labs), 80)
            out.append('<div class="sg" style="justify-content:space-between;padding:0 2pt 0 0">' + "".join(
                f'<span style="display:flex;align-items:flex-end;gap:3pt;white-space:nowrap">'
                f'<span class="sgl" style="width:{w}pt;min-width:{w}pt;flex:0 0 {w}pt"></span><span>{esc(l)}</span></span>'
                for l in labs) + '</div>')
        elif "blank" in p:
            out.append('<div class="blank"></div>' * int(p["blank"]))
        else:
            # ragged = ย่อหน้าปกติแต่ไม่กระจายช่องไฟ (บรรทัดผู้เรียงและพิมพ์)
            cls = {"center": "ctr", "right": "rgt", "none": "noind", "ragged": "par rag"}.get(p.get("align", ""), "par")
            out.append(f'<div class="{cls}">{rich(p["text"])}</div>')
    return "".join(out)


# ---------------------------------------------------------------- หัวแบบร่วม
def header(pg, S, no, title_html, red=True, title2=None, title3=None, mark=True, court_use=False, kind_text=None, labor=False):
    d = S.get("date", {})
    if court_use:
        pg.add(text_at(30, 455, "<u>สำหรับศาลใช้</u>"))
    pg.add((circle(45, 72) if mark else "") + text_at(38, 100 if mark else 72, esc(no))
           + text_at(60, 100 if mark else 72, title_html))
    # ข้อความใต้ชื่อแบบต้องไม่ยาวถึงตราครุฑ (ซ้าย 250 pt) — ยาวเกินสคริปต์ไม่ผ่าน (เดิมวิ่งเข้าใต้ครุฑและชนป้ายเลขคดี)
    tx0 = 100 if mark else 72
    mw = lambda h_: f'<span class="mw" data-maxw="{252 - tx0}" data-name="ข้อความใต้ชื่อแบบ (เช่น subject)">{h_}</span>'
    if title2:
        pg.add(text_at(82, tx0, mw(title2)))
    if title3:
        pg.add(text_at(104, tx0, mw(title3)))
    pg.add(f'<img class="garuda" src="{GARUDA}" style="top:32pt;left:250pt;width:60pt">')
    pg.add(row(86 if red else 96, [("t", "คดีหมายเลขดำที่"), ("f", S.get("black_no", ""), 70, "คดีหมายเลขดำ"),
                                   ("t", "/๒๕"), ("f", yy(S.get("black_year", "")), None, "ปีคดีดำ")], left=360))
    if red:
        pg.add(row(110, [("t", "คดีหมายเลขแดงที่"), ("f", S.get("red_no", ""), 70, "คดีหมายเลขแดง"),
                         ("t", "/๒๕"), ("f", yy(S.get("red_year", "")), None, "ปีคดีแดง")], left=353))
    pg.add(row(148, [("t", "ศาล"), ("f", S.get("court", ""), None, "ศาล")], left=303))
    if labor and not labor_region2(S):           # แบบ รง.: ใต้ชื่อศาลแรงงานมีบรรทัด (ศาลจังหวัด…) สำหรับศาลแรงงานที่นั่งพิจารณา ณ ศาลจังหวัด · ไม่มีบรรทัด ความ
        pg.add(row(173, [("t", "(ศาลจังหวัด"), ("f", S.get("court_province", ""), None, "ศาลจังหวัด"), ("t", ")")], left=303))
    pg.add(row(198 if labor else 173, [("t", "วันที่"), ("f", d.get("day", ""), 30, "วันที่"), ("t", "เดือน"),
                     ("f", d.get("month", ""), None, "เดือน"), ("t", "พุทธศักราช ๒๕"),
                     ("f", yy(d.get("year", "")), 26, "ปี")], left=268))
    if labor:
        pass
    elif kind_text:     # แบบ ผบ. พิมพ์ "ความแพ่ง" ไว้ในแบบ
        pg.add(text_at(201, 303, "ความ" + esc(kind_text)))
    else:
        pg.add(row(198, [("t", "ความ"), ("f", S.get("case_kind", ""), None, "ความ")], left=303))
    pl = [P_(x) for x in S.get("plaintiffs", [])] or [{"name": ""}]
    df = [P_(x) for x in S.get("defendants", [])] or [{"name": ""}]
    lab = S.get("side_labels", ["โจทก์", "จำเลย"])
    pg.add(text_at(288, LM, "ระหว่าง", "font-weight:bold;font-size:18pt"))
    pg.add('<svg class="brace" style="top:262pt;left:134pt" width="20pt" height="84pt" viewBox="0 0 20 92" '
           'preserveAspectRatio="none"><path d="M17 1 C8 1 9 6 9 14 L9 38 C9 44 6 46 2 46 C6 46 9 48 9 54 L9 78 '
           'C9 86 8 91 17 91" fill="none" stroke="#000" stroke-width="1"/></svg>')
    pg.add(row(268, [("f", side_name(pl), None, "ชื่อฝ่ายโจทก์ในวงเล็บ"), ("sp", 8), ("t", lab[0])], left=158))
    pg.add(row(318, [("f", side_name(df), None, "ชื่อฝ่ายจำเลยในวงเล็บ"), ("sp", 8), ("t", lab[1])], left=158))
    return 352


def person_rows(pg, t, p, pre, style="complaint", role=""):
    """แถวรายละเอียดบุคคลตามแบบ
    complaint: ID+role+เชื้อชาติ / สัญชาติ อาชีพ อายุ บ้านเลขที่ หมู่ / ถนน ซอย ตำบล อำเภอ / จังหวัด รหัส โทร / โทรสาร อีเมล
    request:   ID / เชื้อชาติ สัญชาติ อาชีพ เกิดวันที่ / อายุ บ้าน หมู่ ถนน / ซอย ตำบล อำเภอ / จังหวัด รหัส โทร / โทรสาร อีเมล
    answer:    ID+เชื้อชาติ / สัญชาติ อาชีพ เกิด อายุ / บ้าน หมู่ ถนน ซอย / ตำบล อำเภอ จังหวัด / รหัส โทร โทรสาร / อีเมล"""
    g = lambda k: p.get(k, "")
    f = lambda k, w, n: ("f", g(k), w, f"{pre}.{n}")
    R = lambda segs, **kw: pg.add(row(t, segs, **kw))
    if style == "complaint":
        R([("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", g("id")), ("sp", 6), ("t", role), ("t", " เชื้อชาติ"),
           f("race", None, "เชื้อชาติ")]); t += ROW
        R([("t", "สัญชาติ"), f("nationality", 48, "สัญชาติ"), ("t", "อาชีพ"), f("occupation", 62, "อาชีพ"),
           ("t", "อายุ"), f("age", 28, "อายุ"), ("t", "ปี อยู่บ้านเลขที่"), f("house_no", None, "บ้านเลขที่"),
           ("t", "หมู่ที่"), f("moo", 32, "หมู่ที่")]); t += ROW
        R([("t", "ถนน"), f("road", 76, "ถนน"), ("t", "ตรอก/ซอย"), f("soi", 76, "ซอย"), ("t", "ตำบล/แขวง"),
           f("subdistrict", 64, "ตำบล"), ("t", "อำเภอ/เขต"), f("district", None, "อำเภอ")]); t += ROW
        R([("t", "จังหวัด"), f("province", 110, "จังหวัด"), ("t", "รหัสไปรษณีย์"), f("postcode", 80, "รหัสไปรษณีย์"),
           ("t", "โทรศัพท์"), f("phone", None, "โทรศัพท์")]); t += ROW
        R([("t", "โทรสาร"), f("fax", 120, "โทรสาร"), ("t", "ไปรษณีย์อิเล็กทรอนิกส์"), f("email", None, "อีเมล")]); t += ROW
    elif style == "request":
        R([("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", g("id"))]); t += ROW
        R([("t", "เชื้อชาติ"), f("race", 45, "เชื้อชาติ"), ("t", "สัญชาติ"), f("nationality", 45, "สัญชาติ"),
           ("t", "อาชีพ"), f("occupation", None, "อาชีพ"), ("t", "เกิดวันที่"), f("birth_day", 26, "เกิดวันที่"),
           ("t", "เดือน"), f("birth_month", 62, "เกิดเดือน"), ("t", "พ.ศ."), f("birth_year", 40, "เกิดปี")]); t += ROW
        R([("t", "อายุ"), f("age", 28, "อายุ"), ("t", "ปี อยู่บ้านเลขที่"), f("house_no", 80, "บ้านเลขที่"),
           ("t", "หมู่ที่"), f("moo", 32, "หมู่ที่"), ("t", "ถนน"), f("road", None, "ถนน")]); t += ROW
        R([("t", "ตรอก/ซอย"), f("soi", 110, "ซอย"), ("t", "ตำบล/แขวง"), f("subdistrict", 100, "ตำบล"),
           ("t", "อำเภอ/เขต"), f("district", None, "อำเภอ")]); t += ROW
        R([("t", "จังหวัด"), f("province", 110, "จังหวัด"), ("t", "รหัสไปรษณีย์"), f("postcode", 80, "รหัสไปรษณีย์"),
           ("t", "โทรศัพท์"), f("phone", None, "โทรศัพท์")]); t += ROW
        R([("t", "โทรสาร"), f("fax", 120, "โทรสาร"), ("t", "ไปรษณีย์อิเล็กทรอนิกส์"), f("email", None, "อีเมล")]); t += ROW
    elif style == "answer":
        R([("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", g("id")), ("sp", 6), ("t", "เชื้อชาติ"),
           f("race", None, "เชื้อชาติ")]); t += ROW
        R([("t", "สัญชาติ"), f("nationality", 45, "สัญชาติ"), ("t", "อาชีพ"), f("occupation", None, "อาชีพ"),
           ("t", "เกิดวันที่"), f("birth_day", 26, "เกิดวันที่"), ("t", "เดือน"), f("birth_month", 62, "เกิดเดือน"),
           ("t", "พ.ศ."), f("birth_year", 36, "เกิดปี"), ("t", "อายุ"), f("age", 26, "อายุ"), ("t", "ปี")]); t += ROW
        R([("t", "อยู่บ้านเลขที่"), f("house_no", 80, "บ้านเลขที่"), ("t", "หมู่ที่"), f("moo", 32, "หมู่ที่"),
           ("t", "ถนน"), f("road", 100, "ถนน"), ("t", "ตรอก/ซอย"), f("soi", None, "ซอย")]); t += ROW
        R([("t", "ตำบล/แขวง"), f("subdistrict", 100, "ตำบล"), ("t", "อำเภอ/เขต"), f("district", 100, "อำเภอ"),
           ("t", "จังหวัด"), f("province", None, "จังหวัด")]); t += ROW
        R([("t", "รหัสไปรษณีย์"), f("postcode", 70, "รหัสไปรษณีย์"), ("t", "โทรศัพท์"), f("phone", 120, "โทรศัพท์"),
           ("t", "โทรสาร"), f("fax", None, "โทรสาร")]); t += ROW
        R([("t", "ไปรษณีย์อิเล็กทรอนิกส์"), f("email", None, "อีเมล")]); t += ROW
    elif style == "address":
        R([("t", "อยู่บ้านเลขที่"), f("house_no", 80, "บ้านเลขที่"), ("t", "หมู่ที่"), f("moo", 32, "หมู่ที่"),
           ("t", "ถนน"), f("road", 100, "ถนน"), ("t", "ตรอก/ซอย"), f("soi", None, "ซอย")]); t += ROW
        R([("t", "ตำบล/แขวง"), f("subdistrict", 100, "ตำบล"), ("t", "อำเภอ/เขต"), f("district", 100, "อำเภอ"),
           ("t", "จังหวัด"), f("province", None, "จังหวัด")]); t += ROW
        R([("t", "รหัสไปรษณีย์"), f("postcode", 70, "รหัสไปรษณีย์"), ("t", "โทรศัพท์"), f("phone", 120, "โทรศัพท์"),
           ("t", "โทรสาร"), f("fax", None, "โทรสาร")]); t += ROW
        R([("t", "ไปรษณีย์อิเล็กทรอนิกส์"), f("email", None, "อีเมล")]); t += ROW
    return t


def drafter_block(pg, t, doc, dr, ty, with_id=True, typist_label="ผู้เขียนหรือพิมพ์"):
    """ผู้เรียง / ผู้เขียนหรือพิมพ์ (หลังแบบคำฟ้อง (๕)(๖)) · แบบท้ายอุทธรณ์ ท้ายฎีกา (๓๓)–(๓๙) พิมพ์ "ผู้เขียนหรือผู้พิมพ์" """
    g = lambda d, k: d.get(k, "")
    pg.add(row(t, [("t", f"{doc}ฉบับนี้ข้าพเจ้า"), ("f", g(dr, "name"), None, "ผู้เรียง")], left=102)); t += ROW
    if with_id:
        pg.add(row(t, [("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", g(dr, "id"))])); t += ROW
    pg.add(row(t, [("t", "ทนายความใบอนุญาตที่"), ("f", g(dr, "license"), 80, "ใบอนุญาต"),
                   ("t", "อยู่บ้านเลขที่"), ("f", g(dr, "house_no"), 60, "ผู้เรียง.บ้านเลขที่"),
                   ("t", "หมู่ที่"), ("f", g(dr, "moo"), 30, "ผู้เรียง.หมู่"), ("t", "ถนน"),
                   ("f", g(dr, "road"), None, "ผู้เรียง.ถนน")])); t += ROW
    pg.add(row(t, [("t", "ตรอก/ซอย"), ("f", g(dr, "soi"), 170, "ผู้เรียง.ซอย"), ("t", "ตำบล/แขวง"),
                   ("f", g(dr, "subdistrict"), None, "ผู้เรียง.ตำบล")])); t += ROW
    pg.add(row(t, [("t", "อำเภอ/เขต"), ("f", g(dr, "district"), 95, "ผู้เรียง.อำเภอ"), ("t", "จังหวัด"),
                   ("f", g(dr, "province"), 115, "ผู้เรียง.จังหวัด"), ("t", "รหัสไปรษณีย์"),
                   ("f", g(dr, "postcode"), None, "ผู้เรียง.รหัส")])); t += ROW
    pg.add(row(t, [("t", "โทรศัพท์"), ("f", g(dr, "phone"), 190, "ผู้เรียง.โทรศัพท์"), ("t", "โทรสาร"),
                   ("f", g(dr, "fax"), None, "ผู้เรียง.โทรสาร")])); t += ROW
    pg.add(row(t, [("t", "ไปรษณีย์อิเล็กทรอนิกส์"), ("f", g(dr, "email"), 230, "ผู้เรียง.อีเมล"),
                   ("t", " เป็นผู้เรียง")])); t += ROW
    pg.add(sigline(t + 55, 330, 470, "ผู้เรียง", prefix=None)); t += 110
    pg.add(row(t, [("t", f"{doc}ฉบับนี้ข้าพเจ้า"), ("f", g(ty, "name"), None, "ผู้พิมพ์")], left=102)); t += ROW
    pg.add(row(t, [("t", "อยู่บ้านเลขที่"), ("f", g(ty, "house_no"), 70, "ผู้พิมพ์.บ้านเลขที่"), ("t", "หมู่ที่"),
                   ("f", g(ty, "moo"), 40, "ผู้พิมพ์.หมู่"), ("t", "ถนน"), ("f", g(ty, "road"), None, "ผู้พิมพ์.ถนน")])); t += ROW
    pg.add(row(t, [("t", "ตรอก/ซอย"), ("f", g(ty, "soi"), 170, "ผู้พิมพ์.ซอย"), ("t", "ตำบล/แขวง"),
                   ("f", g(ty, "subdistrict"), None, "ผู้พิมพ์.ตำบล")])); t += ROW
    pg.add(row(t, [("t", "อำเภอ/เขต"), ("f", g(ty, "district"), 95, "ผู้พิมพ์.อำเภอ"), ("t", "จังหวัด"),
                   ("f", g(ty, "province"), 115, "ผู้พิมพ์.จังหวัด"), ("t", "รหัสไปรษณีย์"),
                   ("f", g(ty, "postcode"), None, "ผู้พิมพ์.รหัส")])); t += ROW
    pg.add(row(t, [("t", "โทรศัพท์"), ("f", g(ty, "phone"), 190, "ผู้พิมพ์.โทรศัพท์"),
                   ("t", f" เป็น{typist_label}")])); t += ROW
    pg.add(sigline(t + 55, 330, 470, typist_label, prefix=None))
    return t + 80


def lawyer(S, key):
    """ผู้เรียง/ผู้พิมพ์/ทนาย จาก spec เท่านั้น (ผู้พิมพ์ไม่ระบุ = ผู้เรียง) · ไม่มีข้อมูล = เว้นช่องว่างให้เขียนเอง"""
    v = S.get(key)
    if v is None and key == "typist":
        v = S.get("drafter")
    if v == "default":
        raise SystemExit(NO_DEFAULT)
    return P_(v) if v else {}


def _dv(v, n=12):
    """ช่องว่างในร่าง Word เป็นจุดไข่ปลา"""
    return v if str(v or "").strip() else "." * n


def claim_head(S):
    return [f'ข้อหาหรือฐานความผิด {_dv(S.get("charge"), 40)}',
            f'จำนวนทุนทรัพย์ {_dv(S.get("claim_baht"), 20)} บาท {_dv(S.get("claim_satang"), 6)} สตางค์']


def drafter_docx(S, doc, typist_label="ผู้เขียนหรือพิมพ์", with_id=True):
    """บล็อกผู้เรียง / ผู้เขียนหรือพิมพ์ ในร่าง Word ให้ครบเท่าหลังแบบ (๕)(๖) และท้ายอุทธรณ์ ท้ายฎีกา"""
    dots = "." * 40
    dr, ty = lawyer(S, "drafter"), lawyer(S, "typist")

    def adr(d):
        al = re.sub(r"<[^>]+>", "", address_html(d))
        return al
    a = [f'{doc}ฉบับนี้ ข้าพเจ้า {dr.get("name") or dots}']
    if with_id and dr.get("id"):
        a.append(f'เลขประจำตัวประชาชน {dr["id"]}')
    if dr.get("license"):
        a.append(f'ทนายความใบอนุญาตที่ {dr["license"]}')
    a += [adr(dr)] + [f"{lb} {dr[k]}" for k, lb in (("phone", "โทรศัพท์"), ("fax", "โทรสาร"),
                                                    ("email", "ไปรษณีย์อิเล็กทรอนิกส์")) if dr.get(k)]
    b = [f'{doc}ฉบับนี้ ข้าพเจ้า {ty.get("name") or dots}', adr(ty)] + ([f'โทรศัพท์ {ty["phone"]}'] if ty.get("phone") else [])
    return [{"keep": [{"text": " ".join(x for x in a if x) + " เป็นผู้เรียง"}, {"sign": "ผู้เรียง", "name": dr.get("name") or None}]},
            {"keep": [{"text": " ".join(x for x in b if x) + f" เป็น{typist_label}"},
                      {"sign": typist_label, "name": ty.get("name") or None}]}]


def std_closing(S, doc_word, signer_label, signer_name):
    """ท้ายเนื้อความของคำร้อง/คำให้การ: ควรมิควร… ลงชื่อ… และผู้เรียงและพิมพ์"""
    if S.get("closing") is False:
        return []
    dr = lawyer(S, "drafter")
    out = [{"keep": [{"text": "ควรมิควรแล้วแต่จะโปรด", "align": "center"},
                     {"sign": signer_label, "name": signer_name}]}]
    role = S.get("drafter_role", dr.get("role", ""))
    nm = dr.get("name", "")
    who = (f"[[{nm}]] [[{role}]]" if nm else "​" + "." * 60) if (nm or role) else "​" + "." * 60
    out.append({"keep": [
        {"text": f"{doc_word}ฉบับนี้ ข้าพเจ้า {who} [[เป็นผู้เรียงและพิมพ์]]".replace("[[]] ", "").replace("  ", " "), "align": "ragged"},
        {"sign": "ผู้เรียงและพิมพ์", "name": nm or None}]})
    return out


# ---------------------------------------------------------------- แบบแต่ละชนิด
def form_complaint(S, flows, seq):
    pl = [P_(x) for x in S["plaintiffs"]]
    df = [P_(x) for x in S["defendants"]]
    pg = Page("first")
    t = header(pg, S, "(๔)", "คำฟ้อง", red=False)
    pg.add(row(t, [("t", "ข้อหาหรือฐานความผิด"), ("f", S.get("charge", ""), None, "ข้อหา")])); t += ROW
    pg.add(row(t, [("t", "จำนวนทุนทรัพย์"), ("f", S.get("claim_baht", ""), None, "ทุนทรัพย์"), ("t", "บาท"),
                   ("f", S.get("claim_satang", ""), 48, "สตางค์"), ("t", "สตางค์")])); t += ROW
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", pl[0]["name"] + (" โจทก์ที่ ๑" if len(pl) > 1 else ""), None, "ข้าพเจ้า")],
               left=168)); t += ROW
    t = person_rows(pg, t, pl[0], "โจทก์", "complaint", "โจทก์")
    pg.add(row(t, [("t", "ขอยื่นฟ้อง"), ("f", df[0]["name"] + (" จำเลยที่ ๑" if len(df) > 1 else ""), None, "ขอยื่นฟ้อง")]))
    t += ROW
    t = person_rows(pg, t, df[0], "จำเลย", "complaint", "จำเลย")
    pg.add(text_at(t + 3, LM, "มีข้อความตามที่จะกล่าวต่อไปนี้"))
    flows["body"] = body_flow(S["body"])
    pg.flow = ("body", t + 25, BOTTOM)
    seq += [pg, ("cont", "body", "p2")]
    for role, key in (("โจทก์", "plaintiffs"), ("จำเลย", "defendants")):
        lst = [P_(x) for x in S[key]]
        if len(lst) > 1 or any(p.get("extra") for p in lst):     # คนเดียวแต่มี extra (เช่น โดย… ผู้รับมอบอำนาจ) ต้องมีใบต่อ ไม่ทิ้งข้อมูล
            flows["list_" + key] = party_list_flow(lst, role)
            seq.append(("cont", "list_" + key, "list"))
    pr = S["prayer"]
    crim = pr.get("type") == "criminal"
    p5 = Page("prayer")
    p5.add(circle(74, 92) + text_at(68, 121, "(๖)" if crim else "(๕)")
           + text_at(90, 121, "คำขอท้ายคำฟ้องอาญา" if crim else "คำขอท้ายคำฟ้องแพ่ง"))
    if crim:
        intro = [f'<div class="par">การที่จำเลยได้กระทำตามข้อความที่กล่าวมาในคำฟ้องนั้น ข้าพเจ้าถือว่าเป็นความผิดต่อกฎหมาย '
                 f'และบทมาตราดังนี้ คือ <u>{rich(pr.get("sections", ""))}</u></div>',
                 f'<div class="par">ขอให้ศาลออกหมาย <u>{esc(pr.get("warrant", "เรียก"))}</u> จำเลยมาพิจารณาพิพากษาลงโทษ'
                 f'ตามกฎหมาย และขอให้ศาลสั่งและบังคับจำเลยตามคำขอต่อไปนี้</div>']
        crim_html = "".join(intro)      # (๖) ต้นฉบับขึ้นย่อหน้าใหม่ที่ "ขอให้ศาลออกหมาย…" — เก็บ HTML ไว้ก่อนถูกลอกแท็กสำหรับ Word
    else:
        intro = ['<div class="par">เพราะฉะนั้น ขอศาลออกหมายเรียกตัวจำเลยมาพิจารณาพิพากษา และบังคับจำเลยตามคำขอต่อไปนี้</div>']
    S["_docx_head"] = claim_head(S)
    S["_docx_lead"] = [f'ข้าพเจ้า {person_text(pl[0], "โจทก์ที่ ๑" if len(pl) > 1 else "โจทก์")}',
                       f'ขอยื่นฟ้อง {person_text(df[0], "จำเลยที่ ๑" if len(df) > 1 else "จำเลย")}',
                       "มีข้อความตามที่จะกล่าวต่อไปนี้"]
    lists = []
    for role, lst in (("โจทก์", pl), ("จำเลย", df)):
        if len(lst) > 1 or any(p.get("extra") for p in lst):
            lists += party_list_docx(lst, role)
    civ_html = "".join(intro)      # (๕) ต้นฉบับย่อหน้าที่ "เพราะฉะนั้น…" เช่นกัน
    intro = [re.sub(r"<[^>]+>", "", x) for x in intro]
    S["_docx_body"] = (list(S["body"]) + lists
                       + [{"text": "คำขอท้ายคำฟ้องอาญา" if crim else "คำขอท้ายคำฟ้องแพ่ง", "align": "center"}]
                       + [{"text": x} for x in intro] + [{"text": x} for x in pr["items"]]
                       + [{"text": f'ข้าพเจ้าได้ยื่นสำเนาคำฟ้อง โดยข้อความถูกต้องเป็นอย่างเดียวกันมาด้วย '
                                   f'{pr.get("copies") or th_word(len(df))} ฉบับ และรอฟังคำสั่งอยู่ ถ้าไม่รอให้ถือว่าทราบแล้ว'},
                          {"sign": pr.get("signer_label", "โจทก์"), "name": pr.get("signer_name")}]
                       + drafter_docx(S, "คำฟ้อง"))
    flows["prayer"] = (crim_html if crim else civ_html) + "".join(f'<div class="par">{rich(x)}</div>' for x in pr["items"])
    p5.flow = ("prayer", 128, 520, {"strict": "คำขอท้ายฟ้องยาวเกินช่องในแบบ — ย่อคำขอ หรือย้ายรายละเอียดไปไว้ในเนื้อคำฟ้อง"})
    p5.add(f'<div class="tx" style="top:536pt;left:{LM}pt;width:{RM-LM}pt;text-indent:72pt">'
           f'ข้าพเจ้าได้ยื่นสำเนาคำฟ้อง โดยข้อความถูกต้องเป็นอย่างเดียวกันมาด้วย</div>')
    copies = pr.get("copies") or th_word(len(df))
    p5.add(row(560, [("f", copies, 60, "จำนวนสำเนา"), ("t", " ฉบับ และรอฟังคำสั่งอยู่ ถ้าไม่รอให้ถือว่าทราบแล้ว")],
               right=LM + 330))
    # ต้นฉบับ (๕) ไม่มีคำว่า "ลงชื่อ" หน้าเส้น
    p5.add(sigline(650, 360, 505, pr.get("signer_label", "โจทก์"), pr.get("signer_name"), prefix=None))      # ต้นฉบับ (๕) และ (๖) ไม่มีคำว่า ลงชื่อ หน้าเส้น
    p5.add(text_at(745, 515, "(พลิก)"))
    seq.append(p5)
    bk = Page("back")
    drafter_block(bk, 75, "คำฟ้อง", lawyer(S, "drafter"), lawyer(S, "typist"))
    seq.append(bk)


def first_page_footer(pg, note_signer_html, extra=None, top=706, dashed=False, note="ข้าพเจ้ารอฟังคำสั่งอยู่ ถ้าไม่รอให้ถือว่าทราบแล้ว", note_pt=None):
    """note: ถ้อยคำตามแบบ — (๗)(๑๑) มี "ให้" · (๕๗) ฉบับปรับปรุงพิมพ์ "ถ้าไม่รอถือว่าทราบแล้ว" """
    pg.add(hline(top, style="dashed" if dashed else "solid"))
    pg.add(text_at(top + 6, LM, f'<u>หมายเหตุ</u>&nbsp;&nbsp;&nbsp;'
                   + (f'<span style="font-size:{note_pt}pt">{esc(note)}</span>' if note_pt else esc(note))))
    # เส้นลงชื่อกับป้ายอยู่ในกรอบที่จบตรงขอบขวาของแบบ (เดิมป้าย ผู้ร้อง / ผู้แถลง / ผู้ขอ เลยขอบขวาไป ๑๒ pt)
    pg.add(f'<div class="tx" style="top:{top + 35}pt;left:330pt;width:{RM - 330}pt;display:flex;align-items:flex-start">'
           f'<div style="flex:1;min-width:110pt;height:17pt;border-bottom:.6pt dotted #000"></div>'
           f'<span style="padding-left:3pt">{note_signer_html}</span></div>')
    if extra:
        pg.add(text_at(764, LM, extra, "font-size:14pt"))


def request_subject(S):
    """เรื่องใต้หัวแบบ (๗) เช่น ["ขอส่งบันทึกถ้อยคำแทน", "การซักถามพยาน"] · ช่องหัวแบบกว้างราว ๑๔๐ pt จึงรับได้ไม่เกิน ๒ บรรทัด"""
    sub = S.get("subject") or []
    if isinstance(sub, str):
        sub = [sub]
    sub = [str(x).strip() for x in sub if str(x).strip()]
    if len(sub) > 2:
        raise SystemExit("subject ของแบบ (๗) ใส่ได้ไม่เกิน ๒ บรรทัด")
    return sub


def form_request(S, flows, seq):
    kinds = ["คำร้อง", "คำแถลง", "คำขอ"]
    kind = S.get("kind", "คำร้อง")
    who = {"คำร้อง": "ผู้ร้อง", "คำแถลง": "ผู้แถลง", "คำขอ": "ผู้ขอ"}
    f = with_default(S["filer"])
    pg = Page("first")
    sub = request_subject(S)
    t = header(pg, S, "(๗)", choose(kinds, kind),
               title2=esc(sub[0]) if sub else None,
               title3=("&nbsp;" * 3 + esc(sub[1])) if len(sub) > 1 else None)
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", (f["name"] + " " + f.get("role_text", "")).strip(), None, "ข้าพเจ้า")],
               left=168)); t += ROW
    t = person_rows(pg, t, f, "ผู้ยื่น", "request")
    pg.add(text_at(t + 3, LM, f"ขอยื่น{choose(kinds, kind)} มีข้อความตามที่จะกล่าวต่อไปนี้"))
    first_page_footer(pg, choose([who[k] for k in kinds], who[kind]))
    body = list(S["body"]) + std_closing(S, kind, S.get("signer_label", who[kind]), S.get("signer_name", f["name"]))
    S["_docx_lead"] = [f"ข้าพเจ้า {person_text(f)} ขอยื่น{kind} มีข้อความตามที่จะกล่าวต่อไปนี้"]
    S["_docx_body"] = body
    flows["body"] = body_flow(body)
    pg.flow = ("body", t + 25, 700)
    seq += [pg, ("cont", "body", "p2")]


def answer_parties(S):
    """ผู้ให้การสำหรับกรอกลงไฟล์ (๑๑) ของศาล — แบบพิมพ์คำว่า จำเลย ต่อท้ายช่องข้าพเจ้าไว้แล้ว ลำดับจึงอยู่ในวงเล็บหลังชื่อ"""
    ans = [P_(x) for x in S.get("answering", S["defendants"])]
    nos = [int(str(n).translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))) for n in S.get("answering_nos", [])]
    if nos and len(nos) != len(ans):
        raise SystemExit("answering_nos ต้องมีจำนวนเท่ากับ answering")
    n_def = len(S.get("defendants", [])) or len(ans)
    nm = ans[0]["name"] if len(ans) == 1 else f"{ans[0]['name']} กับพวกรวม {th(len(ans))} คน"
    role = "จำเลย"
    if nos and n_def > 1:
        nm += f" ({nos_text(nos)})"
        if len(ans) == 1:
            role = "จำเลย" + nos_text(nos)
    dflt = ans[0]["name"] if len(ans) == 1 and not is_juristic(ans[0]) else None
    return ans, nos, nm, role, S.get("signer_label", role), dflt


def form_answer(S, flows, seq):
    ans = [P_(x) for x in S.get("answering", S["defendants"])]
    nos = [int(str(n).translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))) for n in S.get("answering_nos", [])]
    if nos and len(nos) != len(ans):
        raise SystemExit("answering_nos ต้องมีจำนวนเท่ากับ answering")
    n_def = len(S.get("defendants", [])) or len(ans)
    pg = Page("first")
    t = header(pg, S, "(๑๑)", "คำให้การจำเลย", court_use=True)
    role = "จำเลย"
    if len(ans) == 1:
        # จำเลยคนเดียวให้การในคดีที่มีจำเลยหลายคน: ลำดับไปอยู่ท้ายบรรทัด "จำเลยที่ ๑" ไม่ต่อท้ายชื่อ (ผู้ใช้กำหนด 29 พ.ย. 2569)
        nm = ans[0]["name"]
        if nos and n_def > 1:
            role = "จำเลย" + nos_text(nos)
    else:
        nm = f"{ans[0]['name']} กับพวกรวม {th(len(ans))} คน" + (f" ({nos_text(nos)})" if nos else "")
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", nm, None, "ข้าพเจ้า"), ("t", role)], left=168)); t += ROW
    t = person_rows(pg, t, ans[0], "จำเลย", "answer")
    pg.add(text_at(t + 3, LM, "ได้ทราบคำฟ้องตลอดแล้ว ขอให้การตามที่จะกล่าวต่อไปนี้"))
    first_page_footer(pg, "จำเลย", "(กรณีจำเลยหลายคนให้ระบุชื่อและรายละเอียดของจำเลยแต่ละคนแนบท้ายคำให้การจำเลย)")
    # ผู้ลงชื่อท้ายคำให้การต้องตรงกับบรรทัด "ข้าพเจ้า" หน้าแรก (ผู้ใช้กำหนด 29 พ.ย. 2569) ค่าเริ่มต้นจึงใช้คำเดียวกัน
    signer = S.get("signer_label", role)
    dflt = ans[0]["name"] if len(ans) == 1 and not is_juristic(ans[0]) else None
    body = list(S["body"]) + std_closing(S, "คำให้การ", signer, S.get("signer_name", dflt))
    S["_docx_lead"] = [f"ข้าพเจ้า {person_text(ans[0], role) if len(ans) == 1 else nm + ' ' + role} "
                       "ได้ทราบคำฟ้องตลอดแล้ว ขอให้การตามที่จะกล่าวต่อไปนี้"]
    S["_docx_body"] = body + (party_list_docx(ans, "จำเลย", nos or None) if len(ans) > 1 else [])
    flows["body"] = body_flow(body)
    pg.flow = ("body", t + 25, 700)
    seq += [pg, ("cont", "body", "p2")]
    if len(ans) > 1:
        flows["list_ans"] = party_list_flow(ans, "จำเลย", nos or None)
        seq.append(("cont", "list_ans", "list"))


APPEAL = {
    "appeal": dict(no="(๓๒)", title="อุทธรณ์", tail_no="(๓๓)", tail="ท้ายอุทธรณ์", doc="อุทธรณ์", signer="ผู้อุทธรณ์"),
    "dika": dict(no="(๓๖)", title="ฎีกา", tail_no="(๓๗)", tail="ท้ายฎีกา", doc="ฎีกา", signer="ผู้ฎีกา"),
    "appeal_reply": dict(no="(๓๔)", title="คำแก้อุทธรณ์", tail_no="(๓๕)", tail="ท้ายคำแก้อุทธรณ์", doc="คำแก้อุทธรณ์",
                         signer="ผู้แก้อุทธรณ์"),
    "dika_reply": dict(no="(๓๘)", title="คำแก้ฎีกา", tail_no="(๓๙)", tail="ท้ายคำแก้ฎีกา", doc="คำแก้ฎีกา",
                       signer="ผู้แก้ฎีกา"),
}


def form_appeal(S, flows, seq, kind):
    c = APPEAL[kind]
    pg = Page("first")
    t = header(pg, S, c["no"], c["title"])
    if kind in ("appeal", "dika"):
        pg.add(row(t, [("t", "ข้อหาหรือฐานความผิด"), ("f", S.get("charge", ""), None, "ข้อหา")])); t += ROW
        pg.add(row(t, [("t", "จำนวนทุนทรัพย์"), ("f", S.get("claim_baht", ""), None, "ทุนทรัพย์"), ("t", "บาท"),
                       ("f", S.get("claim_satang", ""), 48, "สตางค์"), ("t", "สตางค์")])); t += ROW
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", S.get("filer_line", ""), None, "ข้าพเจ้า")], left=168)); t += ROW
    pg.add(row(t, [("f", S.get("filer_line2", ""), None, "ข้าพเจ้า บรรทัด ๒")])); t += ROW
    jd, rd = S.get("judgment_date", {}), S.get("read_date", {})
    if kind == "appeal":
        pg.add(row(t, [("t", "ขอยื่นอุทธรณ์คัดค้าน"), ("f", S.get("against", ""), None, "คัดค้าน"), ("t", "ลงวันที่"),
                       ("f", jd.get("day", ""), 26, "ลงวันที่"), ("t", "เดือน"), ("f", jd.get("month", ""), 62, "ลงเดือน"),
                       ("t", "พ.ศ.๒๕"), ("f", yy(jd.get("year", "")), 24, "ลงปี")])); t += ROW
        pg.add(row(t, [("t", "ที่ได้อ่านเมื่อวันที่"), ("f", rd.get("day", ""), 26, "อ่านวันที่"), ("t", "เดือน"),
                       ("f", rd.get("month", ""), 70, "อ่านเดือน"), ("t", "พ.ศ. ๒๕"), ("f", yy(rd.get("year", "")), 24, "อ่านปี"),
                       ("t", "มีข้อความตามที่จะกล่าวต่อไปนี้")])); t += ROW
    elif kind == "dika":
        pg.add(row(t, [("t", "ขอยื่นฎีกาคัดค้าน"), ("f", S.get("against", ""), None, "คัดค้าน"), ("t", "ศาลอุทธรณ์ลงวันที่"),
                       ("f", jd.get("day", ""), 26, "ลงวันที่"), ("t", "เดือน"), ("f", jd.get("month", ""), 60, "ลงเดือน"),
                       ("t", "พ.ศ.๒๕"), ("f", yy(jd.get("year", "")), 24, "ลงปี")])); t += ROW
        pg.add(row(t, [("t", "ที่ได้อ่าน"), ("f", S.get("read_at", ""), None, "อ่านที่"), ("t", "เมื่อวันที่"),
                       ("f", rd.get("day", ""), 26, "อ่านวันที่"), ("t", "เดือน"), ("f", rd.get("month", ""), 62, "อ่านเดือน"),
                       ("t", "พ.ศ.๒๕"), ("f", yy(rd.get("year", "")), 24, "อ่านปี")])); t += ROW
        pg.add(text_at(t + 3, LM, "มีข้อความตามที่จะกล่าวต่อไปนี้")); t += ROW
    elif kind == "appeal_reply":
        pg.add(row(t, [("t", "ได้รับสำเนาอุทธรณ์ ของ"), ("f", S.get("of_whom", ""), None, "อุทธรณ์ของ"),
                       ("t", "แล้ว ขอทำคำแก้อุทธรณ์")])); t += ROW
        pg.add(text_at(t + 3, LM, "ยื่นต่อศาล มีข้อความตามที่จะกล่าวต่อไปนี้")); t += ROW
    else:
        pg.add(row(t, [("t", "ได้รับสำเนาฎีกา ของ"), ("f", S.get("of_whom", ""), None, "ฎีกาของ"),
                       ("t", "แล้ว ขอทำคำแก้ฎีกายื่นต่อศาล")])); t += ROW
        pg.add(text_at(t + 3, LM, "มีข้อความตามที่จะกล่าวต่อไปนี้")); t += ROW
    flows["body"] = body_flow(S["body"])
    pg.flow = ("body", t + 3, BOTTOM)
    seq += [pg, ("cont", "body", "p2")]
    dt = lambda d: f'{_dv(d.get("day"), 6)} เดือน{_dv(d.get("month"), 15)} พ.ศ. ๒๕{_dv(yy(d.get("year", "")), 4)}'
    if kind in ("appeal", "dika"):
        S["_docx_head"] = claim_head(S)
    who = f'ข้าพเจ้า {S.get("filer_line", "")} {S.get("filer_line2", "")}'.strip()
    lead = {"appeal": f'{who} ขอยื่นอุทธรณ์คัดค้าน{_dv(S.get("against"), 30)} ลงวันที่ {dt(jd)} ที่ได้อ่านเมื่อวันที่ {dt(rd)} '
                      'มีข้อความตามที่จะกล่าวต่อไปนี้',
            "dika": f'{who} ขอยื่นฎีกาคัดค้าน{_dv(S.get("against"), 30)} ศาลอุทธรณ์ลงวันที่ {dt(jd)} ที่ได้อ่าน {_dv(S.get("read_at"), 20)} '
                    f'เมื่อวันที่ {dt(rd)} มีข้อความตามที่จะกล่าวต่อไปนี้',
            "appeal_reply": f'{who} ได้รับสำเนาอุทธรณ์ ของ{_dv(S.get("of_whom"), 30)} แล้ว ขอทำคำแก้อุทธรณ์ยื่นต่อศาล '
                            'มีข้อความตามที่จะกล่าวต่อไปนี้',
            "dika_reply": f'{who} ได้รับสำเนาฎีกา ของ{_dv(S.get("of_whom"), 30)} แล้ว ขอทำคำแก้ฎีกายื่นต่อศาล '
                          'มีข้อความตามที่จะกล่าวต่อไปนี้'}[kind]
    S["_docx_lead"] = [lead]
    S["_docx_body"] = (list(S["body"]) + [{"text": c["tail"], "align": "center"},
                       {"text": f'ข้าพเจ้าได้ยื่นสำเนา{c["doc"]} โดยข้อความถูกต้องเป็นอย่างเดียวกันมาด้วย {_dv(S.get("copies"), 10)} ฉบับ '
                                'และรอฟังคำสั่งอยู่ ถ้าไม่รอให้ถือว่าทราบแล้ว'},
                       {"sign": S.get("signer_label", c["signer"]), "name": S.get("signer_name")}]
                       + drafter_docx(S, c["doc"], "ผู้เขียนหรือผู้พิมพ์", with_id=False))
    tl = Page("tail")
    tl.add(circle(52, 72) + text_at(45, 100, c["tail_no"]) + text_at(67, 100, c["tail"]))
    if kind == "appeal":
        # ต้นฉบับ (๓๓): ช่องจำนวนฉบับอยู่ท้ายบรรทัดแรก "…มาด้วย……ฉบับ" บรรทัดถัดไปขึ้น "และรอฟังคำสั่งอยู่…" · ไม่มีคำว่า "ลงชื่อ" หน้าเส้น
        tl.add(row(100, [("sp", 72), ("t", f'ข้าพเจ้าได้ยื่นสำเนา{c["doc"]} โดยข้อความถูกต้องเป็นอย่างเดียวกันมาด้วย'),
                         ("f", S.get("copies", ""), None, "จำนวนสำเนา"), ("t", "ฉบับ")]))
        tl.add(text_at(124, LM, "และรอฟังคำสั่งอยู่ ถ้าไม่รอให้ถือว่าทราบแล้ว"))
        tl.add(sigline(195, 330, 470, S.get("signer_label", c["signer"]), S.get("signer_name"), prefix=None))
    else:   # (๓๕)(๓๗)(๓๙) ไม่มีไฟล์ต้นฉบับให้เทียบ คงรูปเดิม
        tl.add(f'<div class="tx" style="top:100pt;left:{LM}pt;width:{RM-LM}pt;text-indent:72pt">'
               f'ข้าพเจ้าได้ยื่นสำเนา{c["doc"]} โดยข้อความถูกต้องเป็นอย่างเดียวกันมาด้วย</div>')
        tl.add(row(124, [("f", S.get("copies", ""), 60, "จำนวนสำเนา"), ("t", " ฉบับ และรอฟังคำสั่งอยู่ ถ้าไม่รอให้ถือว่าทราบแล้ว")],
                   right=LM + 340))
        tl.add(sigline(195, 330, 470, S.get("signer_label", c["signer"]), S.get("signer_name")))
    drafter_block(tl, 250, c["doc"], lawyer(S, "drafter"), lawyer(S, "typist"), with_id=False,
                  typist_label="ผู้เขียนหรือผู้พิมพ์")
    seq.append(tl)


# ---------------------------------------------------------------- แบบคดีผู้บริโภค (แบบ ผบ.)
# ที่มา: ไฟล์ที่ศาลจังหวัดลพบุรีเผยแพร่ (lbrc.coj.go.th หน้าแบบฟอร์มคดีผู้บริโภค ลง 21 ส.ค. 2566 · ดึง 15 ธ.ค. 2569)
# ห้ามใช้ไฟล์ในโฟลเดอร์ ฟอร์มศาลรวม\แบบฟอร์มคดีผู้บริโภค ของผู้ใช้เป็นต้นแบบ (ผู้ใช้แจ้ง 15 ธ.ค. 2569 ว่าไม่อัปเดต)
def consumer_drafter_block(pg, t, doc, dr, ty):
    """ผู้เรียง / ผู้เขียนหรือผู้พิมพ์ ตามท้ายอุทธรณ์ ท้ายฎีกา ของแบบ ผบ. — ไม่มีช่องรหัสไปรษณีย์ โทรสาร ไปรษณีย์อิเล็กทรอนิกส์"""
    for who, d, lic, lab in (("ผู้เรียง", dr, True, "ผู้เรียง"), ("ผู้พิมพ์", ty, True, "ผู้เขียนหรือผู้พิมพ์")):
        g = lambda k: d.get(k, "")
        pg.add(row(t, [("t", f"{doc}ฉบับนี้ข้าพเจ้า"), ("f", g("name"), None, who)], left=102)); t += ROW
        pg.add(row(t, [("t", "ทนายความใบอนุญาตที่"), ("f", g("license"), 80, who + ".ใบอนุญาต"), ("t", "อยู่บ้านเลขที่"),
                       ("f", g("house_no"), 60, who + ".บ้านเลขที่"), ("t", "หมู่ที่"), ("f", g("moo"), 30, who + ".หมู่"),
                       ("t", "ถนน"), ("f", g("road"), None, who + ".ถนน")])); t += ROW
        pg.add(row(t, [("t", "ตรอก/ซอย"), ("f", g("soi"), 120, who + ".ซอย"), ("t", "ตำบล/แขวง"), ("f", g("subdistrict"), 110, who + ".ตำบล"),
                       ("t", "อำเภอ/เขต"), ("f", g("district"), None, who + ".อำเภอ")])); t += ROW
        prov = " ".join(x for x in (g("province"), g("postcode")) if x)
        pg.add(row(t, [("t", "จังหวัด"), ("f", prov, 170, who + ".จังหวัด"), ("t", "โทรศัพท์"), ("f", g("phone"), None, who + ".โทรศัพท์")]))
        t += ROW
        pg.add(text_at(t + 3, LM, f"เป็น{lab}")); t += ROW
        pg.add(sigline(t + 45, 330, 470, lab, prefix=None)); t += 95
    return t


def consumer_person(pg, t, p, pre, full=True, contact2=True, pitch=ROW):
    """ช่องบุคคลตามแบบ ผบ.: เชื้อชาติ สัญชาติ อาชีพ อายุ / (เลขประจำตัว) บ้านเลขที่ / หมู่ ถนน ซอย / ใกล้เคียง ตำบล /
    อำเภอ จังหวัด / โทรศัพท์ โทรสาร จดหมายอิเล็กทรอนิกส์ / (สถานที่ติดต่อ / โทรศัพท์ โทรสาร จดหมายอิเล็กทรอนิกส์)
    full = ฝ่ายผู้ยื่น (มีเลขประจำตัวและสถานที่ติดต่อ) · contact2 = มีแถวโทรศัพท์ของสถานที่ติดต่อ (แบบ ผบ. ๑)"""
    g = lambda k: p.get(k, "")
    f = lambda k, w, n: ("f", g(k), w, f"{pre}.{n}")
    def R(segs):
        nonlocal t
        pg.add(row(t, segs)); t += pitch
    R([("t", "เชื้อชาติ"), f("race", 70, "เชื้อชาติ"), ("t", "สัญชาติ"), f("nationality", 70, "สัญชาติ"),
       ("t", "อาชีพ"), f("occupation", None, "อาชีพ"), ("t", "อายุ"), f("age", 30, "อายุ"), ("t", "ปี")])
    if full:
        R([("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", g("id")), ("sp", 6), ("t", "อยู่บ้านเลขที่"),
           f("house_no", None, "บ้านเลขที่")])
        R([("t", "หมู่ที่"), f("moo", 36, "หมู่ที่"), ("t", "ถนน"), f("road", 150, "ถนน"), ("t", "ตรอก/ซอย"), f("soi", None, "ซอย")])
    else:
        R([("t", "อยู่บ้านเลขที่"), f("house_no", 70, "บ้านเลขที่"), ("t", "หมู่ที่"), f("moo", 36, "หมู่ที่"),
           ("t", "ถนน"), f("road", 110, "ถนน"), ("t", "ตรอก/ซอย"), f("soi", None, "ซอย")])
    R([("t", "ใกล้เคียง"), f("near", 180, "ใกล้เคียง"), ("t", "ตำบล/แขวง"), f("subdistrict", None, "ตำบล")])
    # แบบ ผบ. ไม่มีช่องรหัสไปรษณีย์ — พิมพ์ต่อท้ายจังหวัด เพื่อไม่ให้ข้อมูลที่ใช้ส่งหมายหายไป
    prov = " ".join(x for x in (g("province"), g("postcode")) if x)
    R([("t", "อำเภอ/เขต"), f("district", 180, "อำเภอ"), ("t", "จังหวัด"), ("f", prov, None, f"{pre}.จังหวัด")])
    R([("t", "โทรศัพท์"), f("phone", 82, "โทรศัพท์"), ("t", "โทรสาร"), f("fax", 66, "โทรสาร"),
       ("t", "จดหมายอิเล็กทรอนิกส์"), f("email", None, "อีเมล")])
    if full:
        R([("t", "สถานที่ติดต่อ"), f("contact", None, "สถานที่ติดต่อ")])
        if contact2:
            R([("t", "โทรศัพท์"), f("contact_phone", 82, "ติดต่อ.โทรศัพท์"), ("t", "โทรสาร"), f("contact_fax", 66, "ติดต่อ.โทรสาร"),
               ("t", "จดหมายอิเล็กทรอนิกส์"), f("contact_email", None, "ติดต่อ.อีเมล")])
    return t


def consumer_person_text(p, role="", full=True):
    """ข้อความบุคคลในร่าง Word ของแบบ ผบ. (เพิ่ม ใกล้เคียง และสถานที่ติดต่อ จากที่ person_text ให้)"""
    a = [person_text(p, role)]
    if p.get("near"):
        a.append(f'ใกล้เคียง {p["near"]}')
    if full and p.get("contact"):
        a.append(f'สถานที่ติดต่อ {p["contact"]}')
        a += [f"{lb} {p[k]}" for k, lb in (("contact_phone", "โทรศัพท์"), ("contact_fax", "โทรสาร"),
                                            ("contact_email", "จดหมายอิเล็กทรอนิกส์")) if p.get(k)]
    return " ".join(a)


def consumer_claim_rows(pg, t, S, pitch=ROW):
    pg.add(row(t, [("t", "เรื่อง"), ("f", S.get("matter", S.get("charge", "")), None, "เรื่อง")])); t += pitch
    pg.add(row(t, [("t", "จำนวนทุนทรัพย์"), ("f", S.get("claim_baht", ""), None, "ทุนทรัพย์"), ("t", "บาท"),
                   ("f", S.get("claim_satang", ""), 48, "สตางค์"), ("t", "สตางค์")])); t += pitch
    return t


def consumer_claim_head(S):
    return [f'เรื่อง {_dv(S.get("matter", S.get("charge")), 40)}',
            f'จำนวนทุนทรัพย์ {_dv(S.get("claim_baht"), 20)} บาท {_dv(S.get("claim_satang"), 6)} สตางค์']


CONSUMER_PRAYER = (("pay", "๑. ให้จำเลยชำระเงิน"), ("act", "๒. ให้จำเลยกระทำหรืองดเว้นการกระทำ"),
                   ("deliver", "๓. ให้จำเลยส่งมอบสิ่งของ"), ("other", "๔. อื่นๆ"))


def form_consumer_complaint(S, flows, seq):
    pl = [P_(x) for x in S["plaintiffs"]]
    df = [P_(x) for x in S["defendants"]]
    PITCH = 24      # แบบ ผบ. ๑ มีช่องหน้าแรกมากกว่าแบบ (๔) สามแถว ช่องจึงเต็มหน้า เนื้อคำฟ้องเริ่มหน้าถัดไป (๔๐ ก.) ตามแบบ
    pg = Page("first")
    t = header(pg, S, "(แบบ ผบ. ๑)", "คำฟ้องคดีผู้บริโภค", mark=False, kind_text="แพ่ง")     # ไฟล์ของศาลมีทั้งคดีหมายเลขดำและแดง
    t = consumer_claim_rows(pg, t, S, PITCH)
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", pl[0]["name"] + (" ที่ ๑" if len(pl) > 1 else ""), None, "ข้าพเจ้า"), ("t", "โจทก์")],
               left=168)); t += PITCH
    t = consumer_person(pg, t, pl[0], "โจทก์", True, True, PITCH)
    pg.add(row(t, [("t", "ขอยื่นฟ้อง"), ("f", df[0]["name"] + (" ที่ ๑" if len(df) > 1 else ""), None, "ขอยื่นฟ้อง"), ("t", "จำเลย")]))
    t += PITCH
    t = consumer_person(pg, t, df[0], "จำเลย", False, False, PITCH)
    pg.add(text_at(t + 3, LM, "มีข้อความตามที่จะกล่าวต่อไปนี้"))
    flows["body"] = body_flow(S["body"])
    seq += [pg, ("cont", "body", "p2")]
    for role, key in (("โจทก์", "plaintiffs"), ("จำเลย", "defendants")):
        lst = [P_(x) for x in S[key]]
        if len(lst) > 1 or any(p.get("extra") for p in lst):     # คนเดียวแต่มี extra (เช่น โดย… ผู้รับมอบอำนาจ) ต้องมีใบต่อ ไม่ทิ้งข้อมูล
            flows["list_" + key] = party_list_flow(lst, role)
            seq.append(("cont", "list_" + key, "list"))
    pr = S["prayer"]
    intro = "ขอศาลโปรดออกหมายเรียกจำเลยมาพิจารณาพิพากษาและบังคับจำเลยตามคำขอต่อไปนี้"
    items = []
    for k, lb in CONSUMER_PRAYER:
        v = pr.get(k) or ""
        v = [v] if isinstance(v, str) else list(v)
        items.append((lb, [x for x in v if str(x).strip()]))
    copies = pr.get("copies") or th_word(len(df))
    tail = f"ข้าพเจ้ายื่นมาพร้อมสำเนา โดยข้อความถูกต้องเป็นอย่างเดียวกันมาด้วย {copies} ฉบับ และรอฟังคำสั่งอยู่ หากไม่รอถือว่าทราบแล้ว"
    dr = lawyer(S, "drafter")
    S["_docx_head"] = consumer_claim_head(S)
    S["_docx_lead"] = [f'ข้าพเจ้า {consumer_person_text(pl[0], "โจทก์ที่ ๑" if len(pl) > 1 else "โจทก์")}',
                       f'ขอยื่นฟ้อง {consumer_person_text(df[0], "จำเลยที่ ๑" if len(df) > 1 else "จำเลย", False)}',
                       "มีข้อความตามที่จะกล่าวต่อไปนี้"]
    lists = []
    for role, lst in (("โจทก์", pl), ("จำเลย", df)):
        if len(lst) > 1 or any(p.get("extra") for p in lst):
            lists += party_list_docx(lst, role)
    S["_docx_body"] = (list(S["body"]) + lists + [{"text": "คำขอท้ายฟ้องคดีผู้บริโภค", "align": "center"}, {"text": intro}]
                       + [{"text": (lb + " " + " ".join(v)).strip()} for lb, v in items]
                       + [{"text": tail}, {"sign": pr.get("signer_label", "โจทก์"), "name": pr.get("signer_name")},
                          {"sign": "เจ้าพนักงานคดี/ผู้บันทึก", "name": None},
                          {"keep": [{"text": f'ข้าพเจ้า {dr.get("name") or "." * 40} ทนายความ ใบอนุญาตที่ {_dv(dr.get("license"))} ผู้เรียง'},
                                    {"sign": "ผู้เรียง", "name": dr.get("name") or None}]}])
    p5 = Page("prayer")
    p5.add(text_at(68, LM, "คำขอท้ายฟ้องคดีผู้บริโภค", "font-weight:bold"))
    html = f'<div class="par">{intro}</div>'
    for lb, v in items:
        html += f'<div class="par">{esc(lb)} {rich(v[0]) if v else ""}</div>' + "".join(f'<div class="par">{rich(x)}</div>' for x in v[1:])
    flows["prayer"] = html
    p5.flow = ("prayer", 100, 520, {"strict": "คำขอท้ายฟ้องยาวเกินช่องในแบบ — ย่อคำขอ หรือย้ายรายละเอียดไปไว้ในเนื้อคำฟ้อง"})
    p5.add(f'<div class="tx" style="top:536pt;left:{LM}pt;width:{RM-LM}pt;text-indent:72pt">'
           'ข้าพเจ้ายื่นมาพร้อมสำเนา โดยข้อความถูกต้องเป็นอย่างเดียวกันมาด้วย</div>')
    p5.add(row(560, [("f", copies, 60, "จำนวนสำเนา"), ("t", " ฉบับ และรอฟังคำสั่งอยู่ หากไม่รอถือว่าทราบแล้ว")], right=LM + 330))
    p5.add(sigline(625, 330, 500, pr.get("signer_label", "โจทก์"), pr.get("signer_name"), prefix=None))
    p5.add(row(672, [("t", "ข้าพเจ้า"), ("f", "", None, "เจ้าพนักงานคดี"), ("t", "เจ้าพนักงานคดี/ผู้บันทึก")], left=168))
    p5.add(row(718, [("t", "ข้าพเจ้า"), ("f", dr.get("name", ""), None, "ผู้เรียง"), ("t", "ทนายความ ใบอนุญาตที่"),
                     ("f", dr.get("license", ""), 70, "ใบอนุญาต"), ("t", "ผู้เรียง")], left=120))
    seq.append(p5)


def form_consumer_answer(S, flows, seq):
    ans = [P_(x) for x in S.get("answering", S["defendants"])]
    nos = [int(str(n).translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))) for n in S.get("answering_nos", [])]
    if nos and len(nos) != len(ans):
        raise SystemExit("answering_nos ต้องมีจำนวนเท่ากับ answering")
    n_def = len(S.get("defendants", [])) or len(ans)
    pg = Page("first")
    t = header(pg, S, "(แบบ ผบ. ๓)", "คำให้การจำเลย", red=False, mark=False, kind_text="แพ่ง")
    role = "จำเลย"
    if len(ans) == 1:
        nm = ans[0]["name"]
        if nos and n_def > 1:
            role = "จำเลย" + nos_text(nos)
    else:
        nm = f"{ans[0]['name']} กับพวกรวม {th(len(ans))} คน" + (f" ({nos_text(nos)})" if nos else "")
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", nm, None, "ข้าพเจ้า"), ("t", role)], left=168)); t += ROW
    t = consumer_person(pg, t, ans[0], "จำเลย", True, False)
    pg.add(text_at(t + 3, LM, "ได้ทราบคำฟ้องตลอดแล้ว ขอให้การตามที่จะกล่าวต่อไปนี้"))
    first_page_footer(pg, "จำเลย")
    signer = S.get("signer_label", role)
    dflt = ans[0]["name"] if len(ans) == 1 and not is_juristic(ans[0]) else None
    body = list(S["body"]) + std_closing(S, "คำให้การ", signer, S.get("signer_name", dflt))
    S["_docx_lead"] = [f"ข้าพเจ้า {consumer_person_text(ans[0], role) if len(ans) == 1 else nm + ' ' + role} "
                       "ได้ทราบคำฟ้องตลอดแล้ว ขอให้การตามที่จะกล่าวต่อไปนี้"]
    S["_docx_body"] = body + (party_list_docx(ans, "จำเลย", nos or None) if len(ans) > 1 else [])
    flows["body"] = body_flow(body)
    pg.flow = ("body", t + 25, 700)
    seq += [pg, ("cont", "body", "p2")]
    if len(ans) > 1:
        flows["list_ans"] = party_list_flow(ans, "จำเลย", nos or None)
        seq.append(("cont", "list_ans", "list"))


CONSUMER_APPEAL = {
    "consumer_appeal": dict(base="appeal", no="(แบบ ผบ. ๗)"), "consumer_appeal_reply": dict(base="appeal_reply", no="(แบบ ผบ. ๘)"),
    "consumer_dika": dict(base="dika", no="(แบบ ผบ. ๙)"), "consumer_dika_reply": dict(base="dika_reply", no="(แบบ ผบ. ๑๐)"),
}


def form_consumer_appeal(S, flows, seq, form):
    kind = CONSUMER_APPEAL[form]["base"]
    c = APPEAL[kind]
    pg = Page("first")
    t = header(pg, S, CONSUMER_APPEAL[form]["no"], c["title"], mark=False, kind_text="แพ่ง")
    if kind in ("appeal", "dika"):
        t = consumer_claim_rows(pg, t, S)
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", S.get("filer_line", ""), None, "ข้าพเจ้า")], left=168)); t += ROW
    jd, rd = S.get("judgment_date", {}), S.get("read_date", {})
    reg = S.get("appeal_region", "")
    if kind == "appeal":
        pg.add(row(t, [("t", "ขอยื่นอุทธรณ์คัดค้าน"), ("f", S.get("against", ""), None, "คัดค้าน"), ("t", "วันที่"),
                       ("f", jd.get("day", ""), 26, "ลงวันที่"), ("t", "เดือน"), ("f", jd.get("month", ""), 66, "ลงเดือน"),
                       ("t", "พ.ศ. ๒๕"), ("f", yy(jd.get("year", "")), 24, "ลงปี")])); t += ROW
        pg.add(row(t, [("t", "ที่ได้อ่านเมื่อวันที่"), ("f", rd.get("day", ""), 26, "อ่านวันที่"), ("t", "เดือน"),
                       ("f", rd.get("month", ""), 70, "อ่านเดือน"), ("t", "พ.ศ. ๒๕"), ("f", yy(rd.get("year", "")), 24, "อ่านปี"),
                       ("t", "มีข้อความที่จะกล่าวต่อไปนี้")])); t += ROW
    elif kind == "dika":
        # แบบพิมพ์ข้อความนี้ต่อเนื่องกัน ช่องในแบบแคบกว่าข้อความจริง จึงแบ่งเป็นสามแถวตามลำดับถ้อยคำเดิม
        pg.add(row(t, [("t", "ขอยื่นฎีกาคัดค้าน"), ("f", S.get("against", ""), None, "คัดค้าน"), ("t", "ศาลอุทธรณ์/ศาลอุทธรณ์ภาค"),
                       ("f", reg, 40, "ภาค")])); t += ROW
        pg.add(row(t, [("t", "ลงวันที่"), ("f", jd.get("day", ""), 26, "ลงวันที่"), ("t", "เดือน"),
                       ("f", jd.get("month", ""), 70, "ลงเดือน"), ("t", "พ.ศ. ๒๕"), ("f", yy(jd.get("year", "")), 24, "ลงปี"),
                       ("t", "ที่ได้อ่าน"), ("f", S.get("read_at", ""), None, "อ่านที่")])); t += ROW
        pg.add(row(t, [("t", "เมื่อวันที่"), ("f", rd.get("day", ""), 26, "อ่านวันที่"), ("t", "เดือน"),
                       ("f", rd.get("month", ""), 70, "อ่านเดือน"), ("t", "พ.ศ. ๒๕"), ("f", yy(rd.get("year", "")), 24, "อ่านปี"),
                       ("t", "มีข้อความที่จะกล่าวต่อไปนี้")])); t += ROW
    elif kind == "appeal_reply":
        pg.add(row(t, [("t", "ได้รับสำเนาอุทธรณ์ ของ"), ("f", S.get("of_whom", ""), None, "อุทธรณ์ของ"),
                       ("t", "แล้ว ขอทำคำแก้อุทธรณ์")])); t += ROW
        pg.add(text_at(t + 3, LM, "ยื่นต่อศาลมีข้อความที่จะกล่าวต่อไปนี้")); t += ROW
    else:
        pg.add(row(t, [("t", "ได้รับสำเนาฎีกา ของ"), ("f", S.get("of_whom", ""), None, "ฎีกาของ"),
                       ("t", "แล้ว ขอทำคำแก้ฎีกา")])); t += ROW
        pg.add(row(t, [("t", "ยื่นต่อศาลอุทธรณ์/ศาลอุทธรณ์ภาค"), ("f", reg, 40, "ภาค"),
                       ("t", "มีข้อความตามที่จะกล่าวต่อไปนี้")], right=LM + 400)); t += ROW
    flows["body"] = body_flow(S["body"])
    pg.flow = ("body", t + 3, BOTTOM)
    seq += [pg, ("cont", "body", "p2")]
    dt = lambda d: f'{_dv(d.get("day"), 6)} เดือน{_dv(d.get("month"), 15)} พ.ศ. ๒๕{_dv(yy(d.get("year", "")), 4)}'
    if kind in ("appeal", "dika"):
        S["_docx_head"] = consumer_claim_head(S)
    who = f'ข้าพเจ้า {S.get("filer_line", "")}'.strip()
    crt = f'ศาลอุทธรณ์/ศาลอุทธรณ์ภาค {_dv(reg, 4)}'
    lead = {"appeal": f'{who} ขอยื่นอุทธรณ์คัดค้าน{_dv(S.get("against"), 30)} วันที่ {dt(jd)} ที่ได้อ่านเมื่อวันที่ {dt(rd)} '
                      'มีข้อความที่จะกล่าวต่อไปนี้',
            "dika": f'{who} ขอยื่นฎีกาคัดค้าน{_dv(S.get("against"), 30)} {crt} ลงวันที่ {dt(jd)} ที่ได้อ่าน {_dv(S.get("read_at"), 20)} '
                    f'เมื่อวันที่ {dt(rd)} มีข้อความที่จะกล่าวต่อไปนี้',
            "appeal_reply": f'{who} ได้รับสำเนาอุทธรณ์ ของ{_dv(S.get("of_whom"), 30)} แล้ว ขอทำคำแก้อุทธรณ์ยื่นต่อศาล'
                            'มีข้อความที่จะกล่าวต่อไปนี้',
            "dika_reply": f'{who} ได้รับสำเนาฎีกา ของ{_dv(S.get("of_whom"), 30)} แล้ว ขอทำคำแก้ฎีกายื่นต่อ{crt} '
                          'มีข้อความตามที่จะกล่าวต่อไปนี้'}[kind]
    S["_docx_lead"] = [lead]
    S["_docx_body"] = (list(S["body"]) + [{"text": c["tail"], "align": "center"},
                       {"text": f'ข้าพเจ้าได้ยื่นสำเนา{c["doc"]} โดยข้อความถูกต้องเป็นอย่างเดียวกันมาด้วย {_dv(S.get("copies"), 10)} ฉบับ '
                                'และรอฟังคำสั่งอยู่ ถ้าไม่รอให้ถือว่าทราบแล้ว'},
                       {"sign": S.get("signer_label", c["signer"]), "name": S.get("signer_name")}]
                       + drafter_docx(S, c["doc"], "ผู้เขียนหรือผู้พิมพ์", with_id=False))
    tl = Page("tail")
    tl.add(text_at(60, LM, c["tail"], "font-weight:bold"))
    tl.add(f'<div class="tx" style="top:100pt;left:{LM}pt;width:{RM-LM}pt;text-indent:72pt">'
           f'ข้าพเจ้าได้ยื่นสำเนา{c["doc"]} โดยข้อความถูกต้องเป็นอย่างเดียวกันมาด้วย</div>')
    tl.add(row(124, [("f", S.get("copies", ""), 60, "จำนวนสำเนา"), ("t", " ฉบับ และรอฟังคำสั่งอยู่ ถ้าไม่รอให้ถือว่าทราบแล้ว")],
               right=LM + 340))
    tl.add(sigline(195, 330, 470, S.get("signer_label", c["signer"]), S.get("signer_name")))
    consumer_drafter_block(tl, 250, c["doc"], lawyer(S, "drafter"), lawyer(S, "typist"))
    seq.append(tl)


# ---------------------------------------------------------------- แบบศาลแรงงาน (รง.)
# ถ้อยคำและลำดับช่องตามไฟล์ที่ศาลแรงงานกลางเผยแพร่ (lbc.coj.go.th หมวดแบบพิมพ์ศาล-WORD · ดึง 15 ธ.ค. 2569)
# รง.๑ "คำฟ้องคดีแรงงาน (word ไม่มีเส้นประ).docx" · รง.๒ lbc_1489462400.doc (ลง 14 มี.ค. 2560)
# ฉบับของศาลแรงงานภาค ๓ มีรายการเดียวกัน แต่ศาลนั้นเติมช่องของตนเอง (ความแพ่ง เกิดวันที่ ไปรษณีย์อิเล็กทรอนิกส์) — ไม่ได้ใช้
LABOR_LAWS = (("contract", "สัญญาจ้างแรงงาน"), ("lpa", "กฎหมายว่าด้วยการคุ้มครองแรงงาน"),
              ("agreement", "ข้อตกลงเกี่ยวกับสภาพการจ้าง"), ("ssa", "กฎหมายว่าด้วยการประกันสังคม"),
              ("lra", "กฎหมายว่าด้วยแรงงานสัมพันธ์"), ("wca", "กฎหมายว่าด้วยเงินทดแทน"),
              ("selra", "กฎหมายว่าด้วยแรงงานรัฐวิสาหกิจสัมพันธ์"), ("homework", "กฎหมายว่าด้วยการคุ้มครองผู้รับงานไปทำที่บ้าน"),
              ("employment", "กฎหมายว่าด้วยการจัดหางานและคุ้มครองคนหางาน"))
LABOR_PAY = (("wage", "ค่าจ้าง"), ("overtime", "ค่าล่วงเวลา"), ("holiday_work", "ค่าทำงานในวันหยุด"),
             ("annual_leave", "ค่าจ้างสำหรับวันหยุดพักผ่อนประจำปี"), ("holiday_overtime", "ค่าล่วงเวลาในวันหยุด"),
             ("severance", "ค่าชดเชย"))
LABOR_BY = (("lra", "ให้จำเลยปฏิบัติตามกฎหมายว่าด้วยแรงงานสัมพันธ์ หรือ กฎหมายว่าด้วยแรงงานรัฐวิสาหกิจสัมพันธ์"),
            ("ssa", "ให้จำเลยปฏิบัติตามกฎหมายประกันสังคม"), ("wca", "ให้จำเลยปฏิบัติตามกฎหมายว่าด้วยเงินทดแทน"),
            ("employment", "ให้จำเลยปฏิบัติตามกฎหมายว่าด้วยการจัดหางานและคุ้มครองคนหางาน"),
            ("homework", "ให้จำเลยปฏิบัติตามกฎหมายว่าด้วยการคุ้มครองผู้รับงานไปทำที่บ้าน"))


# ศาลแรงงานภาค ๒: รง.๑ ฉบับของศาลเอง (lbchnc.coj.go.th · รง.1 คำฟ้อง Version 1.4 ทั่วไป · ดึง 16 ธ.ค. 2569)
#   ต่างจากฉบับศาลแรงงานกลาง: ช่อง เรื่อง/จำนวนทุนทรัพย์ · หมายเหตุวันนัดไกล่เกลี่ย · รายการเงิน ๑๐ รายการพร้อมประโยคดอกเบี้ยที่ศาลพิมพ์ไว้ ·
#   ถ้อยคำข้อเพิกถอนคำสั่ง · คำสั่งศาลที่พิมพ์ไว้ท้ายแบบ (ผู้ใช้กำหนด 16 ธ.ค. 2569 ให้ทำแม่แบบของภาค ๒)
LABOR_R2_URL = "https://lbchnc.coj.go.th"
LABOR_R2_PAY15 = (("wage", "ค่าจ้าง"), ("overtime", "ค่าล่วงเวลา"), ("holiday_work", "ค่าทำงานในวันหยุด"),
                  ("holiday_overtime", "ค่าล่วงเวลาในวันหยุด"), ("annual_leave", "ค่าจ้างสำหรับวันหยุดพักผ่อนประจำปี"),
                  ("severance", "ค่าชดเชย"), ("deposit", "เงินประกัน"), ("notice_pay", "สินจ้างแทนการบอกกล่าวล่วงหน้า"))
LABOR_R2_PAY5 = (("unfair_dismissal", "ค่าเสียหายจากการเลิกจ้างไม่เป็นธรรม"), ("provident", "เงินสมทบกองทุนสำรองเลี้ยงชีพ"))
LABOR_R2_INT15 = "พร้อมด้วยดอกเบี้ยอัตราร้อยละ ๑๕ ต่อปี นับแต่วันผิดนัดเป็นต้นไปจนกว่าจะชำระเสร็จ"
LABOR_R2_INT5 = "พร้อมด้วยดอกเบี้ยอัตราร้อยละ ๕ ต่อปี นับแต่วันผิดนัดเป็นต้นไปจนกว่าจะชำระเสร็จ"
# รง.๒ ฉบับศาลแรงงานภาค ๒ (แบบฟอร์มที่ 2 คำร้อง รง.2.doc ดึง 16 ธ.ค. 2569): หมายเหตุวันนัดไกล่เกลี่ยหน้าแรก · ผู้ลงชื่อท้ายคำขอ ผู้ร้อง/ผู้แทนผู้ร้อง ·
# คำสั่งศาลพิมพ์ไว้ (ถ้อยคำตามแบบของศาล เปลี่ยนเลข 5 เป็นเลขไทยตามกติกาเลขไทย)
LABOR_R2_PET_NOTE = "ข้าพเจ้าทราบคำสั่งศาลและวันนัดไกล่เกลี่ย วันที่ ................ เวลา ๙.๐๐ น. หรือนัดพิจารณาที่ศาลแรงงานภาค ๒"
LABOR_R2_PET_ORDER = ("รับคำร้อง หมายเรียกส่งสำเนาคำร้องให้กรรมการลูกจ้างทราบ ทางไปรษณีย์ลงทะเบียนตอบรับ หากส่งไม่ได้ให้ส่งทางเจ้าพนักงานศาล "
                      "ไม่มีผู้รับโดยชอบให้ปิด การปิดหมายให้มีผลทันที เว้นแต่กรณีกรรมการลูกจ้าง ย้ายไม่ทราบที่อยู่ ให้ผู้ร้องแถลงภายใน ๕ วัน "
                      "นับแต่วันที่ส่งไม่ได้ มิฉะนั้นถือว่าทิ้งคำร้อง ใบแต่งทนายความ ใบมอบฉันทะ(ถ้ามี) ให้รวมไว้",
                      "บัญชีพยานรับรวม ............ อันดับ",
                      "นัดพิจารณาหรือนัดไกล่เกลี่ย วันที่ ........................................ เวลา ............ นาฬิกา",
                      "ให้ผู้รับมอบอำนาจนิติบุคคล กรรมการบริษัท หุ้นส่วนผู้จัดการ หรือตัวความทั้งสองฝ่ายเข้าร่วมการไกล่เกลี่ยด้วยตนเอง "
                      "หากเป็นกรณีที่ต้องมีหนังสือ มอบอำนาจ หนังสือรับรองนิติบุคคล สำเนาบัตรประชาชน หรือสำเนาหนังสือเดินทาง ให้จัดเตรียมให้พร้อมในวันนัดด้วย")
LABOR_R2_ORDER = ("รับคำฟ้อง หมายเรียกส่งสำเนาคำฟ้องให้จำเลยทราบ ทางไปรษณีย์ตอบรับ หากส่งไม่ได้ ให้ส่งทางเจ้าพนักงานศาล ไม่มีผู้รับโดยชอบ ให้ปิด "
                  "การปิดหมายให้มีผลทันที เว้นแต่กรณีจำเลยย้ายไม่ทราบที่อยู่ให้โจทก์แถลงภายใน ๕ วัน นับแต่วันที่ส่งไม่ได้ มิฉะนั้นถือว่า ทิ้งฟ้อง "
                  "หนังสือมอบอำนาจ ใบแต่งทนายความ ใบมอบฉันทะ และเอกสารอื่นๆ (ถ้ามี) ให้รวมไว้ อนุญาตให้ถือเอาเอกสารท้ายคำฟ้องเป็นการส่งสำเนาเอกสาร "
                  "บัญชีพยานรับรวม ............ อันดับ สำเนาให้อีกฝ่าย",
                  "นัดพิจารณาเพื่อการไกล่เกลี่ย ให้การ กำหนดประเด็นข้อพิพาท และสืบพยาน วันที่ ................................................ เวลา ............... นาฬิกา "
                  "ให้ผู้รับมอบอำนาจนิติบุคคล กรรมการบริษัท หุ้นส่วนผู้จัดการ หรือตัวความทั้งสองฝ่ายเข้าร่วมการไกล่เกลี่ยด้วยตนเอง หากเป็นกรณีที่ต้องมีหนังสือมอบอำนาจ "
                  "หนังสือรับรองนิติบุคคล สำเนาบัตรประชาชน หรือสำเนาหนังสือเดินทาง ให้จัดเตรียมให้พร้อมในวันนัดด้วย")


def labor_region2(S):
    return bool(re.search(r"แรงงานภาค\s*(๒|2)(?![๐-๙0-9])", str(S.get("court", ""))))


def labor_person(pg, t, p, pre, age=True):
    """ช่องบุคคลตามแบบ รง.: (อายุ ปี) เลขประจำตัวประชาชน / บ้านเลขที่ หมู่ที่ ถนน / ซอย ใกล้เคียง ตำบล / อำเภอ จังหวัด โทรศัพท์ / ที่ทำงาน โทรศัพท์"""
    g = lambda k: p.get(k, "")
    f = lambda k, w, n: ("f", g(k), w, f"{pre}.{n}")
    def R(segs):
        nonlocal t
        pg.add(row(t, segs)); t += ROW
    R(([("t", "อายุ"), f("age", 36, "อายุ"), ("t", "ปี"), ("sp", 8)] if age else [])
      + [("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", g("id"))])
    R([("t", "อยู่บ้านเลขที่"), f("house_no", 90, "บ้านเลขที่"), ("t", "หมู่ที่"), f("moo", 36, "หมู่ที่"), ("t", "ถนน"), f("road", None, "ถนน")])
    R([("t", "ตรอก/ซอย"), f("soi", 120, "ซอย"), ("t", "ใกล้เคียง"), f("near", 110, "ใกล้เคียง"), ("t", "ตำบล/แขวง"),
       f("subdistrict", None, "ตำบล")])
    prov = " ".join(x for x in (g("province"), g("postcode")) if x)     # แบบ รง. ไม่มีช่องรหัสไปรษณีย์
    R([("t", "อำเภอ/เขต"), f("district", 120, "อำเภอ"), ("t", "จังหวัด"), ("f", prov, None, f"{pre}.จังหวัด"),
       ("t", "โทรศัพท์"), f("phone", 95, "โทรศัพท์")])
    R([("t", "ที่ทำงาน"), f("work", None, "ที่ทำงาน"), ("t", "โทรศัพท์"), f("work_phone", 95, "ที่ทำงาน.โทรศัพท์")])
    return t


def labor_person_text(p, role, age=True):
    a = [p.get("name", ""), role]
    if age and p.get("age"):
        a.append(f'อายุ {p["age"]} ปี')
    if p.get("id"):
        a.append(f'เลขประจำตัวประชาชน {p["id"]}')
    a.append(re.sub(r"<[^>]+>", "", address_html(p)))
    a += [f"{lb} {p[k]}" for k, lb in (("near", "ใกล้เคียง"), ("phone", "โทรศัพท์"), ("work", "ที่ทำงาน"),
                                        ("work_phone", "โทรศัพท์ที่ทำงาน")) if p.get(k)]
    return " ".join(x for x in a if x)


def _cbt(top, left, on, label, extra=""):
    return text_at(top, left, cb(bool(on), 11) + "&nbsp;&nbsp;" + esc(label), extra)


def _labor_count(S, key, lst):
    v = S.get(key)
    return str(v) if v not in (None, "") else (th(len(lst)) if len(lst) > 1 else "")


def labor_court_block(pg, t, signer, hearing):
    """ส่วนท้ายคำขอ: ลงชื่อผู้ยื่น · ผู้พิพากษาผู้จดบันทึก · คำสั่งศาล · นัดพิจารณา — ส่วนของศาลเว้นว่างเสมอ"""
    pg.add(sigline(t + 22, 300, 440, signer, prefix=None))
    pg.add(sigline(t + 54, 300, 440, "ผู้พิพากษาผู้จดบันทึก", prefix=None))
    pg.add(text_at(t + 70, 270, "คำสั่งศาล", "font-weight:bold"))
    pg.add(row(t + 94, [("t", hearing), ("f", "", 34, "นัดวันที่"), ("t", "เดือน"), ("f", "", None, "นัดเดือน"), ("t", "พ.ศ."),
                        ("f", "", 44, "นัดปี"), ("t", "เวลา"), ("f", "", 44, "นัดเวลา"), ("t", "นาฬิกา")], left=120))
    pg.add(sigline(t + 146, 300, 440, "ผู้พิพากษา", prefix=None))


def form_labor_complaint(S, flows, seq):
    global ROW
    row0 = ROW
    pl = [P_(x) for x in S["plaintiffs"]]
    df = [P_(x) for x in S["defendants"]]
    roles = ["โจทก์", "ผู้แทนโจทก์"]
    role = S.get("plaintiff_role", "โจทก์")
    if role not in roles:
        raise SystemExit('plaintiff_role ต้องเป็น "โจทก์" หรือ "ผู้แทนโจทก์"')
    pg = Page("first")
    r2 = labor_region2(S)
    t = header(pg, S, "(รง.๑)", "คำฟ้องคดีแรงงาน", red=False, labor=True)
    if r2:      # ฉบับศาลแรงงานภาค ๒ มีช่อง เรื่อง และ จำนวนทุนทรัพย์ ก่อน ข้าพเจ้า — หน้าแรกมี ๑๖ แถว จึงใช้ระยะแถวแคบลง
        ROW = 22.5
        t -= 6
        pg.add(row(t, [("t", "เรื่อง"), ("f", S.get("subject", "") if isinstance(S.get("subject", ""), str) else " ".join(S["subject"]), None, "เรื่อง")])); t += ROW
        pg.add(row(t, [("t", "จำนวนทุนทรัพย์"), ("f", S.get("claim_amount", ""), None, "จำนวนทุนทรัพย์"), ("t", "บาท")], right=LM + 330)); t += ROW
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", pl[0]["name"], None, "ข้าพเจ้า"), ("h", choose(roles, role))], left=168)); t += ROW
    t = labor_person(pg, t, pl[0], "โจทก์")
    npl, ndf = _labor_count(S, "plaintiff_count", pl), _labor_count(S, "defendant_count", df)
    pg.add(row(t, [("t", "กับพวก รวม"), ("f", npl, 40, "โจทก์รวม"), ("t", "คน ตามบัญชีรายชื่ออายุและที่อยู่แนบท้ายคำฟ้อง")],
               right=LM + 380)); t += ROW
    pg.add(row(t, [("t", "ขอยื่นฟ้อง"), ("f", df[0]["name"], None, "ขอยื่นฟ้อง"), ("t", "จำเลย")])); t += ROW
    t = labor_person(pg, t, df[0], "จำเลย", age=False)
    pg.add(row(t, [("t", "กับพวก รวม"), ("f", ndf, 40, "จำเลยรวม"),
                   ("t", "คน ตามบัญชีรายชื่อและที่อยู่แนบท้ายคำฟ้อง มีข้อความตามที่จะกล่าวต่อไปนี้")], right=LM + 440)); t += ROW
    if r2:
        first_page_footer(pg, "โจทก์", top=724, note="ข้าพเจ้าทราบคำสั่งศาลและวันนัดไกล่เกลี่ย วันที่ ............................................ เวลา ............. น.")
        pg.add(text_at(724 + 28, LM + 62, "ที่ศาลแรงงานภาค ๒"))
        ROW = row0
    else:
        first_page_footer(pg, "โจทก์", note="ข้าพเจ้าทราบกำหนดวันเวลานัดและคำสั่งศาลแล้ว")
    seq.append(pg)
    # หน้า ๒: ข้อ ๑. ช่องกฎหมายที่จำเลยฝ่าฝืน แล้วต่อด้วยเนื้อคำฟ้อง
    vio = set(S.get("violations", []))
    bad = vio - {k for k, _ in LABOR_LAWS} - {"other"}
    if bad:
        raise SystemExit(f"violations ไม่รู้จัก {sorted(bad)} — ใช้ได้: " + " ".join(k for k, _ in LABOR_LAWS) + " other")
    p2 = Page("prayer")
    p2.add(text_at(70, LM + 72, "ข้อ ๑. จำเลยได้ฝ่าฝืนไม่ปฏิบัติตาม"))
    y = 96
    for i, (k, lb) in enumerate(LABOR_LAWS):
        p2.add(_cbt(y + 24 * (i // 2), LM + 10 if i % 2 == 0 else LM + 236, k in vio, lb, "font-size:14pt"))
    y += 24 * 5
    p2.add(row(y, [("h", cb("other" in vio, 11) + "&nbsp;&nbsp;กฎหมายอื่นๆ"), ("f", S.get("violation_other", ""), None, "กฎหมายอื่น")],
               left=LM + 10)); y += 26
    p2.add(text_at(y, LM, "และหรือจำเลยได้กระทำละเมิดต่อโจทก์กล่าวคือ"))
    flows["body"] = body_flow(S["body"])
    p2.flow = ("body", y + 26, BOTTOM)
    seq += [p2, ("cont", "body", "p2")]
    for rl, key in (("โจทก์", "plaintiffs"), ("จำเลย", "defendants")):
        lst = [P_(x) for x in S[key]]
        if len(lst) > 1:
            flows["list_" + key] = party_list_flow(lst, rl)
            seq.append(("cont", "list_" + key, "list"))
    # คำขอท้ายคำฟ้องคดีแรงงาน
    pr = S.get("prayer", {})
    pay = pr.get("lpa") or {}
    if r2:
        return _labor_complaint_r2_tail(S, seq, pl, df, role, npl, ndf, vio, pr, pay)
    extra = [k for k in pay if k in dict(LABOR_R2_PAY15 + LABOR_R2_PAY5) and k not in dict(LABOR_PAY) and pay.get(k)]
    if extra or pr.get("revoke_more"):
        raise SystemExit(f"prayer: {extra + (['revoke_more'] if pr.get('revoke_more') else [])} เป็นช่องของ รง.๑ ฉบับศาลแรงงานภาค ๒ เท่านั้น — "
                         "แบบของศาลแรงงานอื่นไม่มีช่องนี้ ให้ใส่ใน prayer.contract หรือ prayer.other")
    pp = Page("back")
    pp.add(f'<div class="tx" style="top:52pt;left:{LM}pt;width:{RM-LM}pt;text-align:center;font-weight:bold">'
           'คำขอท้ายคำฟ้องคดีแรงงาน (รง.๑)</div>')
    pp.add(f'<div class="tx" style="top:80pt;left:{LM}pt;width:{RM-LM}pt;text-indent:72pt">'
           'เพราะฉะนั้น ขอศาลออกหมายเรียกจำเลยมาพิจารณาพิพากษาและบังคับตามคำขอนี้ต่อไป</div>')
    y, X, PT = 104, LM + 36, 22
    def by(key, label, name):
        nonlocal y
        v = pr.get(key, "")
        pp.add(_cbt(y, X, v, label)); y += PT
        pp.add(row(y - 3, [("t", "โดย"), ("f", v, None, name)], left=X + 20)); y += PT
    v = pr.get("contract", "")
    pp.add(_cbt(y, X, v, "ให้จำเลยปฏิบัติตามสัญญาจ้างแรงงานหรือข้อตกลงเกี่ยวกับสภาพการจ้าง โดย")); y += PT
    pp.add(row(y - 3, [("f", v, None, "คำขอ.สัญญา")], left=X + 20)); y += PT
    pp.add(_cbt(y, X, any(pay.get(k) for k, _ in LABOR_PAY), "ให้จำเลยปฏิบัติตามกฎหมายคุ้มครองแรงงาน โดยจ่าย")); y += PT
    for k, lb in LABOR_PAY:
        pp.add(row(y - 3, [("h", f'<span style="display:inline-block;width:215pt">{cb(bool(pay.get(k)), 11)}&nbsp;&nbsp;{esc(lb)}</span>'),
                           ("t", "รวม"), ("f", pay.get(k, ""), None, "คำขอ." + lb), ("t", "บาท")], left=X + 36, right=X + 36 + 390)); y += PT - 2
    for k, lb in LABOR_BY:
        by(k, lb, "คำขอ." + k)
    v = pr.get("revoke", "")
    pp.add(row(y - 3, [("h", cb(bool(v), 11) + "&nbsp;&nbsp;ให้เพิกถอนคำสั่งของจำเลยและ"), ("f", v, None, "คำขอ.เพิกถอน")], left=X)); y += PT
    v = pr.get("tort_baht", "")
    pp.add(row(y - 3, [("h", cb(bool(v), 11) + "&nbsp;&nbsp;ให้จำเลยใช้ค่าเสียหายที่ได้กระทำละเมิดต่อโจทก์เป็นเงิน"), ("f", v, None, "คำขอ.ละเมิด"),
                       ("t", "บาท")], left=X)); y += PT
    pp.add(row(y - 3, [("t", "และให้จำเลย"), ("f", pr.get("tort_more", ""), None, "คำขอ.ละเมิดเพิ่ม")], left=X)); y += PT
    v = pr.get("other", "")
    pp.add(row(y - 3, [("h", cb(bool(v), 11) + "&nbsp;&nbsp;ให้จำเลยปฏิบัติตามกฎหมายแรงงานในกรณีอื่น"), ("f", v, None, "คำขอ.อื่น")], left=X)); y += PT
    labor_court_block(pp, y + 6, "โจทก์/ผู้แทนโจทก์", "นัดพิจารณาวันที่")
    seq.append(pp)
    S["_docx_lead"] = [f"ข้าพเจ้า {labor_person_text(pl[0], role)}" + (f" กับพวก รวม {npl} คน ตามบัญชีรายชื่ออายุและที่อยู่แนบท้ายคำฟ้อง" if npl else ""),
                       f'ขอยื่นฟ้อง {labor_person_text(df[0], "จำเลย", False)}'
                       + (f" กับพวก รวม {ndf} คน ตามบัญชีรายชื่อและที่อยู่แนบท้ายคำฟ้อง" if ndf else ""), "มีข้อความตามที่จะกล่าวต่อไปนี้"]
    laws = [lb for k, lb in LABOR_LAWS if k in vio] + ([f'กฎหมายอื่นๆ {S.get("violation_other", "")}'.strip()] if "other" in vio else [])
    items = []
    if pr.get("contract"):
        items.append("ให้จำเลยปฏิบัติตามสัญญาจ้างแรงงานหรือข้อตกลงเกี่ยวกับสภาพการจ้าง โดย " + pr["contract"])
    pays = [f"{lb} รวม {pay[k]} บาท" for k, lb in LABOR_PAY if pay.get(k)]
    if pays:
        items.append("ให้จำเลยปฏิบัติตามกฎหมายคุ้มครองแรงงาน โดยจ่าย " + " ".join(pays))
    items += [f"{lb} โดย {pr[k]}" for k, lb in LABOR_BY if pr.get(k)]
    if pr.get("revoke"):
        items.append("ให้เพิกถอนคำสั่งของจำเลยและ " + pr["revoke"])
    if pr.get("tort_baht"):
        items.append(f'ให้จำเลยใช้ค่าเสียหายที่ได้กระทำละเมิดต่อโจทก์เป็นเงิน {pr["tort_baht"]} บาท'
                     + (f' และให้จำเลย {pr["tort_more"]}' if pr.get("tort_more") else ""))
    if pr.get("other"):
        items.append("ให้จำเลยปฏิบัติตามกฎหมายแรงงานในกรณีอื่น " + pr["other"])
    lists = []
    for rl, lst in (("โจทก์", pl), ("จำเลย", df)):
        if len(lst) > 1:
            lists += party_list_docx(lst, rl)
    S["_docx_body"] = ([{"text": "ข้อ ๑. จำเลยได้ฝ่าฝืนไม่ปฏิบัติตาม " + " ".join(laws) + " และหรือจำเลยได้กระทำละเมิดต่อโจทก์กล่าวคือ"}]
                       + list(S["body"]) + lists + [{"text": "คำขอท้ายคำฟ้องคดีแรงงาน (รง.๑)", "align": "center"},
                       {"text": "เพราะฉะนั้น ขอศาลออกหมายเรียกจำเลยมาพิจารณาพิพากษาและบังคับตามคำขอนี้ต่อไป"}]
                       + [{"text": x} for x in items] + [{"sign": "โจทก์/ผู้แทนโจทก์", "name": pr.get("signer_name")}])


def _labor_complaint_r2_tail(S, seq, pl, df, role, npl, ndf, vio, pr, pay):
    """คำขอท้ายคำฟ้อง รง.๑ ฉบับศาลแรงงานภาค ๒ — สองหน้า (ต้นฉบับตัดหน้าหลังข้อเงินทดแทนเช่นกัน)"""
    bad = set(pay) - {k for k, _ in LABOR_R2_PAY15 + LABOR_R2_PAY5}
    if bad:
        raise SystemExit(f"prayer.lpa ไม่รู้จัก {sorted(bad)} — ใช้ได้: " + " ".join(k for k, _ in LABOR_R2_PAY15 + LABOR_R2_PAY5))
    X, PT = LM + 36, 22
    pp = Page("back")
    pp.add(f'<div class="tx" style="top:52pt;left:{LM}pt;width:{RM-LM}pt;text-align:center;font-weight:bold">'
           'คำขอท้ายคำฟ้องคดีแรงงาน (รง.๑)</div>')
    pp.add(f'<div class="tx" style="top:80pt;left:{LM}pt;width:{RM-LM}pt;text-indent:72pt">'
           'เพราะฉะนั้น ขอศาลออกหมายเรียกจำเลยมาพิจารณาพิพากษาและบังคับตามคำขอนี้ต่อไป</div>')
    y = 104
    cur = pp
    def by(label, v, name, lines=1):
        nonlocal y
        cur.add(_cbt(y, X, v, label)); y += PT
        cur.add(row(y - 3, [("t", "โดย"), ("f", v, None, name)], left=X + 20)); y += PT
    v = pr.get("contract", "")
    pp.add(_cbt(y, X, v, "ให้จำเลยปฏิบัติตามสัญญาจ้างแรงงานหรือข้อตกลงเกี่ยวกับสภาพการจ้าง โดย")); y += PT
    pp.add(row(y - 3, [("f", v, None, "คำขอ.สัญญา")], left=X + 20)); y += PT
    pp.add(_cbt(y, X, any(pay.values()), "ให้จำเลยปฏิบัติตามกฎหมายคุ้มครองแรงงาน โดยจ่าย")); y += PT
    for group, line in ((LABOR_R2_PAY15, LABOR_R2_INT15), (LABOR_R2_PAY5, LABOR_R2_INT5)):
        for k, lb in group:
            pp.add(row(y - 3, [("h", f'<span style="display:inline-block;width:215pt">{cb(bool(pay.get(k)), 11)}&nbsp;&nbsp;{esc(lb)}</span>'),
                               ("t", "รวม"), ("f", pay.get(k, ""), None, "คำขอ." + lb), ("t", "บาท")], left=X + 36, right=X + 36 + 390)); y += PT - 2
        pp.add(text_at(y, X, line, "font-size:15pt")); y += PT + 2
    for k, lb in LABOR_BY[:3]:
        by(lb, pr.get(k, ""), "คำขอ." + k)
    seq.append(pp)
    p3 = Page("back"); cur = p3; y = 60
    for k, lb in LABOR_BY[3:]:
        by(lb, pr.get(k, ""), "คำขอ." + k)
    v = pr.get("revoke", "")
    p3.add(row(y - 3, [("h", cb(bool(v), 11) + "&nbsp;&nbsp;ให้เพิกถอน คำสั่ง/คำวินิจฉัยของจำเลย ที่"), ("f", v, None, "คำขอ.เพิกถอน")], left=X)); y += PT
    p3.add(row(y - 3, [("t", "และ"), ("f", pr.get("revoke_more", ""), None, "คำขอ.เพิกถอนเพิ่ม")], left=X)); y += PT
    v = pr.get("tort_baht", "")
    p3.add(row(y - 3, [("h", cb(bool(v), 11) + "&nbsp;&nbsp;ให้จำเลยใช้ค่าเสียหายที่ได้กระทำละเมิดต่อโจทก์เป็นเงิน"), ("f", v, None, "คำขอ.ละเมิด"),
                       ("t", "บาท")], left=X)); y += PT
    p3.add(row(y - 3, [("t", "และให้จำเลย"), ("f", pr.get("tort_more", ""), None, "คำขอ.ละเมิดเพิ่ม")], left=X)); y += PT
    v = pr.get("other", "")
    p3.add(row(y - 3, [("h", cb(bool(v), 11) + "&nbsp;&nbsp;ให้จำเลยปฏิบัติตามกฎหมายแรงงานในกรณีอื่น"), ("f", v, None, "คำขอ.อื่น")], left=X)); y += PT
    p3.add(sigline(y + 28, 300, 440, "โจทก์/ผู้แทนโจทก์", prefix=None))
    p3.add(sigline(y + 62, 300, 440, "ผู้พิพากษาผู้จดบันทึก", prefix=None))
    y += 84
    p3.add(f'<div class="tx" style="top:{y}pt;left:{LM}pt;width:{RM-LM}pt;text-align:center;font-weight:bold;text-decoration:underline">คำสั่งศาล</div>')
    y += 28
    p3.add(f'<div class="tx" style="top:{y}pt;left:{LM}pt;width:{RM-LM}pt;font-size:15pt;line-height:21pt;white-space:normal">'
           + "".join(f'<div style="text-indent:48pt;text-align:justify">{esc(x)}</div>' for x in LABOR_R2_ORDER) + '</div>')
    p3.add(sigline(735, 300, 440, "ผู้พิพากษา", prefix=None))
    seq.append(p3)
    S["_docx_lead"] = ([f"เรื่อง {S.get('subject', '')}" if S.get("subject") else "", f"จำนวนทุนทรัพย์ {S['claim_amount']} บาท" if S.get("claim_amount") else ""]
                       + [f"ข้าพเจ้า {labor_person_text(pl[0], role)}" + (f" กับพวก รวม {npl} คน ตามบัญชีรายชื่ออายุและที่อยู่แนบท้ายคำฟ้อง" if npl else ""),
                          f'ขอยื่นฟ้อง {labor_person_text(df[0], "จำเลย", False)}'
                          + (f" กับพวก รวม {ndf} คน ตามบัญชีรายชื่อและที่อยู่แนบท้ายคำฟ้อง" if ndf else ""), "มีข้อความตามที่จะกล่าวต่อไปนี้"])
    S["_docx_lead"] = [x for x in S["_docx_lead"] if x]
    laws = [lb for k, lb in LABOR_LAWS if k in vio] + ([f'กฎหมายอื่นๆ {S.get("violation_other", "")}'.strip()] if "other" in vio else [])
    items = []
    if pr.get("contract"):
        items.append("ให้จำเลยปฏิบัติตามสัญญาจ้างแรงงานหรือข้อตกลงเกี่ยวกับสภาพการจ้าง โดย " + pr["contract"])
    for group, line in ((LABOR_R2_PAY15, LABOR_R2_INT15), (LABOR_R2_PAY5, LABOR_R2_INT5)):
        pays = [f"{lb} รวม {pay[k]} บาท" for k, lb in group if pay.get(k)]
        if pays:
            items.append("ให้จำเลยปฏิบัติตามกฎหมายคุ้มครองแรงงาน โดยจ่าย " + " ".join(pays) + " " + line)
    items += [f"{lb} โดย {pr[k]}" for k, lb in LABOR_BY if pr.get(k)]
    if pr.get("revoke"):
        items.append("ให้เพิกถอน คำสั่ง/คำวินิจฉัยของจำเลย ที่ " + pr["revoke"] + (f' และ {pr["revoke_more"]}' if pr.get("revoke_more") else ""))
    if pr.get("tort_baht"):
        items.append(f'ให้จำเลยใช้ค่าเสียหายที่ได้กระทำละเมิดต่อโจทก์เป็นเงิน {pr["tort_baht"]} บาท'
                     + (f' และให้จำเลย {pr["tort_more"]}' if pr.get("tort_more") else ""))
    if pr.get("other"):
        items.append("ให้จำเลยปฏิบัติตามกฎหมายแรงงานในกรณีอื่น " + pr["other"])
    lists = []
    for rl, lst in (("โจทก์", pl), ("จำเลย", df)):
        if len(lst) > 1:
            lists += party_list_docx(lst, rl)
    S["_docx_body"] = ([{"text": "ข้อ ๑. จำเลยได้ฝ่าฝืนไม่ปฏิบัติตาม " + " ".join(laws) + " และหรือจำเลยได้กระทำละเมิดต่อโจทก์กล่าวคือ"}]
                       + list(S["body"]) + lists + [{"text": "คำขอท้ายคำฟ้องคดีแรงงาน (รง.๑)", "align": "center"},
                       {"text": "เพราะฉะนั้น ขอศาลออกหมายเรียกจำเลยมาพิจารณาพิพากษาและบังคับตามคำขอนี้ต่อไป"}]
                       + [{"text": x} for x in items] + [{"sign": "โจทก์/ผู้แทนโจทก์", "name": pr.get("signer_name")}])


LABOR_ASK = (("dismiss", "เลิกจ้าง"), ("cut_wage", "ลดค่าจ้าง"), ("punish", "ลงโทษโดย"))


def form_labor_petition(S, flows, seq):
    f = with_default(S["filer"])
    op = [P_(x) for x in S.get("opponents", [])] or [{"name": ""}]
    kinds = ["กรรมการลูกจ้าง", "กรรมการกิจการสัมพันธ์", "นายจ้าง"]
    ok = S.get("opponent_kind", "")
    if ok not in kinds:
        raise SystemExit('labor_petition ต้องระบุ opponent_kind เป็น "กรรมการลูกจ้าง" "กรรมการกิจการสัมพันธ์" หรือ "นายจ้าง" — ถามผู้ใช้ ห้ามเลือกแทน')
    S.setdefault("plaintiffs", [f.get("name", "")]); S.setdefault("defendants", [o.get("name", "") for o in op])
    S.setdefault("side_labels", ["ผู้ร้อง", ok])
    pg = Page("first")
    t = header(pg, S, "(รง.๒)", "คำร้องคดีแรงงาน", red=False, labor=True)
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", f["name"], None, "ข้าพเจ้า"), ("t", "ผู้ร้อง")], left=168)); t += ROW
    t = labor_person(pg, t, f, "ผู้ร้อง")
    nf, no = str(S.get("filer_count", "") or ""), _labor_count(S, "opponent_count", op)
    pg.add(row(t, [("t", "กับพวก รวม"), ("f", nf, 40, "ผู้ร้องรวม"), ("t", "คน ตามบัญชีรายชื่ออายุและที่อยู่แนบท้ายคำร้อง")],
               right=LM + 380)); t += ROW
    pg.add(row(t, [("t", "ขอยื่นคำร้องว่า"), ("f", op[0].get("name", ""), None, "ขอยื่นคำร้องว่า")])); t += ROW
    pg.add(row(t, [("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", op[0].get("id", "")), ("sp", 8),
                   ("h", '<span style="font-size:10.5pt">' + choose(kinds, ok).replace(" / ", "/") + "</span>")])); t += ROW
    g = lambda k: op[0].get(k, "")
    fo = lambda k, w, n: ("f", g(k), w, f"คู่กรณี.{n}")
    pg.add(row(t, [("t", "อยู่บ้านเลขที่"), fo("house_no", 90, "บ้านเลขที่"), ("t", "หมู่ที่"), fo("moo", 36, "หมู่ที่"), ("t", "ถนน"),
                   fo("road", None, "ถนน")])); t += ROW
    pg.add(row(t, [("t", "ตรอก/ซอย"), fo("soi", 120, "ซอย"), ("t", "ใกล้เคียง"), fo("near", 110, "ใกล้เคียง"), ("t", "ตำบล/แขวง"),
                   fo("subdistrict", None, "ตำบล")])); t += ROW
    prov = " ".join(x for x in (g("province"), g("postcode")) if x)
    pg.add(row(t, [("t", "อำเภอ/เขต"), fo("district", 120, "อำเภอ"), ("t", "จังหวัด"), ("f", prov, None, "คู่กรณี.จังหวัด"),
                   ("t", "โทรศัพท์"), fo("phone", 95, "โทรศัพท์")])); t += ROW
    pg.add(row(t, [("t", "ที่ทำงาน"), fo("work", None, "ที่ทำงาน"), ("t", "โทรศัพท์"), fo("work_phone", 95, "ที่ทำงาน.โทรศัพท์")])); t += ROW
    pg.add(row(t, [("t", "กับพวก รวม"), ("f", no, 40, "คู่กรณีรวม"),
                   ("t", "คน ตามบัญชีรายชื่อและที่อยู่แนบท้ายคำร้อง มีข้อความตามที่จะกล่าวต่อไปนี้")], right=LM + 440)); t += ROW
    r2 = labor_region2(S)
    first_page_footer(pg, "ผู้ร้อง", note=LABOR_R2_PET_NOTE if r2 else "ข้าพเจ้าทราบกำหนดวันเวลานัดและคำสั่งศาลแล้ว",
                      note_pt=14 if r2 else None)      # หมายเหตุของภาค ๒ ยาว: ๑๖ pt ล้นขอบกระดาษ
    flows["body"] = body_flow(S["body"])
    seq += [pg, ("cont", "body", "p2")]
    pr = S.get("prayer", {})
    allow = pr.get("allow") or {}
    pp = Page("back")
    pp.add(f'<div class="tx" style="top:52pt;left:{LM}pt;width:{RM-LM}pt;text-align:center;font-weight:bold">'
           'คำขอท้ายคำร้องคดีแรงงาน (รง.๒)</div>')
    pp.add(f'<div class="tx" style="top:80pt;left:{LM}pt;width:{RM-LM}pt;text-indent:72pt">'
           f'เพราะฉะนั้น ขอศาลออกหมายเรียก{choose(kinds, ok)}</div>')
    pp.add(text_at(106, LM, "มาพิจารณาตามคำขอนี้ต่อไป"))
    y, X, PT = 140, LM + 36, 26
    pp.add(row(y - 3, [("h", cb(bool(allow), 11) + "&nbsp;&nbsp;ขอให้ศาลอนุญาตให้ผู้ร้อง"), ("f", pr.get("allow_whom", ""), None, "คำขอ.อนุญาต")],
               left=X)); y += PT
    for k, lb in LABOR_ASK:
        v = allow.get(k, "")
        pp.add(row(y - 3, [("h", cb(bool(v), 11) + "&nbsp;&nbsp;" + esc(lb)), ("f", "" if v is True else v, None, "คำขอ." + lb)], left=X + 36)); y += PT
    v = pr.get("order", "")
    pp.add(row(y - 3, [("h", cb(bool(v), 11) + "&nbsp;&nbsp;ขอให้ศาลมีคำสั่งให้"), ("f", v, None, "คำขอ.มีคำสั่ง")], left=X)); y += PT
    pp.add(text_at(y, X + 20, "กรรมการลูกจ้าง/กรรมการกิจการสัมพันธ์พ้นจากตำแหน่ง")); y += PT
    v = pr.get("rule_on_employer", "")
    pp.add(row(y - 3, [("h", cb(bool(v), 11) + "&nbsp;&nbsp;ขอให้ศาลพิจารณาวินิจฉัยการกระทำของนายจ้าง"),
                       ("f", "" if v is True else v, None, "คำขอ.วินิจฉัย")], left=X)); y += PT
    v = pr.get("other", "")
    pp.add(row(y - 3, [("h", cb(bool(v), 11) + "&nbsp;&nbsp;ขอใช้สิทธิทางศาลในกรณีอื่น"), ("f", v, None, "คำขอ.อื่น")], left=X)); y += PT
    if r2:     # ฉบับศาลแรงงานภาค ๒: ผู้ร้อง/ผู้แทนผู้ร้อง · ผู้พิพากษาผู้จดบันทึก · คำสั่งศาลที่ศาลพิมพ์ไว้ (ส่วนของศาลไม่กรอก)
        pp.add(sigline(y + 22, 300, 440, "ผู้ร้อง/ผู้แทนผู้ร้อง", prefix=None))
        pp.add(sigline(y + 54, 300, 440, "ผู้พิพากษาผู้จดบันทึก", prefix=None))
        y += 74
        pp.add(f'<div class="tx" style="top:{y}pt;left:{LM}pt;width:{RM-LM}pt;text-align:center;font-weight:bold;text-decoration:underline">คำสั่งศาล</div>')
        y += 28
        pp.add(f'<div class="tx" style="top:{y}pt;left:{LM}pt;width:{RM-LM}pt;font-size:15pt;line-height:21pt;white-space:normal">'
               + "".join(f'<div style="text-indent:48pt;text-align:justify">{esc(x)}</div>' for x in LABOR_R2_PET_ORDER) + '</div>')
        pp.add(sigline(735, 300, 440, "ผู้พิพากษา", prefix=None))
    else:
        labor_court_block(pp, y + 30, "ผู้ร้อง", "นัดพิจารณาวันที่")
    seq.append(pp)
    S["_docx_lead"] = [f'ข้าพเจ้า {labor_person_text(f, "ผู้ร้อง")}' + (f" กับพวก รวม {nf} คน ตามบัญชีรายชื่ออายุและที่อยู่แนบท้ายคำร้อง" if nf else ""),
                       f"ขอยื่นคำร้องว่า {labor_person_text(op[0], ok, False)}"
                       + (f" กับพวก รวม {no} คน ตามบัญชีรายชื่อและที่อยู่แนบท้ายคำร้อง" if no else ""), "มีข้อความตามที่จะกล่าวต่อไปนี้"]
    items = []
    if allow:
        items.append("ขอให้ศาลอนุญาตให้ผู้ร้อง " + (pr.get("allow_whom", "") + " ").lstrip()
                     + " ".join((lb if allow[k] is True else f"{lb} {allow[k]}") for k, lb in LABOR_ASK if allow.get(k)))
    if pr.get("order"):
        items.append(f'ขอให้ศาลมีคำสั่งให้ {pr["order"]} กรรมการลูกจ้าง/กรรมการกิจการสัมพันธ์พ้นจากตำแหน่ง')
    if pr.get("rule_on_employer"):
        items.append("ขอให้ศาลพิจารณาวินิจฉัยการกระทำของนายจ้าง" + ("" if pr["rule_on_employer"] is True else " " + pr["rule_on_employer"]))
    if pr.get("other"):
        items.append("ขอใช้สิทธิทางศาลในกรณีอื่น " + pr["other"])
    S["_docx_body"] = (list(S["body"]) + [{"text": "คำขอท้ายคำร้องคดีแรงงาน (รง.๒)", "align": "center"},
                       {"text": f"เพราะฉะนั้น ขอศาลออกหมายเรียก{ok} มาพิจารณาตามคำขอนี้ต่อไป"}]
                       + [{"text": x} for x in items] + [{"sign": "ผู้ร้อง", "name": pr.get("signer_name")}])


def form_proxy(S, flows, seq):
    g, r = with_default(S["grantor"]), with_default(S["grantee"])
    pg = Page("first")
    t = header(pg, S, "(๑๐)", "ใบมอบฉันทะ")
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", (g["name"] + " " + g.get("role_text", "")).strip(), None, "ผู้มอบ")], left=168)); t += ROW
    pg.add(row(t, [("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", g.get("id", ""))])); t += ROW
    pg.add(row(t, [("t", "ขอมอบฉันทะให้"), ("f", r["name"], None, "ผู้รับมอบ")])); t += ROW
    pg.add(row(t, [("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", r.get("id", ""))])); t += ROW
    t = person_rows(pg, t, r, "ผู้รับมอบ", "address")
    pg.add(text_at(t + 3, LM, "ทำการแทน โดยข้าพเจ้ายอมรับผิดชอบในการที่ผู้รับมอบฉันทะของข้าพเจ้าได้ทำการไปนั้นทุกประการ")); t += ROW
    pg.add(text_at(t + 3, LM, "ในกิจการดังที่จะกล่าวต่อไปนี้")); t += ROW
    flows["tasks"] = body_flow(S["tasks"])
    S["_docx_body"] = ([{"text": f'ข้าพเจ้า {person_text(g)} ขอมอบฉันทะให้ {person_text(r)} '
                                 'ทำการแทน โดยข้าพเจ้ายอมรับผิดชอบในการที่ผู้รับมอบฉันทะของข้าพเจ้าได้ทำการไปนั้นทุกประการ ในกิจการดังที่จะกล่าวต่อไปนี้'}]
                       + [{"text": x} for x in S["tasks"]]
                       + [{"sign": "ผู้มอบฉันทะ", "name": g["name"]}, {"sign": "ผู้รับมอบฉันทะ", "name": r["name"]},
                          {"sign": "พยาน", "name": S.get("witness1")}, {"sign": "พยาน", "name": S.get("witness2")}])
    # ต้นฉบับ: ลงชื่อ ๔ บรรทัดเรียงลงมาชิดขวา (ผู้มอบฉันทะ ผู้รับมอบฉันทะ พยาน พยาน) มีคำว่า "ลงชื่อ" หน้าเส้น
    bot = t - 2 + 4 * 22
    pg.flow = ("tasks", t - 2, bot, {"pitch": 22, "strict": "กิจการที่มอบฉันทะยาวเกินช่องในแบบ — ย่อข้อความ"})
    # (ชื่อ) พิมพ์ตัวเล็กชิดใต้เส้นของตัวเอง ไม่ให้อ่านเป็นชื่อของบรรทัดถัดไป · ระยะบรรทัดแคบกว่า sigline ทั่วไปเพราะต้องลง ๔ คนในหน้าเดียว
    y = bot + 24
    for lab_, nm_ in (("ผู้มอบฉันทะ", g["name"]), ("ผู้รับมอบฉันทะ", r["name"]), ("พยาน", S.get("witness1")), ("พยาน", S.get("witness2"))):
        pg.add(sigline(y, 330, 470, lab_))
        if nm_:
            pg.add(f'<div class="tx" style="top:{y + 1}pt;left:300pt;width:200pt;text-align:center;font-size:13pt;'
                   f'line-height:15pt">({esc(nm_)})</div>')
        y += 31
    seq.append(pg)


# ต้นฉบับ (๑๕)(๑๕ ทวิ) ตาราง ๔ ช่อง: อันดับ · ชื่อและสกุลพยาน · ที่อยู่ (ช่องเดียว หัวสองบรรทัด) · หมายเหตุ (ช่องที่อยู่กว้างกว่าสัดส่วนต้นฉบับเล็กน้อยให้ "ตำบล อำเภอ จังหวัด" ลงบรรทัดเดียว)
WCOLS = [38, 140, 228, 62]
WPITCH = 31                   # ความสูงแถวในต้นฉบับ
# พื้นขาวของช่องบังเส้นแถวที่ผ่ากลางพยานอันดับเดียวกัน (ที่อยู่สองบรรทัดอยู่ในช่องเดียว) แล้วแถววาดเส้นใต้และเส้นตั้งของตัวเอง
_WLINE = '<div style="position:absolute;left:0;right:0;bottom:.5pt;height:0;border-top:.5pt dotted #777"></div>'


def _wit_name(w):
    """ชื่อบุคคล: ตัดบรรทัดที่ช่องว่างระหว่างคำนำหน้า-ชื่อกับนามสกุลก่อน ไม่ตัดกลางนามสกุล (เว้นคำที่ยาวกว่าช่องจริง)"""
    nm = str(w.get("name", "") or "")
    tk = nm.split()
    if w.get("summary") or not (2 <= len(tk) <= 4) or re.search(r"[0-9๐-๙/]", nm):
        return rich(nm)
    return " ".join(f'<span style="display:inline-block;max-width:100%;vertical-align:top">{rich(x)}</span>' for x in tk)


def witness_flow(ws):
    out = []
    for i, w in enumerate(ws, 1):
        w = P_(w)
        addr = "".join(f"<div>{rich(w[k])}</div>" for k in ("address1", "address2") if w.get(k))
        cells = [th(w.get("no", i)), _wit_name(w), addr, rich(w.get("note", ""))]
        out.append('<div class="keep wr" style="position:relative">' + "".join(
            f'<div class="wc" style="width:{wd}pt;background:#fff{";border-left:.6pt solid #000" if j else ""}">{c}</div>'
            for j, (wd, c) in enumerate(zip(WCOLS, cells))) + _WLINE + "</div>")
    return "".join(out)


def witness_head(pg, top):
    labs = ["อันดับ", "ชื่อและสกุลพยาน", "บ้านเลขที่&nbsp; หมู่ที่&nbsp; ถนน&nbsp; ซอย<br>ตำบล/แขวง&nbsp; อำเภอ/เขต&nbsp; จังหวัด", "หมายเหตุ"]
    x, h = LM, ""
    for w, l in zip(WCOLS, labs):
        h += f'<div class="th" style="top:{top}pt;left:{x}pt;width:{w}pt;height:40pt;font-weight:bold">{l}</div>'
        x += w
    pg.add(h)
    return top + 40


def form_witness_list(S, flows, seq):
    pg = Page("first")
    t = header(pg, S, "(๑๕)", "บัญชีพยาน", court_use=True)
    # แถวสรุปท้ายตาราง (เช่น "///พยานบุคคล ๓ ปาก") ไม่มีเลขอันดับและไม่นับเป็นอันดับ
    ws = list(S["witnesses"]) + [{"no": "", "name": x, "summary": True} for x in S.get("summary", [])]
    ws = [dict(w, no="") if isinstance(w, dict) and w.get("summary") else w for w in ws]
    n_wit = len([w for w in ws if not (isinstance(w, dict) and w.get("summary"))])
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", S.get("filer_line", ""), None, "ข้าพเจ้า")], left=168)); t += ROW
    pg.add(row(t, [("t", "ขอระบุพยานของข้าพเจ้ารวม"), ("f", th(n_wit), 50, "จำนวนอันดับ"),
                   ("t", "อันดับ ตามบัญชีตารางข้างล่างนี้")])); t += ROW + 12
    t = witness_head(pg, t)
    wrows = [["อันดับ", "ชื่อและสกุลพยาน", "บ้านเลขที่ หมู่ที่ ถนน ซอย ตำบล/แขวง อำเภอ/เขต จังหวัด", "หมายเหตุ"]]
    for i, w in enumerate(ws, 1):
        w = P_(w)
        addr = " ".join(x for x in (w.get("address1", ""), w.get("address2", "")) if x)
        wrows.append([th(w.get("no", i)), w.get("name", ""), addr, w.get("note", "")])
    S["_docx_extra"] = (_tbl(wrows, [700, 2600, 4150, 1600])
                        + _sig(S.get("signer_label", "ผู้ระบุ"), S.get("signer_name")))
    flows["wit"] = witness_flow(ws)
    # ต้นฉบับ: หน้า ๑ มี ๗ แถว · ลงชื่อผู้ระบุ · (พลิก) · เส้นคั่น · หมายเหตุ
    pg.flow = ("wit", t, t + 7 * WPITCH, {"cols": WCOLS, "frame": True, "pitch": WPITCH, "rule": "dotted"})
    signer = S.get("signer_label", "ผู้ระบุ")
    pg.add(sigline(t + 7 * WPITCH + 38, 330, 470, signer, S.get("signer_name"), prefix=None))
    pg.turn = 736
    pg.add(hline(772))
    pg.add(text_at(775, LM, "<u>หมายเหตุ</u>&nbsp; กรณีเด็กอายุไม่เกิน ๑๘ ปี ให้ระบุด้วย เพื่อประสานงานในการสืบพยานเด็ก", "font-size:14pt"))
    seq += [pg, ("cont", "wit", "wit15")]
    SIG = (signer, S.get("signer_name"))
    S["_wit_sig"] = SIG


LA_POWERS = ("ดำเนินกระบวนพิจารณาใด ๆ ไปในทางจำหน่ายสิทธิของข้าพเจ้าได้ด้วย เช่น การยอมรับตามที่คู่ความอีกฝ่ายหนึ่งเรียกร้อง "
             "การถอนฟ้อง การประนีประนอมยอมความ การสละสิทธิ หรือการใช้สิทธิในการอุทธรณ์หรือฎีกา หรือในการขอให้พิจารณาคดีใหม่")


def form_lawyer_appointment_9(S, flows, seq):
    """(๙) ใบแต่งทนายความ — แบบของสำนักงานศาลยุติธรรม (form_coj_pdf/09) ใช้เมื่อยื่นที่ศาล · หน้าหลัง คำรับเป็นทนายความ"""
    lw = lawyer(S, "lawyer")
    name = S.get("lawyer_name", lw.get("name", ""))
    lic = S.get("license", lw.get("license", ""))
    powers = S.get("powers", LA_POWERS)
    pg = Page("first")
    t = header(pg, S, "(๙)", "ใบแต่งทนายความ")
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", S.get("appointer_line", ""), None, "ข้าพเจ้า")])); t += ROW
    pg.add(row(t, [("f", S.get("appointer_line2", ""), None, "ข้าพเจ้า บรรทัด ๒")])); t += ROW
    # ท้ายบรรทัดพิมพ์คำว่า ทนายความ ต่อจากชื่อ บนเส้นบรรทัดเดียวกัน (ผู้ใช้กำหนด 15 ธ.ค. 2569)
    pg.add(row(t, [("t", "ขอแต่งให้"), ("f", name, None, "ทนายความ"), ("f", "ทนายความ", 56, "คำว่าทนายความ")])); t += ROW
    flows["pw"] = f'<div class="noind">เป็นทนายความของข้าพเจ้าในคดีนี้ และให้มีอำนาจ <sup>*</sup> {rich(powers)}</div>'
    pg.flow = ("pw", t, t + 3 * 22, {"pitch": 22, "rule": "dotted", "left": LM, "right": RM,
                                             "strict": "ข้อความอำนาจทนายความยาวเกิน ๓ บรรทัด"})
    t += 3 * 22 + 5      # ช่องอำนาจเริ่มใต้เส้นของบรรทัดบน (เดิมเริ่มสูงไป ๕ pt เส้นจึงขีดทับสระบนและวรรณยุกต์)
    pg.add(row(t, [("t", "ข้าพเจ้ายอมรับผิดชอบตามที่"), ("f", S.get("responsible_for", ""), None, "ยอมรับผิดชอบตามที่")])); t += ROW
    pg.add(text_at(t + 3, LM, "ทนายความจะได้ดำเนินกระบวนพิจารณาต่อไปตามกฎหมาย")); t += ROW + 24
    nsig = max(1, int(S.get("appointer_signatures", 1)))
    if nsig > 3:
        raise SystemExit("แบบ (๙) ลงชื่อผู้แต่งทนายความในหน้าแรกได้ไม่เกิน ๓ คน — เกินกว่านั้นทำใบแต่งทนายความแยกฉบับ")
    names = S.get("appointer_names") or [None] * nsig
    if len(names) != nsig:
        raise SystemExit(f"appointer_names มี {len(names)} ชื่อ แต่ appointer_signatures = {nsig} — จำนวนต้องตรงกัน "
                         "(ชื่อที่เกินจะไม่ปรากฏในแบบ)")
    for i in range(nsig):
        pg.add(sigline(t, 300, 440, "ผู้แต่งทนายความ", names[i], prefix=None)); t += 44
    pg.add(text_at(686, 515, "(พลิก)"))
    pg.add(hline(704))
    note = ("<u><b>หมายเหตุ</b></u> * ตามประมวลกฎหมายวิธีพิจารณาความแพ่งมาตรา ๖๒ ทนายความไม่มีอำนาจดำเนินกระบวนพิจารณาใดไปในทางจำหน่ายสิทธิ"
            "ของคู่ความนั้น เช่น การยอมรับตามที่คู่ความอีกฝ่ายหนึ่งเรียกร้อง การถอนฟ้อง การประนีประนอมยอมความ การสละสิทธิ หรือการใช้สิทธิ"
            "ในการอุทธรณ์หรือฎีกา หรือในการขอให้พิจารณาคดีใหม่ ถ้าจะมอบให้มีอำนาจดังกล่าวประการใดบ้าง ให้กรอกลงในช่องที่ว่างไว้โดยระบุให้ชัดแจ้ง "
            "(คำที่ไม่ใช้และช่องว่างที่เหลือให้ขีดเสีย)")
    pg.add(f'<div class="tx" style="top:708pt;left:{LM}pt;width:{RM-LM}pt;font-size:12.5pt;line-height:16pt;white-space:normal">{note}</div>')
    seq.append(pg)
    bk = Page("back")
    bk.add(text_at(52, 0, "<b><u>คำรับเป็นทนายความ</u></b>", f"width:{PT_W}pt;text-align:center"))
    g = lambda k: lw.get(k, "")
    of = P_(lw.get("office")) if lw.get("office") else {}
    o = lambda k: of.get(k, "")
    y = 84
    def R(segs, left=LM):
        nonlocal y
        bk.add(row(y, segs, left=left)); y += ROW
    R([("t", "ข้าพเจ้า"), ("f", name, None, "ทนาย.ชื่อ")], left=168)
    R([("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", g("id"))])
    R([("t", "ใบอนุญาตให้เป็นทนายความเลขที่"), ("f", lic, 90, "ทนาย.ใบอนุญาต"), ("t", "ได้รับอนุญาตให้ว่าความ"), ("f", g("scope"), None, "ทนาย.ว่าความ")])
    R([("t", "ที่อยู่ปัจจุบันเลขที่"), ("f", g("house_no"), 80, "ทนาย.บ้านเลขที่"), ("t", "หมู่ที่"), ("f", g("moo"), 36, "ทนาย.หมู่"),
       ("t", "ถนน"), ("f", g("road"), None, "ทนาย.ถนน")], left=168)
    R([("t", "ตรอก/ซอย"), ("f", g("soi"), 190, "ทนาย.ซอย"), ("t", "ตำบล/แขวง"), ("f", g("subdistrict"), None, "ทนาย.ตำบล")])
    R([("t", "อำเภอ/เขต"), ("f", g("district"), 120, "ทนาย.อำเภอ"), ("t", "จังหวัด"), ("f", g("province"), None, "ทนาย.จังหวัด"),
       ("t", "รหัสไปรษณีย์"), ("f", g("postcode"), 70, "ทนาย.รหัส")])
    R([("t", "โทรศัพท์"), ("f", g("phone"), 190, "ทนาย.โทรศัพท์"), ("t", "โทรสาร"), ("f", g("fax"), None, "ทนาย.โทรสาร")])
    R([("t", "ไปรษณีย์อิเล็กทรอนิกส์"), ("f", g("email"), None, "ทนาย.อีเมล")])
    R([("t", "สำนักงานอยู่ที่"), ("f", o("house_no"), 100, "สำนักงาน.เลขที่"), ("t", "หมู่ที่"), ("f", o("moo"), 36, "สำนักงาน.หมู่"),
       ("t", "ถนน"), ("f", o("road"), None, "สำนักงาน.ถนน")], left=168)
    R([("t", "ตรอก/ซอย"), ("f", o("soi"), 190, "สำนักงาน.ซอย"), ("t", "ตำบล/แขวง"), ("f", o("subdistrict"), None, "สำนักงาน.ตำบล")])
    # แบบพิมพ์สองบรรทัดนี้ต่อเนื่องกัน ช่องแคบกว่าข้อความจริง จึงแบ่งเป็นสามแถวตามลำดับช่องเดิม
    R([("t", "อำเภอ/เขต"), ("f", o("district"), 170, "สำนักงาน.อำเภอ"), ("t", "จังหวัด"), ("f", o("province"), None, "สำนักงาน.จังหวัด")])
    R([("t", "รหัสไปรษณีย์"), ("f", o("postcode"), 70, "สำนักงาน.รหัส"), ("t", "โทรศัพท์"), ("f", o("phone"), 130, "สำนักงาน.โทรศัพท์"),
       ("t", "โทรสาร"), ("f", o("fax"), None, "สำนักงาน.โทรสาร")])
    R([("t", "ไปรษณีย์อิเล็กทรอนิกส์"), ("f", o("email"), None, "สำนักงาน.อีเมล")])
    R([("t", "ขอรับเป็นทนายความของ"), ("f", S.get("acting_for", ""), None, "ทนายความของ")])
    bk.add(text_at(y + 3, LM, "เพื่อดำเนินกระบวนพิจารณาต่อไปตามหน้าที่ในกฎหมาย")); y += ROW + 40
    bk.add(sigline(y, 300, 440, "ทนายความ", prefix=None)); y += 60
    bk.add(text_at(y, 0, "<u>คำสั่ง</u>", f"width:{PT_W}pt;text-align:center")); y += 50
    bk.add(hline(y, style="dotted")); y += 25
    bk.add(hline(y, style="dotted")); y += 45
    bk.add(sigline(y, 300, 440, "ผู้พิพากษา", prefix=None))
    seq.append(bk)
    adr = lambda d: re.sub(r"<[^>]+>", "", address_html(d)) if d else ""
    S["_docx_body"] = ([{"text": f'ข้าพเจ้า {S.get("appointer_line", "")} {S.get("appointer_line2", "")}'.strip() + f' ขอแต่งให้ {name} ทนายความ '
                                 f'เป็นทนายความของข้าพเจ้าในคดีนี้ และให้มีอำนาจ {powers}'},
                        {"text": f'ข้าพเจ้ายอมรับผิดชอบตามที่ {S.get("responsible_for", "")} ทนายความจะได้ดำเนินกระบวนพิจารณาต่อไปตามกฎหมาย'.replace("  ", " ")}]
                       + [{"sign": "ผู้แต่งทนายความ", "name": names[i]} for i in range(nsig)]
                       + [{"text": "คำรับเป็นทนายความ", "align": "center"},
                          {"text": " ".join(x for x in (f"ข้าพเจ้า {name}", f'เลขประจำตัวประชาชน {g("id")}' if g("id") else "",
                                                        f"ใบอนุญาตให้เป็นทนายความเลขที่ {_dv(lic)}",
                                                        f'ได้รับอนุญาตให้ว่าความ {g("scope")}' if g("scope") else "",
                                                        f"ที่อยู่ปัจจุบัน {adr(lw)}" if g("house_no") else "",
                                                        f"สำนักงานอยู่ที่ {adr(of)}" if of else "",
                                                        f'ขอรับเป็นทนายความของ {_dv(S.get("acting_for"), 30)}',
                                                        "เพื่อดำเนินกระบวนพิจารณาต่อไปตามหน้าที่ในกฎหมาย") if x)},
                          {"sign": "ทนายความ", "name": None}])


def form_lawyer_appointment(S, flows, seq):
    if S.get("filing") == "paper":
        return form_lawyer_appointment_9(S, flows, seq)
    pg = Page("first")
    d = S.get("date", {})
    if S.get("efiling", True):
        pg.add('<div class="efb">E-Filing</div>')
    pg.add(text_at(70, 72, "ใบแต่งทนายความ"))
    pg.add(f'<img class="garuda" src="{GARUDA}" style="top:40pt;left:250pt;width:60pt">')
    dot = "dot"
    pg.add(row(104, [("t", "คดีหมายเลขดำที่"), ("f", S.get("black_no", ""), 70, "คดีหมายเลขดำ"),
                     ("t", "/๒๕"), ("f", yy(S.get("black_year", "")), None, "ปีคดีดำ")], left=345, cls=dot))
    pg.add(row(126, [("t", "คดีหมายเลขแดงที่"), ("f", S.get("red_no", ""), 70, "คดีหมายเลขแดง"),
                     ("t", "/๒๕"), ("f", yy(S.get("red_year", "")), None, "ปีคดีแดง")], left=338, cls=dot))
    pg.add(row(156, [("t", "ศาล"), ("f", S.get("court", ""), None, "ศาล")], left=300, cls=dot))
    pg.add(row(178, [("t", "วันที่"), ("f", d.get("day", ""), 34, "วันที่"), ("t", "เดือน"),
                     ("f", d.get("month", ""), None, "เดือน"), ("t", "พุทธศักราช ๒๕"),
                     ("f", yy(d.get("year", "")), 26, "ปี")], left=265, cls=dot))
    pg.add(row(200, [("t", "ความ"), ("f", S.get("case_kind", ""), None, "ความ")], left=300, right=450, cls=dot))
    pl = [P_(x) for x in S.get("plaintiffs", [])] or [{"name": ""}]
    df = [P_(x) for x in S.get("defendants", [])] or [{"name": ""}]
    pg.add(text_at(272, 72, "ระหว่าง"))
    pg.add('<svg class="brace" style="top:236pt;left:110pt" width="16pt" height="80pt" viewBox="0 0 20 92" '
           'preserveAspectRatio="none"><path d="M17 1 C8 1 9 6 9 14 L9 38 C9 44 6 46 2 46 C6 46 9 48 9 54 L9 78 '
           'C9 86 8 91 17 91" fill="none" stroke="#000" stroke-width="1"/></svg>')
    pg.add(row(230, [("f", side_name(pl), None, "ฝ่ายโจทก์"), ("t", "โจทก์")], left=128, cls=dot))
    pg.add(row(292, [("f", side_name(df), None, "ฝ่ายจำเลย"), ("t", "จำเลย")], left=128, cls=dot))
    t = 336
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", S.get("appointer_line", ""), None, "ข้าพเจ้า")], left=72, cls=dot)); t += ROW
    lw = lawyer(S, "lawyer")
    pg.add(row(t, [("t", "ขอแต่งให้"), ("f", S.get("lawyer_name", lw.get("name", "")), None, "ทนายความ"), ("f", "ทนายความ", 56, "คำว่าทนายความ")], left=72, cls=dot)); t += ROW
    pg.add(row(t, [("t", "ใบอนุญาตว่าความเลขที่"), ("f", S.get("license", lw.get("license", "")), None, "ใบอนุญาต")],
               left=72, cls=dot)); t += ROW
    powers = S.get("powers", "ดำเนินกระบวนพิจารณาใด ๆ ไปในทางจำหน่ายสิทธิของข้าพเจ้าได้ด้วย เช่น การยอมรับตามที่คู่ความ"
                             "อีกฝ่ายหนึ่งเรียกร้อง การถอนฟ้อง การประนีประนอมยอมความ การสละสิทธิ หรือใช้สิทธิในการอุทธรณ์"
                             "หรือฎีกา หรือในการขอให้พิจารณาคดีใหม่")
    flows["pw"] = (f'<div class="noind">เป็นทนายความของข้าพเจ้าในคดีนี้ และให้มีอำนาจ <sup>*</sup> '
                   f'{rich(powers)}</div>')
    nsig = max(1, int(S.get("appointer_signatures", 1)))
    S["_docx_body"] = ([{"text": f'ข้าพเจ้า {S.get("appointer_line", "")} ขอแต่งให้ '
                                 f'{S.get("lawyer_name", lw.get("name", ""))} ทนายความ ใบอนุญาตว่าความเลขที่ '
                                 f'{S.get("license", lw.get("license", ""))} เป็นทนายความของข้าพเจ้าในคดีนี้ '
                                 f'และให้มีอำนาจ {powers}'},
                       {"text": "ข้าพเจ้ายอมรับผิดชอบตามที่ทนายความจะได้ดำเนินกระบวนพิจารณาต่อไปตามกฎหมาย"}]
                      + [{"sign": "ผู้แต่งทนายความ", "name": (S.get("appointer_names") or [None] * nsig)[i]}
                         for i in range(nsig)]
                      + [{"text": "คำรับเป็นทนายความ", "align": "center"},
                         {"text": "ข้าพเจ้าขอรับเป็นทนายความเพื่อดำเนินกระบวนพิจารณาต่อไปตามหน้าที่ในกฎหมาย"},
                         {"sign": "ทนายความ", "name": None}])
    pg.flow = ("pw", t, t + 3 * 22, {"pitch": 22, "rule": "dotted", "left": 72, "right": 530,
                                             "strict": "ข้อความอำนาจทนายความยาวเกิน ๓ บรรทัด"})
    t += 3 * 22 + 5      # ช่องอำนาจเริ่มใต้เส้นของบรรทัดบน (เดิมเริ่มสูงไป ๕ pt เส้นจึงขีดทับสระบนและวรรณยุกต์)
    pg.add(text_at(t, 72, "ข้าพเจ้ายอมรับผิดชอบตามที่ทนายความจะได้ดำเนินกระบวนพิจารณาต่อไปตามกฎหมาย")); t += 60
    n_sign = max(1, int(S.get("appointer_signatures", 1)))
    if S.get("appointer_names") and len(S["appointer_names"]) != n_sign:
        raise SystemExit(f"appointer_names มี {len(S['appointer_names'])} ชื่อ แต่ appointer_signatures = {n_sign} — จำนวนต้องตรงกัน "
                         "(ชื่อที่เกินจะไม่ปรากฏในแบบ)")
    if n_sign > 3:
        raise SystemExit("ใบแต่งทนายความ (E-Filing) ลงชื่อผู้แต่งทนายความได้ไม่เกิน ๓ คนต่อฉบับ — เกินกว่านั้นให้ทำเพิ่มอีกฉบับ")
    for i in range(n_sign):
        pg.add(sigline(t, 300, 440, "ผู้แต่งทนายความ", (S.get("appointer_names") or [None] * n_sign)[i], prefix=None)); t += 34
    t += 6
    pg.add(text_at(t, 0, "<b><u>คำรับเป็นทนายความ</u></b>", f"width:{PT_W}pt;text-align:center")); t += 22
    pg.add(text_at(t, 72, "ข้าพเจ้าขอรับเป็นทนายความเพื่อดำเนินกระบวนพิจารณาต่อไปตามหน้าที่ในกฎหมาย")); t += 55
    pg.add(sigline(t, 300, 440, "ทนายความ", prefix=None)); t += 34
    pg.add(text_at(t, 0, "<b><u>คำสั่ง</u></b>", f"width:{PT_W}pt;text-align:center")); t += 40
    pg.add(hline(t, 72, 530, "dotted")); t += 25
    pg.add(hline(t, 72, 530, "dotted")); t += 45
    pg.add(sigline(t, 300, 440, "ผู้พิพากษา", prefix=None))
    seq.append(pg)


def cb(checked=False, size=10):
    """ช่องทำเครื่องหมายในแบบ (๕๗)"""
    return f'<span class="cb{" on" if checked else ""}" style="width:{size}pt;height:{size}pt"></span>'


def form_settlement(S, flows, seq):
    """(๒๙) สัญญาประนีประนอมยอมความ"""
    pg = Page("first")
    t = header(pg, S, "(๒๙)", "สัญญาประนี", title2="ประนอม", title3="ยอมความ")
    pg.add(row(t, [("t", "เรื่อง"), ("f", S.get("subject", ""), None, "เรื่อง")], left=LM)); t += ROW
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", S.get("declarant", ""), None, "ข้าพเจ้า")], left=168)); t += ROW
    pg.add(text_at(t + 3, LM, "ขอทำสัญญาประนีประนอมยอมความต่อหน้าศาลมีข้อความตามที่จะกล่าวต่อไปนี้")); t += ROW
    sg = S.get("signers", {})
    body = list(S["body"])
    lab = S.get("side_labels", ["โจทก์", "จำเลย"])
    tail, tl = "", 0
    if S.get("closing") is not False:
        tail_docx = [{"keep": [{"text": "ข้าพเจ้าได้ลงลายมือชื่อไว้เป็นสำคัญ", "align": "none"},
                               {"sign": lab[0], "name": sg.get("plaintiff_name"), "prefix": ""},
                               {"sign": lab[1], "name": sg.get("defendant_name"), "prefix": ""},
                               {"text": "คู่ความได้ลงชื่อต่อหน้าข้าพเจ้า", "align": "none"},
                               {"sign": "ผู้พิพากษา", "name": sg.get("judge1"), "prefix": ""},
                               {"sign": "ผู้พิพากษา", "name": sg.get("judge2"), "prefix": ""}]}]
        # ท้ายสัญญาตามต้นฉบับ: เส้นลงชื่อยาวชิดขวา ไม่มีคำว่า "ลงชื่อ" · โจทก์ จำเลย เรียงบรรทัดติดกัน · "คู่ความได้ลงชื่อต่อหน้าข้าพเจ้า"
        # เริ่มตรงหัวเส้น · ผู้พิพากษาสองบรรทัดเว้นหนึ่งบรรทัด · แยกเป็นสองก้อน keep ชั้นบนสุด เส้นลงชื่อกับ (ชื่อ) จึงไม่แยกหน้า
        def sgn(label, name):
            nonlocal tl
            tl += 2 if name else 1
            return ('<div class="sg" style="padding:0;justify-content:flex-start"><span class="sgl" style="width:250pt"></span>'
                    f'<span>{esc(label)}</span></div>'
                    + (f'<div style="width:250pt;text-align:center">({esc(name)})</div>' if name else ""))
        box = '<div style="display:flex;justify-content:flex-end"><div>'
        tail = ('<div class="keep"><div class="noind">ข้าพเจ้าได้ลงลายมือชื่อไว้เป็นสำคัญ</div>' + box
                + sgn(lab[0], sg.get("plaintiff_name")) + sgn(lab[1], sg.get("defendant_name")) + '</div></div></div>'
                + '<div class="keep">' + box + '<div>คู่ความได้ลงชื่อต่อหน้าข้าพเจ้า</div>'
                + sgn("ผู้พิพากษา", sg.get("judge1")) + '<div class="blank"></div>' + sgn("ผู้พิพากษา", sg.get("judge2"))
                + '</div></div></div>')
        tl += 3
    else:
        tail_docx = []
    S["_docx_lead"] = [f'เรื่อง {S.get("subject", "")}',
                       f'ข้าพเจ้า {S.get("declarant", "")} ขอทำสัญญาประนีประนอมยอมความต่อหน้าศาลมีข้อความตามที่จะกล่าวต่อไปนี้']
    S["_docx_body"] = body + tail_docx
    flows["body"] = body_flow(body) + tail
    pg.flow = ("body", t + 3, BOTTOM, {"tail_norule": tl} if tl else {})
    if tl:
        S["_cont_opts"] = {"body": {"tail_norule": tl}}
    pg.turn = True          # (พลิก) เมื่อสัญญาต่อหน้าถัดไป
    seq += [pg, ("cont", "body", "p2")]


def form_witness_statement(S, flows, seq):
    """(๒๑ ทวิ) บันทึกถ้อยคำแทนการซักถามพยาน"""
    w = P_(S["witness"])
    pg = Page("first")
    t = header(pg, S, "(๒๑ ทวิ)", "บันทึกถ้อยคำแทนการ", title2="ซักถามพยาน", mark=False, court_use=True)
    t += 8
    pg.add(row(t, [("t", "๑.  ข้าพเจ้าชื่อ"), ("f", w.get("name", ""), None, "ชื่อพยาน")])); t += ROW
    pg.add(row(t, [("t", "๒.  เกิดวันที่"), ("f", w.get("birth_day", ""), 40, "เกิดวันที่"), ("t", "เดือน"),
                   ("f", w.get("birth_month", ""), None, "เกิดเดือน"), ("t", "พ.ศ."),
                   ("f", w.get("birth_year", ""), 60, "เกิดปี"), ("t", "อายุ"), ("f", w.get("age", ""), 40, "อายุ"),
                   ("t", "ปี")])); t += ROW
    pg.add(row(t, [("t", "๓.  ตำแหน่งหรืออาชีพ"), ("f", w.get("occupation", ""), None, "อาชีพ")])); t += ROW
    pg.add(row(t, [("t", "๔.  ภูมิลำเนา"), ("f", w.get("domicile", ""), None, "ภูมิลำเนา")])); t += ROW
    pg.add(row(t, [("t", "๕.  เกี่ยวพันกับคู่ความ"), ("f", w.get("relation", ""), None, "เกี่ยวพันกับคู่ความ")])); t += ROW
    if S.get("place"):
        pg.add(row(t, [("t", "ทำบันทึกถ้อยคำนี้ที่"), ("f", S.get("place", ""), None, "สถานที่ทำบันทึก")])); t += ROW
    lead = S.get("lead", "ขอยืนยันข้อเท็จจริงหรือความเห็นของข้าพเจ้าต่อศาลแทนการซักถามว่า")
    body = [{"text": lead + " " + S["body"][0], "align": ""}] + list(S["body"][1:]) if S.get("body") else []
    sg = S.get("signers", {})
    lab = S.get("side_labels", ["โจทก์", "จำเลย"])
    tail, tl, tail_docx = "", 0, []
    if S.get("closing") is not False:
        sl = [("พยาน", sg.get("witness_name", w.get("name"))), (lab[0], sg.get("plaintiff_name")), (lab[1], sg.get("defendant_name"))]
        tail_docx = [{"keep": [{"sign": l, "name": n} for l, n in sl]}]
        if any(n and _vis(str(n)) > 26 for _, n in sl):
            # ชื่อยาวเกินช่องใต้เส้นในแถวเดียว: ลงชื่อเรียงลงมาทีละคน (กันชื่อทับกัน)
            body += [{"keep": [{"blank": 1}] + [{"sign": l, "name": n} for l, n in sl]}]
        else:
            # ท้ายแบบตามต้นฉบับ: ลงชื่อ พยาน โจทก์ จำเลย แถวเดียว ไม่มีคำว่า "ลงชื่อ" · (ชื่อ) พิมพ์ใต้เส้นของแต่ละคน
            slot = 'display:flex;align-items:flex-end;gap:3pt;white-space:nowrap'
            line = "".join(f'<span style="{slot}"><span class="sgl" style="width:105pt;min-width:105pt;flex:0 0 105pt"></span>'
                           f'<span>{esc(l)}</span></span>' for l, _ in sl)
            names = "".join(f'<span style="{slot}"><span style="flex:0 0 105pt;display:flex;justify-content:center;font-size:14pt">'
                            f'{"(" + esc(n) + ")" if n else ""}</span><span style="visibility:hidden">{esc(l)}</span></span>'
                            for l, n in sl)
            sgrow = '<div class="sg" style="justify-content:space-between;padding:0 2pt 0 0">'
            has = any(n for _, n in sl)
            tail = ('<div class="keep">' + sgrow + line + "</div>"
                    + (sgrow + names + "</div>" if has else "") + "</div>")
            tl = 2 if has else 1
    S["_docx_lead"] = ([f'๑. ข้าพเจ้าชื่อ {w.get("name", "")}',
                        f'๒. เกิดวันที่ {w.get("birth_day", "")} เดือน{w.get("birth_month", "")} พ.ศ. {w.get("birth_year", "")} '
                        f'อายุ {w.get("age", "")} ปี',
                        f'๓. ตำแหน่งหรืออาชีพ {w.get("occupation", "")}', f'๔. ภูมิลำเนา {w.get("domicile", "")}',
                        f'๕. เกี่ยวพันกับคู่ความ {w.get("relation", "")}']
                       + ([f'ทำบันทึกถ้อยคำนี้ที่ {S["place"]}'] if S.get("place") else []))
    S["_docx_body"] = (body + tail_docx) if tail else body
    flows["body"] = body_flow(body) + tail
    pg.flow = ("body", t + 3, BOTTOM, {"tail_norule": tl} if tl else {})
    if tl:
        S["_cont_opts"] = {"body": {"tail_norule": tl}}
    pg.turn = True          # (พลิก) เมื่อบันทึกถ้อยคำต่อหน้าถัดไป
    seq += [pg, ("cont", "body", "p2")]


IPITC_COURT = "ทรัพย์สินทางปัญญาและการค้าระหว่างประเทศกลาง"
IPITC_URL = "https://ipitc.coj.go.th/th/content/category/detail/id/2704/iid/361283"


def form_ipitc_affidavit(S, flows, seq):
    """แบบของศาลทรัพย์สินทางปัญญาและการค้าระหว่างประเทศกลาง (เว็บศาล · ไม่มีเลขแบบ ไม่มีตราครุฑ)
    บันทึกถ้อยคำยืนยันข้อเท็จจริงหรือความเห็นของพยานแทนการซักถามต่อหน้าศาล — ผังและถ้อยคำคัดตามต้นฉบับของศาล
    หน้า ๒ ขึ้น -๒- ตามแบบ · หน้า ๓ เป็นต้นไป (๔๐ ก.) ตามกติกาของผู้ใช้ · ผู้ให้ถ้อยคำลงชื่อเฉพาะหน้าสุดท้าย (หมายเหตุของศาล)"""
    w = P_(S["witness"]) if S.get("witness") else {"name": ""}
    S["court"] = re.sub(r"^ศาล", "", S.get("court") or IPITC_COURT)
    S["_p2_dash"] = True
    d = S.get("date", {})
    when_made = f'{d.get("day", "")} {d.get("month", "")} พ.ศ. ๒๕{yy(d.get("year", ""))}'.strip() if d.get("day") else ""
    caseno = lambda no, y: (f"{no}/๒๕{yy(y)}" if y else str(no)) if no else ""
    it = S.get("interpreter")              # dict = มีล่าม · False = ไม่ใช้ล่าม (ใส่ขีด) · ไม่ระบุ = เว้นว่าง
    it = it if isinstance(it, dict) else ({"language": "-", "name": "-"} if it is False else {})
    pg = Page("first")
    ctr = f"width:{PT_W}pt;text-align:center"
    pg.add(text_at(40, 0, "<b>บันทึกถ้อยคำยืนยันข้อเท็จจริงหรือความเห็นของพยานแทนการซักถามต่อหน้าศาล</b>", ctr))
    pg.add(row(72, [("t", "คู่ความผู้ส่ง"), ("f", S.get("submitted_by", ""), None, "คู่ความผู้ส่ง")], right=338))
    pg.add(row(72, [("t", "คดีหมายเลขดำที่"), ("f", caseno(S.get("black_no"), S.get("black_year")), None, "คดีหมายเลขดำ")],
               left=352))
    pg.add(row(97, [("t", "คำสั่งอนุญาตของศาลวันที่"), ("f", S.get("permit_date", ""), None, "วันที่ศาลมีคำสั่งอนุญาต")],
               right=338))
    pg.add(row(97, [("t", "คดีหมายเลขแดงที่"), ("f", caseno(S.get("red_no"), S.get("red_year")), None, "คดีหมายเลขแดง")],
               left=352))
    pg.add(text_at(124, 0, f'<b>ศาล{esc(S["court"])}</b>', ctr))
    pg.add(row(150, [("t", "ความ"), ("f", S.get("case_kind", ""), 120, "ความ")], left=238, right=420))
    pl = [P_(x) for x in S.get("plaintiffs", [])] or [{"name": ""}]
    df = [P_(x) for x in S.get("defendants", [])] or [{"name": ""}]
    lab = S.get("side_labels", ["โจทก์", "จำเลย"])
    pg.add(text_at(200, LM + 10, "ระหว่าง"))
    pg.add('<svg class="brace" style="top:174pt;left:146pt" width="20pt" height="76pt" viewBox="0 0 20 92" '
           'preserveAspectRatio="none"><path d="M17 1 C8 1 9 6 9 14 L9 38 C9 44 6 46 2 46 C6 46 9 48 9 54 L9 78 '
           'C9 86 8 91 17 91" fill="none" stroke="#000" stroke-width="1"/></svg>')
    pg.add(row(176, [("f", side_name(pl), None, "ชื่อฝ่ายโจทก์"), ("sp", 8), ("t", lab[0])], left=168))
    pg.add(row(226, [("f", side_name(df), None, "ชื่อฝ่ายจำเลย"), ("sp", 8), ("t", lab[1])], left=168))
    # ตั้งแต่สถานที่ทำบันทึกลงไปอยู่ในเนื้อความบนเส้นไข่ปลา ค่ายาว (ที่อยู่ สถานที่) จึงขึ้นบรรทัดใหม่ได้เหมือนแบบที่เขียนมือ
    val = lambda x, wd: ("V", str(x)) if x else ("S", wd)
    head = dsl_html([
        ("p", ["สถานที่ที่ทำบันทึกถ้อยคำ ", val(S.get("place"), 230)]),
        ("p", ["วัน เดือน ปี ที่ทำบันทึก ", val(when_made, 230)]),
        ("p", ["๑.ชื่อและสกุลผู้ให้ถ้อยคำ ", val(w.get("name"), 300)], "noind"),
        ("p", ["๒.อายุ ", val(w.get("age"), 50), " ปี ", val(w.get("age_months"), 40), " เดือน  อาชีพ ",
               val(w.get("occupation"), 200)], "noind"),
        ("p", ["๓.ที่อยู่ ", val(w.get("address", w.get("domicile")), 380)], "noind"),
        ("p", ["๔. เกี่ยวพันกับคู่ความ ", val(w.get("relation"), 300)], "noind"),
        ("p", ["ขอให้ถ้อยคำยืนยันข้อเท็จจริงหรือความเห็นผ่านล่ามภาษา ", val(it.get("language"), 60), " ชื่อ ",
               val(it.get("name"), 60)])])
    t = 262

    body = list(S.get("body") or [])
    lead = " " * 5 + "ต่อไปว่า"
    if body:
        b0 = body[0] if isinstance(body[0], str) else body[0].get("text", "")
        items = [{"text": lead + " " + b0, "align": "none"}] + body[1:]
    else:
        items = [{"text": lead, "align": "none"}]

    def signb(label, name=None, extra=()):
        nm = esc(name) if name else '<span class="sgl" style="width:130pt;margin-bottom:6pt"></span>'
        col = "margin-left:210pt;width:258pt;height:var(--P);text-align:center"
        h = (f'<div class="sg" style="justify-content:center;padding:0;margin-left:210pt;width:258pt">'
             f'<span>ลงชื่อ</span><span class="sgl"></span></div>'
             f'<div style="{col}">({nm})</div>')
        h += "".join(f'<div style="{col}">{esc(x)}</div>' for x in ([label] if label else []) + list(extra))
        return h

    sg = S.get("signers", {})
    of = sg.get("offeror_role")
    contact = lambda k, lb: (f'<div style="height:var(--P);margin-left:210pt">* {lb} '
                             + (esc(w[k]) if w.get(k) else '<span class="fb" style="width:170pt"></span>') + '</div>')
    tail = ('<div class="blank"></div>' + signb("ผู้ให้ถ้อยคำ", sg.get("witness_name", w.get("name")))
            + contact("phone", "โทร") + contact("email", "อีเมล") + '<div class="blank"></div>'
            + signb("คู่ความฝ่ายที่เสนอบันทึกถ้อยคำ", sg.get("offeror_name"),
                    [of] if of else ["(เช่น โจทก์หรือทนายโจทก์ จำเลยหรือทนายจำเลย)"]))
    if S.get("interpreter") is not False:
        tail += signb("ล่าม", sg.get("interpreter_name", it.get("name") if it.get("name") not in (None, "-") else None))
    tail += '<div class="noind" style="height:var(--P)">* ไม่บังคับ</div>'
    # ย่อหน้าสุดท้ายไปกับส่วนลงชื่อเสมอ ไม่ให้มีหน้าที่มีแต่ลายมือชื่อแยกจากเนื้อความ
    flows["body"] = (head + body_flow(items[:-1]) + '<div class="keep">' + body_flow(items[-1:])
                     + tail + "</div>")
    tl = tail.count("height:var(--P)") + tail.count('class="blank"') + tail.count('class="sg"')
    pg.flow = ("body", t + 2, BOTTOM, {"rule": "dotted", "tail_norule": tl})
    S["_cont_opts"] = {"body": {"rule": "dotted", "tail_norule": tl}}

    head = [f'คู่ความผู้ส่ง {S.get("submitted_by", "")}'.strip(),
            f'คำสั่งอนุญาตของศาลวันที่ {S.get("permit_date", "")}'.strip(),
            f'สถานที่ที่ทำบันทึกถ้อยคำ {S.get("place", "")}'.strip(),
            f"วัน เดือน ปี ที่ทำบันทึก {when_made}".strip(),
            f'๑. ชื่อและสกุลผู้ให้ถ้อยคำ {w.get("name", "")}'.strip(),
            f'๒. อายุ {w.get("age", "…")} ปี {w.get("age_months", "…")} เดือน อาชีพ {w.get("occupation", "")}'.strip(),
            f'๓. ที่อยู่ {w.get("address", w.get("domicile", ""))}'.strip(),
            f'๔. เกี่ยวพันกับคู่ความ {w.get("relation", "")}'.strip(),
            f'ขอให้ถ้อยคำยืนยันข้อเท็จจริงหรือความเห็นผ่านล่ามภาษา {it.get("language", "…")} ชื่อ {it.get("name", "…")}']
    dsign = [{"blank": 1}, {"sign": "ผู้ให้ถ้อยคำ", "name": sg.get("witness_name", w.get("name"))},
             {"text": f'* โทร {w.get("phone", "")}', "align": "right"},
             {"text": f'* อีเมล {w.get("email", "")}', "align": "right"},
             {"sign": "คู่ความฝ่ายที่เสนอบันทึกถ้อยคำ", "name": sg.get("offeror_name")},
             {"text": of or "(เช่น โจทก์หรือทนายโจทก์ จำเลยหรือทนายจำเลย)", "align": "right"}]
    if S.get("interpreter") is not False:
        dsign.append({"sign": "ล่าม", "name": sg.get("interpreter_name")})
    S["_docx_body"] = ([{"text": x, "align": "none"} for x in head] + [{"text": "ต่อไปว่า", "align": "none"}]
                       + list(S.get("body") or []) + dsign + [{"text": "* ไม่บังคับ", "align": "none"}])
    seq += [pg, ("cont", "body", "p2")]


def form_bail_contract(S, flows, seq):
    """(๕๘) สัญญาประกัน"""
    su = with_default(S["surety"])
    S.setdefault("case_kind", "อาญา")
    S.setdefault("side_labels", ["ผู้ร้อง/โจทก์", "ผู้ต้องหา/จำเลย"])
    pg = Page("first")
    t = header(pg, S, "(๕๘)", "สัญญาประกัน")
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", su.get("name", ""), None, "ผู้ประกัน"), ("t", "ผู้ประกัน")], left=120)); t += 22
    pg.add(row(t, [("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", su.get("id", ""))])); t += 22
    pg.add(text_at(t, LM, "ขอทำสัญญาประกันให้ไว้ต่อศาล ดังนี้")); t += 22
    g = lambda k, d="": S.get(k, d)
    items = [
        f'ข้อ ๑. ข้าพเจ้าสัญญารับประกันตัว [[{g("accused_name")}]] {S.get("accused_label", "ผู้ต้องหา/จำเลย")} '
        f'ในคดีเรื่องนี้เพื่อให้ศาลปล่อยชั่วคราวจนกว่าข้าพเจ้าได้นำบุคคลดังกล่าว มอบตัวต่อศาล และศาลสั่งให้ถอนประกัน หรือปล่อยตัวไป',
        f'ข้อ ๒. ในระหว่างประกันนี้ ข้าพเจ้าและ/หรือผู้ที่ได้รับการปล่อยชั่วคราวจะปฏิบัติตามคำสั่งศาล '
        f'โดยจะมารายงานตัวตามนัดหรือหมายเรียกของศาลทุกครั้ง มิฉะนั้น ข้าพเจ้ายอมรับผิดใช้เงินจำนวน '
        f'[[{g("penalty_baht")}]] บาท ([[{g("penalty_text")}]]) ให้แก่ศาลจนครบ',
        f'ข้อ ๓. ข้าพเจ้าขอวาง {g("collateral")}'
        + (f' และ/หรือเงินสด [[{g("cash_baht") or "." * 16}]] บาท ([[{g("cash_text") or "." * 30}]])')
        + ' ไว้เป็นหลักประกันต่อศาล',
        'ข้อ ๔. ข้าพเจ้าจะมาศาลตามนัดทุกนัด ถ้าไม่มาให้ถือว่าทราบคำสั่งของศาลในแต่ละนัดแล้ว',
        'ข้อ ๕. หากข้าพเจ้าผิดสัญญา ศาลมีอำนาจบังคับข้าพเจ้าให้ใช้เบี้ยปรับเต็มตามจำนวนในสัญญานี้ '
        'แล้วบังคับคดีเอาแก่ทรัพย์สินทั้งหลายของข้าพเจ้าใช้เบี้ยปรับนั้น ตลอดจนค่าฤชาธรรมเนียมและค่าเสียหายทั้งปวงอันเกี่ยวแก่การนี้',
    ]
    body = [{"text": x} for x in items] + list(S.get("extra_body", []))
    S["_docx_lead"] = [f'ข้าพเจ้า {person_text(su, "ผู้ประกัน")} ขอทำสัญญาประกันให้ไว้ต่อศาล ดังนี้']
    sl = [("ผู้ประกัน", S.get("signer_name", su.get("name"))), ("พยาน", S.get("witness1")), ("พยาน", S.get("witness2"))]
    S["_docx_body"] = body + [{"keep": [{"sign": l, "name": n} for l, n in sl]}]
    # ต้นฉบับ: สัญญาจบในหน้าเดียว (คำสั่งอยู่ด้านหลัง) เนื้อความไม่มีเส้นบรรทัด ระยะบรรทัดชิด · ลงชื่อ ๓ บรรทัดชิดขวา ไม่มีคำว่า "ลงชื่อ"
    # (ชื่อ) พิมพ์ตัวเล็กชิดใต้เส้น · ก้อนลงชื่อสูงเป็นจำนวนเต็มบรรทัด (๕ บรรทัดเมื่อมีชื่อ ๓ บรรทัดเมื่อไม่มี)
    has = any(n for _, n in sl)
    tail = f'<div class="keep" style="height:calc(var(--P) * {5 if has else 3});overflow:hidden">'
    for l, n in sl:
        tail += ('<div class="sg" style="padding:0;justify-content:flex-end"><span class="sgl" style="width:170pt"></span>'
                 f'<span style="flex:0 0 52pt">{esc(l)}</span></div>')
        if has:
            tail += ('<div style="height:11pt;margin-top:-7pt;padding-right:56pt;text-align:right"><span style="display:inline-block;'
                     f'width:170pt;text-align:center;font-size:13pt;line-height:15pt;white-space:nowrap">{"(" + esc(n) + ")" if n else ""}</span></div>')
    tail += "</div>"
    flows["body"] = body_flow(body) + tail
    pg.flow = ("body", t + 2, 820, {"pitch": 22, "rule": None})
    S["_cont_opts"] = {"body": {"pitch": 22, "rule": None}}     # ยาวเกินหน้าเดียวจริง ๆ จึงต่อหน้า ๒ ก่อนหน้าคำสั่ง
    seq += [pg, ("cont", "body", "p2"), bail_order_page(S)]


def bail_order_page(S):
    """หน้าคำสั่งศาลท้าย (๕๘) — ศาลกรอก สคริปต์พิมพ์แบบไว้ให้ครบชุด"""
    pg = Page("order")
    pg.add(text_at(110, 0, "<b>คำสั่ง</b>", f"width:{PT_W}pt;text-align:center"))
    pg.add(row(140, [("t", "อนุญาตให้"), ("f", "", None, "")], left=150))
    pg.add(text_at(165, LM, "เป็นผู้ประกันตามสัญญานี้"))
    pg.add(row(190, [("t", "วันที่"), ("f", "", 50, ""), ("t", "เดือน"), ("f", "", 130, ""),
                     ("t", "พุทธศักราช ๒๕"), ("f", "", 60, "")], left=150, right=480))
    pg.add(sigline(250, 330, 470, "ผู้พิพากษา", prefix=None))
    pg.add(text_at(390, 0, "รับทราบคำสั่งศาลและกำหนดนัดรายงานตัวแล้ว", f"width:{PT_W}pt;text-align:center"))
    pg.add(row(440, [("t", "นัด"), ("f", "", 210, ""), ("t", "ในวันที่"), ("f", "", None, "")], left=150))
    # เส้นสั้นลงให้คำท้ายเส้นไม่ทับเส้นถัดไปและไม่เลยขอบขวาของแบบ (RM)
    pg.add(sigline(520, 85, 215, S.get("accused_label", "ผู้ต้องหา / จำเลย"), prefix=None)
           + sigline(520, 330, 495, "ผู้ประกัน", prefix=None))
    return pg


BAIL_STAGES = ["สอบสวน", "พิจารณา", "อุทธรณ์/ฎีกา"]


def form_bail_request(S, flows, seq):
    """(๗) คำร้องขอปล่อยชั่วคราว ชั้นสอบสวน/พิจารณา/อุทธรณ์/ฎีกา (แบบ ๕๗)"""
    f = with_default(S["filer"])
    lab = S.get("filer_label", "ผู้ต้องหา/จำเลย")
    pg = Page("first")
    S.setdefault("case_kind", "อาญา")
    S.setdefault("side_labels", ["ผู้ร้อง/โจทก์", "ผู้ต้องหา/จำเลย"])
    t = header(pg, S, "(๗)", "คำร้องขอปล่อยชั่วคราว", title2="ชั้นสอบสวน/พิจารณา/อุทธรณ์/ฎีกา")
    R = 21
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", f.get("name", ""), None, "ข้าพเจ้า"), ("t", lab)], left=120)); t += R
    pg.add(text_at(t, LM, "ขอยื่นคำร้องขอให้ศาลปล่อยชั่วคราว มีข้อความตามที่จะกล่าวต่อไปนี้")); t += R
    stage = S.get("stage", "")
    seg = [("h", "ข้อ ๑. ข้าพเจ้าประสงค์ขอให้ปล่อยชั่วคราวในชั้น")]
    for sname in BAIL_STAGES:
        seg += [("sp", 6), ("h", cb(stage == sname)), ("sp", 3), ("h", esc(sname))]
    pg.add(row(t, seg, left=LM + 36, right=RM)); t += R
    rel = [P_(x) for x in S.get("relatives", [])]
    if len(rel) > 2:
        raise SystemExit(f"แบบ (๕๗) มีช่องญาติหรือบุคคลที่สามารถติดต่อได้ ๒ คน — relatives ใส่มา {len(rel)} คน "
                         "คนที่เกินจะไม่ปรากฏในแบบ ให้เลือก ๒ คน หรือระบุคนที่เหลือในเนื้อคำร้อง")
    pg.add(row(t, [("h", cb(bool(rel))), ("sp", 4), ("h", "โดยมีญาติหรือบุคคลที่สามารถติดต่อได้ ดังนี้")])); t += R
    for i in range(2):
        r = rel[i] if i < len(rel) else {}
        pg.add(row(t, [("t", f"{th(i + 1)}. ชื่อ"), ("f", r.get("name", ""), None, f"ญาติ{i+1}.ชื่อ"),
                       ("t", "เกี่ยวข้องเป็น"), ("f", r.get("relation", ""), 120, f"ญาติ{i+1}.เกี่ยวข้อง")],
                   left=LM + 36)); t += R
        pg.add(row(t, [("t", "หมายเลขโทรศัพท์"), ("f", r.get("phone", ""), None, f"ญาติ{i+1}.โทรศัพท์")])); t += R
    pg.add(row(t, [("h", cb(S.get("agree_conditions", True))), ("sp", 4),
                   ("h", "ข้าพเจ้ายินยอมปฏิบัติตามคำสั่งหรือเงื่อนไขใด ๆ ของศาลเพื่อป้องกันการหลบหนี หรือเหตุอันตราย หรือความ")]))
    t += R
    pg.add(text_at(t, LM, "เสียหายที่อาจเกิดขึ้นจากการปล่อยชั่วคราว รวมถึงการใช้มาตรการกำกับดูแลผู้ถูกปล่อยชั่วคราว")); t += R + 5
    pg.add(row(t, [("h", cb(S.get("agree_em", False))), ("sp", 4),
                   ("h", "ข้าพเจ้ายินยอมใช้อุปกรณ์อิเล็กทรอนิกส์สำหรับติดตามตัว (EM) ในระหว่างปล่อยชั่วคราว")])); t += R
    body = list(S.get("body", []))
    mark = lambda on: "[X]" if on else "[  ]"
    dx = [{"text": f'ข้าพเจ้า {f.get("name", "")} {lab} ขอยื่นคำร้องขอให้ศาลปล่อยชั่วคราว มีข้อความตามที่จะกล่าวต่อไปนี้'},
          {"text": "ข้อ ๑. ข้าพเจ้าประสงค์ขอให้ปล่อยชั่วคราวในชั้น "
                   + "  ".join(f"{mark(stage == x)} {x}" for x in BAIL_STAGES)}]
    if rel:
        dx.append({"text": "โดยมีญาติหรือบุคคลที่สามารถติดต่อได้ ดังนี้"})
        for i, r in enumerate(rel, 1):
            dx.append({"text": f'{th(i)}. ชื่อ {r.get("name", "")} เกี่ยวข้องเป็น {r.get("relation", "")} '
                               f'หมายเลขโทรศัพท์ {r.get("phone", "")}'})
    dx.append({"text": f'{mark(S.get("agree_conditions", True))} ข้าพเจ้ายินยอมปฏิบัติตามคำสั่งหรือเงื่อนไขใด ๆ ของศาล'
                       'เพื่อป้องกันการหลบหนี หรือเหตุอันตราย หรือความเสียหายที่อาจเกิดขึ้นจากการปล่อยชั่วคราว '
                       'รวมถึงการใช้มาตรการกำกับดูแลผู้ถูกปล่อยชั่วคราว'})
    dx.append({"text": f'{mark(S.get("agree_em", False))} ข้าพเจ้ายินยอมใช้อุปกรณ์อิเล็กทรอนิกส์สำหรับติดตามตัว (EM) '
                       'ในระหว่างปล่อยชั่วคราว'})
    dx += body + [{"text": "ขอประทานศาลได้โปรดพิจารณาคำร้องนี้ด้วย"},
                  {"text": "ควรมิควรแล้วแต่จะโปรด", "align": "center"},
                  {"sign": S.get("signer_label", lab), "name": S.get("signer_name")}]
    if S.get("data_sheet", True):
        dx += bail_data_docx(S, lab)
    S["_docx_body"] = dx
    flows["body"] = body_flow(body) if body else ""
    if body:
        pg.flow = ("body", t + 4, 580)
        t = 580
    pg.add(text_at(t + 10, LM, "ขอประทานศาลได้โปรดพิจารณาคำร้องนี้ด้วย", "text-indent:72pt"))
    pg.add(text_at(t + 38, 0, "ควรมิควรแล้วแต่จะโปรด", f"width:{PT_W}pt;text-align:center"))
    # เว้นที่ลงลายมือชื่อใต้ "ควรมิควรแล้วแต่จะโปรด" ตามต้นฉบับ (๕๗) และเลื่อนหมายเหตุท้ายหน้าลงรับ
    pg.add(sigline(t + 102, 300, 470, S.get("signer_label", lab), S.get("signer_name"), prefix="ลงชื่อ"))
    first_page_footer(pg, esc(lab), top=724, dashed=True, note="ข้าพเจ้ารอฟังคำสั่งอยู่ ถ้าไม่รอถือว่าทราบแล้ว")
    seq.append(pg)
    if body:
        seq.append(("cont", "body", "p2"))
    if S.get("court_order_page", True):
        seq.append(bail_order_sheet(S))
    if S.get("data_sheet", True):
        seq.append(bail_data_sheet(S))


def _jl(top, left, right, html, extra=""):
    """บรรทัดถ้อยคำแบบที่ตัดบรรทัดตามต้นฉบับ — กระจายเต็มบรรทัด"""
    return (f'<div class="tx jl" style="top:{top}pt;left:{left}pt;width:{right - left}pt;{extra}">{html}</div>')


def bail_order_sheet(S):
    """หน้า ๒ ของแบบ (๕๗) ฉบับปรับปรุง — คำสั่งปล่อยชั่วคราวของผู้ต้องหา/จำเลย (ศาลกรอก พิมพ์เปล่าเสมอ)
    ถ้อยคำและการตัดบรรทัดตามแบบของสำนักงานศาลยุติธรรม · ตัวอักษร ๑๔ pt เพราะแบบหน้าเดียวยาว"""
    pg = Page("order sm")
    lab = esc(S.get("filer_label", "ผู้ต้องหา/จำเลย"))
    R, L0, L1, L2, RR = 18.5, 72, 92, 150, RM
    pg.add(text_at(30, 0, f"<b>คำสั่งปล่อยชั่วคราวของ{lab}</b>", f"width:{PT_W}pt;text-align:center"))
    t = 50
    box = lambda: ("h", cb(False, 10))
    pg.add(row(t, [box(), ("sp", 4), ("h", "พิเคราะห์แล้ว อนุญาตให้ปล่อยชั่วคราวระหว่างสอบสวน/พิจารณา/อุทธรณ์/ฎีกา โดย")], left=L0)); t += R
    pg.add(row(t, [box(), ("sp", 4), ("h", f"<b>ไม่มีประกัน</b> ให้{lab} สาบาน/ปฏิญาณตนว่าจะมาศาลตามนัดหรือหมายเรียก")], left=L1)); t += R
    pg.add(row(t, [box(), ("sp", 4), ("h", f"<b>กำหนดเงื่อนไข</b>ให้{lab} ปฏิบัติในระหว่างปล่อยชั่วคราว ดังนี้")], left=L1)); t += R
    for i in range(3):
        pg.add(row(t, [("t", f"{th(i + 1)}."), ("f", "", None, "")], left=L2 - 20, cls="dot")); t += R
    pg.add(row(t, [box(), ("sp", 4), ("h", "<b>ให้แต่งตั้ง</b>"), ("f", "", 150, ""),
                   ("h", "<b>เป็นผู้กำกับดูแลผู้ถูกปล่อยชั่วคราว</b>* โดยให้")], left=L1, cls="dot")); t += R
    pg.add(text_at(t, L0, "มีหน้าที่ดังต่อไปนี้")); t += R
    pg.add(text_at(t, L2, "(&nbsp;&nbsp;&nbsp;) สอดส่องดูแลให้ปฏิบัติตามคำสั่งหรือเงื่อนไขที่ศาลกำหนด")); t += R
    pg.add(_jl(t, L2, RR, f"(&nbsp;&nbsp;&nbsp;) รับรายงานตัวแทนศาล โดยให้{lab} ไปรายงานตัวต่อผู้กำกับดูแลผู้ถูกปล่อยชั่วคราวทุก")); t += R
    pg.add(row(t, [("f", "", 40, ""), ("t", "วัน และให้มารายงานตัวต่อศาลในวันครบกำหนดฝากขังครั้งสุดท้าย หรือในวันที่"),
                   ("f", "", None, "")], left=L0, cls="dot")); t += R
    pg.add(text_at(t, L2, "(&nbsp;&nbsp;&nbsp;) ให้คำปรึกษา")); t += R
    pg.add(text_at(t, L2 + 20, "มีหนังสือแจ้งคำสั่งให้ผู้กำกับดูแลผู้ถูกปล่อยชั่วคราวทราบ")); t += R
    pg.add(row(t, [box(), ("sp", 4), ("h", "<b>มีประกันแต่ไม่ต้องวางหลักประกัน</b> ให้"), ("f", "", 110, ""),
                   ("t", "ทำสัญญาประกันในวงเงิน"), ("f", "", None, ""), ("t", "บาท")], left=L1, cls="dot")); t += R
    pg.add(row(t, [box(), ("sp", 4), ("h", "<b>ติดอุปกรณ์อิเล็กทรอนิกส์สำหรับติดตามตัว (EM)</b> โดยกำหนดเงื่อนไข"),
                   ("f", "", None, "")], left=L1, cls="dot")); t += R
    pg.add(row(t, [("f", "", None, "")], left=L0, cls="dot")); t += R
    pg.add(row(t, [box(), ("sp", 4), ("h", "<b>มีประกันและมีเหตุจำเป็นให้เรียกหลักประกัน</b> ตีราคาประกันในวงเงิน"),
                   ("f", "", None, ""), ("t", "บาท และ")], left=L1, cls="dot")); t += R
    pg.add(row(t, [("t", "วางหลักประกัน เต็มวงเงินประกัน/บางส่วนของวงเงินประกันเป็นเงิน"), ("f", "", None, ""),
                   ("t", "บาท ให้ทำสัญญาประกัน")], left=L0, cls="dot")); t += R
    pg.add(text_at(t, L0, "และวางหลักประกันตามคำสั่งศาลก่อนปล่อยตัว หากไม่ดำเนินการ ให้หมายขัง")); t += R
    pg.add(row(t, [box(), ("sp", 4), ("h", "<b>มีประกันและมีเหตุจำเป็นให้เรียกหลักประกัน</b> ตีราคาประกันในวงเงิน"),
                   ("f", "", None, ""), ("t", "บาท แต่ตาม")], left=L1, cls="dot")); t += R
    pg.add(row(t, [("h", f"คำร้องปรากฏว่า {lab} ไม่สามารถเสนอหลักประกันได้ทันในวันนี้ / {lab} มี"), ("f", "", None, ""),
                   ("t", "เป็น")], left=L0, cls="dot")); t += R
    pg.add(row(t, [("t", "หลักประกันในวันนี้เพียง"), ("f", "", None, ""),
                   ("t", "บาท จึงให้ทำสัญญาประกันและยึดหลักประกันดังกล่าวไว้ แต่หลักประกันที่ขาด")], left=L0, cls="dot")); t += R
    pg.add(_jl(t, L0, RR, f"อยู่มีจำนวนไม่มากและ{lab} ไม่มีพฤติการณ์หลบหนี จึงอนุญาตให้ปล่อยชั่วคราวไปพลางก่อน ให้{lab}")); t += R
    pg.add(row(t, [("t", "นำหลักประกันส่วนที่เหลือมาวางศาลให้ครบภายใน"), ("f", "", 50, ""),
                   ("t", "วัน นับแต่วันนี้ มิฉะนั้นถือว่าผิดสัญญาประกัน")], left=L0, cls="dot")); t += R
    pg.add(row(t, [box(), ("sp", 4), ("h", f"{lab} เป็นชาวต่างประเทศและยินยอมส่งมอบหนังสือเดินทางหรือเอกสารใช้แทนหนังสือเดินทาง")],
               left=L1)); t += R
    pg.add(_jl(t, L0, RR, f"ไว้ต่อศาล จึงให้มอบสำเนาหนังสือเดินทางหรือเอกสารใช้แทนหนังสือเดินทางแก่{lab} ไว้แทนและกำหนด")); t += R
    pg.add(_jl(t, L0, RR, "เงื่อนไขห้ามเดินทางออกนอกราชอาณาจักร เว้นแต่ได้รับอนุญาตจากศาล ก่อนปล่อยตัวให้มีหนังสือแจ้งสำนักงานตรวจ")); t += R
    pg.add(text_at(t, L0, "คนเข้าเมืองทราบ")); t += R
    pg.add(row(t, [box(), ("sp", 4), ("t", "อื่น ๆ (ระบุ)"), ("f", "", None, "")], left=L1, cls="dot")); t += R + 4
    pg.add(row(t, [("h", cb(False, 11)), ("sp", 4), ("h", "<b>ไม่อนุญาตให้ปล่อยชั่วคราว</b> เนื่องจาก"), ("f", "", None, "")],
               left=L1, cls="dot")); t += R
    for _ in range(2):
        pg.add(row(t, [("f", "", None, "")], left=L0, cls="dot")); t += R
    pg.add(_jl(t, L0, RR, f"<b>ให้ยกคำร้องขอปล่อยชั่วคราว หมายขัง</b> แจ้งคำสั่งพร้อมเหตุผลเป็นหนังสือให้{lab}/ผู้ร้องขอประกัน ทราบ")); t += R
    pg.add(text_at(t, L0, "โดยเร็ว")); t += R + 10
    pg.add(f'<div class="frame" style="top:{t}pt;left:{L0}pt;width:200pt;height:78pt;border-top:.6pt solid #000"></div>')
    pg.add(text_at(t + 2, L0 + 12, "ทราบคำสั่งแล้ว"))
    pg.add(sigline(t + 40, L0 + 26, L0 + 120, "ผู้ร้องขอประกัน", prefix=None))
    pg.add(sigline(t + 62, L0 + 26, L0 + 120, S.get("filer_label", "ผู้ต้องหา/จำเลย"), prefix=None))
    pg.add(sigline(t + 40, 360, 490, "ผู้พิพากษา", prefix=None))
    pg.add(text_at(t + 84, L0, "*ถ้ายังไม่ได้กำหนดตัวผู้กำกับดูแลผู้ถูกปล่อยชั่วคราว ให้ระบุในภายหลัง"))
    return pg


BAIL_TITLES = ("นาย", "นาง", "นางสาว")


def _title_name(name):
    """แยกคำนำหน้า นาย/นาง/นางสาว ออกจากชื่อ — คืน (html ป้ายที่ขีดฆ่าคำนำหน้าที่ไม่ใช้, ชื่อที่เหลือ)"""
    name = (name or "").strip()
    used = next((x for x in ("นางสาว", "นาย", "นาง") if name.startswith(x)), None)
    if not used:
        return "นาย/นาง/นางสาว", name
    parts = [x if x == used else f"<s>{x}</s>" for x in BAIL_TITLES]
    return "/".join(parts), name[len(used):].strip()


def bail_data_docx(S, lab):
    """แบบกรอกข้อมูล (หน้า ๓ ของ (๕๗)) ในร่าง Word — ช่องที่ไม่มีค่าเป็นจุดไข่ปลา"""
    d = lambda v, n=20: v if str(v or "").strip() else "." * n

    def adr(p, head):
        p = p or {}
        return [{"text": f'{head}เลขที่ {d(p.get("house_no"), 10)} หมู่ที่ {d(p.get("moo"), 6)} ซอย {d(p.get("soi"))} '
                         f'ถนน {d(p.get("road"))}', "align": "left"},
                {"text": f'ตำบล/แขวง {d(p.get("subdistrict"))} อำเภอ/เขต {d(p.get("district"))} '
                         f'จังหวัด {d(p.get("province"))} รหัสไปรษณีย์ {d(p.get("postcode"), 10)}', "align": "left"}]

    def per(p, head, extra):
        p = P_(p)
        tl, nm = _title_name(p.get("name", ""))
        tl = re.sub(r"<s>.*?</s>/?", "", tl).strip("/")
        out = [{"text": f"**{head}**", "align": "left"},
               {"text": f"ชื่อ-นามสกุล {tl}{nm}" if "/" not in tl else f"ชื่อ-นามสกุล {tl} {d(nm, 40)}", "align": "left"},
               {"text": f'เลขประจำตัวประชาชน {d(p.get("id"), 30)}', "align": "left"},
               {"text": f'หมายเลขโทรศัพท์เคลื่อนที่ {d(p.get("phone"))} ID Line {d(p.get("line"))} (จำเป็นต้องกรอก หากมี)',
                "align": "left"}]
        out += adr(p, "ที่อยู่ปัจจุบัน") + adr(p.get("reg_address"), "ที่อยู่ตามทะเบียนราษฎร์")
        out += [{"text": f"{lb} {d(p.get(k))}", "align": "left"} for k, lb in extra]
        return out

    out = [{"text": "", "align": "none"}, {"text": f"**แบบกรอกข้อมูลของ{lab}**", "align": "center"}]
    out += per(S.get("filer"), f"ข้อมูล {lab}", [("education", "ระดับการศึกษา"), ("occupation", "อาชีพ")])
    rel = list(S.get("relatives", []))
    for i in range(2):
        out += per(rel[i] if i < len(rel) else {}, f"บุคคลที่สามารถติดต่อได้ที่ {th(i + 1)}", [("relation", "เกี่ยวข้องเป็น")])
    return out


def bail_data_sheet(S):
    """หน้า ๓ ของแบบ (๕๗) ฉบับปรับปรุง — แบบกรอกข้อมูลของผู้ต้องหา/จำเลย และบุคคลที่ติดต่อได้ ๒ คน
    ค่าจาก filer และ relatives · ข้อมูลที่ไม่ได้ให้เว้นว่างไว้เขียนเอง ห้ามเติมเอง"""
    pg = Page("order sm")
    lab = S.get("filer_label", "ผู้ต้องหา/จำเลย")
    R, L0 = 18.6, 72
    pg.add(text_at(34, 0, f"<b>แบบกรอกข้อมูลของ{esc(lab)}</b>", f"width:{PT_W}pt;text-align:center"))
    t = 64
    fv = lambda p, k, w, nm: ("f", (p or {}).get(k, ""), w, nm)

    def addr(p, head, nm):
        nonlocal t
        p = p or {}
        pg.add(row(t, [("t", f"{head}เลขที่"), fv(p, "house_no", 70, nm + ".เลขที่"), ("t", "หมู่ที่"), fv(p, "moo", 35, nm + ".หมู่"),
                       ("t", "ซอย"), fv(p, "soi", 100, nm + ".ซอย"), ("t", "ถนน"), fv(p, "road", None, nm + ".ถนน")],
                   left=L0, cls="dot")); t += R
        pg.add(row(t, [("t", "ตำบล/แขวง"), fv(p, "subdistrict", 105, nm + ".ตำบล"), ("t", "อำเภอ/เขต"),
                       fv(p, "district", 105, nm + ".อำเภอ"), ("t", "จังหวัด"), fv(p, "province", None, nm + ".จังหวัด")],
                   left=L0, cls="dot")); t += R
        pg.add(row(t, [("t", "รหัสไปรษณีย์"), fv(p, "postcode", 110, nm + ".รหัสไปรษณีย์")], left=L0, right=L0 + 190,
                   cls="dot")); t += R

    def person(p, head, nm, extra):
        nonlocal t
        p = P_(p)
        pg.add(text_at(t, L0, f"<b>{esc(head)}</b>")); t += R
        tl, name = _title_name(p.get("name", ""))
        pg.add(row(t, [("h", f"ชื่อ-นามสกุล {tl}"), ("f", name, None, nm + ".ชื่อ")], left=L0, cls="dot")); t += R
        pg.add(row(t, [("t", "เลขประจำตัวประชาชน"), fv(p, "id", None, nm + ".เลขประจำตัว")], left=L0, cls="dot")); t += R
        pg.add(row(t, [("t", "หมายเลขโทรศัพท์เคลื่อนที่"), fv(p, "phone", 120, nm + ".โทรศัพท์"), ("t", "ID Line"),
                       fv(p, "line", None, nm + ".ไลน์"), ("t", "(จำเป็นต้องกรอก หากมี)")], left=L0, cls="dot")); t += R
        addr(p, "ที่อยู่ปัจจุบัน", nm + ".ปัจจุบัน")
        addr(p.get("reg_address"), "ที่อยู่ตามทะเบียนราษฎร์", nm + ".ทะเบียนราษฎร์")
        for k, label, w in extra:
            pg.add(row(t, [("t", label), fv(p, k, 150, nm + "." + label)], left=L0, right=L0 + 230, cls="dot")); t += R
        t += R * 0.9

    person(S.get("filer"), f"ข้อมูล {lab}", "ผู้ต้องหา", [("education", "ระดับการศึกษา", 0), ("occupation", "อาชีพ", 0)])
    rel = list(S.get("relatives", []))
    for i in range(2):
        person(rel[i] if i < len(rel) else {}, f"บุคคลที่สามารถติดต่อได้ที่ {th(i + 1)}", f"ผู้ติดต่อ{i + 1}",
               [("relation", "เกี่ยวข้องเป็น", 0)])
    return pg


PCOLS = [50, 152, 53, 76, 53, 84]     # รวม 468 pt = RM - LM (เดิมรวม 474 หัวตารางกว้างกว่าตัวตาราง ข้อความเหลื่อมเส้น)


def property_flow(items):
    out = []
    for i, it in enumerate(items, 1):
        it = P_(it)
        cells = [th(it.get("no", i)), rich(it.get("name", "")), rich(it.get("qty", "")),
                 rich(it.get("baht", "")), rich(it.get("satang", "")), rich(it.get("note", ""))]
        out.append('<div class="keep wr">' + "".join(
            f'<div class="wc wc{j}" style="width:{wd}pt">{c}</div>' for j, (wd, c) in enumerate(zip(PCOLS, cells))) + "</div>")
    return "".join(out)


def property_total_box():
    """แถว รวม ท้ายตาราง (๘) — อยู่ในกรอบเดียวกับตาราง มีเส้นแบ่งช่อง บาท สตางค์ หมายเหตุ ตามแบบ"""
    h = (f'<div class="frame" style="top:700pt;left:{LM}pt;width:{RM-LM}pt;height:32pt;border-top:.6pt solid #000"></div>'
         + text_at(702, LM + 8, "<b>รวม</b>"))
    for k in (3, 4, 5):
        h += f'<div class="vl" style="top:700pt;left:{LM + sum(PCOLS[:k])}pt;height:32pt;bottom:auto"></div>'
    return h


def property_total_values(S):
    return (text_at(702, LM + sum(PCOLS[:3]), esc(th_text(S.get("total_baht", ""))), f"width:{PCOLS[3]}pt;text-align:center")
            + text_at(702, LM + sum(PCOLS[:4]), esc(th_text(S.get("total_satang", ""))), f"width:{PCOLS[4]}pt;text-align:center"))


def property_head(pg, top):
    """หัวตาราง (๘): ชั้นบน อันดับ | รายการ | จำนวน | ราคา (คร่อม ๒ ช่อง) | หมายเหตุ · ชั้นล่าง บาท | สตางค์"""
    x = LM
    h = ""
    for i, (w, l) in enumerate(zip(PCOLS, ["อันดับ", "รายการ", "จำนวน", "บาท", "สตางค์", "หมายเหตุ"])):
        if i in (3, 4):
            h += f'<div class="th" style="top:{top+22}pt;left:{x}pt;width:{w}pt;height:22pt">{l}</div>'
        else:
            h += f'<div class="th" style="top:{top}pt;left:{x}pt;width:{w}pt;height:44pt">{l}</div>'
        x += w
    xp = LM + sum(PCOLS[:3])
    h += f'<div class="th" style="top:{top}pt;left:{xp}pt;width:{PCOLS[3]+PCOLS[4]}pt;height:22pt;border-bottom:none">ราคา</div>'
    pg.add(h)
    return top + 44


def form_property_list(S, flows, seq):
    """(๘) บัญชีทรัพย์"""
    pg = Page("first")
    items = S.get("items", [])
    pg.add(circle(68, 86) + text_at(62, 112, "(๘)"))
    pg.add(f'<img class="garuda" src="{GARUDA}" style="top:58pt;left:266pt;width:62pt">')
    pg.add(row(122, [("t", "คดีหมายเลขดำที่"), ("f", S.get("black_no", ""), 70, "คดีหมายเลขดำ"), ("t", "/๒๕"),
                     ("f", yy(S.get("black_year", "")), None, "ปีคดีดำ")], left=360))
    pg.add(row(149, [("t", "คดีหมายเลขแดงที่"), ("f", S.get("red_no", ""), 70, "คดีหมายเลขแดง"), ("t", "/๒๕"),
                     ("f", yy(S.get("red_year", "")), None, "ปีคดีแดง")], left=353))
    pg.add(text_at(176, 0, S.get("title", "บัญชีทรัพย์"), f"width:{PT_W}pt;text-align:center"))
    top = property_head(pg, 200)
    flows["prop"] = property_flow(items)
    pg.flow = ("prop", top, 700, {"cols": PCOLS, "frame": True, "pitch": float(S.get("row_pitch_pt", 32))})
    pg.add(property_total_box())
    try:        # สคริปต์ไม่บวกยอดให้ แต่เตือนเมื่อยอดรวมที่ใส่มาไม่ตรงผลบวกของรายการ (อ่านเลขได้ครบทุกรายการเท่านั้น)
        num = lambda v: int(re.sub(r"[,\s]", "", str(v or "0").translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")).replace("-", "0")) or 0)
        tot = sum(num(P_(i).get("baht")) * 100 + num(P_(i).get("satang")) for i in items)
        if items and S.get("total_baht") and tot != num(S.get("total_baht")) * 100 + num(S.get("total_satang")):
            print(f"หมายเหตุ: ยอดรวมที่ใส่มา ({S.get('total_baht')} บาท {S.get('total_satang', '-')} สตางค์) ไม่ตรงกับผลบวกของรายการ "
                  f"({th(format(tot // 100, ','))} บาท {th(tot % 100)} สตางค์) — ตรวจก่อนใช้")
    except ValueError:
        pass
    pg.last_only = property_total_values(S)      # ยอดรวมลงเฉพาะแผ่นสุดท้าย (รายการเกินหนึ่งแผ่นต่อแผ่น (๘) ถัดไป)
    pg.add(sigline(770, 330, 505, S.get("signer_label", "ผู้ยื่น"), S.get("signer_name"), prefix=None))
    S.setdefault("_cont_opts", {})["prop"] = {"cols": PCOLS, "frame": True, "pitch": float(S.get("row_pitch_pt", 32))}
    rows = [["อันดับ", "รายการ", "จำนวน", "บาท", "สตางค์", "หมายเหตุ"]]
    for i, it in enumerate(items, 1):
        it = P_(it)
        rows.append([th(it.get("no", i)), it.get("name", ""), it.get("qty", ""),
                     it.get("baht", ""), it.get("satang", ""), it.get("note", "")])
    rows.append(["", "รวม", "", S.get("total_baht", ""), S.get("total_satang", ""), ""])
    S["_docx_extra"] = (_tbl(rows, [750, 3250, 1100, 1450, 950, 1550])
                        + _sig(S.get("signer_label", "ผู้ยื่น"), S.get("signer_name")))
    seq += [pg, ("cont", "prop", "prop8")]
    S["_prop_head"] = True



# ---------------------------------------------------------------- แบบหมาย คำสั่ง คำบังคับ คำเบิกความ และสัญญาต่อศาล
# เพิ่ม 13 ธ.ค. 2569 (ผู้ใช้สั่งทำแบบกลุ่มหมายที่คู่ความเตรียมร่างให้ศาลลงนาม แบบหมายยึด/อายัด/ห้ามชั่วคราว คำบังคับ
# หมายบังคับคดี คำเบิกความพยาน และสัญญาตาม ป.อ. มาตรา ๔๖ ๗๔ (๒))
# ถ้อยคำที่พิมพ์ในแบบคัดจากแบบพิมพ์ของสำนักงานศาลยุติธรรม (form_coj_pdf) ทีละแบบ ห้ามแก้ถ้อยคำเอง
# ช่องที่ศาลหรือเจ้าหน้าที่กรอก (ลายมือชื่อผู้พิพากษา วันรับหมาย ผู้ส่งหมาย คำสั่งศาล) เว้นว่างเสมอ
#
# โครงเนื้อหาแบบกลุ่มนี้เขียนเป็นรายการ (DSL) ชุดเดียว แล้วแปลงเป็นทั้ง HTML (PDF) และเนื้อความ Word
#   ("p", [ข้อความ | F(ค่า, กว้าง)], cls)  ย่อหน้า ค่าว่างพิมพ์เส้นไข่ปลาตามความกว้าง (pt) ให้เขียนเอง
#   ("r", segs, left)                    แถวช่องกรอกบรรทัดเดียว (segs แบบเดียวกับ row())
#   ("c", html) ("rt", html)              กึ่งกลาง / ชิดขวา
#   ("sign", ป้าย, ชื่อ, บรรทัดว่างก่อน)     ลายมือชื่อชิดขวา ไม่มีคำว่า "ลงชื่อ" (ตามแบบหมาย)
#   ("signs", [ป้าย…])                    ลายมือชื่อหลายช่องในบรรทัดเดียว
#   ("dl", n) ("blank", n) ("hr", style) ("note", ป้าย, ข้อความ) ("keep", [items])

def F(val, w=90):
    return ("F", "" if val is None else str(val), w)


def _blank_fill(w):
    return f'<span class="w fb" style="width:{w}pt"></span>'


def seg_html(segs):
    """ช่องแถวแบบ row() สำหรับใช้ใน flow"""
    out = []
    for sg in segs:
        k = sg[0]
        if k == "t":
            out.append(f'<span class="lb">{esc(sg[1])}</span>')
        elif k == "h":
            out.append(f'<span class="lb">{sg[1]}</span>')
        elif k == "sp":
            out.append(f'<span style="flex:0 0 {sg[1]}pt"></span>')
        elif k == "f":
            val, w = sg[1], sg[2]
            fname = sg[3] if len(sg) > 3 else ""
            style = f"flex:0 0 {w}pt" if w else "flex:1 1 0"
            c = "f c" if (w and w <= 40) else "f"
            out.append(f'<span class="{c}" style="{style}" data-name="{esc(fname)}"><span class="v">{esc(val)}</span></span>')
        elif k == "id":
            out.append(id_boxes(sg[1]))
    return "".join(out)


def dsl_html(items):
    out = []
    for it in items:
        k = it[0]
        if k == "p":
            h = []
            for x in it[1]:
                if isinstance(x, tuple) and x[0] == "V":
                    h.append(rich(x[1]))
                elif isinstance(x, tuple) and x[0] == "S":
                    h.append(f'<span class="w" style="display:inline-block;width:{x[1]}pt"></span>')
                elif isinstance(x, tuple):
                    h.append(f'<span class="fv">{rich(x[1])}</span>' if x[1].strip() else _blank_fill(x[2]))
                else:
                    h.append(rich(x))
            cls = it[2] if len(it) > 2 and it[2] else "par"
            out.append(f'<div class="{cls}">{"".join(h)}</div>')
        elif k == "r":
            left = it[2] if len(it) > 2 else 0
            out.append(f'<div class="frow" style="padding-left:{left}pt">{seg_html(it[1])}</div>')
        elif k == "c":
            out.append(f'<div class="ctr">{it[1]}</div>')
        elif k == "rt":
            out.append(f'<div class="rgt">{it[1]}</div>')
        elif k == "sign":
            lab, nm = it[1], (it[2] if len(it) > 2 else None)
            nb = it[3] if len(it) > 3 else 1
            h = '<div class="blank"></div>' * nb
            h += (f'<div class="sg"><span class="sgl" style="width:190pt"></span><span>{esc(lab)}</span></div>')
            if nm:
                h += f'<div class="sgn">({esc(nm)})</div>'
            out.append(f'<div class="keep">{h}</div>')
        elif k == "signs":
            labs = it[1]
            w = {1: 190, 2: 140, 3: 100}.get(len(labs), 80)
            slots = "".join(f'<span style="display:flex;align-items:flex-end;gap:3pt;white-space:nowrap">'
                            f'<span class="sgl" style="width:{w}pt;min-width:{w}pt;flex:0 0 {w}pt"></span>'
                            f'<span>{esc(l)}</span></span>' for l in labs)
            out.append(f'<div class="sg" style="justify-content:space-between;padding:0 4pt 0 0">{slots}</div>')
        elif k == "dl":
            out.append('<div class="dl"></div>' * int(it[1]))
        elif k == "blank":
            out.append('<div class="blank"></div>' * int(it[1]))
        elif k == "hr":
            out.append(f'<div class="hrl" style="--hs:{it[1] if len(it) > 1 else "solid"}"></div>')
        elif k == "note":
            out.append(f'<div class="nt"><span class="ntl"><u>{esc(it[1])}</u></span><span>{rich(it[2])}</span></div>')
        elif k == "keep":
            out.append(f'<div class="keep">{dsl_html(it[1])}</div>')
        elif k == "raw":
            out.append(it[1])
    return "".join(out)


def _dots(w):
    return "." * max(6, int(w / 4))


def dsl_docx(items):
    """รายการเดียวกันเป็นเนื้อความ Word (ร่างสำหรับแก้ต่อ)"""
    out = []
    for it in items:
        k = it[0]
        if k == "p":
            t = "".join(((_dots(x[1]) if x[0] == "S" else x[1] if x[0] == "V" else (x[1] if x[1].strip() else _dots(x[2])))
                         if isinstance(x, tuple) else x) for x in it[1])
            out.append({"text": t} if (len(it) < 3 or it[2] in (None, "par")) else {"text": t, "align": "none"})
        elif k == "r":
            t = []
            for sg in it[1]:
                if sg[0] == "t":
                    t.append(sg[1])
                elif sg[0] == "h":
                    t.append(re.sub(r"<[^>]+>", "", sg[1]))
                elif sg[0] == "f":
                    t.append(f" {sg[1]} " if str(sg[1]).strip() else _dots(sg[2] or 160))
                elif sg[0] == "id":
                    t.append(f" {sg[1]} " if sg[1] else " " + "." * 20 + " ")
                elif sg[0] == "sp":
                    t.append(" ")
            out.append({"text": re.sub(r"\s+", " ", "".join(t)).strip(), "align": "none"})
        elif k in ("c", "rt"):
            out.append({"text": re.sub(r"<[^>]+>", "", it[1]), "align": "center" if k == "c" else "right"})
        elif k == "sign":
            out.append({"sign": it[1], "name": it[2] if len(it) > 2 else None, "prefix": ""})
        elif k == "signs":
            out.append({"signs": list(it[1])})
        elif k == "dl":
            out += [{"text": "." * 110, "align": "none"}] * int(it[1])
        elif k == "blank":
            out += [{"text": "", "align": "none"}] * int(it[1])
        elif k == "hr":
            out.append({"text": "-" * 60, "align": "center"})
        elif k == "note":
            out.append({"text": f"__{it[1]}__  {it[2]}", "align": "none"})
        elif k == "keep":
            out += dsl_docx(it[1])
    return out


def writ_header(pg, S, no, titles, kind=None, crown=True, court_use=True, mark=True):
    """หัวแบบกลุ่มหมาย: (เลขแบบ) ชื่อแบบ · ครุฑ · เลขคดี · ในพระปรมาภิไธยพระมหากษัตริย์ · ศาล วันที่ ความ · ระหว่าง
    kind = ข้อความ "ความ…" ที่พิมพ์ตายในแบบ (เช่น แพ่ง) · None = ช่องกรอกจาก case_kind"""
    d = S.get("date", {})
    if court_use:
        pg.add(text_at(18, 470, "<u>สำหรับศาลใช้</u>"))
    x = 112 if mark else 98
    if mark:
        pg.add(circle(58, 88))
    pg.add(text_at(50, x, esc(no)))
    for i, tl in enumerate(titles):
        pg.add(text_at(70 + i * 20, x, esc(tl)))
    pg.add(f'<img class="garuda" src="{GARUDA}" style="top:46pt;left:262pt;width:58pt">')
    pg.add(row(104, [("t", "คดีหมายเลขดำที่"), ("f", S.get("black_no", ""), 70, "คดีหมายเลขดำ"),
                     ("t", "/๒๕"), ("f", yy(S.get("black_year", "")), None, "ปีคดีดำ")], left=362, cls="dot"))
    pg.add(row(126, [("t", "คดีหมายเลขแดงที่"), ("f", S.get("red_no", ""), 70, "คดีหมายเลขแดง"),
                     ("t", "/๒๕"), ("f", yy(S.get("red_year", "")), None, "ปีคดีแดง")], left=355, cls="dot"))
    if crown:
        pg.add(text_at(156, 0, "<b>ในพระปรมาภิไธยพระมหากษัตริย์</b>",
                       f"width:{PT_W}pt;text-align:center;font-size:19pt;padding-left:40pt"))
    pg.add(row(182, [("t", "ศาล"), ("f", S.get("court", ""), None, "ศาล")], left=300, cls="dot"))
    pg.add(row(204, [("t", "วันที่"), ("f", d.get("day", ""), 30, "วันที่"), ("t", "เดือน"),
                     ("f", d.get("month", ""), None, "เดือน"), ("t", "พุทธศักราช ๒๕"),
                     ("f", yy(d.get("year", "")), 30, "ปี")], left=262, cls="dot"))
    if kind:
        pg.add(text_at(226, 300, esc("ความ" + kind)))
    else:
        pg.add(row(226, [("t", "ความ"), ("f", S.get("case_kind", ""), None, "ความ")], left=300, right=480, cls="dot"))
    pl = [P_(x) for x in S.get("plaintiffs", [])] or [{"name": ""}]
    df = [P_(x) for x in S.get("defendants", [])] or [{"name": ""}]
    lab = S.get("side_labels", ["โจทก์", "จำเลย"])
    pg.add(text_at(278, LM, "ระหว่าง", "font-weight:bold;font-size:18pt"))
    pg.add('<svg class="brace" style="top:262pt;left:134pt" width="18pt" height="58pt" viewBox="0 0 20 92" '
           'preserveAspectRatio="none"><path d="M17 1 C8 1 9 6 9 14 L9 38 C9 44 6 46 2 46 C6 46 9 48 9 54 L9 78 '
           'C9 86 8 91 17 91" fill="none" stroke="#000" stroke-width="1"/></svg>')
    pg.add(row(250, [("f", side_name(pl), None, "ชื่อฝ่ายโจทก์"), ("sp", 6), ("t", lab[0])], left=158, cls="dot"))
    pg.add(row(300, [("f", side_name(df), None, "ชื่อฝ่ายจำเลย"), ("sp", 6), ("t", lab[1])], left=158, cls="dot"))
    return 336


def _fld(p, k, w, name=""):
    return ("f", p.get(k, ""), w, name or k)


def addr_rows(prefix, p, phone=True):
    """ที่อยู่ ๓ แถวตามแบบหมาย: <prefix>อยู่บ้านเลขที่ หมู่ที่ ถนน / ตรอก/ซอย ตำบล/แขวง อำเภอ/เขต / จังหวัด รหัสไปรษณีย์ โทรศัพท์"""
    p = p or {}
    r3 = [("t", "จังหวัด"), _fld(p, "province", 120), ("t", "รหัสไปรษณีย์"), _fld(p, "postcode", 70)]
    if phone:
        r3 += [("t", "โทรศัพท์"), _fld(p, "phone", None)]
    else:
        r3 += [("sp", 1)]
    return [("r", [("t", f"{prefix}อยู่บ้านเลขที่"), _fld(p, "house_no", 80), ("t", "หมู่ที่"), _fld(p, "moo", 40),
                   ("t", "ถนน"), _fld(p, "road", None)]),
            ("r", [("t", "ตรอก/ซอย"), _fld(p, "soi", 115), ("t", "ตำบล/แขวง"), _fld(p, "subdistrict", 110),
                   ("t", "อำเภอ/เขต"), _fld(p, "district", None)]),
            ("r", r3)]


def when(d, time=True, label="วันที่ "):
    """วันที่ … เดือน … พ.ศ. ๒๕… เวลา … นาฬิกา (ค่าที่ไม่ได้ให้มาเว้นเส้นไข่ปลา ห้ามคำนวณวันเอง)"""
    d = d or {}
    out = [label, F(d.get("day"), 32), " เดือน ", F(d.get("month"), 90), " [[พ.ศ. ๒๕]]", F(yy(d.get("year", "")), 30)]
    if time:
        out += [" เวลา ", F(d.get("time"), 55), " นาฬิกา"]
    return out


def names_of(S, key):
    lst = [P_(x)["name"] for x in S.get(key, []) if P_(x).get("name")]
    return side_name([{"name": n} for n in lst]) if lst else ""


def to_person(S, default_key=None):
    """ผู้รับหมาย: spec "to" (dict หรือชื่อ) · ไม่ระบุ = คู่ความคนแรกของ default_key"""
    if S.get("to") is not None:
        return P_(S["to"])
    if default_key and S.get(default_key):
        return P_(S[default_key][0])
    return {"name": ""}


def contact_rows(S):
    return [("r", [("t", "ศาล"), ("f", S.get("contact_court", S.get("court", "")), 150, "ศาล (ติดต่อ)")]),
            ("r", [("t", "โทรศัพท์"), ("f", S.get("contact_phone", ""), 130, "โทรศัพท์ศาล")])]


def receipt(title, line_items, r_label, s_label):
    return [("hr", "dashed"), ("c", f"<u>{esc(title)}</u>")] + line_items + [
        ("sign", r_label, None, 0), ("sign", s_label, None, 0)]


def writ_pages(S, flows, seq, no, titles, p1, p2=None, kind=None, crown=True, court_use=True, mark=True,
               turn=True, cap_note=None):
    """หน้า ๑ (หัวแบบ + เนื้อ ต้องจบในหน้า) และหน้าหลัง (ถ้ามี) — ยาวเกินหน้า สคริปต์เตือนให้ย่อ"""
    pg = Page("first")
    t = writ_header(pg, S, no, titles, kind, crown, court_use, mark)
    flows["w1"] = dsl_html(p1)
    pg.flow = ("w1", t, 806, {"pitch": 22, "rule": None,
                             "strict": cap_note or "ข้อความในหน้าแรกของแบบยาวเกินหน้า — ย่อข้อความที่กรอก"})
    if turn and p2:
        pg.add(text_at(812, 520, "(พลิก)"))
    seq.append(pg)
    body = dsl_docx(p1)
    if p2:
        bk = Page("back")
        flows["w2"] = dsl_html(p2)
        bk.flow = ("w2", 60, 806, {"pitch": 22, "rule": None, "strict": "ข้อความหน้าหลังของแบบยาวเกินหน้า — ย่อข้อความที่กรอก"})
        seq.append(bk)
        body += [{"text": "", "align": "none"}] + dsl_docx(p2)
    S["_docx_body"] = body


def long_field(lead, val, n, tail="", w_first=150, cls="par"):
    """ข้อความยาวต่อท้ายถ้อยคำในแบบ: มีค่า = ย่อหน้าเดียว · ไม่มีค่า = ถ้อยคำ + เส้นไข่ปลาให้เขียนรวม n บรรทัด
    tail = ถ้อยคำในแบบที่พิมพ์ต่อท้ายช่อง (เช่น นั้น · และศาลได้มีคำสั่งอนุญาตตามคำขอแล้ว)"""
    if str(val or "").strip():
        return [("p", list(lead) + [F(val)] + ([" " + tail] if tail else []), cls)]
    out = [("p", list(lead) + [F("", w_first)], cls)]
    if tail:
        out += [("dl", max(0, n - 2)), ("p", [F("", max(60, 440 - 9 * len(tail))), " " + tail], "noind")]
    else:
        out += [("dl", max(0, n - 1))]
    return out


# ---- (๑๒) (๑๓) (๑๔) หมายเรียกจำเลย
def _to_def(S):
    """หมายถึง … จำเลย"""
    to = to_person(S, "defendants")
    return to, [("p", ["หมายถึง ", F(to.get("name"), 340), " จำเลย"], "noind")]


def form_summons_minor(S, flows, seq):
    to, top = _to_def(S)
    h = S.get("hearing", {})
    p1 = top + long_field(["ด้วยโจทก์ได้ยื่นฟ้องจำเลยต่อศาลนี้มีข้อหาเป็นใจความว่า "], S.get("charge_summary"), 4, w_first=110) + [
        ("r", [("t", "จำนวนทุนทรัพย์หรือราคาที่เรียกร้อง"), ("f", S.get("claim_baht", ""), None, "ทุนทรัพย์"), ("t", "บาท"),
               ("f", S.get("claim_satang", ""), 50, "สตางค์"), ("t", "สตางค์")]),
        ("p", ["เพราะฉะนั้น ให้ท่านไปศาลเพื่อการไกล่เกลี่ย ให้การแก้ข้อหาแห่งคดี และสืบพยาน"]),
        ("p", when(h), "noind"),
        ("sign", "ผู้พิพากษา", None, 2)]
    p2 = addr_rows("จำเลย", to) + [("blank", 2), ("c", "<u>คำแนะนำ</u>"), ("blank", 1),
                                   ("p", ["หากประสงค์จะไกล่เกลี่ยให้ติดต่อหน่วยงานไกล่เกลี่ยประนอมข้อพิพาทประจำศาล"]),
                                   ("r", [("t", "โทรศัพท์"), ("f", S.get("mediation_phone", ""), 170, "โทรศัพท์ศูนย์ไกล่เกลี่ย")])]
    writ_pages(S, flows, seq, "(๑๒)", ["หมายเรียกคดีมโนสาเร่", "หรือคดีไม่มีข้อยุ่งยาก"], p1, p2, kind="แพ่ง")


def form_summons_civil(S, flows, seq):
    to, top = _to_def(S)
    p1 = top + [
        ("p", ["ด้วยโจทก์ได้ยื่นฟ้องจำเลยต่อศาลนี้ มีข้อความตามสำเนาคำฟ้อง ซึ่งได้ส่งมาให้ทราบพร้อมกับหมายนี้แล้ว"]),
        ("p", ["เพราะฉะนั้น ให้ท่านทำคำให้การแก้คดียื่นต่อศาลภายใน ๑๕ วัน นับแต่วันที่ได้รับหมายหรือถือว่าได้รับหมายนี้"]),
        ("p", ["นัดชี้สองสถานและกำหนดแนวทางการดำเนินคดีหรือสืบพยานโจทก์ "] + when(S.get("hearing"))),
        ("sign", "ผู้พิพากษา", None, 2), ("blank", 1),
        ("r", [("t", "รับหมายวันที่"), ("f", "", 170, "")]),
        ("r", [("t", "ปิดหมายวันที่"), ("f", "", 170, "")]),
        ("r", [("t", "ผู้ส่ง"), ("f", "", 197, "")])]
    p2 = addr_rows("จำเลย", to) + [("blank", 2), ("c", "<u>คำแนะนำ</u>"), ("blank", 1),
                                   ("p", ["หากประสงค์จะไกล่เกลี่ยให้ติดต่อหน่วยงานไกล่เกลี่ยประนอมข้อพิพาทประจำศาล"]),
                                   ("r", [("t", "โทรศัพท์"), ("f", S.get("mediation_phone", ""), 170, "โทรศัพท์ศูนย์ไกล่เกลี่ย")])]
    writ_pages(S, flows, seq, "(๑๓)", ["หมายเรียก", "คดีแพ่งสามัญ"], p1, p2, kind="แพ่ง")


def form_summons_criminal(S, flows, seq):
    to, top = _to_def(S)
    p1 = top + [
        ("p", ["ตามที่โจทก์ได้ยื่นฟ้องกล่าวโทษจำเลยต่อศาลนี้หาว่ากระทำผิดเป็นความอาญา มีข้อความตามสำเนาคำฟ้อง"
               "ซึ่งได้ส่งมาให้ทราบพร้อมกับหมายนัดไต่สวนมูลฟ้องแล้วนั้น"])]
    p1 += long_field(["บัดนี้ ศาลได้มีคำสั่งประทับฟ้องในกระทงความผิด "], S.get("counts"), 4)
    p1 += [("p", ["และนัดจำเลยให้การแก้ข้อหาแห่งคดี พร้อมกับนัดสืบพยานโจทก์ "] + when(S.get("hearing")), "noind"),
           ("p", ["เพราะฉะนั้น ให้จำเลยไปศาลตามกำหนดนี้"]),
           ("sign", "ผู้พิพากษา", None, 2)] + contact_rows(S)
    p2 = addr_rows("จำเลย", to) + [("blank", 4), ("c", "<u>คำเตือน</u>"),
                                   ("p", ["หากจำเลยไม่มาตามหมายเรียกโดยไม่มีข้อแก้ตัวอันควรเป็นเหตุที่ศาลอาจออกหมายจับได้"])]
    writ_pages(S, flows, seq, "(๑๔)", ["หมายเรียก", "คดีอาญา"], p1, p2, kind="อาญา")


# ---- (๑๖) (๑๗) (๑๘) หมายเรียกพยาน
def _cited(S):
    """ด้วย … โดย … ทนายความ … (คู่ความผู้อ้างพยาน)"""
    return ["ด้วย ", F(S.get("cited_by"), 120), " โดย ", F(S.get("lawyer"), 130), " ทนายความ", F(S.get("lawyer_of"), 60)]


def _to_addr(to, first="หมายถึง"):
    return [("r", [("t", first), _fld(to, "name", None, "ชื่อผู้รับหมาย")])] + addr_rows("", to)


def form_witness_summons(S, flows, seq):
    to = to_person(S)
    h = S.get("hearing", {})
    pl, df = names_of(S, "plaintiffs"), names_of(S, "defendants")
    p1 = _to_addr(to) + [
        ("p", _cited(S) + [" อ้างท่านเป็นพยานในคดีเรื่องนี้ ศาลนัดนั่งพิจารณา"] + when(h)
         + [" ให้ท่านไปศาลตามกำหนดนี้ (ให้ดูคำเตือนหลังหมายนี้)"]),
        ("sign", "ผู้พิพากษา", None, 1)] + contact_rows(S) + receipt(
        "ใบรับหมายเรียกพยานบุคคล",
        [("p", when({}, time=False) + [" ข้าพเจ้า ", F(to.get("name"), 150), " ได้รับหมายเรียกพยานของศาล ",
                                      F(S.get("court"), 90), " ซึ่งได้กำหนดให้ข้าพเจ้าไปเบิกความเป็นพยาน ในคดีระหว่าง ",
                                      F(pl, 120), " โจทก์ ", F(df, 120), " จำเลย "] + when(h) + [" ไว้แล้ว"], "noind")],
        "ผู้รับหมาย", "ผู้ส่งหมาย")
    facts = S.get("facts")
    p2 = [("c", "<u>คำเตือนพยาน</u>"), ("blank", 1),
          ("p", ["ผู้ใดขัดขืนไม่ไปศาลตามหมายนี้ ศาลอาจออกหมายจับเอาตัวกักขังไว้ ตามประมวลกฎหมายวิธีพิจารณาความแพ่ง "
                 "มาตรา ๑๑๑ (๒) และผู้นั้นอาจถูกฟ้องตามประมวลกฎหมายอาญา มาตรา ๑๗๐ ต้องระวางโทษจำคุกไม่เกินหกเดือน"
                 "หรือปรับไม่เกินหนึ่งหมื่นบาท หรือทั้งจำทั้งปรับ"]),
          ("p", ["ผู้ใดเบิกความเท็จมีความผิดตามประมวลกฎหมายอาญา มาตรา ๑๗๗ หรือมาตรา ๑๘๑ "
                 "ต้องระวางโทษอย่างสูงจำคุกไม่เกินสิบห้าปี และปรับไม่เกินสามแสนบาท"]),
          ("raw", '<div class="hrs"></div>')]
    if facts:
        p2 += [("p", [x]) for x in ([facts] if isinstance(facts, str) else facts)]
    else:
        p2 += [("dl", 18)]
    p2 += [("hr", "solid"),
           ("note", "หมายเหตุ", "ถ้าศาลเห็นว่าพยานจะไม่สามารถเบิกความได้โดยมิได้ตระเตรียม ศาลจะจดแจ้งข้อเท็จจริงซึ่งพยาน"
                               "อาจถูกซักถามลงไว้ในหมายเรียกนี้ด้วยก็ได้ ตามประมวลกฎหมายวิธีพิจารณาความแพ่ง มาตรา ๑๐๖")]
    writ_pages(S, flows, seq, "(๑๖)", ["หมายเรียก", "พยานบุคคล"], p1, p2)


def _doc_summons(S, flows, seq, civil):
    to = to_person(S)
    pl, df = names_of(S, "plaintiffs"), names_of(S, "defendants")
    w = "คำสั่ง" if civil else "หมาย"
    dl = S.get("deadline", {})
    p1 = _to_addr(to, "ถึง" if civil else "หมายถึง") + [
        ("p", _cited(S) + [" อ้าง ", F(S.get("items"), 200), " ซึ่งมีอยู่ที่ท่านเป็นพยาน"], "noind"),
        ("p", ["เพราะฉะนั้น ให้ท่านจัดการส่ง ", F(S.get("send_text"), 230), " ดังกล่าวแล้วไปยังศาล ",
               F(S.get("send_to", S.get("court")), 100), " ก่อน"] + when(dl, time=False)
         + [f" เพื่อประกอบการพิจารณาต่อไป (ให้ดูคำเตือนหลัง{w}นี้)"]),
        ("sign", "ผู้พิพากษา", None, 1)] + contact_rows(S) + receipt(
        f"ใบรับ{w}เรียกพยานเอกสารหรือพยานวัตถุ",
        [("p", when({}, time=False) + [" ข้าพเจ้า ", F(to.get("name"), 150),
                                      f" ได้รับ{w}เรียกพยานเอกสารหรือพยานวัตถุของศาล ", F(S.get("court"), 90),
                                      " ซึ่งได้กำหนดให้ข้าพเจ้าส่ง ", F(S.get("send_text"), 150),
                                      " ไปประกอบการพิจารณา ในคดีระหว่าง ", F(pl, 120), " โจทก์ ", F(df, 120), " จำเลย ก่อน"]
         + when(dl, time=False) + [" ไว้แล้ว"], "noind")],
        f"ผู้รับ{w}", f"ผู้ส่ง{w}")
    p2 = [("blank", 1), ("c", "<u>คำเตือน</u>"), ("blank", 1),
          ("p", [f"ผู้ใดขัดขืนไม่ส่งพยานเอกสารหรือพยานวัตถุตาม{w}นี้ ผู้นั้นอาจถูกฟ้องตามประมวลกฎหมายอาญา มาตรา ๑๗๐ "
                 "ต้องระวางโทษจำคุกไม่เกินหกเดือน หรือปรับไม่เกินหนึ่งหมื่นบาท หรือทั้งจำทั้งปรับ"])]
    if civil:
        writ_pages(S, flows, seq, "(๑๘)", ["คำสั่งเรียกพยานเอกสาร", "หรือพยานวัตถุ (คดีแพ่ง)"], p1, p2, kind="แพ่ง")
    else:
        writ_pages(S, flows, seq, "(๑๗)", ["หมายเรียกพยานเอกสาร", "หรือพยานวัตถุ (คดีอาญา)"], p1, p2, kind="อาญา")


# ---- (๑๙) (๑๙ ตรี) หมายนัด
def form_notice(S, flows, seq):
    to = to_person(S)
    h = S.get("hearing", {})
    pl, df = names_of(S, "plaintiffs"), names_of(S, "defendants")
    p1 = [("p", ["หมายถึง ", F(to.get("name"), 380)], "noind")]
    if not to.get("name"):
        p1.append(("dl", 1))
    p1 += [("p", ["ด้วยคดีเรื่องนี้ศาลได้นัด ", F(S.get("purpose"), 260), " "] + when(h)),
           ("p", ["เพราะฉะนั้น ให้ท่านไปศาลตามกำหนดนี้"]),
           ("sign", "ผู้พิพากษา", None, 1)] + contact_rows(S) + receipt(
        "ใบรับหมายนัด",
        [("p", when({}, time=False) + [" ข้าพเจ้า ", F(to.get("name"), 150), " ได้รับหมายนัดของศาล ",
                                      F(S.get("court"), 90), " ซึ่งกำหนดให้ข้าพเจ้าไป ", F(S.get("purpose"), 120),
                                      " ในคดีระหว่าง ", F(pl, 120), " โจทก์ ", F(df, 120), " จำเลย "] + when(h)
         + [" ไว้แล้ว"], "noind")], "ผู้รับหมาย", "ผู้ส่งหมาย")
    p2 = addr_rows("ผู้รับหมาย", to)
    writ_pages(S, flows, seq, "(๑๙)", ["หมายนัด"], p1, p2)


def form_inquiry_notice(S, flows, seq):
    to = to_person(S, "defendants")
    h = S.get("hearing", {})
    pl, df = names_of(S, "plaintiffs"), names_of(S, "defendants")
    p1 = [("p", ["หมายถึง ", F(to.get("name"), 340), " จำเลย"], "noind"),
          ("p", ["ด้วยโจทก์ได้ยื่นฟ้องจำเลยต่อศาลนี้อ้างว่าจำเลยได้กระทำผิดอาญามีข้อความตามสำเนาฟ้องซึ่งได้ส่งมาให้ทราบ"
                 "พร้อมกับหมายนี้ และศาลได้มีคำสั่งนัดไต่สวนมูลฟ้อง "] + when(h)),
          ("p", ["เพราะฉะนั้น จึงแจ้งมาเพื่อทราบ"]),
          ("sign", "ผู้พิพากษา", None, 1)] + contact_rows(S) + receipt(
        "ใบรับหมายนัดไต่สวนมูลฟ้อง",
        [("p", when({}, time=False) + [" ข้าพเจ้า ", F(to.get("name"), 150), " ได้รับหมายนัดไต่สวนมูลฟ้องของศาล ",
                                      F(S.get("court"), 90), " ในคดีระหว่าง ", F(pl, 120), " โจทก์ ", F(df, 120),
                                      " จำเลย ซึ่งนัดไต่สวนมูลฟ้อง "] + when(h) + [" ไว้แล้ว"])],
        "ผู้รับหมาย", "ผู้ส่งหมาย")
    p2 = addr_rows("ผู้รับหมาย", to) + [
        ("blank", 2),
        ("note", "หมายเหตุ", "จำเลยจะไปฟังการไต่สวนมูลฟ้อง โดยตั้งทนายให้ซักค้านพยานโจทก์ด้วยหรือไม่ก็ได้ "
                            "หรือจำเลยจะไม่ไป แต่ตั้งทนายไปซักค้านพยานโจทก์ก็ได้")]
    writ_pages(S, flows, seq, "(๑๙ ตรี)", ["หมายนัด", "ไต่สวนมูลฟ้อง"], p1, p2, kind="อาญา")


# ---- (๒๑) คำเบิกความพยาน
def form_testimony(S, flows, seq):
    """(๒๑) คำเบิกความพยาน — ประวัติพยาน ๕ ข้อ แล้วคำเบิกความไหลต่อหน้า ๒ และใบต่อ (๔๐ ก.) ท้ายลงชื่อ พยาน โจทก์ จำเลย"""
    w = P_(S["witness"]) if S.get("witness") else {"name": ""}
    v = lambda k, wd: (w.get(k) or ("S", wd))
    val = lambda x: ("V", str(x)) if not isinstance(x, tuple) else x     # ค่าในบรรทัดเส้นไข่ปลาของแบบ ไม่ขีดเส้นใต้ซ้ำ
    pg = Page("first")
    t = writ_header(pg, S, "(๒๑)", ["คำเบิกความพยาน"], crown=False)
    head = [("p", ["ข้าพเจ้าพยานได้ปฏิญาณหรือสาบานตนแล้ว ขอให้คำเบิกความว่า"]),
            ("p", ["๑.  ข้าพเจ้าชื่อ ", val(v("name", 300))], "noind"),
            ("p", ["๒.  เกิดวันที่ ", val(v("birth_day", 40)), " เดือน ", val(v("birth_month", 100)), " พ.ศ. ",
                   val(v("birth_year", 60)), " อายุ ", val(v("age", 50)), " ปี"], "noind"),
            ("p", ["๓.  ตำแหน่งหรืออาชีพ ", val(v("occupation", 250))], "noind"),
            ("p", ["๔.  ภูมิลำเนา ", val(v("domicile", 300))], "noind"),
            ("p", ["๕.  เกี่ยวพันกับคู่ความ ", val(v("relation", 250))], "noind")]
    body = list(S.get("body") or [])
    lead = "และขอให้คำเบิกความต่อไปว่า"
    if body:
        b0 = body[0] if isinstance(body[0], str) else body[0].get("text", "")
        items = [{"text": "\u00a0" * 6 + lead + " " + b0, "align": "none"}] + body[1:]
    else:
        items = [{"text": "\u00a0" * 6 + lead, "align": "none"}]
    lab = S.get("side_labels", ["โจทก์", "จำเลย"])
    tail = {"keep": [{"blank": 1}, {"signs": ["พยาน", lab[0], lab[1]]}]}
    flows["body"] = dsl_html(head) + body_flow(items + [tail])
    pg.flow = ("body", t + 4, 790, {"rule": "dotted"})
    pg.turn = True          # (พลิก) เฉพาะเมื่อคำเบิกความต่อหน้าถัดไป
    S["_cont_opts"] = {"body": {"rule": "dotted"}}
    S["_docx_body"] = dsl_docx(head) + items + [{"signs": ["พยาน", lab[0], lab[1]]}]
    seq += [pg, ("cont", "body", "p2")]


# ---- (๒๔)–(๒๘) วิธีการชั่วคราวก่อนพิพากษา
def _signed(S):
    return [("sign", "ผู้พิพากษา", None, 3)]


def form_attach_writ(S, flows, seq):
    od = S.get("order_date", {})
    p1 = [("r", [("t", "หมายถึง"), ("f", to_person(S).get("name", ""), None, "ผู้รับหมาย")]),
          ("p", ["ด้วยคดี ", F(S.get("case_ref"), 110), " เรื่องนี้ทุนทรัพย์ ", F(S.get("claim_baht"), 110), " บาท ",
                 F(S.get("claim_satang"), 40), " สตางค์ ศาลได้มีคำสั่งลง"] + when(od, time=False)
           + [" ให้ยึดทรัพย์ของ ", F(names_of(S, "defendants") if S.get("defendant_name") is None else S.get("defendant_name"), 200),
              " จำเลยไว้ชั่วคราว"]),
          ("p", ["เพราะฉะนั้น จึงตั้งให้ท่านเป็นเจ้าพนักงานบังคับคดี จัดการยึดทรัพย์สินของจำเลยไว้ชั่วคราวและทำการอื่นใด"
                 "โดยอำนาจและหน้าที่ตามกฎหมาย ในการนี้ ", F(S.get("guide"), 160),
                 " จะเป็นผู้นำเจ้าพนักงานบังคับคดีไปดำเนินการตามประมวลกฎหมายวิธีพิจารณาความแพ่ง"])] + _signed(S)
    writ_pages(S, flows, seq, "(๒๔)", ["หมายยึดทรัพย์", "ชั่วคราว"], p1, None, kind="แพ่ง")


def _claim_text(S, debtor_word):
    od = S.get("contract_date", {})
    dname = names_of(S, "defendants") if S.get("defendant_name") is None else S.get("defendant_name")
    return (["จำเลยอันมีต่อ ", F(S.get("third_party"), 170), f" {debtor_word}ซึ่งจะต้องชำระเงินจำนวน ",
             F(S.get("debt_baht"), 100), " บาท ", F(S.get("debt_satang"), 40), " สตางค์ หรือส่งมอบ ",
             F(S.get("deliver"), 160), " แก่ ", F(dname, 160), " จำเลย ตามสัญญา ", F(S.get("contract"), 150), " ลง"]
            + when(od, time=False)), dname


def form_garnish_debtor(S, flows, seq):
    ct, dname = _claim_text(S, "")
    p1 = [("r", [("t", "หมายถึง"), ("f", to_person(S).get("name") or S.get("third_party", ""), None, "ผู้รับหมาย")]),
          ("p", ["ด้วย ", F(S.get("applicant", names_of(S, "plaintiffs")), 170),
                 " โจทก์ได้ยื่นคำร้องขอให้อายัดสิทธิเรียกร้องของ ", F(dname, 150), " "] + ct
           + [" ไว้ชั่วคราว และศาลได้มีคำสั่งอนุญาตตามคำขอแล้ว"]),
          ("p", ["เพราะฉะนั้น ห้ามไม่ให้ท่านชำระเงินหรือส่งมอบทรัพย์สินดังกล่าวข้างต้นให้แก่ ", F(dname, 150),
                 " จำเลย แต่ให้ชำระเงินหรือส่งมอบทรัพย์สินเมื่อถึงกำหนดชำระให้แก่ ", F(S.get("pay_to"), 170),
                 " ภายใน ", F(S.get("days"), 50), " วัน นับตั้งแต่วันได้รับคำสั่งนี้หรือวันที่หนี้ถึงกำหนดชำระ "
                 "(แล้วแต่กรณี) ถ้ามีข้อคัดค้านประการใด ให้ยื่นคำคัดค้านต่อศาลภายในกำหนดที่กล่าวมานั้น"])] + _signed(S)
    tp = P_(S["to"]) if S.get("to") else {}
    p2 = addr_rows("ลูกหนี้ของจำเลย", tp)
    writ_pages(S, flows, seq, "(๒๕)", ["หมายอายัด", "ชั่วคราว", "(ถึงลูกหนี้ของจำเลย)"], p1, p2, kind="แพ่ง", turn=False)


def form_garnish_defendant(S, flows, seq):
    to = to_person(S, "defendants")
    ct, dname = _claim_text(S, "ลูกหนี้")
    p1 = [("p", ["หมายถึง ", F(to.get("name"), 340), " จำเลย"], "noind"),
          ("p", ["ด้วย ", F(S.get("applicant", names_of(S, "plaintiffs")), 170),
                 " โจทก์ได้ยื่นคำร้องขอให้อายัดสิทธิเรียกร้องของ ", F(dname, 150), " "] + ct
           + [" ไว้ชั่วคราว และศาลได้มีคำสั่งอนุญาตตามคำขอแล้ว"]),
          ("p", ["เพราะฉะนั้น ห้ามไม่ให้จำหน่ายสิทธิเรียกร้องดังกล่าวข้างต้นนั้น"])] + _signed(S)
    p2 = addr_rows("จำเลย", to)
    writ_pages(S, flows, seq, "(๒๖)", ["หมายอายัด", "ชั่วคราว", "(ถึงจำเลย)"], p1, p2, kind="แพ่ง", turn=False)


def form_garnish_officer(S, flows, seq):
    ct, dname = _claim_text(S, "ลูกหนี้")
    p1 = [("r", [("t", "หมายถึง"), ("f", to_person(S).get("name", ""), None, "ผู้รับหมาย")]),
          ("p", ["ด้วยคดีเรื่องนี้ โจทก์ได้ยื่นฟ้องจำเลยเรื่อง ", F(S.get("subject"), 170), " เรียกร้องทุนทรัพย์จำนวน ",
                 F(S.get("claim_baht"), 100), " บาท ", F(S.get("claim_satang"), 40),
                 " สตางค์ และศาลได้มีคำสั่งอายัดสิทธิเรียกร้องของ ", F(dname, 150), " "] + ct + [" ไว้ชั่วคราวแล้ว"]),
          ("p", ["เพราะฉะนั้น จึงตั้งให้ท่านเป็นเจ้าพนักงานบังคับคดีโดยมีอำนาจหน้าที่ตามกฎหมาย"])] + _signed(S)
    writ_pages(S, flows, seq, "(๒๗)", ["หมายอายัดชั่วคราว", "(ถึงเจ้าพนักงาน", "บังคับคดี)"], p1, None, kind="แพ่ง")


def form_injunction(S, flows, seq):
    to = to_person(S, "defendants")
    p1 = [("p", ["หมายถึง ", F(to.get("name"), 380)], "noind")]
    if not to.get("name"):
        p1.append(("dl", 1))
    p1 += long_field(["ด้วย ", F(S.get("applicant", names_of(S, "plaintiffs")), 220), " ยื่นคำขอให้ห้ามชั่วคราว "],
                     S.get("request"), 5, "และศาลได้มีคำสั่งอนุญาตตามคำขอแล้ว", 120)
    p1 += [("p", ["เพราะฉะนั้น ห้ามไม่ให้ท่าน ", F(S.get("prohibited"), 230),
                  " กระทำการดังที่กล่าวมาข้างต้น นับตั้งแต่วันได้รับหมายนี้"])] + _signed(S)
    p2 = addr_rows("ผู้รับหมาย", to)
    writ_pages(S, flows, seq, "(๒๘)", ["หมายห้าม", "ชั่วคราว"], p1, p2, kind="แพ่ง", turn=False)


# ---- (๔๑) คำบังคับ (๔๒) หมายบังคับคดี
def form_enforcement_notice(S, flows, seq):
    to = to_person(S, "defendants")
    p1 = long_field(["ตามคำพิพากษาหรือคำสั่งของศาล ", F(S.get("judgment_court", S.get("court")), 160), " ที่บังคับให้ "],
                    S.get("terms"), 6, "นั้น", 90)
    p1 += [("p", ["ให้ ", F(S.get("debtor", to.get("name")), 170), " ปฏิบัติตามคำพิพากษาหรือคำสั่งที่กล่าวแล้ว ภายใน ",
                  F(S.get("days"), 40), " วัน นับแต่วันที่ได้รับคำบังคับนี้เป็นต้นไป ถ้าไม่ปฏิบัติตามคำบังคับภายในระยะเวลา"
                  "หรือเงื่อนไขดังกล่าวข้างต้น จะต้องถูกยึดทรัพย์หรือถูกจับและจำขังดังที่บัญญัติไว้ในประมวลกฎหมาย"
                  "วิธีพิจารณาความแพ่ง"])] + _signed(S)
    p2 = addr_rows("ผู้รับคำบังคับ", to)
    writ_pages(S, flows, seq, "(๔๑)", ["คำบังคับ"], p1, p2, mark=False)


def form_execution_writ(S, flows, seq):
    fd = S.get("filed", {})
    p1 = [("r", [("t", "หมายถึง"), ("f", to_person(S).get("name", ""), None, "ผู้รับหมาย")])]
    p1 += long_field(["ด้วยคดีเรื่องนี้ ", F(S.get("applicant"), 180), " ร้องขอให้บังคับคดีตามคำพิพากษา ซึ่งศาลได้มีคำสั่งให้ "],
                     S.get("terms"), 5, w_first=90)
    p1 += [("p", ["โดยคดีนี้โจทก์ได้ยื่นฟ้องเมื่อ"] + when(fd, time=False), "noind"),
           ("p", ["เพราะฉะนั้น จึงตั้งให้ท่านเป็นเจ้าพนักงานบังคับคดีจัดการยึดอายัดทรัพย์สินของลูกหนี้ตามคำพิพากษาหรือคำสั่ง "
                  "หรือทำการอื่นใดโดยอำนาจและหน้าที่ตามกฎหมาย ในการนี้ ", F(S.get("guide"), 160),
                  " จะเป็นผู้นำเจ้าพนักงานบังคับคดีไปดำเนินการตามประมวลกฎหมายวิธีพิจารณาความแพ่ง"])] + _signed(S)
    writ_pages(S, flows, seq, "(๔๒)", ["หมายบังคับคดี"], p1, None, mark=False)


# ---- (๕๙) (๖๐) (๖๑) ทัณฑ์บนและสัญญาตามประมวลกฎหมายอาญา
def _person_46(p, id_row=False):
    rows = []
    if id_row:
        rows.append(("r", [("t", "เลขประจำตัวประชาชน"), ("sp", 4), ("id", p.get("id", "")), ("sp", 6),
                           ("t", "เชื้อชาติ"), _fld(p, "race", None)]))
        rows.append(("r", [("t", "สัญชาติ"), _fld(p, "nationality", 60), ("t", "อาชีพ"), _fld(p, "occupation", None),
                           ("t", "เกิดวันที่"), _fld(p, "birth_day", 30), ("t", "เดือน"), _fld(p, "birth_month", 70),
                           ("t", "พ.ศ."), _fld(p, "birth_year", 40)]))
        rows.append(("r", [("t", "อายุ"), _fld(p, "age", 30), ("t", "ปี อยู่บ้านเลขที่"), _fld(p, "house_no", 80),
                           ("t", "หมู่ที่"), _fld(p, "moo", 36), ("t", "ถนน"), _fld(p, "road", None)]))
        rows.append(("r", [("t", "ตรอก/ซอย"), _fld(p, "soi", 115), ("t", "ตำบล/แขวง"), _fld(p, "subdistrict", 105),
                           ("t", "อำเภอ/เขต"), _fld(p, "district", None)]))
        rows.append(("r", [("t", "จังหวัด"), _fld(p, "province", 95), ("t", "รหัสไปรษณีย์"), _fld(p, "postcode", 55),
                           ("t", "โทรศัพท์"), _fld(p, "phone", 80), ("t", "โทรสาร"), _fld(p, "fax", None)]))
        return rows
    rows.append(("r", [("t", "เชื้อชาติ"), _fld(p, "race", 60), ("t", "สัญชาติ"), _fld(p, "nationality", 60),
                       ("t", "อาชีพ"), _fld(p, "occupation", None), ("t", "เกิดวันที่"), _fld(p, "birth_day", 34)]))
    rows.append(("r", [("t", "เดือน"), _fld(p, "birth_month", 80), ("t", "พ.ศ."), _fld(p, "birth_year", 50),
                       ("t", "อายุ"), _fld(p, "age", 30), ("t", "ปี อยู่บ้านเลขที่"), _fld(p, "house_no", None),
                       ("t", "หมู่ที่"), _fld(p, "moo", 36)]))
    rows.append(("r", [("t", "ถนน"), _fld(p, "road", 100), ("t", "ตรอก/ซอย"), _fld(p, "soi", 110),
                       ("t", "ตำบล/แขวง"), _fld(p, "subdistrict", None)]))
    rows.append(("r", [("t", "อำเภอ/เขต"), _fld(p, "district", 110), ("t", "จังหวัด"), _fld(p, "province", 110),
                       ("t", "รหัสไปรษณีย์"), _fld(p, "postcode", None)]))
    rows.append(("r", [("t", "โทรศัพท์"), _fld(p, "phone", 90), ("t", "โทรสาร"), _fld(p, "fax", 90),
                       ("t", "ไปรษณีย์อิเล็กทรอนิกส์"), _fld(p, "email", None)]))
    return rows


def _period(S, lead=" ปี นับแต่"):
    """(๕๙) พิมพ์ "นับแต่วันที่" · (๖๑) พิมพ์ "นับตั้งแต่วันที่" """
    sd = S.get("start", {})
    return [F(S.get("years"), 40), lead] + when(sd, time=False)


def form_bond_46(S, flows, seq):
    p = with_default(S.get("maker"))
    p1 = [("r", [("t", "ข้าพเจ้า"), _fld(p, "name", None, "ผู้ทำทัณฑ์บน"), ("t", S.get("maker_label", "จำเลย"))], 102)]
    p1 += _person_46(p)
    p1 += [("p", ["ขอทำทัณฑ์บนไว้ต่อศาล มีข้อความตามที่จะกล่าวต่อไปนี้"], "noind"),
           ("p", ["ด้วยศาลได้มีคำสั่งไม่ให้ข้าพเจ้าก่อเหตุร้ายให้เกิดภยันตรายหรือไม่ให้กระทำการให้เกิดความเสียหายแก่ ",
                  F(S.get("protected_person"), 200), " หรือทรัพย์ของ ", F(S.get("property_of"), 200),
                  " ข้าพเจ้าจึงสัญญาว่าจะปฏิบัติตามคำสั่งศาลตลอดเวลาที่ศาลกำหนดไว้คือ "] + _period(S)
            + [" เป็นต้นไป ถ้าผิดทัณฑ์บนยอมให้ศาลปรับ ", F(S.get("fine_baht"), 150), " บาท ตามประมวลกฎหมายอาญา มาตรา ๔๖"]),
           ("sign", S.get("maker_label", "จำเลย"), None, 1), ("sign", "พยาน", None, 0), ("sign", "พยาน", None, 0)]
    writ_pages(S, flows, seq, "(๕๙)", ["ทัณฑ์บน", "(ตามมาตรา ๔๖", "แห่งประมวล", "กฎหมายอาญา)"], p1, None,
               kind="อาญา", crown=False, court_use=False)


def form_surety_46(S, flows, seq):
    su = with_default(S.get("surety"))
    pg = Page("first")
    t = writ_header(pg, S, "(๖๐)", ["สัญญาประกัน", "(ตามมาตรา ๔๖", "แห่งประมวล", "กฎหมายอาญา)"],
                    kind="อาญา", crown=False, court_use=False)
    items = [("r", [("t", "ข้าพเจ้า"), _fld(su, "name", None, "ผู้ประกัน")], 102)] + _person_46(su) + [
        ("p", ["ขอทำสัญญาประกันไว้ต่อศาลนี้ มีข้อความตามที่จะกล่าวต่อไปนี้"], "noind"),
        ("p", ["ข้อ ๑ ตามที่ศาลได้เรียกทัณฑ์บนไว้จาก ", F(S.get("bond_maker"), 220),
               " นั้น ถ้าผู้ให้ทัณฑ์บนนี้ต้องถูกศาลปรับฐานผิดทัณฑ์บน และศาลเรียกค่าปรับจากผู้ให้ทัณฑ์บนไม่ได้ "
               "ข้าพเจ้ายอมรับผิดใช้เงิน ", F(S.get("amount_baht"), 90), " บาท (", F(S.get("amount_text"), 180),
               ") ให้แก่ศาลจนครบ"]),
        ("p", ["ข้อ ๒ ข้าพเจ้าขอรับรองว่าทรัพย์สินตามบัญชีที่ข้าพเจ้าได้ยื่นต่อศาลนั้น ข้าพเจ้ามีกรรมสิทธิ์ตามกฎหมาย* ",
               F(S.get("ownership"), 300)])]
    if not S.get("ownership"):
        items.append(("dl", 1))
    items += [
        ("p", ["มิได้จำนอง ขายฝาก หรือมีสัญญาผูกพันแต่อย่างใด และไม่มีภาระใดผูกมัดอันเป็นเหตุให้รอนสิทธิหรือเสื่อมราคา "
               "ราคาทรัพย์สินเหล่านี้ตามที่ข้าพเจ้าระบุไว้ในบัญชีเป็นราคาอันถูกต้องกับราคาในท้องตลาดขณะนี้ "
               "และตั้งแต่นี้ต่อไปจะไม่ทำให้ถูกรอนสิทธิหรือเสื่อมราคาด้วยประการใด ๆ"], "noind"),
        ("p", ["ข้อ ๓ หากข้าพเจ้าผิดสัญญาศาลมีอำนาจบังคับคดีเอาแก่ทรัพย์สินทั้งหลายของข้าพเจ้าใช้ค่าปรับนั้น "
               "ตลอดจนค่าฤชาธรรมเนียมและค่าเสียหายทั้งปวงอันเกี่ยวกับการนี้"]),
        ("p", ["ข้อ ๔ หากข้าพเจ้าย้ายที่อยู่โดยมิได้แจ้งให้ศาลทราบ ข้าพเจ้ายินยอมให้ถือว่าที่อยู่ของข้าพเจ้าตามที่ระบุไว้"
               "ตามสัญญานี้ เป็นภูมิลำเนาเฉพาะการตามกฎหมาย"]),
        ("keep", [("sign", "ผู้ประกัน", None, 1), ("sign", "พยาน", None, 0), ("sign", "พยาน", None, 0)]),
        ("keep", [("blank", 1), ("c", "<b><u>คำสั่ง</u></b>"),
                  ("p", ["ได้ตรวจดูสัญญานี้แล้ว เห็นสมควรอนุญาตให้ ", F("", 190), " ", F("", 150),
                         " เป็นผู้ประกันตามข้อความในสัญญาประกันได้"]),
                  ("p", ["วันที่ ", F("", 50), " เดือน ", F("", 120), " [[พุทธศักราช ๒๕]]", F("", 40)]),
                  ("sign", "ผู้พิพากษา", None, 1)])]
    flows["body"] = dsl_html(items)
    pg.flow = ("body", t, 736, {"pitch": 23, "rule": None})
    pg.add(hline(762, LM, RM))
    pg.add(text_at(764, LM, "<b><u>หมายเหตุ</u></b> * ถ้ามีผู้อื่นถือกรรมสิทธิ์ร่วมด้วย ต้องแจ้งให้ชัดเจนว่ากี่คน และมีส่วนสัดเท่าใด",
                   "font-size:15pt"))
    pg.turn = 736
    S["_cont_opts"] = {"body": {"pitch": 23, "rule": None}}
    S["_docx_body"] = dsl_docx(items) + [{"text": "หมายเหตุ * ถ้ามีผู้อื่นถือกรรมสิทธิ์ร่วมด้วย ต้องแจ้งให้ชัดเจนว่ากี่คน "
                                                  "และมีส่วนสัดเท่าใด", "align": "none"}]
    seq += [pg, ("cont", "body", "p2")]


def form_child_bond(S, flows, seq):
    p = with_default(S.get("guardian"))
    p1 = [("r", [("t", "ข้าพเจ้า"), _fld(p, "name", None, "ผู้ให้สัญญา")], 102)] + _person_46(p, id_row=True)
    p1 += [("r", [("t", "ไปรษณีย์อิเล็กทรอนิกส์"), _fld(p, "email", 160), ("t", "เกี่ยวกับ"),
                  ("f", S.get("child_name", ""), None, "ชื่อเด็ก"), ("t", "จำเลย")]),
           ("p", ["โดยเป็น ", F(S.get("relation"), 150), " ขอทำสัญญาไว้ต่อศาลมีข้อความตามที่จะกล่าวต่อไปนี้"], "noind"),
           ("p", ["ด้วยศาลได้พิจารณาว่า ", F(S.get("child_name"), 160), " มีความผิดฐาน ", F(S.get("offence"), 160),
                  " ข้าพเจ้าจึงสัญญาว่าข้าพเจ้าจะระวังให้ ", F(S.get("child_name"), 160),
                  " ประพฤติตนรักษาความเรียบร้อย ไม่ให้ก่อเหตุร้ายตลอดเวลาที่ศาลกำหนดไว้ คือ "] + _period(S, " ปี นับตั้งแต่")
            + [" เป็นต้นไป ถ้าผิดสัญญายอมให้ศาลปรับครั้งละ ", F(S.get("fine_baht"), 100), " บาท (", F(S.get("fine_text"), 180),
               ") ตามประมวลกฎหมายอาญามาตรา ๗๔ (๒)"]),
           ("sign", "ผู้ให้สัญญา", None, 1), ("sign", "พยาน", None, 0), ("sign", "พยาน", None, 0)]
    writ_pages(S, flows, seq, "(๖๑)", ["สัญญาวางข้อกำหนด", "ให้ระวังเด็ก", "(ตามมาตรา ๗๔ (๒) แห่ง", "ประมวลกฎหมายอาญา)"],
               p1, None, kind="อาญา", crown=False, court_use=False)


WRIT_FORMS = {
    "summons_minor": form_summons_minor, "summons_civil": form_summons_civil,
    "summons_criminal": form_summons_criminal, "witness_summons": form_witness_summons,
    "doc_summons_criminal": lambda S, f, s: _doc_summons(S, f, s, civil=False),
    "doc_order_civil": lambda S, f, s: _doc_summons(S, f, s, civil=True),
    "notice": form_notice, "inquiry_notice": form_inquiry_notice, "testimony": form_testimony,
    "attach_writ": form_attach_writ, "garnish_debtor": form_garnish_debtor,
    "garnish_defendant": form_garnish_defendant, "garnish_officer": form_garnish_officer,
    "injunction": form_injunction, "enforcement_notice": form_enforcement_notice,
    "execution_writ": form_execution_writ, "peace_bond": form_bond_46, "peace_surety": form_surety_46,
    "child_bond": form_child_bond,
}


# ---------------------------------------------------------------- ไฟล์ Word (.docx)
# เขียน XML เองเพื่อให้เปิดใน MS Office 2016 ได้ตรงรูปแบบที่สำนักงานกำหนด และไม่ต้องติดตั้งไลบรารีใด
# TH SarabunPSK 16 pt (ตั้ง w:cs และ w:szCs ด้วย ไม่งั้น Word สลับเป็น Cordia New 14 pt)
# ภาษา th-TH ทั้ง val/eastAsia/bidi เพื่อให้ Word ตัดคำไทยเอง · จัดชิดขอบแบบ both (ไม่ใช่ thaiDistribute)
# A4 ขอบซ้าย 3 ขวา 2 บน 2.5 ล่าง 2 ซม. ย่อหน้าแรก 2.54 ซม. · ไม่ตั้งระยะบรรทัดแบบ exact (สระบนล่างจะถูกตัด)
import zipfile, time

TW = 566.93          # 1 ซม. = 566.93 twip
DOCX_FONT = "TH SarabunPSK"


def _rpr(b=False, u=False, s=False, sz=32):
    x = f'<w:rFonts w:ascii="{DOCX_FONT}" w:hAnsi="{DOCX_FONT}" w:cs="{DOCX_FONT}"/>'
    if b: x += "<w:b/><w:bCs/>"
    if u: x += '<w:u w:val="single"/>'
    if s: x += "<w:strike/>"
    return f"<w:rPr>{x}<w:sz w:val=\"{sz}\"/><w:szCs w:val=\"{sz}\"/></w:rPr>"


def _xml_esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _runs(text):
    """แปลงมาร์กอัป **หนา** __ขีดเส้นใต้__ ~~ขีดฆ่า~~ [[ไม่ตัดบรรทัด]] เป็น run ของ Word"""
    import re as _re
    text = _re.sub(r"\{\{(.+?)\}\}", lambda m: "**" + m.group(1).replace("[[", "").replace("]]", "") + "**", text)
    out, pos = [], 0
    pat = _re.compile(r"\*\*(.+?)\*\*|__(.+?)__|~~(.+?)~~|\[\[(.+?)\]\]")
    for m in pat.finditer(text):
        if m.start() > pos:
            out.append((text[pos:m.start()], False, False, False))
        g = m.lastindex
        out.append((m.group(g), g == 1, g == 2, g == 3))
        pos = m.end()
    if pos < len(text):
        out.append((text[pos:], False, False, False))
    if not out:
        out = [("", False, False, False)]
    return "".join(f'<w:r>{_rpr(b, u, s)}<w:t xml:space="preserve">{_xml_esc(t)}</w:t></w:r>'
                   for t, b, u, s in out)


def _p(text="", align="both", indent=0, b=False, space_after=0):
    pr = f'<w:pPr><w:jc w:val="{align}"/>'
    if indent:
        pr += f'<w:ind w:firstLine="{int(indent)}"/>'
    pr += f'<w:spacing w:after="{int(space_after)}" w:line="240" w:lineRule="auto"/></w:pPr>'
    body = _runs(f"**{text}**" if b and text else text)
    return f"<w:p>{pr}{body}</w:p>"


def _sig(label, name=None, prefix="ลงชื่อ"):
    out = [_p(), _p((prefix + " " if prefix else "") + "....................................................... " + label, "right")]
    if name:
        out.append(_p(f"({name})", "right"))
    return "".join(out)


def _sig2(labels, blank=2):
    a, b = (list(labels) + ["", ""])[:2]
    dots = "................................"
    return _p() * int(blank) + _p(f"ลงชื่อ {dots} {a}        ลงชื่อ {dots} {b}", "center")


def _signs(labels):
    return _p() + _p("   ".join(f"......................... {l}" for l in labels), "center")


def _tbl(rows, widths, head=True):
    """ตารางใน .docx — rows[0] เป็นหัวตารางถ้า head=True · widths หน่วย twip"""
    out = ['<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="0" w:type="auto"/>'
           '<w:tblBorders>' + "".join(
               f'<w:{k} w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
               for k in ("top", "left", "bottom", "right", "insideH", "insideV")) + '</w:tblBorders></w:tblPr>'
           '<w:tblGrid>' + "".join(f'<w:gridCol w:w="{int(w)}"/>' for w in widths) + '</w:tblGrid>']
    for i, r in enumerate(rows):
        out.append("<w:tr>")
        for j, c in enumerate(r):
            al = "center" if (head and i == 0) else ("center" if j in (2, 3, 4) and len(r) >= 5 else "left")
            out.append(f'<w:tc><w:tcPr><w:tcW w:w="{int(widths[j])}" w:type="dxa"/></w:tcPr>'
                       + _p(str(c), al, b=(head and i == 0)) + "</w:tc>")
        out.append("</w:tr>")
    out.append("</w:tbl>" + _p())
    return "".join(out)


def docx_body(S, title):
    """เนื้อหา .docx ของทุกแบบ: หัวคดี → ย่อหน้าเปิด → เนื้อความ → ลงชื่อ
    เป็นร่างสำหรับแก้ต่อและพิมพ์ลงแบบพิมพ์ ไม่ใช่การวาดแบบพิมพ์ (ฉบับยื่นศาลใช้ PDF)"""
    d = S.get("date", {})
    pl = [P_(x)["name"] for x in S.get("plaintiffs", [])]
    df = [P_(x)["name"] for x in S.get("defendants", [])]
    lab = S.get("side_labels", ["โจทก์", "จำเลย"])
    ps = [_p(title, "center", b=True), _p()]
    hd = []
    if S.get("court"):
        hd.append(f'ศาล{S["court"]}')
    if S.get("black_no"):
        hd.append(f'คดีหมายเลขดำที่ {S["black_no"]}/๒๕{yy(S.get("black_year", ""))}')
    if S.get("red_no"):
        hd.append(f'คดีหมายเลขแดงที่ {S["red_no"]}/๒๕{yy(S.get("red_year", ""))}')
    if d.get("day") and S.get("form") != "ipitc_affidavit":     # แบบศาล ทป. ใช้วันที่เป็นวันทำบันทึก (อยู่ในเนื้อความ)
        hd.append(f'วันที่ {d.get("day","")} เดือน{d.get("month","")} พุทธศักราช ๒๕{yy(d.get("year",""))}')
    if S.get("case_kind"):
        hd.append(f'ความ{S["case_kind"]}')
    for x in hd:
        ps.append(_p(x, "right"))
    if pl or df:
        ps.append(_p())
        if pl:
            ps.append(_p(f'{"  ".join(pl)}  {lab[0]}', "center"))
        if df:
            ps.append(_p("ระหว่าง", "center"))
            ps.append(_p(f'{"  ".join(df)}  {lab[1]}', "center"))
    for x in S.get("_docx_head", []):
        ps.append(_p(x, "left"))
    ps.append(_p())
    for x in S.get("_docx_lead", []):
        ps.append(_p(x, indent=TW * 2.54 / 1))
    for item in S.get("_docx_body", S.get("body", [])):
        if isinstance(item, str):
            ps.append(_p(item, indent=int(TW * 2.54)))
        elif isinstance(item, dict):
            if "text" in item:
                al = {"center": "center", "right": "right", "none": "both"}.get(item.get("align", ""), "both")
                ps.append(_p(item["text"], al, indent=0 if item.get("align") else int(TW * 2.54)))
            elif "sign2" in item:
                ps.append(_sig2(item["sign2"], item.get("blank", 2)))
            elif "signs" in item:
                ps.append(_signs(item["signs"]))
            elif "sign" in item:
                ps.append(_sig(item["sign"], item.get("name"), item.get("prefix", "ลงชื่อ")))
            elif "keep" in item:
                for k in item["keep"]:
                    if isinstance(k, str):
                        ps.append(_p(k, indent=int(TW * 2.54)))
                    elif "sign2" in k:
                        ps.append(_sig2(k["sign2"], k.get("blank", 2)))
                    elif "sign" in k:
                        ps.append(_sig(k["sign"], k.get("name")))
                    elif "text" in k:
                        al = {"center": "center", "right": "right"}.get(k.get("align", ""), "both")
                        ps.append(_p(k["text"], al, indent=0 if k.get("align") else int(TW * 2.54)))
    for s in S.get("_docx_tail", []):
        ps.append(_p(s, "center"))
    extra = S.get("_docx_extra")
    if extra:
        ps.append(extra)
    return "".join(ps)


DOCX_RELS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''

DOCX_DOC_RELS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>
</Relationships>'''

# ---------------------------------------------------------------- แบบของศาลปกครอง (ค.๑–ค.๖)
# ต้นฉบับ: เว็บไซต์ศาลปกครอง admincourt.go.th หน้าแบบฟอร์ม (ดึง 15 ธ.ค. 2569) — แบบไม่มีตราครุฑ ใบต่อขึ้นหัว "แผ่นที่"
#   ท้ายแบบศาลพิมพ์ว่าเป็นเพียงตัวอย่าง ไม่จำเป็นต้องทำตามแบบ (ค.๑ ค.๖: ต้องมีเนื้อหาสาระสำคัญครบถ้วนตามที่ระบุ)
#   ผู้ใช้สั่งทำแม่แบบ 16 ธ.ค. 2569 · วาดจากถ้อยคำในไฟล์ PDF ของศาล (อ่านจากภาพทุกหน้าแรก)
ADMIN_URL = "https://www.admincourt.go.th"
ADMIN_FORMS = {
    # form: (เลขแบบ, ชื่อ, ป้ายผู้ยื่น, ข้อความนำ, มีคดีแดง)
    "admin_answer": ("(ค.๓)", "คำให้การ", "ผู้ถูกฟ้องคดี", "ได้ทราบคำฟ้องตลอดแล้ว ขอให้การตามที่จะกล่าวต่อไปนี้", False),
    "admin_objection": ("(ค.๔)", "คำคัดค้านคำให้การ", "ผู้ฟ้องคดี", "ได้ทราบคำให้การตลอดแล้ว ขอคัดค้านคำให้การตามที่จะกล่าวต่อไปนี้", False),
    "admin_answer_more": ("(ค.๕)", "คำให้การเพิ่มเติม", "ผู้ถูกฟ้องคดี",
                          "ได้ทราบคำคัดค้านคำให้การตลอดแล้ว ขอให้การเพิ่มเติมตามที่จะกล่าวต่อไปนี้", False),
}
ADMIN_NOTE_SAMPLE = "แบบฟอร์มนี้เป็นเพียงตัวอย่าง ไม่จำเป็นต้องทำตามแบบนี้"
ADMIN_K1_NOTES = ("๑. คำฟ้องต้องใช้ถ้อยคำสุภาพและให้ทำเป็นภาษาไทย",
                  "๒. ผู้ฟ้องคดีแนบพยานหลักฐานที่เกี่ยวข้องกับคำฟ้อง ถ้าไม่อาจแนบพยานหลักฐานมาได้ ให้ระบุเหตุที่ไม่อาจแนบพยานหลักฐานไว้ด้วย",
                  "๓. ผู้ฟ้องคดีต้องจัดทำสำเนาคำฟ้อง และสำเนาพยานหลักฐานที่ผู้ฟ้องคดีรับรองสำเนาถูกต้องตามจำนวนของผู้ถูกฟ้องคดีที่ยื่นมาพร้อมกับคำฟ้อง",
                  "๔. การจัดทำคำฟ้อง ผู้ฟ้องคดีไม่จำเป็นต้องทำตามรูปแบบของคำฟ้องนี้ แต่ต้องมีเนื้อหาสาระสำคัญครบถ้วนตามที่ระบุไว้นี้")
ADMIN_K6_NOTES = ("๑. ข้อเท็จจริงหรือข้อกฎหมายที่จะยกขึ้นอ้างในการยื่นคำอุทธรณ์ ผู้อุทธรณ์จะต้องกล่าวไว้โดยชัดแจ้งและต้องเป็นข้อที่ได้ยกขึ้นว่ากันมาแล้วโดยชอบในศาลปกครองชั้นต้น",
                  "๒. การจัดทำคำอุทธรณ์ ผู้อุทธรณ์ไม่จำเป็นต้องทำตามรูปแบบของคำอุทธรณ์นี้ แต่ต้องมีเนื้อหาสาระครบถ้วนตามที่ระบุไว้นี้",
                  "๓. ผู้อุทธรณ์ต้องจัดทำสำเนาคำอุทธรณ์และสำเนาพยานหลักฐาน ตามจำนวนคู่กรณี โดยรับรองสำเนาถูกต้องทุกหน้าทุกแผ่น",
                  "๔. หากมีการเปลี่ยนแปลงที่อยู่หรือเปลี่ยนแปลงผู้รับมอบอำนาจ ให้ดำเนินการยื่นคำแถลงต่อศาลทุกครั้ง")


def admin_court_name(S):
    """ช่องหลังคำว่า ศาลปกครอง: court = "ปกครองกลาง" → "กลาง" · "ปกครองสูงสุด" → "สูงสุด" """
    c = str(S.get("court", "")).strip()
    if c and not c.startswith("ปกครอง"):
        raise SystemExit(f'แบบของศาลปกครอง: court = "{c}" ต้องขึ้นต้นด้วย ปกครอง (เช่น "ปกครองกลาง" "ปกครองเชียงใหม่" "ปกครองสูงสุด")')
    return c[len("ปกครอง"):].strip()


def admin_head(pg, S, no, title, red=False, parties=True, court_label="ศาลปกครอง", court_val=None, officer_box=False):
    """หัวแบบศาลปกครอง (ไม่มีครุฑ) — คืนตำแหน่งแถวถัดไป"""
    d = S.get("date", {})
    pg.add(text_at(46, RM - 60, esc(no), "width:60pt;text-align:right;font-weight:bold"))
    pg.add(circle(74, 72) + text_at(68, 100, esc(title), "font-weight:bold"))
    y = 70
    if officer_box:      # ค.๖: ช่องเลขคดีของศาลปกครองสูงสุด สำหรับเจ้าหน้าที่ — เว้นว่าง
        pg.add(f'<div style="position:absolute;top:{y - 4}pt;left:352pt;width:{RM - 352 + 6}pt;height:44pt;border:0.6pt solid #999"></div>')
        pg.add(row(y, [("t", "คดีหมายเลขดำที่ อ."), ("f", "", 60, "คดีดำชั้นอุทธรณ์"), ("t", "/๒๕"), ("f", "", None, "ปีคดีดำชั้นอุทธรณ์")], left=358))
        pg.add(text_at(y + 22, RM - 90, "สำหรับเจ้าหน้าที่", "width:90pt;text-align:right;font-size:12pt"))
        y += 50
    pg.add(row(y, [("h", "<b>คดีหมายเลขดำที่</b>"), ("f", S.get("black_no", ""), 76, "คดีหมายเลขดำ"), ("h", "<b>/๒๕</b>"),
                   ("f", yy(S.get("black_year", "")), None, "ปีคดีดำ")], left=340)); y += ROW
    if red:
        pg.add(row(y, [("h", "<b>คดีหมายเลขแดงที่</b>"), ("f", S.get("red_no", ""), 76, "คดีหมายเลขแดง"), ("h", "<b>/๒๕</b>"),
                       ("f", yy(S.get("red_year", "")), None, "ปีคดีแดง")], left=333)); y += ROW
    y += 12
    pg.add(row(y, [("h", f"<b>{esc(court_label)}</b>"), ("f", admin_court_name(S) if court_val is None else court_val, None, "ศาล")], left=290)); y += ROW + 6
    pg.add(row(y, [("h", "<b>วันที่</b>"), ("f", d.get("day", ""), 34, "วันที่"), ("h", "<b>เดือน</b>"), ("f", d.get("month", ""), None, "เดือน"),
                   ("h", "<b>พุทธศักราช ๒๕</b>"), ("f", yy(d.get("year", "")), 28, "ปี")], left=262)); y += ROW
    if parties:
        pl = [P_(x) for x in S.get("plaintiffs", [])] or [{"name": ""}]
        df = [P_(x) for x in S.get("defendants", [])] or [{"name": ""}]
        y += 6
        pg.add(text_at(y + 22, LM + 26, "ระหว่าง", "font-weight:bold"))
        pg.add(f'<svg class="brace" style="top:{y}pt;left:150pt" width="18pt" height="66pt" viewBox="0 0 20 92" '
               'preserveAspectRatio="none"><path d="M17 1 C8 1 9 6 9 14 L9 38 C9 44 6 46 2 46 C6 46 9 48 9 54 L9 78 '
               'C9 86 8 91 17 91" fill="none" stroke="#000" stroke-width="1"/></svg>')
        pg.add(row(y, [("f", side_name(pl), None, "ชื่อฝ่ายผู้ฟ้องคดี"), ("sp", 6), ("h", "<b>ผู้ฟ้องคดี</b>")], left=172))
        pg.add(row(y + 44, [("f", side_name(df), None, "ชื่อฝ่ายผู้ถูกฟ้องคดี"), ("sp", 6), ("h", "<b>ผู้ถูกฟ้องคดี</b>")], left=172))
        y += 44 + ROW + 4
    else:
        y += 16
    return y


def admin_addr(pg, t, p, pre, first="อยู่ที่", fax=True):
    """ช่องที่อยู่ตามแบบศาลปกครอง: อยู่ที่ หมู่ที่ / ถนน ตรอก/ซอย ตำบล/แขวง / อำเภอ/เขต จังหวัด รหัสไปรษณีย์ / โทรศัพท์ โทรสาร / e-mail"""
    g = lambda k: p.get(k, "")
    f = lambda k, w, n: ("f", g(k), w, f"{pre}.{n}")
    pg.add(row(t, [("t", first), f("house_no", None, "อยู่ที่"), ("t", "หมู่ที่"), f("moo", 60, "หมู่ที่")])); t += ROW
    pg.add(row(t, [("t", "ถนน"), f("road", 120, "ถนน"), ("t", "ตรอก/ซอย"), f("soi", 110, "ซอย"), ("t", "ตำบล/แขวง"), f("subdistrict", None, "ตำบล")])); t += ROW
    pg.add(row(t, [("t", "อำเภอ/เขต"), f("district", 120, "อำเภอ"), ("t", "จังหวัด"), f("province", None, "จังหวัด"),
                   ("t", "รหัสไปรษณีย์"), f("postcode", 62, "รหัสไปรษณีย์")])); t += ROW
    if fax:
        pg.add(row(t, [("t", "โทรศัพท์"), f("phone", 170, "โทรศัพท์"), ("t", "โทรสาร"), f("fax", None, "โทรสาร")])); t += ROW
        pg.add(row(t, [("t", "ไปรษณีย์อิเล็กทรอนิกส์ (e-mail)"), f("email", None, "อีเมล")])); t += ROW
    return t


def admin_birth(pg, t, p, pre, occupation=False):
    g = lambda k: p.get(k, "")
    segs = [("t", "เกิดวันที่"), ("f", g("birth_day"), 34, pre + ".เกิดวันที่"), ("t", "เดือน"), ("f", g("birth_month"), 86, pre + ".เกิดเดือน"),
            ("t", "พ.ศ."), ("f", g("birth_year"), 50, pre + ".เกิดปี"), ("t", "อายุ"), ("f", g("age"), 34, pre + ".อายุ"), ("t", "ปี")]
    segs += [("t", "อาชีพ"), ("f", g("occupation"), None, pre + ".อาชีพ")] if occupation else [("f", "", None, "")]
    pg.add(row(t, segs)); return t + ROW


def admin_footer(pg, notes, top, more=True):
    pg.add(hline(top))
    y = top + 4
    for i, n in enumerate(notes):
        pg.add(f'<div class="tx" style="top:{y}pt;left:{LM}pt;width:{RM - LM}pt;font-size:11pt;line-height:13pt;white-space:normal;'
               f'padding-left:44pt;text-indent:-44pt">{"<u><b>หมายเหตุ</b></u>&nbsp;&nbsp;" if i == 0 else "&nbsp;" * 14}{esc(n)}</div>')
        y += 13 * (2 if len(n) > 150 else 1)
    if more:
        # class more: ซ่อนเมื่อหน้านี้เป็นหน้าสุดท้ายของไฟล์ (ไม่มีหน้าต่อ) — ดู CSS .page:last-child .more
        pg.add(text_at(806, RM - 80, "(ต่อหน้าหลัง)", "width:80pt;text-align:right;font-size:11pt;font-weight:bold").replace('class="tx"', 'class="tx more"', 1))


def admin_person_text(p, role="", occupation=True):
    p = dict(p)
    a = [p.get("name", ""), role]
    if p.get("id"): a.append("บัตรประชาชนเลขที่ " + p["id"])
    if p.get("birth_day"): a.append(f'เกิดวันที่ {p["birth_day"]} เดือน{p.get("birth_month", "")} พ.ศ. {p.get("birth_year", "")}')
    if p.get("age"): a.append(f'อายุ {p["age"]} ปี')
    if occupation and p.get("occupation"): a.append("อาชีพ " + p["occupation"])
    for k, lb in (("house_no", "อยู่ที่ "), ("moo", "หมู่ที่ "), ("road", "ถนน"), ("soi", "ตรอก/ซอย "), ("subdistrict", "ตำบล/แขวง "),
                  ("district", "อำเภอ/เขต "), ("province", "จังหวัด"), ("postcode", "รหัสไปรษณีย์ "), ("phone", "โทรศัพท์ "),
                  ("fax", "โทรสาร "), ("email", "ไปรษณีย์อิเล็กทรอนิกส์ ")):
        if p.get(k): a.append(lb + str(p[k]))
    return " ".join(x for x in a if x)


def admin_sign(label, name):
    return {"sign": label, "name": name, "prefix": "(ลงชื่อ)"}


def admin_lists(S, flows_body, docx, many):
    """คู่กรณีหลายคน: รายละเอียดต่อท้ายเนื้อความ (แบบศาลปกครองไม่มีใบต่อ (๔๐ ก.))"""
    html = ""
    for rl, key in many:
        lst = [P_(x) for x in S.get(key, [])]
        if len(lst) > 1:
            html += party_list_flow(lst, rl)
            docx += party_list_docx(lst, rl)
    return flows_body + html


def form_admin_complaint(S, flows, seq):
    """(ค.๑) คำฟ้อง ศาลปกครอง — หน้าแรก: ผู้ฟ้องคดี ผู้ถูกฟ้องคดี · เนื้อคำฟ้องไหลต่อแผ่นถัดไป · ท้ายสุด คำขอของผู้ฟ้องคดี ลงชื่อ และหมายเหตุการยื่นคำฟ้องเรื่องเดียวกัน"""
    pl = [P_(x) for x in S["plaintiffs"]]
    df = [P_(x) for x in S["defendants"]]
    global ROW
    row0, ROW = ROW, 24
    pg = Page("first")
    t = admin_head(pg, S, "(ค.๑)", "คำฟ้อง", parties=False)
    p0, d0 = pl[0], df[0]
    pn = p0["name"] + (f" ที่ ๑ กับพวกรวม {th(len(pl))} คน" if len(pl) > 1 else "")
    dn = d0["name"] + (f" ที่ ๑ กับพวกรวม {th(len(df))} คน" if len(df) > 1 else "")
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", pn, None, "ข้าพเจ้า")], left=168)); t += ROW
    pg.add(row(t, [("f", p0.get("role_text", ""), None, "ผู้ฟ้องคดี.ฐานะ"), ("t", "บัตรประชาชนเลขที่"), ("sp", 4), ("id", p0.get("id", ""))])); t += ROW
    t = admin_birth(pg, t, p0, "ผู้ฟ้องคดี", occupation=True)
    t = admin_addr(pg, t, p0, "ผู้ฟ้องคดี")
    pg.add(row(t, [("t", "มีความประสงค์ขอฟ้อง"), ("f", dn, None, "ผู้ถูกฟ้องคดี")], left=168)); t += ROW
    t = admin_addr(pg, t, d0, "ผู้ถูกฟ้องคดี")
    pg.add(f'<div class="tx" style="top:{t + 2}pt;left:{LM}pt;width:{RM - LM}pt;white-space:normal;text-indent:83pt;line-height:{ROW}pt">'
           'รายละเอียดของการกระทำ ข้อเท็จจริง หรือพฤติการณ์ เกี่ยวกับการกระทำที่เป็นเหตุให้เกิดความเดือดร้อนเสียหายที่พอเข้าใจได้</div>')
    t += 2 * ROW
    ROW = row0
    admin_footer(pg, ADMIN_K1_NOTES, 728, more=False)
    relief = S.get("relief") or []
    if isinstance(relief, str):
        relief = [relief]
    prior = S.get("prior_cases")        # None = ยังไม่รู้ (เว้นให้กา) · [] = ไม่เคย · [{court, black_no, red_no}] = เคย
    nm = S.get("signer_name", p0["name"] if len(pl) == 1 and not is_juristic(p0) else None)
    tail = [{"text": "คำขอของผู้ฟ้องคดี (ระบุวัตถุประสงค์หรือความต้องการของผู้ฟ้องคดี)"}]
    tail += [{"text": f"{th(i)}. {x}"} for i, x in enumerate(relief, 1)] or [{"blank": 3}]
    tail.append(admin_sign("ผู้ฟ้องคดี", nm))
    tick = lambda on: "☑" if on else "☐"
    note = [{"text": "__หมายเหตุ__ ข้าพเจ้าขอแจ้งข้อมูลว่า", "align": "none"},
            {"text": f"{tick(prior == [])} **ไม่เคย** ยื่นคำฟ้องเรื่องนี้ต่อศาลปกครองกลาง หรือศาลปกครองในภูมิภาค หรือศาลปกครองสูงสุด ก่อนมายื่นฟ้องคดีครั้งนี้"},
            {"text": f"{tick(bool(prior))} **เคย** ยื่นคำฟ้องเรื่องนี้ต่อศาลปกครองกลาง หรือศาลปกครองในภูมิภาค หรือศาลปกครองสูงสุด แล้ว ดังนี้"}]
    for i, c in enumerate(prior or [], 1):
        note.append({"text": f'{th(i)}. ศาลปกครอง{c.get("court", "")} คดีหมายเลขดำที่ {c.get("black_no", "")} คดีหมายเลขแดงที่ {c.get("red_no", "")}'})
    body = list(S["body"]) + [{"keep": tail}, {"keep": note}]
    S["_docx_lead"] = [f"ข้าพเจ้า {admin_person_text(p0)}" + (f" กับพวกรวม {th(len(pl))} คน" if len(pl) > 1 else ""),
                       f"มีความประสงค์ขอฟ้อง {admin_person_text(d0)}" + (f" กับพวกรวม {th(len(df))} คน" if len(df) > 1 else ""),
                       "รายละเอียดของการกระทำ ข้อเท็จจริง หรือพฤติการณ์ เกี่ยวกับการกระทำที่เป็นเหตุให้เกิดความเดือดร้อนเสียหายที่พอเข้าใจได้"]
    S["_docx_body"] = body
    flows["body"] = admin_lists(S, body_flow(body), S["_docx_body"], (("ผู้ฟ้องคดี", "plaintiffs"), ("ผู้ถูกฟ้องคดี", "defendants")))
    pg.flow = ("body", t + 4, 722)
    seq += [pg, ("cont", "body", "adm")]


def _admin_filer(S, key_default):
    f = S.get("filer")
    return P_(f) if f else P_(S[key_default][0])


def form_admin_statement(S, flows, seq):
    """(ค.๓) คำให้การ · (ค.๔) คำคัดค้านคำให้การ · (ค.๕) คำให้การเพิ่มเติม"""
    no, title, role, lead, red = ADMIN_FORMS[S["form"]]
    f = _admin_filer(S, "plaintiffs" if role == "ผู้ฟ้องคดี" else "defendants")
    pg = Page("first")
    t = admin_head(pg, S, no, title, red=red)
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", f["name"], None, "ข้าพเจ้า")], left=168)); t += ROW
    pg.add(row(t, [("f", f.get("role_text", ""), None, "ผู้ยื่น.ฐานะ"), ("t", S.get("filer_role", role))])); t += ROW
    t = admin_birth(pg, t, f, "ผู้ยื่น")
    t = admin_addr(pg, t, f, "ผู้ยื่น", fax=False)
    pg.add(row(t, [("t", "โทรศัพท์"), ("f", f.get("phone", ""), 150, "ผู้ยื่น.โทรศัพท์"), ("sp", 6), ("t", lead.split(" ขอ")[0])])); t += ROW
    pg.add(text_at(t + 3, LM, esc("ขอ" + lead.split(" ขอ", 1)[1])))
    admin_footer(pg, (ADMIN_NOTE_SAMPLE,), 772)
    signer = S.get("signer_label", S.get("filer_role", role))
    body = list(S["body"]) + [admin_sign(signer, S.get("signer_name", None if is_juristic(f) else f["name"]))]
    S["_docx_lead"] = [f"ข้าพเจ้า {admin_person_text(f, S.get('filer_role', role), occupation=False)} {lead}"]
    S["_docx_body"] = body
    flows["body"] = body_flow(body)
    pg.flow = ("body", t + 27, 766)
    seq += [pg, ("cont", "body", "adm")]


def form_admin_request(S, flows, seq):
    """(ค.๒) คำร้อง คำขอ คำแถลง คำชี้แจง คำคัดค้าน ฯลฯ — kind = ชื่อคำ (ขึ้นต้นด้วย คำ)"""
    kind = str(S.get("kind", "")).strip()
    if not kind.startswith("คำ"):
        raise SystemExit('admin_request ต้องระบุ kind ว่าเป็นคำอะไร (เช่น "คำร้อง" "คำขอ" "คำแถลง" "คำชี้แจง" "คำคัดค้าน")')
    sub = request_subject(S)
    f = P_(S["filer"])
    pg = Page("first")
    pg.add(text_at(68 + ROW - 2, 100, esc(" ".join(sub)), "font-size:15pt") if sub else "")
    t = admin_head(pg, S, "(ค.๒)", kind, red=True)
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", f["name"], None, "ข้าพเจ้า")], left=168)); t += ROW
    pg.add(row(t, [("t", "ในฐานะที่เป็น"), ("f", f.get("role_text", S.get("filer_role", "")), None, "ในฐานะที่เป็น")])); t += ROW
    t = admin_birth(pg, t, f, "ผู้ยื่น", occupation=True)
    t = admin_addr(pg, t, f, "ผู้ยื่น", fax=False)
    pg.add(row(t, [("t", "โทรศัพท์"), ("f", f.get("phone", ""), 150, "ผู้ยื่น.โทรศัพท์"), ("sp", 6), ("t", "ขอยื่นคำ"),
                   ("f", kind[2:], 90, "ขอยื่นคำ"), ("t", "มีข้อความตามที่จะกล่าว")])); t += ROW
    pg.add(text_at(t + 3, LM, "ต่อไปนี้"))
    admin_footer(pg, ("๑. ในช่อง “คำ..............” ให้ระบุรายละเอียดว่าเป็นคำร้อง คำขอ คำแถลง คำชี้แจง หรือคำคัดค้าน เป็นต้น",
                      "๒. " + ADMIN_NOTE_SAMPLE), 758)
    body = list(S["body"]) + [admin_sign(S.get("signer_label", "ผู้ยื่น" + kind), S.get("signer_name", None if is_juristic(f) else f["name"]))]
    S["_docx_lead"] = [f"ข้าพเจ้า {admin_person_text(f)} ในฐานะที่เป็น {f.get('role_text', S.get('filer_role', ''))} ขอยื่น{kind} มีข้อความตามที่จะกล่าวต่อไปนี้"]
    S["_docx_body"] = body
    flows["body"] = body_flow(body)
    pg.flow = ("body", t + 27, 752)
    seq += [pg, ("cont", "body", "adm")]


def form_admin_appeal(S, flows, seq):
    """(ค.๖) คำอุทธรณ์ ยื่นต่อศาลปกครองชั้นต้นที่มีคำพิพากษาหรือคำสั่ง (ฉบับที่ศาลลงเว็บ พ.ศ. ๒๕๖๘)"""
    f = P_(S["filer"])
    global ROW
    row0, ROW = ROW, 23
    pg = Page("first")
    t = admin_head(pg, S, "(ค.๖)", "คำอุทธรณ์", red=True, court_label="ศาลปกครองชั้นต้น", court_val=admin_court_name(S), officer_box=True) + 4
    pg.add(row(t, [("t", "ข้าพเจ้า"), ("f", f["name"], None, "ข้าพเจ้า"), ("t", "ผู้อุทธรณ์"), ("f", f.get("role_text", S.get("filer_role", "")), 110, "ผู้อุทธรณ์.ฐานะ")],
               left=168)); t += ROW
    t = admin_addr(pg, t, f, "ผู้อุทธรณ์", first="ที่อยู่อาศัยปัจจุบัน")
    sv = S.get("service_address")           # None/"same" = ที่อยู่อาศัยปัจจุบัน · dict = ที่อยู่อื่น
    other = P_(sv) if isinstance(sv, dict) else {}
    pg.add(row(t, [("h", f'ที่อยู่สำหรับใช้ในการส่งเอกสาร&nbsp; {cb(not other and sv is not False, 11)} ที่อยู่อาศัยปัจจุบัน&nbsp; {cb(bool(other), 11)} ที่อยู่อื่น (โปรดระบุ)'),
                   ("f", "", None, "")], left=168)); t += ROW
    t = admin_addr(pg, t, other, "ที่อยู่ส่งเอกสาร", first="")
    j = S.get("judgment", {})
    pg.add(row(t, [("t", "ขอยื่นอุทธรณ์คัดค้าน"), ("f", j.get("kind", ""), 130, "คัดค้าน"), ("t", "ของศาลปกครองชั้นต้น"),
                   ("f", j.get("court", admin_court_name(S)), None, "ศาลชั้นต้น")], left=168)); t += ROW
    for lb, k in (("ลงวันที่", "dated"), ("ที่ได้อ่านเมื่อวันที่", "read")):
        d = j.get(k, {})
        pg.add(row(t, [("t", lb), ("f", d.get("day", ""), 120, lb), ("t", "เดือน"), ("f", d.get("month", ""), None, lb + ".เดือน"),
                       ("t", "พ.ศ. ๒๕"), ("f", yy(d.get("year", "")), 60, lb + ".ปี")])); t += ROW
    pg.add(text_at(t + 3, LM, "มีข้อความตามที่จะกล่าวต่อไปนี้ (ระบุข้อคัดค้านคำพิพากษาหรือคำสั่งของศาลปกครองชั้นต้น)"))
    ROW = row0
    admin_footer(pg, ADMIN_K6_NOTES, 722)
    body = list(S["body"]) + [admin_sign("ผู้อุทธรณ์", S.get("signer_name", None if is_juristic(f) else f["name"]))]
    S["_docx_lead"] = [f"ข้าพเจ้า {admin_person_text(f, 'ผู้อุทธรณ์', occupation=False)}",
                       f'ขอยื่นอุทธรณ์คัดค้าน{j.get("kind", "")}ของศาลปกครองชั้นต้น {j.get("court", admin_court_name(S))} '
                       f'ลงวันที่ {j.get("dated", {}).get("day", "")} เดือน{j.get("dated", {}).get("month", "")} พ.ศ. ๒๕{yy(j.get("dated", {}).get("year", ""))} '
                       f'ที่ได้อ่านเมื่อวันที่ {j.get("read", {}).get("day", "")} เดือน{j.get("read", {}).get("month", "")} พ.ศ. ๒๕{yy(j.get("read", {}).get("year", ""))} '
                       "มีข้อความตามที่จะกล่าวต่อไปนี้"]
    S["_docx_body"] = body
    flows["body"] = body_flow(body)
    pg.flow = ("body", t + 27, 718)
    seq += [pg, ("cont", "body", "adm")]


# แบบที่ต้นฉบับไม่มีตราครุฑ (ไฟล์ของศาล ทป.) — แบบอื่นทุกแบบมีครุฑที่หัวหน้าแรก
NO_GARUDA_FORMS = {"ipitc_affidavit", "admin_complaint", "admin_request", "admin_appeal"} | set(ADMIN_FORMS)


def form_has_garuda(S):
    return S.get("form", "complaint") not in NO_GARUDA_FORMS


def garuda_png():
    """ไบต์ PNG ของตราครุฑที่สคริปต์ใช้ (assets/garuda.png ถ้ามี ไม่มีใช้ที่ฝังในสคริปต์)"""
    gp = os.path.join(ASSETS, "garuda.png")
    if os.path.exists(gp):
        return open(gp, "rb").read()
    return base64.b64decode(GARUDA_B64)


def garuda_problem(data):
    """ตรวจภาพครุฑก่อนใช้ — คืนข้อความปัญหา หรือ None ถ้าใช้ได้"""
    if not data or data[:8] != b"\x89PNG\r\n\x1a\n":
        return "ไฟล์ภาพตราครุฑไม่ใช่ PNG หรือเสีย (ดึง court_form.py ใหม่จาก repo ห้ามวาดครุฑเอง)"
    w, h = struct.unpack(">II", data[16:24])
    if w < 200 or h < 200 or len(data) < 2000:
        return f"ภาพตราครุฑเล็กผิดปกติ ({w}×{h} px · {len(data)} ไบต์) — ดึง court_form.py ใหม่จาก repo"
    return None


DOCX_CT = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>
</Types>'''

DOCX_STYLES = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:docDefaults><w:rPrDefault><w:rPr>
<w:rFonts w:ascii="{DOCX_FONT}" w:hAnsi="{DOCX_FONT}" w:cs="{DOCX_FONT}" w:eastAsia="{DOCX_FONT}"/>
<w:sz w:val="32"/><w:szCs w:val="32"/>
<w:lang w:val="th-TH" w:eastAsia="th-TH" w:bidi="th-TH"/>
</w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:jc w:val="both"/><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault>
</w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
</w:styles>'''


DOC_TITLES = {
    "admin_complaint": "คำฟ้อง", "admin_request": None, "admin_answer": "คำให้การ", "admin_objection": "คำคัดค้านคำให้การ",
    "admin_answer_more": "คำให้การเพิ่มเติม", "admin_appeal": "คำอุทธรณ์",
    "complaint": "คำฟ้อง", "request": None, "answer": "คำให้การจำเลย", "appeal": "อุทธรณ์",
    "appeal_reply": "คำแก้อุทธรณ์", "dika": "ฎีกา", "dika_reply": "คำแก้ฎีกา", "proxy": "ใบมอบฉันทะ",
    "labor_complaint": "คำฟ้องคดีแรงงาน", "labor_petition": "คำร้องคดีแรงงาน",
    "consumer_complaint": "คำฟ้องคดีผู้บริโภค", "consumer_answer": "คำให้การจำเลย", "consumer_appeal": "อุทธรณ์",
    "consumer_appeal_reply": "คำแก้อุทธรณ์", "consumer_dika": "ฎีกา", "consumer_dika_reply": "คำแก้ฎีกา",
    "witness_list": "บัญชีระบุพยาน", "lawyer_appointment": "ใบแต่งทนายความ", "property_list": "บัญชีทรัพย์",
    "witness_statement": "บันทึกถ้อยคำแทนการซักถามพยาน",
    "ipitc_affidavit": "บันทึกถ้อยคำยืนยันข้อเท็จจริงหรือความเห็นของพยานแทนการซักถามต่อหน้าศาล", "settlement": "สัญญาประนีประนอมยอมความ",
    "bail_request": "คำร้องขอปล่อยชั่วคราว", "bail_contract": "สัญญาประกัน",
    "summons_minor": "หมายเรียกคดีมโนสาเร่หรือคดีไม่มีข้อยุ่งยาก", "summons_civil": "หมายเรียกคดีแพ่งสามัญ",
    "summons_criminal": "หมายเรียกคดีอาญา", "witness_summons": "หมายเรียกพยานบุคคล",
    "doc_summons_criminal": "หมายเรียกพยานเอกสารหรือพยานวัตถุ (คดีอาญา)",
    "doc_order_civil": "คำสั่งเรียกพยานเอกสารหรือพยานวัตถุ (คดีแพ่ง)", "notice": "หมายนัด",
    "inquiry_notice": "หมายนัดไต่สวนมูลฟ้อง", "testimony": "คำเบิกความพยาน", "attach_writ": "หมายยึดทรัพย์ชั่วคราว",
    "garnish_debtor": "หมายอายัดทรัพย์ชั่วคราว (ถึงลูกหนี้ของจำเลย)", "garnish_defendant": "หมายอายัดชั่วคราว (ถึงจำเลย)",
    "garnish_officer": "หมายอายัดชั่วคราว (ถึงเจ้าพนักงานบังคับคดี)", "injunction": "หมายห้ามชั่วคราว",
    "enforcement_notice": "คำบังคับ", "execution_writ": "หมายบังคับคดี",
    "peace_bond": "ทัณฑ์บน (ตามมาตรา ๔๖ แห่งประมวลกฎหมายอาญา)",
    "peace_surety": "สัญญาประกัน (ตามมาตรา ๔๖ แห่งประมวลกฎหมายอาญา)",
    "child_bond": "สัญญาวางข้อกำหนดให้ระวังเด็ก (ตามมาตรา ๗๔ (๒) แห่งประมวลกฎหมายอาญา)",
}


def docx_title(S):
    form = S.get("form", "complaint")
    if form == "request":
        return " ".join([S.get("kind", "คำร้อง"), "".join(request_subject(S))]).strip()
    return DOC_TITLES.get(form) or S.get("kind", "คำร้อง")


# ป้ายหัวกระดาษทุกหน้าของไฟล์ Word (23 ธ.ค. 2569: ผู้ใช้เปิดไฟล์ร่างแล้วเข้าใจว่าแบบพิมพ์ศาลไม่ออก)
DOCX_DRAFT_LABEL = "ร่างข้อความสำหรับแก้ไข ไม่ใช่แบบพิมพ์ศาล — ฉบับยื่นศาลคือไฟล์ PDF"
DOCX_HEADER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
               '<w:r><w:rPr><w:b/><w:bCs/><w:color w:val="C00000"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>'
               f'<w:t>{DOCX_DRAFT_LABEL}</w:t></w:r></w:p></w:hdr>')


def write_docx(S, path, title):
    sect = (f'<w:sectPr><w:headerReference w:type="default" r:id="rId2"/><w:pgSz w:w="11906" w:h="16838"/>'
            f'<w:pgMar w:top="{int(2.5*TW)}" w:right="{int(2*TW)}" w:bottom="{int(2*TW)}" w:left="{int(3*TW)}"'
            f' w:header="709" w:footer="709" w:gutter="0"/></w:sectPr>')
    # ไฟล์ Word เป็นร่างข้อความธรรมดา ไม่มีตราครุฑหรือกรอบแบบพิมพ์ (ผู้ใช้กำหนด 15 ธ.ค. 2569)
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
           ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
           f'<w:body>{docx_body(S, title)}{sect}</w:body></w:document>').translate(UNPUA)
    zi = lambda n: zipfile.ZipInfo(n, date_time=time.localtime()[:6])
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zi("[Content_Types].xml"), DOCX_CT)
        z.writestr(zi("_rels/.rels"), DOCX_RELS)
        z.writestr(zi("word/document.xml"), doc)
        z.writestr(zi("word/_rels/document.xml.rels"), DOCX_DOC_RELS)
        z.writestr(zi("word/styles.xml"), DOCX_STYLES)
        z.writestr(zi("word/header1.xml"), DOCX_HEADER)
    return path

# ---------------------------------------------------------------- CSS / JS
CSS = """
@page { size: A4; margin: 0 }
* { box-sizing: border-box }
html, body { margin: 0; padding: 0; background: #fff }
body { font-family: %(ff)s; font-size: 16pt; color: #000; -webkit-print-color-adjust: exact; print-color-adjust: exact }
.page { position: relative; width: 595.28pt; height: 841.89pt; overflow: hidden; break-after: page }
.page:last-child { break-after: auto }
.page:last-child .more { display: none }
.row { position: absolute; display: flex; align-items: flex-end; height: 22pt; line-height: 22pt; white-space: nowrap; gap: 3pt }
.lb { flex: 0 0 auto; border-bottom: .6pt solid transparent }
.f { border-bottom: .6pt solid #555; overflow: hidden; padding: 0 3pt; min-width: 0 }
.row.dot .f { border-bottom: 1pt dotted #333 }
.f.c { text-align: center; padding: 0 }
.f .v { display: inline-block }
.tx { position: absolute; line-height: 22pt; white-space: nowrap }
.circ { position: absolute; width: 11pt; height: 11pt; border: .8pt solid #000; border-radius: 50%% }
.garuda, .brace { position: absolute }
.ids { display: inline-flex; align-items: center; flex: 0 0 auto; margin-bottom: 2pt }
.box { display: inline-block; width: 12.5pt; height: 15pt; border: .6pt solid #000; line-height: 15pt; text-align: center; font-size: 14pt; margin: 0 .8pt }
.dash { padding: 0 1.5pt; line-height: 15pt }
.sig { position: absolute; border-bottom: .6pt dotted #000; height: 0 }
.hl { position: absolute; height: 0; border-top: .6pt solid #000 }
.win { position: absolute }
.clip { position: absolute; left: 0; top: 0; width: 100%%; overflow: hidden }
.rl { position: absolute; left: 0; right: 0; height: 0; border-top: .5pt solid #777 }
.vl { position: absolute; top: 0; bottom: 0; width: 0; border-left: .6pt solid #000 }
.flowcopy, .flowsrc { position: absolute; left: 0; width: 100%%; line-height: var(--P); text-align: left }
.flowsrc { visibility: hidden; top: 0 }
.par { text-indent: 72pt }
.noind { text-indent: 0 }
.ctr { text-align: center }
.rgt { text-align: right }
.blank { height: var(--P) }
.sg { display: flex; justify-content: flex-end; align-items: flex-end; height: var(--P); gap: 4pt; padding-right: 20pt }
.sgl { display: inline-block; width: 150pt; border-bottom: .6pt dotted #000; height: 0; margin-bottom: 9pt }
.sgn { text-align: right; padding-right: 60pt }
.pl .pk { display: inline-block; width: 72pt }
.pd { padding-left: 72pt }
.nb { white-space: nowrap }
.hd { position: absolute; line-height: 22pt }
.wr { display: flex }
.wc { padding: 0 3pt; overflow-wrap: anywhere }
.wc:first-child { text-align: center }
.th { position: absolute; height: 44pt; border: .6pt solid #000; margin-left: -.3pt; display: flex; align-items: center;
      justify-content: center; text-align: center; line-height: 18pt; font-size: 15pt; padding: 0 2pt; white-space: normal }
.frame { position: absolute; border: .6pt solid #000; border-top: none }
.efb { position: absolute; top: 40pt; left: 455pt; width: 70pt; height: 26pt; border: 1pt solid #000; text-align: center;
       line-height: 26pt; font-family: Arial, sans-serif; font-size: 11pt; font-weight: bold }
sup { font-size: 11pt; line-height: 0 }
.cb { display: inline-block; position: relative; border: 1pt solid #000; vertical-align: -1pt; flex: 0 0 auto }
.cb.on::after { content: "\\2713"; position: absolute; left: 0; right: 0; top: 0; line-height: 9pt; text-align: center; font-size: 11pt }
.wc2, .wc3, .wc4 { text-align: center }
.frow { display: flex; align-items: flex-end; height: var(--P); line-height: var(--P); white-space: nowrap; gap: 3pt }
.frow .f { border-bottom: 1pt dotted #333; height: calc(var(--P) - 3pt); line-height: var(--P); align-self: flex-start; overflow: visible }
.fv { text-decoration: underline dotted #333; text-decoration-thickness: 1pt; text-underline-offset: 5pt; text-decoration-skip-ink: none }
.fb { display: inline-block; height: 1.2em; border-bottom: 1pt dotted #333; vertical-align: text-top }
.dl { height: var(--P); position: relative }
.dl::after { content: ""; position: absolute; left: 0; right: 0; bottom: 3pt; border-bottom: 1pt dotted #333 }
.hrl { height: var(--P); position: relative }
.hrl::after { content: ""; position: absolute; left: 0; right: 0; top: 50%%; border-top: .8pt solid #000; border-top-style: var(--hs, solid) }
.hrs { height: var(--P); position: relative }
.hrs::after { content: ""; position: absolute; left: 36%%; right: 36%%; top: 30%%; border-top: .8pt solid #000 }
.nt { display: flex; gap: 8pt; font-size: 15pt }
.page.sm .row, .page.sm .tx { font-size: 14pt; height: 18pt; line-height: 18pt }
.page.sm .f { overflow: visible; height: 15pt; line-height: 18pt; align-self: flex-start }
.tx.jl { white-space: nowrap }
.ntl { flex: 0 0 auto; font-weight: bold }
"""

# แบ่งคำไทยด้วย Intl.Segmenter แล้วกระจายช่องว่างที่เหลือของแต่ละบรรทัดตามรอยต่อคำ (เว้นวรรคได้น้ำหนักมากกว่า)
# บรรทัดสุดท้ายของย่อหน้าชิดซ้าย  และคืนตำแหน่งก้อน .keep (ห้ามแยกข้ามหน้า) เป็นหน่วยบรรทัด
MEASURE_JS = r"""
(P) => {
  const seg = new Intl.Segmenter('th', {granularity: 'word'});
  const out = {};
  for (const src of document.querySelectorAll('.flowsrc')) {
    const Ppx = parseFloat(getComputedStyle(src).lineHeight);
    // กลุ่มห้ามตัด (.nb) ที่กว้างกว่าช่องหรือบรรทัดที่บรรจุ (เช่น ชื่อยาวในช่องตารางบัญชีพยาน) ให้ตัดบรรทัดได้ตามปกติ กันล้นช่อง
    src.querySelectorAll('.nb').forEach(n => { const b = n.closest('div'); if (!b) return; const cs = getComputedStyle(b);
      if (n.getBoundingClientRect().width > b.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) + 0.5) n.style.whiteSpace = 'normal'; });
    for (const par of src.querySelectorAll('.par, .noind')) {
      par.querySelectorAll('.nb').forEach(n => { if (!n.parentElement.closest('.nb')) n.classList.add('w'); });
      const tw = document.createTreeWalker(par, NodeFilter.SHOW_TEXT,
        {acceptNode: n => n.parentElement.closest('.nb') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT});
      const nodes = [];
      while (tw.nextNode()) nodes.push(tw.currentNode);
      for (const tn of nodes) {
        const fr = document.createDocumentFragment();
        for (const s of seg.segment(tn.data)) {
          const sp = document.createElement('span');
          sp.className = /^\s+$/.test(s.segment) ? 'ws' : 'w'; sp.textContent = s.segment; fr.appendChild(sp);
        }
        tn.replaceWith(fr);
      }
      const h0 = par.getBoundingClientRect().height;
      const lines = []; let cur = null, lt = null;
      for (const s of par.querySelectorAll('.w:not(.w .w), span.ws')) {
        const r = s.getClientRects(); if (!r.length) continue;
        if (lt === null || Math.abs(r[0].top - lt) > 3) { cur = []; lines.push(cur); lt = r[0].top; }
        cur.push(s);
      }
      const pr = par.getBoundingClientRect();
      lines.slice(0, -1).forEach((L, li) => {
        // บรรทัดที่บรรทัดถัดไปขึ้นต้นด้วยช่องว่างไว้เขียน (.fb) ปล่อยชิดซ้าย ไม่ถ่างคำ (ช่องว่างตัดขึ้นบรรทัดใหม่ทั้งช่อง)
        const nx = (lines[li + 1] || []).find(g => g.className !== 'ws');
        if (nx && nx.classList.contains('fb')) return;
        if (par.classList.contains('rag')) return;
        let e = L.length; while (e > 0 && L[e - 1].className === 'ws') e--;
        const it = L.slice(0, e); if (it.length < 2) return;
        const free = pr.right - it[it.length - 1].getBoundingClientRect().right - 0.8;
        if (free <= 0) return;
        // บรรทัดที่มีช่องว่างไว้เขียน (.fb) ให้ช่องนั้นยืดรับที่เหลือของบรรทัด แทนการถ่างช่องไฟระหว่างคำ
        const fbs = it.filter(g => g.classList.contains('fb'));
        if (fbs.length) { const f = fbs[fbs.length - 1]; f.style.width = (f.getBoundingClientRect().width + free) + 'px'; return; }
        if (free > pr.width * 0.35) return;
        const gaps = it.slice(0, -1);
        const nsp = gaps.filter(g => g.className === 'ws').length;
        // ยืดที่เว้นวรรคจริงก่อน (ไม่เกิน SP ต่อวรรค) · ไม่พอจึงเติมที่รอยต่อคำ ไม่เกิน JC (๐.๑๕ em) ต่อรอยต่อ
        // เกินเพดานปล่อยบรรทัดนั้นชิดซ้าย ไม่ถ่างจนอ่านเป็นคำแยก (บรรทัดก่อนกลุ่มห้ามตัดยาว เช่น จำนวนเงิน วันที่ ชื่อคู่ความ)
        const SP = 18, JC = 0.07 * parseFloat(getComputedStyle(par).fontSize);
        // บรรทัดที่มีข้อความอ้างเอกสารท้าย (.tt): ยืดเฉพาะที่เว้นวรรคจริง ถ้ายืดเกิน 12px ต่อช่อง ปล่อยชิดซ้าย ไม่ถ่างคำ
        const hasTT = it.some(g => g.closest('.tt'));
        if (hasTT && (!nsp || free / nsp > 12)) return;
        // รอยต่อคำ = คำไทยติดคำไทย (ไม่นับรอยต่อที่ติดเครื่องหมายวรรคตอน วงเล็บ หรือเว้นวรรค)
        const TH = /[ก-๛A-Za-z]/;
        const isJ = (g, i) => g.className !== 'ws' && it[i + 1].className !== 'ws'
          && TH.test(g.textContent.slice(-1)) && TH.test(it[i + 1].textContent.charAt(0));
        const nj = gaps.filter(isJ).length;
        let ms = 0, mj = 0;
        if (nsp && (hasTT || free / nsp <= SP)) ms = free / nsp;
        else if (nj && (free - nsp * SP) / nj <= JC) { ms = SP; mj = (free - nsp * SP) / nj; }
        else return;
        gaps.forEach((g, i) => { const m = g.className === 'ws' ? ms : (isJ(g, i) ? mj : 0);
          if (m > 0) g.style.marginRight = m.toFixed(3) + 'px'; });
      });
      if (Math.abs(par.getBoundingClientRect().height - h0) > 1)
        par.querySelectorAll('.w, span.ws').forEach(s => s.style.marginRight = '');
    }
    const top0 = src.getBoundingClientRect().top;
    const keeps = [...src.querySelectorAll(':scope > .keep')].map(k => {
      const r = k.getBoundingClientRect();
      return [Math.round((r.top - top0) / Ppx), Math.round((r.bottom - top0) / Ppx)];
    });
    out[src.id.slice(2)] = {html: src.innerHTML, n: Math.round(src.getBoundingClientRect().height / Ppx), keeps};
  }
  return out;
}"""


def assemble(S):
    global GARUDA
    gp = os.path.join(ASSETS, "garuda.png")
    GARUDA = data_uri(gp, "image/png") if os.path.exists(gp) else "data:image/png;base64," + GARUDA_B64
    NAMES[:] = [P_(x)["name"] for k in ("plaintiffs", "defendants") for x in S.get(k, []) if P_(x).get("name")]
    flows, seq = {}, []
    form = S.get("form", "complaint")
    if form == "complaint":
        form_complaint(S, flows, seq)
    elif form == "request":
        form_request(S, flows, seq)
    elif form == "answer":
        form_answer(S, flows, seq)
    elif form in APPEAL:
        form_appeal(S, flows, seq, form)
    elif form == "labor_complaint":
        form_labor_complaint(S, flows, seq)
    elif form == "labor_petition":
        form_labor_petition(S, flows, seq)
    elif form == "consumer_complaint":
        form_consumer_complaint(S, flows, seq)
    elif form == "consumer_answer":
        form_consumer_answer(S, flows, seq)
    elif form in CONSUMER_APPEAL:
        form_consumer_appeal(S, flows, seq, form)
    elif form == "proxy":
        form_proxy(S, flows, seq)
    elif form == "witness_list":
        form_witness_list(S, flows, seq)
    elif form == "lawyer_appointment":
        form_lawyer_appointment(S, flows, seq)
    elif form == "property_list":
        form_property_list(S, flows, seq)
    elif form == "witness_statement":
        form_witness_statement(S, flows, seq)
    elif form == "ipitc_affidavit":
        form_ipitc_affidavit(S, flows, seq)
    elif form == "admin_complaint":
        form_admin_complaint(S, flows, seq)
    elif form in ADMIN_FORMS:
        form_admin_statement(S, flows, seq)
    elif form == "admin_request":
        form_admin_request(S, flows, seq)
    elif form == "admin_appeal":
        form_admin_appeal(S, flows, seq)
    elif form == "settlement":
        form_settlement(S, flows, seq)
    elif form == "bail_request":
        form_bail_request(S, flows, seq)
    elif form == "bail_contract":
        form_bail_contract(S, flows, seq)
    elif form in WRIT_FORMS:
        WRIT_FORMS[form](S, flows, seq)
    else:
        raise SystemExit(f"ไม่รู้จักแบบ {form} — ใช้ --list ดูแบบที่รองรับ")
    return flows, seq


def chunk(info, start, cap):
    """จำนวนบรรทัดที่ลงหน้าได้จริง โดยไม่ตัดกลางก้อน keep (ลายมือชื่อ คู่ความแต่ละคน แถวพยาน)"""
    n = info["n"]
    end = min(start + cap, n)
    if end < n:
        for a, b in info["keeps"]:
            if a < end < b and a > start and (b - a) <= cap:
                end = a
    return end - start


# ---------------------------------------------------------------- แบบทั่วไปที่กรอกลงไฟล์ของศาล
# คำสั่งงาน 25 ธ.ค. 2569: แบบพิมพ์ศาลต้องใช้ไฟล์ที่ศาลเผยแพร่เป็นฐาน ไม่วาดแบบและไม่ทำตราครุฑขึ้นเอง
# แบบในตารางนี้ย้ายแล้ว — spec คีย์เดิม แต่สคริปต์แปลงเป็นช่องของ court_original.py แล้วกรอกลงไฟล์ของศาล (forms/sources_coj.json)
ADDR_KEYS = ("house_no", "moo", "road", "soi", "subdistrict", "district", "province", "postcode", "phone", "fax", "email")


def _year4(y):
    y = str(y or "").strip()
    return ("๒๕" + y) if re.fullmatch(r"\S\S", y) else y


def _routed_fields(S):
    """แบบที่กรอกลงไฟล์ของศาล — ศาลแรงงานกลางใช้ไฟล์ของศาลแรงงานกลางเองก่อน ศาลอื่นใช้แบบทั่วไป"""
    if "แรงงานกลาง" in str(S.get("court", "")):
        r = _routed_lbc(S)
        if r:
            return r
    return _routed_general(S)


def _routed_lbc(S):
    """แบบทั่วไปที่ศาลแรงงานกลางเผยแพร่ฉบับของตนเอง (lbc.coj.go.th ดึง 31 ธ.ค. 2569 · tools/build_maps_1231.py) — spec คีย์เดิม แปลงเป็นช่องของ lbc_*
    คืน None = เรื่องนี้ใช้แบบทั่วไป ((๑๐) ใบมอบฉันทะ ไฟล์ตรงกับแบบทั่วไปทุกไบต์ · ใบแต่งทนาย E-Filing · ใบแต่งทนายของฝ่ายโจทก์)"""
    form = S.get("form")
    clean = lambda F: {k: v for k, v in F.items() if str(v or "").strip() or k == "powers"}
    full_no = lambda k: (f'{S[k + "_no"]}/๒๕{yy(S.get(k + "_year", ""))}' if S.get(k + "_no") and yy(S.get(k + "_year", "")) else S.get(k + "_no", ""))
    if form in ("appeal", "appeal_reply"):
        d, doc = S.get("date", {}), APPEAL[form]
        pl, df = [P_(x) for x in S.get("plaintiffs", [])], [P_(x) for x in S.get("defendants", [])]
        F = {"black_no": full_no("black"), "red_no": full_no("red"), "day": d.get("day", ""), "month": d.get("month", ""), "year": _year4(d.get("year", "")),
             "case_type": S.get("case_kind", ""), "plaintiff": side_name(pl) if pl else "", "defendant": side_name(df) if df else "",
             "filer": S.get("filer_line", ""), "filer_2": S.get("filer_line2", ""), "copies": S.get("copies", "")}
        if form == "appeal":
            jd, rd = S.get("judgment_date", {}), S.get("read_date", {})
            F.update(charge=S.get("charge", ""), claim_baht=S.get("claim_baht", ""), claim_satang=S.get("claim_satang", ""), against=S.get("against", ""),
                     judgment_day=jd.get("day", ""), judgment_month=jd.get("month", ""), judgment_year=_year4(jd.get("year", "")),
                     read_day=rd.get("day", ""), read_month=rd.get("month", ""), read_year=_year4(rd.get("year", "")))
        else:
            F["of_whom"] = S.get("of_whom", "")
        dr, ty = lawyer(S, "drafter"), lawyer(S, "typist")
        F.update({"drafter_" + k: dr.get(k, "") for k in ("name", "license", "near") + ADDR_KEYS})
        F.update({"typist_" + k: ty.get(k, "") for k in ("name", "near") + ADDR_KEYS if k not in ("fax", "email")})
        dropped = []
        if S.get("signer_label", doc["signer"]) != doc["signer"]:
            dropped.append(f'signer_label "{S["signer_label"]}" (แบบของศาลพิมพ์คำว่า {doc["signer"]} ไว้แล้ว)')
        if S.get("signer_name"):
            dropped.append("signer_name (ชื่อใต้เส้นลงชื่อ)")
        return "lbc_" + form, clean(F), dropped, list(S["body"])
    if form not in LBC_FORMS or (form == "lawyer_appointment" and S.get("filing") != "paper"):
        return None
    if form == "lawyer_appointment":
        line = str(S.get("appointer_line", "")).strip()
        m = re.search(r"\s*\(?จำเลย(?:\s*ที่\s*([๐-๙0-9]+))?\)?$", line)
        if not m:
            if not re.search(r"(โจทก์|ผู้ร้อง|ผู้คัดค้าน|ผู้ร้องสอด|จำเลยร่วม)", line):
                raise SystemExit(f'ใบแต่งทนายความ ศาลแรงงานกลาง: appointer_line "{line}" ไม่บอกฐานะผู้แต่งทนาย — ไฟล์ของศาลพิมพ์คำว่า จำเลย ไว้ จึงใช้ได้เฉพาะฝ่ายจำเลย '
                                 'ให้ใส่ฐานะต่อท้ายชื่อ เช่น "นาย ก จำเลยที่ ๒" หรือ "บริษัท ข จำกัด โจทก์"')
            S["_route_note"] = ("ใบแต่งทนายความที่ศาลแรงงานกลางเผยแพร่พิมพ์คำว่า จำเลย ไว้ท้ายช่อง ข้าพเจ้า ใช้กับฝ่ายนี้ไม่ได้ "
                                "จึงกรอกลงแบบ (๙) ทั่วไปของศาลยุติธรรมแทน — ต้องบอกผู้ใช้")
            return None
    fid, F, dropped, body = _routed_general(S)
    F["year"] = _year4(S.get("date", {}).get("year", ""))
    bd = [F.pop(k, "") for k in ("birth_day", "birth_month", "birth_year")]
    if any(bd):
        F["birth_date"] = " ".join(x for x in bd[:2] + [_year4(bd[2])] if x)
    if form == "request":
        kind = str(F.pop("case_type", "") or "แพ่ง").strip()
        if kind != "แพ่ง":
            raise SystemExit(f'แบบ (๗) ของศาลแรงงานกลางพิมพ์คำว่า ความแพ่ง ไว้แล้ว แต่ case_kind = "{kind}" — ตรวจประเภทคดีกับผู้ใช้ก่อน')
    elif form == "lawyer_appointment":
        F["client"] = line[:m.start()].strip() + (f" (ที่ {m.group(1)})" if m.group(1) else "")
        F["client_2"] = S.get("appointer_line2", "")
    elif form == "answer":
        F["answerer"], F["answerer_id"] = F.pop("filer", ""), F.pop("filer_id", "")
        # ไฟล์ของศาลพิมพ์ ๑. ไว้ต้นบรรทัดแรก (ไม่มีคำว่า ข้อ) — หัวข้อทุกข้อจึงใช้ ๑. ๒. ๓. ให้เป็นแบบเดียวกัน
        lab = lambda t: re.sub(r"^(\s*(?:\*\*)?)ข้อ\s*([๐-๙0-9]+(?:\.[๐-๙0-9]+)*)(?=\s*\.|\s)", r"\1\2", t)
        body = [lab(b) if isinstance(b, str) else dict(b, text=lab(b["text"])) if isinstance(b.get("text"), str) else b for b in body]
    return "lbc_" + form, clean(F), dropped, body


GENERAL_ROUTED = ("proxy", "lawyer_appointment", "request", "answer", "witness_list",
                  # 31 ธ.ค. 2569 (tools/build_maps_general3.py)
                  "complaint", "appeal", "appeal_reply", "dika", "dika_reply", "settlement", "witness_statement", "property_list",
                  "bail_request", "bail_contract")


def _routed_general3(S, form, F, pl, df):
    """แบบที่คู่ความยื่นชุดที่สาม: คำฟ้อง+คำขอท้ายฟ้อง (๓๒)–(๓๙) (๒๙) (๒๑ ทวิ) (๘) (๕๗) (๕๘) — คีย์ spec เดิม"""
    dropped = []
    clean = lambda x: {k: v for k, v in x.items() if str(v or "").strip()}

    def printed(key, src, words):
        v = src.get(key)
        if v and v != words:
            dropped.append(f'{key} "{v}" (แบบของศาลพิมพ์คำว่า {words} ไว้แล้ว)')

    def drafters(doc_id=False):
        dr, ty = lawyer(S, "drafter"), lawyer(S, "typist")
        F.update({"drafter_" + k: dr.get(k, "") for k in ("name", "license") + (("id",) if doc_id else ()) + ADDR_KEYS})
        F.update({"typist_" + k: ty.get(k, "") for k in ("name",) + ADDR_KEYS if k not in ("fax", "email")})

    if form == "complaint":
        pr = S["prayer"]
        crim = pr.get("type") == "criminal"
        F.pop("red_no", None), F.pop("red_year", None)
        F.update(charge=S.get("charge", ""), claim_baht=S.get("claim_baht", ""), claim_satang=S.get("claim_satang", ""))
        body = list(S["body"])
        for pre, lst, role in (("plaintiff_", pl, "โจทก์"), ("defendant_", df, "จำเลย")):
            x = with_default(lst[0])
            F[pre + "name"] = x["name"] + (f" {role}ที่ ๑" if len(lst) > 1 else "")
            F.update({pre + k: x.get(k, "") for k in ("id", "race", "nationality", "occupation", "age") + ADDR_KEYS})
            if len(lst) > 1 or x.get("extra"):
                body += [{"page": "cont"}] + party_list_rows([with_default(y) for y in lst], role)
        items = [re.sub(r"^\s*(?:ข้อ\s*)?[๐-๙0-9]+\s*[.)]?\s+", "", str(x)) for x in pr["items"]]     # แบบพิมพ์เลข ๑–๔ ไว้แล้ว
        if len(items) > 4:
            items = items[:3] + [" ".join([items[3]] + [f"{th(i)}. {x}" for i, x in enumerate(items[4:], 5)])]
        F.update({f"prayer_{i}": x for i, x in enumerate(items, 1)})
        F["copies"] = pr.get("copies") or th_word(len(df))
        if crim:
            F.update(sections=pr.get("sections", ""), warrant=pr.get("warrant", "เรียก"))
        drafters(True)
        printed("signer_label", pr, "โจทก์")
        if pr.get("signer_name"):
            dropped.append("signer_name (ชื่อใต้เส้นลงชื่อโจทก์)")
        return "coj_complaint_" + ("criminal" if crim else "civil"), clean(F), dropped, body
    if form in ("appeal", "appeal_reply", "dika", "dika_reply"):
        F.update(filer=S.get("filer_line", ""), filer_2=S.get("filer_line2", ""), copies=S.get("copies", ""))
        if form in ("appeal", "dika"):
            jd, rd = S.get("judgment_date", {}), S.get("read_date", {})
            F.update(charge=S.get("charge", ""), claim_baht=S.get("claim_baht", ""), claim_satang=S.get("claim_satang", ""), against=S.get("against", ""),
                     judgment_day=jd.get("day", ""), judgment_month=jd.get("month", ""), judgment_year=yy(jd.get("year", "")),
                     read_day=rd.get("day", ""), read_month=rd.get("month", ""), read_year=yy(rd.get("year", "")))
            if form == "dika":
                F["read_at"] = S.get("read_at", "")
        else:
            F["of_whom"] = S.get("of_whom", "")
        drafters()
        # ไฟล์ (๓๙) ของศาลพิมพ์ป้ายลงชื่อว่า ผู้ฎีกา ทั้งที่เป็นท้ายคำแก้ฎีกา
        printed("signer_label", S, APPEAL[form]["signer"])
        if form == "dika_reply":
            S["_route_note"] = "ไฟล์ (๓๙) ท้ายคำแก้ฎีกาที่ศาลเผยแพร่พิมพ์ป้ายลงชื่อว่า ผู้ฎีกา — ไม่ได้แก้ตัวพิมพ์ของศาล ให้ผู้ใช้ตรวจและแก้ด้วยมือก่อนยื่น"
        if S.get("signer_name"):
            dropped.append("signer_name (ชื่อใต้เส้นลงชื่อ)")
        return "coj_" + form, clean(F), dropped, list(S["body"])
    if form in ("settlement", "witness_statement"):
        sg = S.get("signers", {})
        if S.get("side_labels") and list(S["side_labels"]) != ["โจทก์", "จำเลย"]:
            dropped.append(f'side_labels {" / ".join(S["side_labels"])} (แบบของศาลพิมพ์คำว่า โจทก์ จำเลย ไว้แล้ว)')
        # ช่องลงชื่อคู่ท้ายเนื้อความ (sign2) ซ้ำกับช่องลงชื่อที่ศาลพิมพ์ไว้ในหน้าสุดท้าย — ใช้ของศาล
        body = [b for b in S["body"] if not (isinstance(b, dict) and b.get("sign2"))]
        for b in S["body"]:
            if isinstance(b, dict) and b.get("sign2"):
                dropped.append(f'ช่องลงชื่อ {" / ".join(map(str, b["sign2"]))} ท้ายเนื้อความ (ศาลพิมพ์ช่องลงชื่อไว้แล้วในหน้าสุดท้าย ให้ลงชื่อในช่องของศาลตามฝ่าย)')
        if form == "settlement":
            F.update(subject=S.get("subject", ""), declarant=S.get("declarant", ""), judge1_name=sg.get("judge1", ""), judge2_name=sg.get("judge2", ""))
        else:
            w = P_(S["witness"])
            F.update(witness_name=w.get("name", ""), birth_day=w.get("birth_day", ""), birth_month=w.get("birth_month", ""),
                     birth_year=_year4(w.get("birth_year", "")), age=w.get("age", ""), occupation=w.get("occupation", ""),
                     domicile=w.get("domicile", ""), relation=w.get("relation", ""), witness_sign_name=sg.get("witness_name", w.get("name", "")))
            if S.get("place"):
                body = [f'บันทึกถ้อยคำนี้ทำที่ {S["place"]}'] + body
            if S.get("lead"):
                dropped.append('lead (ศาลพิมพ์ข้อความ ขอยืนยันข้อเท็จจริงหรือความเห็นของข้าพเจ้าต่อศาลแทนการซักถามว่า ไว้แล้ว)')
        F.update(plaintiff_sign_name=sg.get("plaintiff_name", ""), defendant_sign_name=sg.get("defendant_name", ""))
        for k in [k for k in F if k.endswith("_sign_name") or k in ("judge1_name", "judge2_name")]:
            if F[k]:
                F[k] = "(" + F[k] + ")"
        return "coj_" + form, clean(F), dropped, body
    if form == "property_list":
        for k in ("day", "month", "year", "case_type", "plaintiff", "defendant"):
            F.pop(k, None)
        its = [P_(i) for i in S.get("items", [])]
        rows = [{"no": th(i.get("no", n)), "name": i.get("name", ""), "qty": i.get("qty", ""), "baht": i.get("baht", ""),
                 "satang": i.get("satang", ""), "note": i.get("note", "")} for n, i in enumerate(its, 1)]
        F.update(total_baht=S.get("total_baht", ""), total_satang=S.get("total_satang", ""))
        printed("signer_label", S, "ผู้ยื่น")
        if S.get("signer_name"):
            dropped.append("signer_name (ชื่อใต้เส้นลงชื่อ)")
        num = lambda v: int(re.sub(r"[,\s]", "", str(v or "0").translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")).replace("-", "0")) or 0)
        try:
            tot = sum(num(i.get("baht")) * 100 + num(i.get("satang")) for i in its)
            if its and S.get("total_baht") and tot != num(S.get("total_baht")) * 100 + num(S.get("total_satang")):
                S["_route_note"] = (f"ยอดรวมที่ใส่มา ({S.get('total_baht')} บาท {S.get('total_satang', '-')} สตางค์) ไม่ตรงกับผลบวกของรายการ "
                                    f"({th(format(tot // 100, ','))} บาท {th(tot % 100)} สตางค์)")
        except ValueError:
            pass
        return "coj_property_list", clean(F), dropped, {"rows": rows}
    F.pop("case_type", None)            # (๕๗) (๕๘) ศาลพิมพ์ ความอาญา ไว้
    if form == "bail_contract":
        su = with_default(S["surety"])
        F.update(surety=su.get("name", ""), surety_id=su.get("id", ""), accused=S.get("accused_name", ""), penalty_baht=S.get("penalty_baht", ""),
                 penalty_text=S.get("penalty_text", ""), collateral=S.get("collateral", ""), cash_baht=S.get("cash_baht", ""), cash_text=S.get("cash_text", ""))
        dropped += [k for k in ("signer_name", "witness1", "witness2", "extra_body") if S.get(k)]
        return "coj_bail_contract", clean(F), dropped, None
    f, rel = with_default(S["filer"]), [P_(x) for x in S.get("relatives", [])]
    if len(rel) > 2:
        raise SystemExit(f"แบบ (๕๗) มีช่องญาติหรือบุคคลที่สามารถติดต่อได้ ๒ คน — relatives ใส่มา {len(rel)} คน ให้เลือก ๒ คน")
    if S.get("body"):
        raise SystemExit("แบบ (๕๗) ของศาลไม่มีช่องเขียนเหตุผลประกอบคำร้อง — ทำเหตุผลเป็นคำร้องแบบ (๗) (form: request) แยกอีกฉบับแล้วยื่นประกอบกัน")
    st = {"สอบสวน": "stage_inquiry", "พิจารณา": "stage_trial", "อุทธรณ์/ฎีกา": "stage_appeal", "อุทธรณ์": "stage_appeal", "ฎีกา": "stage_appeal"}
    F.update(filer=f.get("name", ""), agree_conditions="x" if S.get("agree_conditions") else "", agree_em="x" if S.get("agree_em") else "",
             has_relatives="x" if rel else "")
    if S.get("stage"):
        if S["stage"] not in st:
            raise SystemExit(f'stage ของแบบ (๕๗) ต้องเป็น สอบสวน พิจารณา หรือ อุทธรณ์/ฎีกา ได้ "{S["stage"]}"')
        F[st[S["stage"]]] = "x"
    for i, r in enumerate(rel, 1):
        F.update({f"relative{i}_{k}": r.get(k, "") for k in ("name", "relation", "phone")})
    if S.get("data_sheet", True):
        AK = [k for k in ADDR_KEYS if k not in ("phone", "fax", "email")]
        for pre, x in [("data_", f)] + [(f"p{i}_", r) for i, r in enumerate(rel, 1)]:
            F.update({pre + k: x.get(k, "") for k in ["name", "id", "phone"] + AK})
            F[pre + "line_id"] = x.get("line", "")
            F.update({pre + "reg_" + k: P_(x.get("reg_address")).get(k, "") for k in AK} if x.get("reg_address") else {})
            F.update({pre + k: x.get(k, "") for k in (("education", "occupation") if pre == "data_" else ("relation",))})
    if S.get("signer_name"):
        dropped.append("signer_name (ชื่อใต้เส้นลงชื่อ)")
    return "coj_bail_request", clean(F), dropped, None


def _routed_general(S):
    """คืน (รหัสแบบของ court_original, fields, คีย์ที่แบบของศาลไม่มีช่องให้ลง) หรือ None ถ้าแบบนี้ยังไม่ย้าย"""
    form = S.get("form")
    if form not in GENERAL_ROUTED:
        return None
    d = S.get("date", {})
    pl = [P_(x) for x in S.get("plaintiffs", [])] or [{"name": ""}]
    df = [P_(x) for x in S.get("defendants", [])] or [{"name": ""}]
    F = {"black_no": S.get("black_no", ""), "black_year": yy(S.get("black_year", "")), "red_no": S.get("red_no", ""),
         "red_year": yy(S.get("red_year", "")), "day": d.get("day", ""), "month": d.get("month", ""), "year": yy(d.get("year", "")),
         "case_type": S.get("case_kind", ""), "plaintiff": side_name(pl) if pl[0].get("name") else "",
         "defendant": side_name(df) if df[0].get("name") else ""}
    dropped = []
    if form in GENERAL_ROUTED[5:]:
        return _routed_general3(S, form, F, pl, df)
    if form == "request":
        kinds = ["คำร้อง", "คำแถลง", "คำขอ"]
        kind = S.get("kind", "คำร้อง")
        if kind not in kinds:
            raise SystemExit(f'kind ของแบบ (๗) ต้องเป็น คำร้อง คำแถลง หรือ คำขอ ได้ "{kind}"')
        who = {"คำร้อง": "ผู้ร้อง", "คำแถลง": "ผู้แถลง", "คำขอ": "ผู้ขอ"}
        f = with_default(S["filer"])
        sub = request_subject(S)
        F.update(filer=(f.get("name", "") + " " + f.get("role_text", "")).strip(), filer_id=f.get("id", ""))
        F.update({k: f.get(k, "") for k in ("race", "nationality", "occupation", "birth_day", "birth_month", "birth_year", "age") + ADDR_KEYS})
        for i, x in enumerate(sub[:2]):
            F[f"subject{i + 1}"] = x
        for part in ("title", "lead", "signer"):
            for k, code in zip(kinds, ("request", "statement", "application")):
                if k != kind:
                    F[f"strike_{part}_{code}"] = "x"
        body = list(S["body"]) + std_closing(S, kind, S.get("signer_label", who[kind]), S.get("signer_name", f.get("name")))
        return "coj_request", {k: v for k, v in F.items() if str(v or "").strip()}, dropped, body
    if form == "answer":
        ans, nos, nm, role, signer, dflt = answer_parties(S)
        F.update(filer=nm, filer_id=ans[0].get("id", ""))
        F.update({k: ans[0].get(k, "") for k in ("race", "nationality", "occupation", "birth_day", "birth_month", "birth_year", "age") + ADDR_KEYS})
        body = list(S["body"]) + std_closing(S, "คำให้การ", signer, S.get("signer_name", dflt))
        if len(ans) > 1:
            body += [{"page": "cont"}] + party_list_rows(ans, "จำเลย", nos or None)
        return "coj_answer", {k: v for k, v in F.items() if str(v or "").strip()}, dropped, body
    if form == "witness_list":
        ws = [P_(w) for w in S["witnesses"]]
        n_wit = len([w for w in ws if not w.get("summary")])
        rows = [{"no": "" if w.get("summary") else th(w.get("no", i)), "name": w.get("name", ""), "address": [w.get(k, "") for k in ("address1", "address2")],
                 "note": w.get("note", ""), "summary": bool(w.get("summary"))} for i, w in enumerate(ws, 1)]
        rows += [{"no": "", "name": x, "summary": True} for x in S.get("summary", [])]      # แถวสรุป ไม่มีเลขอันดับ ไม่นับ
        F.update(filer=S.get("filer_line", ""), count=th(n_wit))
        if S.get("signer_label", "ผู้ระบุ") != "ผู้ระบุ":
            dropped.append(f'signer_label "{S["signer_label"]}" (แบบของศาลพิมพ์คำว่า ผู้ระบุ ไว้แล้ว)')
        if S.get("signer_name"):
            dropped.append("signer_name (ชื่อใต้เส้นลงชื่อ)")
        return "coj_witness_list", {k: v for k, v in F.items() if str(v or "").strip()}, dropped, {"rows": rows}
    if form == "proxy":
        g, r = with_default(S["grantor"]), with_default(S["grantee"])
        F.update(grantor=(g.get("name", "") + " " + g.get("role_text", "")).strip(), grantor_id=g.get("id", ""),
                 grantee=r.get("name", ""), grantee_id=r.get("id", ""), acts=" ".join(str(x) for x in S.get("tasks", [])))
        F.update({k: r.get(k, "") for k in ADDR_KEYS})
        dropped += [k for k in ("witness1", "witness2") if S.get(k)]
        fid = "coj_proxy"
    else:
        lw = lawyer(S, "lawyer")
        name = S.get("lawyer_name", lw.get("name", ""))
        lic = S.get("license", lw.get("license", ""))
        F.update(client=" ".join(x for x in (S.get("appointer_line", ""), S.get("appointer_line2", "")) if x), lawyer=name)
        if "powers" in S:
            F["powers"] = S["powers"]
        if S.get("filing") == "paper":
            fid = "coj_lawyer_appointment"
            of = P_(lw.get("office")) if lw.get("office") else {}
            F.update(year=_year4(d.get("year", "")), lawyer_name=name, lawyer_id=lw.get("id", ""), license_no=lic,
                     license_type=lw.get("scope", ""), acting_for=S.get("acting_for", ""))
            if S.get("responsible_for"):
                F["responsible_for"] = S["responsible_for"]
            F.update({k: lw.get(k, "") for k in ADDR_KEYS})
            F.update({"office_" + k: of.get(k, "") for k in ADDR_KEYS})
        else:
            fid = "coj_lawyer_appointment_efiling"
            F["license_no"] = lic
            dropped += [k for k in ("acting_for", "responsible_for") if S.get(k)]
            if any(lw.get(k) for k in ADDR_KEYS) or lw.get("office"):
                dropped.append("lawyer (ที่อยู่ทนายความและสำนักงาน)")
        if S.get("appointer_names") and any(S["appointer_names"]):
            dropped.append("appointer_names (ชื่อใต้ช่องลงชื่อ)")
    return fid, {k: v for k, v in F.items() if str(v or "").strip() or k == "powers"}, dropped, None


WIT_NOTES = ("นำ", "หมาย", "นำ/หมาย", "คำสั่งศาล", "นำ/คำสั่งศาล", "ประเด็น", "เบิกตัว")


def witness_notes(S):
    """ช่องหมายเหตุของบัญชีพยาน (ผู้ใช้กำหนด 28 ธ.ค. 2569) — เตือนอย่างเดียว ไม่แก้ค่าให้"""
    out = []
    civil = "อาญา" not in str(S.get("case_type", ""))
    for i, w in enumerate((P_(x) for x in S.get("witnesses", [])), 1):
        if w.get("summary"):
            continue
        n, name = re.sub(r"\s+", "", str(w.get("note", ""))), str(w.get("name", "")).strip()
        child = "พยานเด็ก" in n
        n = re.sub(r"\(?พยานเด็ก\)?", "", n)
        who = f"อันดับ {th(w.get('no', i))} ({name})"
        person = bool(re.match(r"(นาย|นาง|นางสาว|เด็กชาย|เด็กหญิง|ว่าที่|พัน|ร้อย|สิบ|จ่า|ดาบ|พล|ดร\.|นพ\.|พญ\.|[ก-ฮ]{1,2}\.[ก-ฮ]\.)", name))
        addr = " ".join(str(w.get(k, "") or "") for k in ("address1", "address2")).strip()
        if not addr or re.search(r"จะเสนอ|จะแจ้ง|ภายหลัง|ไม่ทราบ", addr):
            out.append(f"{who} ยังไม่ระบุที่อยู่หรือผู้ครอบครอง — ป.วิ.พ. ม.๘๘ ให้แสดงที่อยู่ ศาลไม่รับอันดับที่ไม่ระบุที่อยู่ได้ (ฎ.๑๕๙๐/๒๕๔๒) ถามผู้ใช้"
                       if civil and "แรงงาน" not in str(S.get("court", "")) else f"{who} ยังไม่ระบุที่อยู่หรือผู้ครอบครอง — ถามผู้ใช้")
        if re.match(r"(บรรดา)?(สรรพ)?เอกสาร(ต่างๆ|ต่าง ๆ|ทั้งหมด|อื่น ๆ|อื่นๆ|ที่เกี่ยวข้อง|ทุกฉบับ)?$", name):
            out.append(f"{who} ระบุเอกสารกว้างเกินไป — ให้บอกชนิด ผู้ทำ วันที่ และเป็นต้นฉบับหรือสำเนา")
        if re.match(r"(เด็กชาย|เด็กหญิง|ด\.ช\.|ด\.ญ\.)", name) and not child:
            out.append(f"{who} แบบของศาลให้ระบุกรณีเด็กอายุไม่เกิน ๑๘ ปี — เติม (พยานเด็ก) ในช่องหมายเหตุ เช่น หมาย (พยานเด็ก)")
        if not n:
            out.append(f"{who} ยังไม่ระบุช่องหมายเหตุ — เลือก " + " · ".join(WIT_NOTES))
        elif "เผชิญสืบ" in n:
            out.append(f"{who} ใส่ เผชิญสืบ — กฎหมายเปิดช่องไว้แต่ทางปฏิบัติไม่ใช้ ให้ผู้ใช้ยืนยันก่อน")
        elif n not in WIT_NOTES:
            out.append(f'{who} หมายเหตุ "{w.get("note")}" ไม่อยู่ในคำที่ใช้ ({" · ".join(WIT_NOTES)})')
        elif civil and person and "คำสั่งศาล" in n:
            out.append(f"{who} เป็นพยานบุคคล ปกติใช้ หมาย หรือ นำ/หมาย ส่วน คำสั่งศาล ใช้กับพยานเอกสารหรือวัตถุ")
        elif re.match(r"(พระ(?!ราช|บรม)|สามเณร)", name) and "หมาย" in n:
            out.append(f"{who} ถ้าเป็นพระภิกษุหรือสามเณร ศาลออกหมายเรียกไม่ได้ (ป.วิ.พ. ม.๑๐๖/๑) ใช้คำบอกกล่าวแทน")
        # ผู้ต้องขัง (28 ธ.ค. 2569): ศาลสั่งผู้บัญชาการเรือนจำตามแบบ (๕๖) ไม่ใช่หมายเรียกตัวพยาน
        jail = bool(re.search(r"เรือนจำ|ทัณฑสถาน|สถานกักขัง", addr))
        if person and jail and n in ("นำ", "หมาย", "นำ/หมาย"):
            out.append(f"{who} ที่อยู่เป็นเรือนจำ — ถ้าพยานเป็นผู้ต้องขังใช้ เบิกตัว · ถ้าเป็นเจ้าหน้าที่ของเรือนจำใช้คำเดิมได้ ถามผู้ใช้")
        elif n == "เบิกตัว" and not jail:
            out.append(f"{who} ใช้ เบิกตัว แต่ช่องที่อยู่ไม่มีชื่อเรือนจำหรือทัณฑสถานที่คุมขังพยานอยู่ — ถามผู้ใช้")
    ns = [re.sub(r"\s+", "", str(P_(x).get("note", ""))) for x in S.get("witnesses", [])]
    if civil and any("คำสั่งศาล" in n for n in ns):
        out.append("มีพยานที่ใช้ คำสั่งศาล — ต้องยื่นคำร้องขอให้ศาลมีคำสั่งเรียกแยกต่างหากภายในกำหนดเวลาตาม ป.วิ.พ. ม.๙๐ ประกอบ ม.๑๒๓ การเขียนในบัญชีพยานอย่างเดียวไม่พอ")
    if any("หมาย" in n and "เบิก" not in n for n in ns):
        out.append("มีพยานที่ใช้ หมาย — ต้องขอให้ศาลออกหมายเรียกแยกต่างหากก่อนวันสืบพยาน" + (" (ป.วิ.พ. ม.๑๐๖)" if civil else ""))
    if any("เบิกตัว" in n for n in ns):
        out.append("มีพยานที่ใช้ เบิกตัว — ต้องยื่นคำร้องขอให้ศาลมีคำสั่งเบิกตัวแยกต่างหาก ระบุชื่อผู้ต้องขัง เรือนจำ เลขที่หมายขัง และเลขคดีที่ถูกขัง (ช่องที่ศาลใช้ในคำสั่งแบบ (๕๖)) "
                   "· ตรวจก่อนวันนัดว่าพยานยังอยู่เรือนจำเดิม · ไม่มีบทกฎหมายหรือแบบพิมพ์กำหนดคำที่ใช้ในช่องหมายเหตุกรณีนี้ ถ้าศาลที่ยื่นใช้คำอื่นให้ใช้ตามศาลนั้น")
    ct, cs = str(S.get("court", "")), str(S.get("case_type", ""))
    if "แรงงาน" in ct:
        dl = "ศาลแรงงานเป็นผู้กำหนด (พ.ร.บ.จัดตั้งศาลแรงงานฯ ม.๔๔)"
    elif "ผู้บริโภค" in cs:
        dl = "ศาลเป็นผู้กำหนด (พ.ร.บ.วิธีพิจารณาคดีผู้บริโภค ม.๓๑)"
    elif "ทุจริต" in ct:
        dl = "ก่อนวันตรวจพยานหลักฐานไม่น้อยกว่าเจ็ดวัน พร้อมคำแถลงเหตุผลความจำเป็นและวิธีการได้มาซึ่งพยาน (พ.ร.บ.วิธีพิจารณาคดีทุจริตฯ ม.๒๐)"
    elif not civil:
        dl = "มีวันตรวจพยานหลักฐาน ดู ป.วิ.อ. ม.๑๗๓/๑ · ไม่มี ดู ม.๒๒๙/๑ (โจทก์กับจำเลยกำหนดต่างกัน)"
    elif "ทรัพย์สินทางปัญญา" in ct:
        dl = "มีวันเปิดเผยพยานหลักฐาน ดูข้อกำหนดคดีทรัพย์สินทางปัญญาฯ ๒๕๖๖ ข้อ ๔๐ · ไม่มี ดู ป.วิ.พ. ม.๘๘"
    else:
        dl = "ก่อนวันสืบพยานไม่น้อยกว่าเจ็ดวัน (ป.วิ.พ. ม.๘๘) · คดีมโนสาเร่ศาลเป็นผู้กำหนด (ม.๑๙๓ ตรี)"
    out.append("ตรวจกำหนดเวลายื่นก่อนส่ง: " + dl)
    if "ประเด็น" in ns:
        out.append("มีพยานที่ใช้ ประเด็น — ต้องขอให้ศาลที่พิจารณาคดีส่งประเด็นไปสืบที่ศาลอื่น (ป.วิ.พ. ม.๑๐๒ · คดีอาญา ป.วิ.อ. ม.๒๓๐)")
    return out


def drafting_notes(S):
    """ข้อควรแก้ของเนื้อความแบบ (๗) — เตือนอย่างเดียว ไม่เติมข้อเท็จจริงให้"""
    if S.get("form") == "witness_list":
        return witness_notes(S)
    if S.get("form") != "request":
        return []
    txt = " ".join(x if isinstance(x, str) else str(x.get("text", "")) for x in S.get("body", []) if isinstance(x, (str, dict)))
    plain = re.sub(r"[\[\]{}*_~]", "", txt)
    out = []
    if "ปรากฎ" in plain:
        out.append('สะกดผิด: "ปรากฎ" ต้องเป็น "ปรากฏ" (ฏ ปฏัก)')
    # ขอเลื่อนคดีเพราะติดว่าความ (ผู้ใช้กำหนด 28 ธ.ค. 2569)
    m = re.search(r"ติดว่าความ|(?:มีนัด|ต้อง|ติดนัด)ว่าความ", plain)
    if m and "เลื่อน" in plain + " ".join(request_subject(S)):
        rest = plain[m.start():]
        lack = [n for n, pat in (("ศาลที่ติดว่าความ", r"ศาล"), ("เลขคดี", r"คดีหมายเลข|หมายเลขดำ|หมายเลขแดง"), ("คู่ความของคดีนั้น", r"ระหว่าง"),
                                 ("วันเวลานัดของคดีนั้น", r"วันที่|วันเดียวกัน|วันและเวลา|วันเวลา"), ("ข้อความว่านัดไว้ก่อน", r"ไว้ก่อน|ก่อนคดีนี้"),
                                 ('ประโยค "รายละเอียดปรากฏตาม… เอกสารท้ายคำร้องหมายเลข …"', r"ปราก[ฏฎ]ตาม")) if not re.search(pat, rest)]
        if lack:
            out.append("ขอเลื่อนคดีเพราะติดว่าความ ต้องลงรายละเอียดพอสังเขปและอ้างเอกสารท้าย ยังขาด: " + " · ".join(lack) + " — ถามผู้ใช้ ห้ามเติมเอง")
    return out


def render_via_original(S, routed, out_pdf, out_docx):
    """กรอกลงไฟล์ของศาลด้วย court_original.py — ไม่มีไฟล์ของศาลหรือสคริปต์ ให้หยุด ห้ามวาดแทน"""
    fid, fields, dropped, body = routed
    here = os.path.dirname(os.path.abspath(__file__))
    co = os.path.join(here, "court_original.py")
    if not os.path.exists(co):             # ดึง court_form.py มาไฟล์เดียวตามคู่มือ — ดึงคู่ของมันให้เอง (ทะเบียน แผนที่ช่อง ไฟล์ศาล court_original.py ดึงเอง)
        import urllib.request
        try:
            urllib.request.urlretrieve("https://raw.githubusercontent.com/Amataykul/court-form/main/court_original.py", co + ".part")
            os.replace(co + ".part", co)
        except Exception as ex:
            print("คำเตือน — ต้องแก้ก่อนส่งไฟล์:")
            print(f'  - แบบ {S["form"]} กรอกลงไฟล์ที่ศาลเผยแพร่ ({fid}) แต่ไม่พบ court_original.py ข้างสคริปต์ และดึงจากคลังไม่ได้ ({ex}) — '
                  "ดึง repo court-form ทั้งชุด (git clone https://github.com/Amataykul/court-form) แล้วรันใหม่ · ระบบไม่วาดแบบและไม่ทำตราครุฑขึ้นเอง")
            sys.exit(2)
    if out_docx:
        assemble(S)                    # ใช้เฉพาะเนื้อความของร่าง Word (ไม่มีครุฑ ไม่ใช่แบบพิมพ์ศาล)
        write_docx(S, out_docx, docx_title(S))
    import tempfile, subprocess
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump(dict({"court": S.get("court", ""), "form": fid, "fields": fields}, **(body if isinstance(body, dict) else {"body": body} if body else {})), tf, ensure_ascii=False)
    try:
        rc = subprocess.run([sys.executable, co, tf.name, out_pdf]).returncode
    finally:
        os.unlink(tf.name)
    if rc == 0:
        print(f"แบบ {S['form']} กรอกลงไฟล์ที่ศาลเผยแพร่ ({fid}) — ตราครุฑและตัวแบบมาจากไฟล์ของศาล · คำตอบที่ส่งไฟล์ต้องบอกที่มาและวันที่ดึงไฟล์ต้นฉบับ (บรรทัด ต้นฉบับ: ข้างบน)")
        if S.get("_route_note"):
            print("คำเตือน (ต้องบอกผู้ใช้): " + S["_route_note"])
        for k in dropped:
            print(f"หมายเหตุ: ไฟล์ของศาลไม่มีช่องสำหรับ {k} จึงไม่ได้พิมพ์ลงแบบ — ต้องบอกผู้ใช้")
    sys.exit(rc)


# แบบที่ยังไม่ได้ย้ายไปกรอกลงไฟล์ของศาล: หน้าของศาลที่มีไฟล์เปล่า (แบบทั่วไปหาไฟล์จาก forms/sources_coj.json เอง)
BLANK_AT = [("admin_", "ศาลปกครอง", "https://www.admincourt.go.th/service/service-form"),
            ("consumer_", "แบบ ผบ. — ขอไฟล์จากศาลที่ยื่นหรือเว็บของศาลนั้น (คลังยังไม่มีไฟล์แบบ ผบ. ที่ยืนยันที่มาแล้ว)", ""),
            ("labor_", "ศาลแรงงานกลาง", "https://lbc.coj.go.th/th/content/category/index/id/2763"),
            ("ipitc_affidavit", "ศาลทรัพย์สินทางปัญญาฯ กลาง", "https://ipitc.coj.go.th/th/content/category/detail/id/2704/iid/361283")]


def no_draw(S, out_pdf, out_docx):
    """แบบที่ยังไม่มีแผนที่ช่องบนไฟล์ของศาล: ไม่วาดแบบและไม่ทำตราครุฑขึ้นเอง (ผู้ใช้กำหนด 31 ธ.ค. 2569) — ส่งไฟล์เปล่าของศาลแทน"""
    form = S["form"]
    print("คำเตือน — ต้องแก้ก่อนส่งไฟล์:")
    print(f"  - {FORMS.get(form, form)} ({form}) ยังไม่ได้ย้ายไปกรอกลงไฟล์ของศาล ระบบไม่วาดแบบพิมพ์และไม่ทำตราครุฑขึ้นเอง จึงไม่ได้สร้างไฟล์แบบที่กรอกแล้ว "
          "— แจ้งผู้ใช้ตรง ๆ และห้ามสร้างแบบด้วยวิธีอื่น")
    if out_docx:
        assemble(S)
        write_docx(S, out_docx, docx_title(S))
        print(f"  - เขียนร่างข้อความ {out_docx} (ไม่มีตราครุฑ ไม่ใช่แบบพิมพ์ศาล ใช้คัดข้อความลงแบบของศาลเท่านั้น)")
    got = False
    try:
        import court_original as co
        sp = os.path.join(co.FORMS, "sources_coj.json")
        if not os.path.exists(sp):
            import urllib.request
            sp = os.path.join(co.CACHE, "forms", "sources_coj.json")
            os.makedirs(os.path.dirname(sp), exist_ok=True)
            urllib.request.urlretrieve(co.RAW + "forms/sources_coj.json", sp)
        src = json.load(open(sp, encoding="utf-8"))
        for f in src["files"]:
            if form in f["used_by"]:
                out = os.path.splitext(out_pdf)[0] + "_แบบเปล่าของศาล_" + os.path.basename(f["file"]).split("_")[0] + ".pdf"
                shutil.copyfile(co.original_path({"original": f}), out)
                print(f'  - ไฟล์เปล่าของศาล {f["no"]}: {out} · ที่มา {f["url"]} ดึงเมื่อ {f["fetched"]} — ส่งไฟล์นี้ให้ผู้ใช้กรอกเอง')
                got = True
    except SystemExit:
        raise
    except Exception as ex:
        print(f"  - หาไฟล์เปล่าของศาลในคลังไม่ได้ ({ex})")
    if not got:
        for pre, nm, url in BLANK_AT:
            if form.startswith(pre):
                print(f"  - ไฟล์เปล่าของศาล: {nm} {url}")
    sys.exit(2)


def render(spec_path, out_pdf, out_html=None, out_docx=None):
    from playwright.sync_api import sync_playwright
    S = thai_spec(json.load(open(spec_path, encoding="utf-8")))
    P = float(S.get("line_pitch_pt", 32))
    if str(S.get("form", "")).startswith("ipitc_") and S.get("form") != "ipitc_affidavit":
        print(f'แบบ {S["form"]} เป็นแบบที่กรอกลงไฟล์ต้นฉบับของศาล — ใช้: python3 court_original.py <spec.json> <out.pdf> '
              "(ดูชื่อช่องด้วย court_original.py --fields " + S["form"] + ")")
        sys.exit(2)
    # ด่านศาลและแบบ — ตรวจก่อนสร้างทั้ง PDF และ Word
    gate_errors, gate_notes = court_gate(S)
    if gate_errors:
        print("คำเตือน — ต้องแก้ก่อนส่งไฟล์:")
        for e in gate_errors:
            print("  - " + e)
        sys.exit(2)
    for n in gate_notes:
        print("หมายเหตุด่านศาลและแบบ: " + n)
    for n in drafting_notes(S):
        print("คำเตือน (ต้องบอกผู้ใช้): " + n)
    routed = _routed_fields(S)
    if routed:
        return render_via_original(S, routed, out_pdf, out_docx)
    return no_draw(S, out_pdf, out_docx)
    # ---- ส่วนวาดแบบเดิม เลิกใช้ 31 ธ.ค. 2569 (คงไว้ชั่วคราวให้ใช้อ่านถ้อยคำตอนทำแผนที่ช่อง ห้ามเปิดใช้) ----
    # ด่านตราครุฑ (ผู้ใช้แจ้ง 15 ธ.ค. 2569 ว่าผู้ใช้บางรายได้ไฟล์ที่ครุฑไม่ขึ้น) — ภาพต้องใช้ได้ก่อนสร้างไฟล์
    gp_err = garuda_problem(garuda_png()) if form_has_garuda(S) else None
    if gp_err:
        print("คำเตือน — ต้องแก้ก่อนส่งไฟล์:")
        print("  - " + gp_err)
        sys.exit(2)
    flows, seq = assemble(S)
    if out_docx:
        write_docx(S, out_docx, docx_title(S))
    fdir = font_dir()
    fset = next((fs for fs in FONT_SETS if os.path.exists(os.path.join(fdir, fs[0][0]))), None)
    if fset is None:
        raise SystemExit(f"ไม่พบไฟล์ฟอนต์ TH Sarabun ใน {fdir}")
    font_css = "".join(
        f"@font-face{{font-family:'CourtThai';src:url('{data_uri(os.path.join(fdir, fn), 'font/ttf')}');"
        f"font-weight:{w};font-style:{st}}}" for fn, w, st in fset if os.path.exists(os.path.join(fdir, fn)))
    css = font_css + CSS % {"ff": FONT_FAMILY} + f":root{{--P:{P}pt}}"

    # ความกว้างและระยะบรรทัดของแต่ละ flow ตามหน้าต่างแรกที่ใช้
    geo = {}
    for it in seq:
        if isinstance(it, Page) and it.flow:
            fid, top, bot, *o = it.flow
            o = o[0] if o else {}
            geo[fid] = (o.get("left", LM), o.get("right", RM), o.get("pitch", P))
    for k in flows:
        geo.setdefault(k, (LM, RM, P))

    def doc(inner):
        return (f'<!doctype html><html lang="th"><head><meta charset="utf-8"><style>{css}</style></head>'
                f'<body>{inner}</body></html>').translate(UNPUA)

    errors = []
    # ระยะบรรทัดต่ำกว่า ๒๒ pt ทำให้สระบนและวรรณยุกต์ซ้อนของตัวอักษร ๑๖ pt ถูกตัด (ทดสอบ 13 ธ.ค. 2569: ๑๗ และ ๑๙ pt ถูกตัด)
    for k in ("line_pitch_pt", "row_pitch_pt"):
        if k in S and float(S[k]) < 22:
            errors.append(f"{k} = {S[k]} ต่ำกว่า ๒๒ pt — สระบนหรือวรรณยุกต์จะถูกตัด ใช้ค่าตั้งต้นหรือไม่ต่ำกว่า ๒๒")
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page()
        meas = "".join(f'<div class="flowsrc" id="m_{k}" style="width:{geo[k][1]-geo[k][0]}pt;position:relative;'
                       f'--P:{geo[k][2]}pt">{v}</div>' for k, v in flows.items())
        pg.set_content(doc(meas))
        pg.evaluate("document.fonts.ready")
        info = pg.evaluate(MEASURE_JS, P)
        flows = {k: info[k]["html"] for k in flows}
        if os.environ.get("COURT_FORM_DEBUG"):
            print({k: (v["n"], v["keeps"]) for k, v in info.items()}, file=sys.stderr)
        pages_html, pageno, used = [], 0, {}

        def place(page, fid, top, bot, o):
            Pp = o.get("pitch", P)
            cap = int((bot - top) // Pp)
            st = used.get(fid, 0)
            n = chunk(info[fid], st, cap) if st < info[fid]["n"] else 0
            if o.get("strict") and info[fid]["n"] > cap:
                errors.append(f'{o["strict"]} (ยาว {info[fid]["n"]} บรรทัด รับได้ {cap})')
            mask = None
            if o.get("tail_norule"):
                # ไม่ขีดเส้นใต้ส่วนลงชื่อท้ายเรื่อง และใต้ที่ว่างหลังจบเรื่องในหน้าสุดท้าย (ตามแบบของศาล ทป.)
                tot, tl = info[fid]["n"], int(o["tail_norule"])
                last = st + n >= tot
                mask = lambda i: (st + i) < tot - tl if (i < n or last) else True
            page.add(window(fid, top, st, cap, n, Pp, o.get("left", LM), o.get("right", RM),
                            o.get("rule", "solid"), o.get("cols"), mask))
            if o.get("frame"):
                page.add(f'<div class="frame" style="top:{top}pt;left:{LM}pt;width:{RM-LM}pt;height:{cap*Pp}pt"></div>')
            used[fid] = st + n

        for it in seq:
            if isinstance(it, Page):
                pageno += 1
                if it.flow:
                    fid, top, bot, *o = it.flow
                    place(it, fid, top, bot, o[0] if o else {})
                    if getattr(it, "turn", None) and used[fid] < info[fid]["n"]:
                        it.add(text_at(806 if it.turn is True else it.turn, 520, "(พลิก)"))
                    if getattr(it, "last_only", None) and used[fid] >= info[fid]["n"]:
                        it.add(it.last_only)
                pages_html.append(it.html())
                continue
            _, fid, style = it
            copt = S.get("_cont_opts", {}).get(fid, {})
            first = True
            while used.get(fid, 0) < info[fid]["n"] or (first and style == "list"):
                pageno += 1
                px = Page("p40")
                o = {}
                if style == "p2" and pageno == 2:
                    pn = f"-{th(pageno)}-" if S.get("_p2_dash") else th(pageno)
                    px.add(f'<div class="hd" style="top:38pt;left:0;width:{PT_W}pt;text-align:center">{pn}</div>')
                    top, bot = 72, BOTTOM
                elif style == "adm":      # ใบต่อแบบศาลปกครอง: หัว "แผ่นที่" มุมขวาบน
                    px.add(text_at(48, RM - 120, f"แผ่นที่ {th(pageno)}", "width:120pt;text-align:right"))
                    top, bot = 84, BOTTOM
                elif style == "wit15":
                    # ต้นฉบับ: หน้า ๒ = ด้านหลังของ (๑๕) หัวตาราง + ๑๗ แถว · ใบต่อ (๑๕ ทวิ) ด้านหน้า ๑๕ แถว มี (พลิก) · ด้านหลัง ๑๕ แถว
                    wfront = pageno >= 3 and pageno % 2 == 1
                    if wfront:
                        px.add(circle(45, 72) + text_at(38, 100, "(๑๕ ทวิ)") + text_at(60, 100, "บัญชีพยาน"))
                        px.add(row(86, [("t", "คดีหมายเลขดำที่"), ("f", S.get("black_no", ""), 70), ("t", "/๒๕"),
                                        ("f", yy(S.get("black_year", "")), None)], left=360))
                        px.add(row(110, [("t", "คดีหมายเลขแดงที่"), ("f", S.get("red_no", ""), 70), ("t", "/๒๕"),
                                         ("f", yy(S.get("red_year", "")), None)], left=353))
                    top = witness_head(px, 150 if wfront else 58)
                    wn = 17 if pageno == 2 else 15
                    bot = top + wn * WPITCH
                    o = {"cols": WCOLS, "frame": True, "pitch": WPITCH, "rule": "dotted"}
                    lab, nm = S.get("_wit_sig", ("ผู้ระบุ", None))
                    px.add(sigline(bot + 38, 330, 470, lab, nm, prefix=None))
                    wst = used.get(fid, 0)
                    if wfront and wst + chunk(info[fid], wst, wn) < info[fid]["n"]:
                        px.add(text_at(bot + 44, 520, "(พลิก)"))
                elif style == "prop8":     # รายการทรัพย์เกินหนึ่งแผ่น: ต่อด้วยแบบ (๘) แผ่นถัดไป เลขอันดับต่อเนื่อง ยอดรวมลงแผ่นสุดท้าย
                    px.kind = "first"
                    px.add(circle(68, 86) + text_at(62, 112, "(๘)"))
                    px.add(f'<img class="garuda" src="{GARUDA}" style="top:58pt;left:266pt;width:62pt">')
                    px.add(row(122, [("t", "คดีหมายเลขดำที่"), ("f", S.get("black_no", ""), 70), ("t", "/๒๕"),
                                     ("f", yy(S.get("black_year", "")), None)], left=360))
                    px.add(row(149, [("t", "คดีหมายเลขแดงที่"), ("f", S.get("red_no", ""), 70), ("t", "/๒๕"),
                                     ("f", yy(S.get("red_year", "")), None)], left=353))
                    px.add(text_at(176, 0, S.get("title", "บัญชีทรัพย์"), f"width:{PT_W}pt;text-align:center"))
                    top, bot = property_head(px, 200), 700
                    px.add(property_total_box())
                    px.add(sigline(770, 330, 505, S.get("signer_label", "ผู้ยื่น"), S.get("signer_name"), prefix=None))
                else:
                    # หัวแบบ (๔๐ ก.) ตามต้นฉบับ: วงกลม เลขแบบ และ สำหรับศาลใช้ มุมขวาบน · เลขหน้ากลางหน้าทุกหน้า รวมใบต่อรายละเอียดคู่ความ
                    # (ผู้ใช้กำหนด 25 ธ.ค. 2569: ใบต่อรายละเอียดคู่ความต้องมีเลขหน้าไล่ตามลำดับ)
                    px.add(circle(58, 72) + f'<div class="hd" style="top:52pt;left:100pt">(๔๐ ก.)</div>'
                           + text_at(44, 455, "<u>สำหรับศาลใช้</u>"))
                    px.add(f'<div class="hd" style="top:52pt;left:0;width:{PT_W}pt;text-align:center">{th(pageno)}</div>')
                    top, bot = 96, BOTTOM
                place(px, fid, top, bot, {**copt, **o})
                if style == "prop8" and used[fid] >= info[fid]["n"]:
                    px.add(property_total_values(S))
                pages_html.append(px.html())
                first = False

        # ด่านกันข้อมูลหาย: เนื้อหาส่วนใดวางลงแบบไม่หมด (แบบไม่มีใบต่อ) ต้องไม่ผ่าน ห้ามตัดทิ้งเงียบ
        for fid_, inf_ in info.items():
            if fid_ in used and used[fid_] < inf_["n"] and not any(f"รับได้" in e for e in errors):
                errors.append(f'เนื้อหาส่วน "{fid_}" ยาวเกินที่แบบรับได้ (มี {inf_["n"]} บรรทัด วางได้ {used[fid_]} บรรทัด) '
                              f'— ส่วนที่เกินจะไม่ปรากฏในไฟล์ ให้ย่อ หรือแยกเป็นเอกสารแนบ')
        body_html = re.sub(r'(<div class="flowcopy" data-flow="([^"]+)"[^>]*>)(</div>)',
                           lambda m: m.group(1) + flows[m.group(2)] + m.group(3), "".join(pages_html))
        # ระยะบรรทัดเฉพาะ flow
        for k, (l, r, pp) in geo.items():
            if pp != P:
                body_html = body_html.replace(f'data-flow="{k}" style="', f'data-flow="{k}" style="--P:{pp}pt;')
        pg.set_content(doc(body_html))
        pg.evaluate("document.fonts.ready")
        bad = pg.evaluate("""() => { const bad = [];
          document.querySelectorAll('.f').forEach(f => { const v = f.querySelector('.v');
             // ชื่อศาลยาว (เช่น ศาลทรัพย์สินทางปัญญาและการค้าระหว่างประเทศกลาง) ลดขนาดอักษรได้ถึง ๑๒ pt ห้ามย่อชื่อศาลเอง
             if (v && (f.dataset.name === 'ศาล' || /^(ชื่อฝ่าย|ฝ่ายโจทก์|ฝ่ายจำเลย)/.test(f.dataset.name))) { let z = 16;
                while (v.offsetWidth > f.clientWidth + 1 && z > 12) { z -= 0.5; v.style.fontSize = z + 'pt'; } }
             if (v && v.offsetWidth > f.clientWidth + 1) bad.push((f.dataset.name || 'ช่อง') + ' = "' + v.textContent + '"'); });
          document.querySelectorAll('.mw').forEach(m => { const mx = parseFloat(m.dataset.maxw) * 96 / 72;
             if (m.offsetWidth > mx + 1) bad.push(m.dataset.name + ' = "' + m.textContent.trim() + '" (กว้าง ' + Math.round(m.offsetWidth * 72 / 96) + ' pt ที่ว่าง ' + m.dataset.maxw + ' pt — แบ่งเป็นสองบรรทัดหรือย่อ)'); });
          // ข้อความใดเลยขอบกระดาษ ไม่ผ่านเสมอ
          document.querySelectorAll('.page').forEach((pgEl, pi) => { const pr = pgEl.getBoundingClientRect();
             pgEl.querySelectorAll('.tx, .hd').forEach(t => { const rg = document.createRange(); rg.selectNodeContents(t);
                for (const r of rg.getClientRects()) if (r.width > 1 && (r.right > pr.right - 20 || r.left < pr.left + 20)) {
                   bad.push('หน้า ' + (pi + 1) + ': ข้อความล้นขอบกระดาษ = "' + t.textContent.trim().slice(0, 40) + '"'); break; } }); });
          return bad; }""")
        for a in arabic_left(pg.evaluate("document.body.innerText")):
            errors.append(f"พบเลขอารบิกในแบบ (ต้องเป็นเลขไทยเท่านั้น): …{a}…")
        if out_html:
            open(out_html, "w", encoding="utf-8").write(pg.content())
        pg.pdf(path=out_pdf, prefer_css_page_size=True, print_background=True)
        br.close()
    # ตรวจผล: แบบที่มีครุฑต้องมีภาพครุฑอยู่ใน PDF จริง (หน้าแรก)
    if form_has_garuda(S):
        first_page = body_html.split("</section>", 1)[0]
        if 'class="garuda"' not in first_page:
            errors.append("หน้าแรกของแบบไม่มีตราครุฑ (ห้ามส่งไฟล์ · ห้ามวาดครุฑเอง)")
        if open(out_pdf, "rb").read().count(b"/Subtype /Image") < 1:
            errors.append("ไฟล์ PDF ไม่มีภาพตราครุฑ (ห้ามส่งไฟล์ · ตรวจด้วย pdfimages -list -f 1 -l 1)")
    if out_docx:
        import zipfile
        with zipfile.ZipFile(out_docx) as z:
            dx = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", z.read("word/document.xml").decode("utf-8")))
        for a in arabic_left(html.unescape(dx)):
            errors.append(f"พบเลขอารบิกในไฟล์ Word (ต้องเป็นเลขไทยเท่านั้น): …{a}…")
    if bad or errors:
        print("คำเตือน — ต้องแก้ก่อนส่งไฟล์:")
        for b in bad:
            print("  - ข้อความยาวเกินช่อง:", b)
        for e in errors:
            print("  -", e)
        # ไม่ผ่านด่านตรวจ = ไม่มีไฟล์ (เดิมยังเขียน PDF ที่ข้อความถูกตัดออกมา เสี่ยงถูกนำไปใช้) · เก็บไฟล์ไว้ดูได้ด้วย COURT_FORM_KEEP_BAD=1
        if not os.environ.get("COURT_FORM_KEEP_BAD"):
            for fp in (out_pdf, out_docx):
                if fp and os.path.exists(fp):
                    os.remove(fp)
            print("ไม่ได้เขียนไฟล์ — แก้ตามคำเตือนแล้วรันใหม่")
        return 2
    print(f"สร้าง {out_pdf} แล้ว ({pageno} หน้า)")
    if out_docx:
        print(f"สร้าง {out_docx} แล้ว (ร่างสำหรับแก้ต่อ ไม่ใช่แบบพิมพ์ศาล — ส่ง PDF เป็นไฟล์หลัก ส่ง Word เฉพาะเมื่อผู้ใช้ขอ)")
    return 0


# ตราครุฑในหัวแบบ (ฝังไว้ในไฟล์ เพื่อให้สคริปต์ไฟล์เดียวทำงานได้โดยไม่ต้องมีไฟล์ประกอบ)
GARUDA_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAXEAAAGQAQMAAABiUcLAAAAABGdBTUEAALGIlZj0pgAAAAZQTFRFAAAA////pdmf3QAAAAlwSFlz"
    "AAAuJAAALiIBfLs+jwAAHklJREFUeJzNnM+PI0eW3yM7251tT7mihbnUGLWMXsxhju6GFlgKw2FoMAddDAz8H7Sgg25GCX0YNsRh"
    "Js2BuAYE5Rw1QG1z/Fd4FpjdSi7byjWwaPpmGxC6k5tr8TYdNAF30BWK8PdF8kdWFatVPdjDFiCpivwwM/LFi/e+70VQzL3VT8L+"
    "OfKv35Iv35IfvCUfvh1vohuxdsNrfjNerHklbsSbDV/cjNcbPpM34/kfyX9+DW8v/klm9PxBfKPrm6Di7fENebbmW2/Hm+7NeLvl"
    "5Q352PPa3PD698Tb8c2KX9yQdy3+dnw78nx5U17+sby8IT/w/OTrm/F2zeenN+Unfxz/9O344Y35mefTm/Lxmv/iptcvqvHckDef"
    "FnHFi5vxTyp+8PymvPLjCac35Ree5zflV563fLo3Pi+v8AtvT8PzdB+/uPyCXowrfl7xpp4rz526yveJ1xs+Y3L35hV6y6t0PvR/"
    "M1b7wB5+sfD2XAyXOf1pw4LtHryogdM1Xyqar2Ve8VpkLNrHW9bz/12Wfn6Xk6XP10XM9C6xjmuPwhAI8VOWhQRfjheeHxvugi3U"
    "r12+u+bnmQA/n628qQdKFjuLJjuzsHjDJ54vKz7KzPrG9LP7TbGoSnB5nnDPGzKeFYOsZtAdPzZhlaDz/DPi89Jo5+ZG8kQUG4Pa"
    "B9tP9l3W8S9P09zzS9NxL7NuWwRObwxqm7s7cdXwL6fpMAI/XdhuPMpYtxs6szGo6YrNb4xZ7l/mo+GQ+JVtScyVUVKzDa97G17f"
    "esSjjH4TDT6o+HZDfsZeFvC4LW83vIp1NCliSLZGq+JbThzLaTIaW7blF27z5LBdf6HiwdK2W9yP5/fxKJG5Gg0N6234mRtueOGK"
    "E90OFwZ87nmRJrLUgsM6kzVVbjWdYrFudhn4Vk94/qmYFkLBnkpulWW+/SSm1xyAV7rTExPwr16IV6XQ7abM3PZnuOWdDlxkwStt"
    "pOdfinkpTKMZ73zSpXiCzU/mBjaaqEdKV/xULOfSNu65mkzkNV7HJZxLBQv1XsWnq/mZFYGthSFRW8CI+yaOVDgrPiF+Pp/q+ciK"
    "cDtFl3jHdafLVVRmnww8/8rwkZFhPa3yVzV+qDtKqChPHhO/nJcWfBxd4PMaPzEPlVzwIStpfpdLhZCrcde4dsnB7nndzAaFW6Zp"
    "4HmEITmarhyvh6gsqGn2hfO8GOfk/7OVBr9woh6i6qEIjz5QxA88X0IvjfKlG9VHUDT5y+1fOh7oePlMRn59zUwv/sv50tVmyI1V"
    "l+9mw8QTzFnWi1Jav5ntydMCIWuy45NOr7EbkJWQPPPM8EPPOymfFnO39XjiH9jj2gPI0sp8prAgwT+LpXt+8vEF/nbgWK1IEcSX"
    "WeOY4tsX8VnF17LSYeiSn9b4mZNpmbSbxKfiZcGbP6rzVkQuq+WvFNY+nCfd+57n0+LnzegCL1M31jUeweF4XnQYjT9N54v8NxH5"
    "5M6AHNOy45FPTsGr9z0/Xap5P7zIC7eouVPFjwtF84XL63w8cPaN/Jfv5f2ZGnp+ZaLxBIOujV+4WY3H5CQPs3Ay9vzSuMFsXOPn"
    "TqRuUhs/Jp89zqJJn+JPurJxX89q/MSJfFpfMOBv/TDhw9DHKy3lRT5zw/GQj12+eQHOeCf6XPDI80aMvjQndV72M8YRdC7ybVHx"
    "Vk5Puyex3ToM8hh+Il3nDznrCh9vX8FdT3tH8e5yfw/6AX1ix9uGYLpd8U4snraZ3PHPWaA64D+o8S0ZqK6Pz/OX6epvGkzuqmbo"
    "Ld2NPwu2z1s6BPOwULLi8/Ozw0cIYOt3dZqiBpJusuXHzjRNOM5iz7+auNGzE8Y2XQLFc7eAd0zyzQrqO/2J+WCQxUPPz9yo6Nb5"
    "Emufu2nGd/yHeo4smVJ8e63cSPUY2ywQDb4II5du6+LAqf7iGz577fmldqNuO9wuKB2Rbgyd2PIsLoJZISYl+f/5yslRmwu12vB5"
    "ISmzyi3/QBTBpJDRhPiVcWJ6FvFsyyMrsG5g5Wdx9YJtMvYw+sdO5PWGtvFg+jJi7JM1bwq8bR8wfuh2vOLzgqe03k1b5q+mmM4f"
    "bnjFk5XtsNvHG76ThJirQjY8L0U5L4+inTZRkq1MR2StLe/yIs5Ve80PF3N1HOkdr1jzqCNVd8vH+bicql5Lej7XEyP6yUYc6ll2"
    "nxy688sNf3LAB/M0Mx3Pi9IEVmRhsTZf9hHpZNZobPmA3YnyL0Lt9arhGhPIM75po2QfD10BMcq34w+RbtLTaFHxPzVxAtXnJmt3"
    "KSLu/TP/ndhc3yXvi6d8nHk9X1jM5GTuBumGF84g+sx/t74AFGuQyWMx8PWFRiotxHiiw7UOnxP/AKvq1+vrF5i7zB7JyNcX2rjh"
    "kmNOH8/X/GeShuCW/dH6gSTjfXPPcl8vGBOXy0HJgtl6AZTJmo/W/FfQsZEJDAQq8Vaq5azM4s2CWWbC1zKKrw38NLJC6FB3mefd"
    "QH+iPpqZjQMtsnCAR3yZiQ0f2oYsuNJrfmLfMYFijbWaX0HSfmhanG341skBk5kYq3uej0vMF/jeWp1rc8BCc/+AubgyfwuLWyZy"
    "oDq+vosXCBhZJzJb/jAKNAvG676EfdBmrH0YR4X2/C81pIa6J/X9eM0/5xRv/9s6AxiE0nan0RPjiv+JDfVjXHy8FkwLM3UFk8Pf"
    "rK+vw6TZfdTt9sKqnm1DWp3Y+yxaZ7ClmbjinnQbXkUFM8y8b6KKl3Jom70WRl9FxPN+9mhspf0Tu+ZDWA/Lz/CKH43G/699KNmm"
    "D3o+hq637MHxmkfV1C+E5lpU9XI6Lb4nEjHYFGmrSZZFqCaPDyt+TJVfDKPIip8iAqaIXpsic+XGRe7uthqNyj5DFyW3jIrZqqz6"
    "IQvLh0jBJLzo/W/db8AftYWpzM+RoD5Qj1ywqPohM+0GgQshxyqDGvdXxcQdtXjFG2jdMC9KGy6qfk5h4gye+sitJYFx3dnAHrfm"
    "FY+bGpEPcsOzqr+khEARkah4LTns7e6noeWd11XAVnQLJOvfil9t+NQiwGi5kUDMNt4x6UJVAQyy1CAdciYPKl6LsePRhPgqY7Fv"
    "2CdmMlnnX9hNI1rzxDT4mldxmgXUzq1W2L8s2Yku7jSjtTmd7khzGOp1vw4rDSGRUblQSdYfj/uZ1kfNKt3hZVQimvGiU/UDV30b"
    "5YbF0aZH8eO/C5OT7r2WjxdkM7Igi/uonzw/c/3S/ZqKSj/B9tPn0cFJIzj1PM0J6pEQM6SqfuZKueIjZyKUR6pN/OP0aeM+H1Y8"
    "zflE6zuRiYo1b4QJMO1jH/kovI4etKPInX60Nr/LFUM1J7Kqv6oRnGgZkP5nPyH+KR6m774mfklF3LBgiLG9TT8W+Ru3EvgHnsWJ"
    "R0mnwq/DyvlhItSEkuktnzndFhyP7xR8xL37VNrQVnyCEdpGgII73PA2Vr9w/G6oBeUuQD9+KfFAw6/ndL87ZKLIaVRUzTXv380Y"
    "dQEMhB94OKDLyT6+I6HjlMrarLPuh0s8bm5ZF0OxXcig96ZppuX093OHiptMBL4IVKDXfCPO4plTJPjAh/a9eQJv4n89d+oJeUhh"
    "OYKvihZrfiRUoBBHKaEi9LGH8wIVr/jJ3NGSpQXfiJJY8Q0/HSLACCuoxyICqMkSRXvS7syLYElzTI0kFBCiXPM5HOiE2SDDs/HB"
    "hJTHyzTrnpCkpBWB+NYgC0zWfKngCOyQUcIO4VaHHaQUWJCxFk8pQBRTI1Ww3PAz+GC/A9EJgwY2sI0WBYDFnLUEeb9GaFIfF3w2"
    "3Oyn4FUTY84jxHrWdI0Gz+67yauJ4YZWC6YrQ8AebPYjNFwTt1jCoJA9Xcc4g7NE06Huk0QskEoC+NGdzX4HBV6oc01e3RniTjxD"
    "vOUJX2QMY8g0Hpi6EGLDw7kc5VDwTzDRbALX6+MTpSJNHBhSN1I1tzyKSIlHCAtnllPH3isoEpkmrvmnubNIbEEW4jZyywvkKMW4"
    "ionPmorEun6ScfsepHakC4nyJqD14Xn7SKC8BK89r1qKF7jeOfJ8s0S4GVMQ0nCJDd9FLpq5/xLhjssReBL/j9jyWexaJTw5JD4T"
    "zG34GAoDwQIqzr0euaLdZZR/X0PftJYIPrA7/7/Mu6PnnVQixuoq2tG38xGevXcMzw/nmP/fLx21neCL4f8Md7xFeRE6qJYV+KEc"
    "RZRFp89QNi7JsEinTCTRlj9z7M8wBib6xHORDsjLRs9jd3ruQnMUUuOM7fgR9SwZuyUy36kZTTEBqOJG0j391EZ4MniDn+o1n9JC"
    "bbNYFE/Ao/RWjaiw8Wjknp4bznx3MwvzLT8dYQFgtifq4VwaGSqMN4TMz92LT7VgKOXORkzseLIEiYGiE4AHGjPGF7Sf8OJTiG+e"
    "hCkCy248JU01nlF1A4znPtTxBCrKhH3wRXwXN6P6JN3yCwptE2rhgqesMcit5GSUF58mRrAQxhA+eVY8CWg4BOWQOQVRiDvXFOq1"
    "cy91QKuayhm74w3UHBwiO5Bjz0OKQGtSfLeaepOWLv/7HW8RLXy4FQviv4mcEEPnXatDaYRykjmSW96RpKDm9rDzAV6dz91TPrI/"
    "97zEEqacVDyId/zt2PheZtaMwL9auhE/M7RdaU/iZyz0K8XnwjWf0L2K2CbG84UcCalJXr34EJUEPYIKiss8gu49z6PQTJ1MPP9T"
    "WALWQ/jt1/jTO3hPJawbk2ZNEXtsj7Vjks4oCi37N5jesMa/9GlEQVEmFDQaYW66tw/w0VOqghBcIQCjGj/NWtL9DpktVMHUJeaE"
    "qQ9zGuRRVED6oR50htf4uWayDTk8RJSYuqEha82RBBCzJhnzhRk9x453PoRZPtG0jAwmNJrjig+YinTFe5Ns+NKPkZNS8Lw5vBO9"
    "dsIiTkRuXp6RS9T5BbmUpHidUZvgW/hGtCQo1HCDCfjsTp2vhOqYAIo2q9nIfd/zP1Nt4Yajs1PWrvOVUM0k1i3ZbTV46ZrEB0sK"
    "gixsIKTENd749jp8znk7Kz51rYcUU2A38mYK/3Xeylu+cx8a1iSZFU8tdZeNsCEn9YmH03XeCerhhIjQ96gKW7m5iUl3CrBnWQyx"
    "t37EDZ/STWXq/rcJvaYsDRapMxOoeFYhxQV+4nezc/fKRRXvax1T0AgrZHaBL+LqU8g+nl/4ZoShFPVbdosGEFzglYyre+rCv6H9"
    "7toKuYjbY8bustvhBd74/RYYe1zxxveWNFwIyg3mYUfRBR5qiVr9HA7tK5TKe3XxM5pLBO9gfaZix7POivI6IgXxVe9dMYwwQ9j6"
    "r2fr3suGdwc0iRThaFDpunLAioZk9o+SxBd57jePqGdRnW7wfNG1EBLvuurswAUe4eznzt7FOw3iq0qm6GHeW+wX+C28xPvSTh9v"
    "dnYq/plIoRVYMP9m07vb8r60K6z0nS63ts8XnJqPPrfxS7yfbnLm0J+OqY6w8IFf58yH/4u8sqjIsWA1n1Mg87WRpZb9rYiM3bvM"
    "a0n9RU1GIgWfvU+D+olGWerjoLnMW0FTlD2aVpGDDA9zxkHRoN+clpd4P2oTUMGDwI5iFzPByJwHfhu2uMKTWEUljd+a7DPGDWuc"
    "3JJDlyRgfjildy/yRRjrRGBVQw3BfLTeIpQoi4x03XSD1XjvQFq41arJ+BfH98FPdVwifqnABld45Y086SMbyRVFO8b+HEttSKdg"
    "Xm5buTt+ZSiB8eJ9jhS5+lNIOvvuAgEeOua13p4QqvHVLCgmp3CKpXrl7HsUHeDj499udzt3vC+mC1f23cuP3eR8dQ7vI2UlSa1u"
    "921rvPR7e0OsrV6Ynp+jymrECfPV/j7eCtqetTyneoyfn9sHIY/NCW3sZsPZVR6WgAMZOXCL2ArwJHiMEf5Ryz28XzEJVCaI6fkS"
    "SyGE1wrvDpM9vA9xgWk1bn3gpisEXExShpCa4LbRHt57ZKQsO+y6UEfQ0kwmIotJn/E9vA7dkomZY/+hxx6inLsdfMmiCFcpwt0B"
    "sBrv0wjixN0/xEU30iGTpww6joayO6BV470EskIf/CEuXaSjsTtFQnPs8Tq4XuHpOIB2xfGr+LUrV8ixf/nsT7REjad22/J1fvYK"
    "YeXb4usIV1su8dG/fv6vLS2ELNrLL6g0M+HX0Zl/eBM3vwioVK8fW6jzqAqR2qIXH5z5s2K21zwsaOHWmfrvGiUeZuEFJL2Pb+3O"
    "c0V7yPWzCnXeCqwBJl6ghPHx0376tYnIHWb7eZp1E/HnS+rLVjyWF/RS/xq+/+38v/P8+bsk3OkZll9DxazC+r7wBT4JvkLNxt9Z"
    "93HN8lSfiE2s3sOTJEBYPFp7+6pojmn4WlzzvBSnIJRa65Mtq2dNPO7RJnVd4TUrRJq6YWu90bCcNiWUYn0j8uJ8oa6YTl34N53q"
    "7zJ9EJsuq+/UXvTPJ+Bz+65pxe417pGPTsB3GLuGHyxQEeXm3dOGdNRbmB6cSNO130+usU+0Aj83T37zVBQHt99xDVaeaW1lsd/+"
    "EGuOl0utR9M0aUhm2yfzEfHzcC8P8RWn5WJlXJ41pDxudVf5dIEqbJ7t5TU3MpqtluZDlPsybrPF+RS8iXOfwa7wCkspWqyW9iTQ"
    "8kzGYbFMX5VLEw83yfEiX+TglSlt6whRjVvUIWJeljrm+/nZ2MiJRtBtN2TBgn+MG1ws84m+J2oOV+MnxfuoGXvwoQZWlf6RbTT4"
    "bJijcDV71/ukuBXPwN+JDkJIeakbLXw2VRlXg338sPxCzlBm2jB7hIpezj6HKwg+s+F4sp93CGcitQ8LhYDWjjKFT4kS+me2j0+J"
    "j/nQNrXv5EWTf5DGoqp+EKi9/LKECE9z2+09hhoevh7OUePJIUam9/FiUSCf5jPbkyQjpoq/lJjd1Mra1vQFXqOEmixszAe44Mui"
    "fXY2o9mClfdevzgvmKDTDYOi4+YvMx3LUkEPx7UDljWeZ3EWRAvTjfuG6WjIC3eG0YXaTfbytw8Fw0hsK2ZxokUiMzdKS2pSDXdb"
    "z7V8zQR7SJ3g4+6hwFCGSMAjkev3A8jGffwDmT2h1t3nLP4XEAdITPxUprQJVDuZUuNbsTZI0DKDhDmA/xQyOYoxvVDExX4eS1HH"
    "Am82UChxBgllxcR9xbobtXqBb4OPFUYQu1HCEgYtjYEM3bTv9vGuLZc0iBzGG00SFmCSIurcjqbui328hMOJsZghtaTDLFwYamRC"
    "UMPj0r08HvQ/RqlCip9G+QoPb+TMwJZzJ/byqIwyjuHM3N/z6Uo/QRk50J9oOkyyxz7wn3uQznhT4WPpt/o91AR+Dw5Ot5efanko"
    "Fw7hA7zRfRdZMYP8zJjbx4+mljWkhs6KJmn67WoMMS8ntBca7PMHh9SStCWe0WVROl19OytQ0g5tyx3u5xHmJ0i78DUVpbAPVMkY"
    "caXHxGIvDxWS430M3zKeL7TicEzEbKTgff7mYP7cDRdD2L8gnsWGU4xP/ObuVb6gM2wZYg3CvchnWkCbKKzkhdOP4j28KqAWslCR"
    "Kk4nFEP6bkx9a6dqD1njFZZe8n1DByfAG9JAw+J6HgXA/Zifw90COOhYUwLhBbXVyv+8j9c2QDxBCQ5BLMa0l4mU9kpDTA72xk/T"
    "4//ApL4XUn+5/59MB+Ub6k2R8Kjcy7dlmcQokVEyi+QH+BDtxlgWJnxvPLcticBX9pGtjPjyB3ScYJBEKF8KMdzLHzk4f76ihos4"
    "PcIcGZ597JI/13Jv/sLzoWTgK+pVEk+KPS8dX7preY4Kb+XucyefEp/EUyScpWuLvXz2AVcFgkSLOfG0hfm6FU91GyvoWO7lobdn"
    "PjmwA9loUX0kkcKFWrfGrvDwhz6iBIshmCF8oOIF8TquCbgL+k0wrKTP8Q/xSNxxOoHi0lHi9vKWEz+CLFCeb0tauZNiV61d0p8h"
    "+xBBX0HlYR33QseTJiLkBYF4Ud8efGjuoeiBK0nqmH0V2bt4Hn2dvi1uf4JsNw+ox0F89iPH5LMjLa7hNbv/741MUNZ1EXpQCzyG"
    "501Xu2xxiaeupKHWR9J9uZKh0w8gJ6b6Ov1Jf0VUgzlmpueS4fPHcpCr6/Swr+Eh+py9p+dLkdA2QVSMM34tvz6grB+uytfiV5L+"
    "fsR2yegK76rKrPhwtZyP8qi6QuCu56tvOvUni9U0nXgVdvHyV3gqXSArl4anpZe1F0Z/lac9BHUclQYR0btx7t7Ev6CbZ20+sce5"
    "OqbBlW/kE7imYQ2R9Vqhpv3ey6fuL/EZFcF3UIffRRHepSZX/ZDqVX7sD9GzmDP20HQ67GhoasXpVb6wPGFxhtKBCn/UOoF9oz0V"
    "k39g8dj3iOPA3YYzBaM38Mb3Gwc0CPzHsYdKXvyu2mX7B85GIlI6/LsDSB/2WF+ovi7w/nTR5LXhCTUhoLQLoz627Lr5rZbFcKl+"
    "lMmJQ14Zqo7iy3rxeIGvvr3A9fvwGz+GiQ6UWI7dNXxAYQD5OVTrg9ClDZGHZ9fxvi+pYhOhFhH0AqTwIHpOpzpcIq7wMDlKxoKq"
    "MFEFBIiTNDugz1p2tZ9jP6Y8Pca/zPocHrWW1HtUS6k9/Su7pMP5A0gHXe0c0q6w1O/6rqVIrvBOl2esd+iywczc9S8qKHmNFE+9"
    "4ewqD9dJWCMOoCCOvI+xyEIJQRPhvpv2ZI1PmPwt63VCHRZPoNhcEZ66ETRRQUs4E5d5zdjdNnOt0Ebj86+o1RS+QCgdOPVv4YNf"
    "XeFVrGiCf83+XRQsp/fAP56mWZTdofr9OR9d5hfVDlF2wg7Y438F6PZyOihkduD3gq/av6x6zpllByes8WS6HD151Vcxa6K8K/bY"
    "f756TcGn79yRY23iW18xTdEw+wnE+tkV/n/5rwr0aclk9pfT81GP9ZqsEZIp+DYlbfl8Rm0uiFBkvKL3ZHo+hTD8qwU5oQ53Z7W3"
    "/CTzoRz6nX1PN342Pf8mDqEoqO9PverJZX6cVX0P2t2OWZQviw5u5Vfdt+7VHp5VuWJBbpnxeakeIZWSNsfPq20La8v/beQqLzNS"
    "RwUvc03HDOL1Llx4hX8l3Dn+M9IWz4cikKuIzikNqQ9csHB8mV9viESaztA42qGRmbCOU/Ot1iDe8f7GJIdRf3C9jpxWvM6u4/8H"
    "1qIv7ceko2GaaAQ+uwteFlf5dvgC15kF1Pj1T5nIFDwBI6c+vMr7XTosKESKhIKsP5/CaVbOnL5iH3fk27GFIDdNqHMakNHv0FaH"
    "nO/hk2NatQg9+Ainz75DRyIS+lUm+qOrfEzXGNPBICt+RTtYTkMCcb+PsIevQsZrC9MZiYL2I00nwGm7lfhfXOEL/+9vKP8rKZKA"
    "mhT+FAXtNHbiK3x1FMzLnyIWf/EOHIl6n369nOzZL/CJVnsnTaw8ekehMNHex63YSawd73sSfpvLouY9+oGO/XEcvxDNHt5vYyW0"
    "iBE4e0dHmjZQ15ubZs/+gv+JyKczoW3zSPuw7oPY7mtYl3i/q0ar0DSPu5KOGznf2y729fPd+rwinGdhnhz3hB+F/9c23F7i/TkE"
    "TECpP2mgCPFjoVSxv5/v/BYuPeFQL55KFJ/fc9U87pLwZV77nT0+o2/H4E1RRZ/9/X/ifRQyYlamaRZHtAy1cG5vvel537tXcjKf"
    "Dgvp95YpQYbX8X6PCtlqkOcT2uSgHQpOC/Iano480tnkCDzFZGRee0HQXOJVR9ImjOXD+YwKSDoq9AbeJDQDiTAiLZXv+iRJ7008"
    "Hbkr6CwsL3Xsz4I9avPreWq2IV9hofMFnWDDAzSP38gvHJ2yUbFQxu9MmfYb9SR4OuGYWaFo5wXqT7yRnyxc8kA6lHXa0RFf+R18"
    "uXC8wLCQNLC8qHwXb9TDbmXF2He6TZyhMgzBx2/i6Tt2iOs6NrKQuhFYcUnwX+GRgjKMxgglIL6tCN7IGx2nENEFBZ3QRYWt9RL2"
    "8h1HJxMzFMNYuQO1/drkNTyCg0DyQWKPIAzGu69lXsNjKVGfL/Ebs3Jmdl/7vIZPYjke4i50BlYs7PpI+vV8Fsthao6cfeB+xZVl"
    "38UXTqapblJ79m+phrl8+8svLJzkQmlnW6IcKht8F4/ELeQYfJvPJsqG382PhByAl9GiXFh+I35I/EDPZrVIci2fN2JO/FgvZlfe"
    "3MNnjVgY+hImfZ/7BnxxGMP7rVR6cdk6e3l1pwfexEoXl62zlzdR2/O6k0U34R1vxLR+9ckNefclRo8VFmSXrX8NnxCP4LhLc2/m"
    "kd4E1ExYb8y8iYdi8vyl2v1aHolaFE5fteY1vInoG5L6qnWu4aH20/LCtux38HPi7b539vMozif7X7+Oz/P9r1/Hz9+Wn74d/3+u"
    "+V/eXMdf97+8+afiN+eD/rnw1/0vTv7JePF2fP275DfhdztAN+Sv+Xlr/v8DAgict4hALEkAAAAASUVORK5CYII="
)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", nargs="?"); ap.add_argument("out", nargs="?"); ap.add_argument("--html")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--docx", nargs="?", const=True, default=None,
                    help="ออกไฟล์ Word ควบคู่ (ไม่ระบุชื่อ = ชื่อ PDF ต่อท้าย _ร่างแก้ข้อความ) — ร่างสำหรับแก้ต่อ ไม่ใช่แบบพิมพ์ศาล")
    a = ap.parse_args()
    if a.list or not a.spec:
        for k, v in FORMS.items():
            print(f"{k:20s} {v}" + ("" if k in GENERAL_ROUTED else " — [ยังไม่กรอกลงไฟล์ของศาล: ส่งไฟล์เปล่าหรือลิงก์ของศาล]"))
        sys.exit(0)
    dx = a.docx if isinstance(a.docx, str) else (re.sub(r"\.pdf$", "", a.out or "out") + "_ร่างแก้ข้อความ.docx" if a.docx else None)
    sys.exit(render(a.spec, a.out, a.html, dx))
