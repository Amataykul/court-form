# แก้แผนที่ช่องจากการทดสอบด้วยสำนวนจริง 1 ม.ค. 2570 — รันซ้ำหลังสร้างแผนที่ใหม่ด้วย build_maps_*.py (ไม่แตะไฟล์ของศาล)
import json, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "forms", "")
HINT = " — ช่องสั้น นิติบุคคลเขียน บริษัท … โดยชื่อผู้มีอำนาจ ไม่ต้องต่อตำแหน่ง"
def edit(name, fn):
    t = open(D + name + ".json", encoding="utf-8").read()
    d = json.loads(t); fn(d["fields"])
    open(D + name + ".json", "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1 if t.startswith('{\n "') else 2) + ("\n" if t.endswith("\n") else ""))
def seg(k, x0=None, x1=None, i=0):
    def f(F):
        if x0: F[k]["segs"][i][0] = x0
        if x1: F[k]["segs"][i][1] = x1
    return f
def hint(F):
    if HINT not in F["grantor"]["label"]: F["grantor"]["label"] += HINT
edit("coj_property_list", lambda F: [F[k].update(min_pt=9, or_blank=True) for k in ("black_no", "red_no")])
edit("lb5_poa", lambda F: (F["grantor"].update(min_pt=10), hint(F)))
edit("lb6_poa", hint); edit("lb8_poa", hint)
for k in ("birth_year", "r_birth_year"): edit("lbchnc_premediation", seg(k, 516.5))      # ปีเกิดทับคำว่า พ.ศ.
edit("coj_request", seg("birth_year", 515.0))
for n in ("lbc_request", "lbc_submit_witness_statement"): edit(n, seg("nationality", 233.8))
edit("lbc_rg3_order", seg("workplace", x1=395.0, i=1))
src = json.load(open(D + "lbchnc_rg1_complaint.json", encoding="utf-8"))["fields"]
for n, y in (("main", 403.7), ("joined", 429.3)):
    edit("lb2_consolidation_" + n, seg("moo", x1=163.5))
    edit("lbchnc_complaint_consolidated_" + n, seg("d_id_no", 178.0))
    def strikes(F, y=y):                                  # รอยขีดฆ่า โจทก์/ผู้แทนโจทก์ ที่ฉบับทั่วไปมีแล้ว
        for k in ("strike_role_plaintiff", "strike_role_rep", "strike_sign_plaintiff", "strike_sign_rep"):
            F[k] = json.loads(json.dumps(src[k]))
            if "sign" in k: F[k]["rect"][2] = y
    edit("lbchnc_complaint_consolidated_" + n, strikes)
