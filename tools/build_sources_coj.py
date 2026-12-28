#!/usr/bin/env python3
"""สร้าง forms/sources_coj.json และคัดไฟล์แบบทั่วไปลง originals/coj
ต้นทาง: ไฟล์ที่ศาลจังหวัดพัทยาเผยแพร่ (หน้า แบบฟอร์มศาล ศาลลงรายการ 15/12/2564)
รัน: python3 tools/build_sources_coj.py <โฟลเดอร์ที่มีไฟล์ชื่อเดิมของศาล>
สคริปต์ไม่ดาวน์โหลดเอง — ตรวจ sha256 ของไฟล์ที่ให้มากับค่าที่คิดจากไฟล์บนเว็บศาลเมื่อวันที่ดึง ไม่ตรงไม่คัด"""
import sys, os, json, hashlib, shutil
PAGE = "https://ptyc.coj.go.th/th/content/category/detail/id/35/iid/273434"
FILE = "https://ptyc.coj.go.th/th/file/get/file/"
FETCHED = "2026-12-25"
# (คำขึ้นต้นชื่อไฟล์ของศาล, เลขแบบ, ชื่อไฟล์ในคลัง, รหัสไฟล์บนเว็บ, sha256 จากเว็บ, รหัสแบบของ court_form.py ที่ใช้)
ROWS = [
("04 ", "(๔)", "04_complaint", "20211215d7e92f573f163a3c25dccdf0eaaa353b094822", "306c881651b4a31751adc218eecf45c8cd74321f8a8884547f58c65c490df7b8", ["complaint"]),
("05 ", "(๕)", "05_civil_prayer", "2021121519f6eaa29d7b2cffd4b0ae34debe6119094822", "5e82e65d2ff9cf400415f967280af3ddb0855972ccee79a1a662da68121f6b29", ["complaint"]),
("06 ", "(๖)", "06_criminal_prayer", "202112157b7406975a7d4bf0af1323be55ca5f75094822", "22f03448415d55e7a6712db7516f8d378d27eadd028035611fd49a45160ec273", ["complaint"]),
("07 ", "(๗)", "07_request", "20211215df3f0115bcf04bfd4bb99381e0b833a8094822", "4391a02829dc2e0f588067b5e26fb6746dbabe613c3fd64b2d5f60f99036d9c9", ["request"]),
("08 ", "(๘)", "08_property_list", "2021121514c85fe2320dde91802ec13557b351ce094822", "324a99b5de387517e2c3c1af7a070372ff6b393758fcd78e9014a8879c5d80db", ["property_list"]),
("09 ", "(๙)", "09_lawyer_appointment", "20211215359cec2e45384de1c574ff4a70705aab094822", "ce074347649feb770e45f133f634d82c6e7914536d5193db88b5a0d0946fc043", ["lawyer_appointment"]),
("10 ", "(๑๐)", "10_proxy", "20211215c9bca05b1ced4f53a13175c632ce17d8094822", "91c69eeec40d90db5b7ce35cfcc53381b9c1964ca56fd09089a8fc8a0517a35e", ["proxy"]),
("11 ", "(๑๑)", "11_answer", "20211215c6bde563e6ba14d6136d91417565d419094822", "80bed0ef427fea81193e28bf70688db46e0fcb788f34ae45b6f49dabf8115c30", ["answer"]),
("12 ", "(๑๒)", "12_summons_minor", "202112153401b66a1cb550e067646811d49b7d53094822", "8937a48a9aca38da0fa5a98b26cb4959fb721b52f73288b3cad7f3c6567fac44", ["summons_minor"]),
("13 ", "(๑๓)", "13_summons_civil", "202112158c7fedbcf5e7f8d0a6b064cbdb6f1add094822", "7d30bdcc6c078d4f63011acb0e267b4a72157563b4b9052d16ecf31c0966d803", ["summons_civil"]),
("14 ", "(๑๔)", "14_summons_criminal", "202112153c0c0080a6f0cafdd298ff96f6214759094822", "303fd7536b70d03aabcfd79127e509f4273d03cb3c758a6a6f8c87953dd44c99", ["summons_criminal"]),
("15 แ", "(๑๕)", "15_witness_list", "202112152a171b56ae74a119f8c4f97141eef4d4094822", "c1ead36da9278c64d1bffad1dc7bdc156fa66290f525021e7be23e2aa2043dab", ["witness_list"]),
("15 ท", "(๑๕ ทวิ)", "15bis_witness_list_cont", "20211215664dd7f23f388213bfa2092f3306306a094822", "f78dbb9800a49cc4066af119e41329f2f40ca83495c0e7d5add1f9317a05103b", ["witness_list"]),
("19 แ", "(๑๙)", "19_notice", "20211215bfed8802c1b8496ccf3257ed1996bd22094822", "b20c241979bb66026992953a76f471ff6f77122e416fa879829aea4591a829c6", ["notice"]),
("19 ต", "(๑๙ ตรี)", "19ter_inquiry_notice", "2021121512b63bdf3131fcc288aca6571712c228094822", "6d863255227d21696b042681a27fe1517db25ffb851b286a49c56cf91418b21a", ["inquiry_notice"]),
("21 ค", "(๒๑)", "21_testimony", "20211215cd63fec19793c4f79957627bb061d7e0094822", "eb686a3d156e4fa15415e7bcec0c6227ec9755c8f2cfc88408f3d5f6f1476dc3", ["testimony"]),
("21 ท", "(๒๑ ทวิ)", "21bis_witness_statement", "20211215722f3ae6a6e485c6c472ea17e07a09fd094822", "0b5daf58d362d67237db0296d644848093176898d54788c93a08688320ef254a", ["witness_statement"]),
("24 ", "(๒๔)", "24_attach_writ", "202112152239a53d443a929cf9a6c979300c8370094822", "ee0f87810907b3344010546304ebb89a2ade8b55fe7ffe2ae42ef19ed0fc59e3", ["attach_writ"]),
("25 ", "(๒๕)", "25_garnish_debtor", "20211215294e7af9ed0cd0bb7e5f40e64e4197f9094822", "ee12973332ca67c27ca0e33115d2f1cd821adde5f744b3473cd3b309e31c748e", ["garnish_debtor"]),
("26 ", "(๒๖)", "26_garnish_defendant", "20211215c96ad50b313081d18ba6ddc92ada92d7094822", "5647e54fbba8ba9022f492aa6cf43febd020edba34b15f46c643b07247259de6", ["garnish_defendant"]),
("27 ", "(๒๗)", "27_garnish_officer", "202112157439aadb6e7e9e1366b42236d5114740094822", "8c95355827f19c35610363f10477fd559b7c4c66611da564729b165de4e2e227", ["garnish_officer"]),
("28 ", "(๒๘)", "28_injunction", "202112155707a76de9764c767ea47fb7134f81ae094822", "96a90637b653e90d511694aaee57b6a0fb0b993be59006d0f5bf3b36ab25cbbc", ["injunction"]),
("29 ", "(๒๙)", "29_settlement", "20211215a7599677558a3ce95be55371fb891f9d094822", "9de1d24f29766e4ea3f82c95208aea8cb3c1d48086d498966f4c2f1fb4b6098e", ["settlement"]),
("32 ", "(๓๒)", "32_appeal", "20211215e1cbc535323e173fc5c5d0977e2932cb094822", "563a21de85e701e0c21e72ced9a4100d72822ae4ffae111a147b945fd804e3e5", ["appeal"]),
("33 ", "(๓๓)", "33_appeal_end", "20211215938e453035805f4966bd8c0316d19ea5094822", "884d568cef0406406d6ac1bbe6a61cd80f6909b2a6b7cbe5d4c12e358264dbec", ["appeal"]),
("34 ", "(๓๔)", "34_appeal_reply", "20211215638d1d5216b9cd687c53c5e92baa85c4094822", "35754d8f288e4af4f4cb31b79b2a0cea80887e8a315f5cbb3bafe5cf27dfa369", ["appeal_reply"]),
("35 ", "(๓๕)", "35_appeal_reply_end", "202112152fed0a19d4cb69c23476bf4dac886c94094822", "b30b475d461dfd5d2b1107661ee4b22a2fb3ee96892635dfb0c9115997b8c251", ["appeal_reply"]),
("36 ", "(๓๖)", "36_dika", "20211215c0a15d029a18df2d91c467883bbf376e094822", "31c9a13efdcb568c6f2efc1cde34831fa26e5f20ac45e8018a2518dd3d369b20", ["dika"]),
("37 ", "(๓๗)", "37_dika_end", "202112158b295e0021e06b2a4d219e215a538842094822", "98dfe10b1fe1214d9d27cff8c825c855a791c6005999a650faefa353e7e3d1fa", ["dika"]),
("38 ", "(๓๘)", "38_dika_reply", "20211215ff25691a21b95f02953c178d771da911094822", "a3ca0777e7f84ac43468c38262732e889e9711bbd325d18139c4050b4bd4f35a", ["dika_reply"]),
("39 ", "(๓๙)", "39_dika_reply_end", "2021121536ba94d8881d1fbc9035a8a1555dd39c094822", "74c2ef689556e251129e81c992e3e481027d4f6e10f416acdc01656366c7c172", ["dika_reply"]),
("40 ก", "(๔๐ ก.)", "40k_continuation", "202112155b1ff845754f5cabd5960026345a77ea094822", "8905db417af0ae32605fa1b5ac9d59067bc49170f65f61473565abed8f9e8b91", ["*"]),
("40.", "(๔๐)", "40_continuation", "20211215d645920e395fedad7bbbed0eca3fe2e0094822", "661aee153c444ed7cb3eeb4081ce52e1b1c9e62753dd5788b565530cb66aa61a", ["*"]),
("41 ", "(๔๑)", "41_enforcement_notice", "202112158b3c7a2768b265094b8b8f1447955ffd094823", "8e2df3ebb48fe7d96fd18788860d308b1274b99500adbba413f4c7c7ee416a2e", ["enforcement_notice"]),
("42 แบบฟอร์มหมายบังคับคดี.", "(๔๒)", "42_execution_writ", "20211215891801428be67c4d9f0cefa890dcd260094823", "2155cf4973bdc7a361fd032db66ba0a28966224b1e1150e842989dc280cb1bb0", ["execution_writ"]),
("42 แบบฟอร์มหมายบังคับคดี พ18", "(๔๒) พ.๑๘", "42_execution_writ_p18", "20211215460bd0d6ac4db033d0d424200be90868094823", "89416f31fe1bda9b015416ad5243c73a31d5e961136895a01d0b332ce45050f0", ["execution_writ"]),
("58 ", "(๕๘)", "58_bail_contract", "20211215d9ce8a8204d841e9a30799c8a59822b3094823", "bb7454fba2c33d1b4d432724ea5dac17d428b93ac3863307e2d3de85f4662158", ["bail_contract"]),
("59 ", "(๕๙)", "59_peace_bond", "20211215af0bd40b15f3cb641810382a7f571d1f094823", "e6cbaec63077e18f55c24b9c62788c3cb63af4483a261984edfa0bbd136fd263", ["peace_bond"]),
("60 ", "(๖๐)", "60_peace_surety", "2021121528f5373253ae6d7b901ac8b74b104fe0094823", "6261f20daf2f803bae665f3301ee2fee0add35e3893677946f67055e8bc048be", ["peace_surety"]),
("61 ", "(๖๑)", "61_child_bond", "202112156ef04c29de8dd7eff5770a61ddf3124e094823", "190a7d331d2a9899030e6920451d76b91b32ccb6aef118475cbf201dc12ee1fb", ["child_bond"]),
]
# แบบที่ระบบวาดอยู่แต่ยังไม่มีไฟล์ของศาลที่ยืนยันที่มาได้ (รอผู้ใช้ตัดสิน — คำสั่งงาน 25 ธ.ค. 2569 ข้อ 4)
PENDING = []
# ไฟล์จากเว็บศาลอื่นที่คัดลง originals/coj แล้ว (สคริปต์ตรวจ sha256 ของไฟล์ในคลัง)
EXTRA = [
 {"no": "ใบแต่งทนายความแบบ E-Filing", "court_filename": "อัพเดท_ใบแต่งทนายความ E-Filing (ปกติ)15012569.pdf", "used_by": ["lawyer_appointment"],
  "file": "originals/coj/09e_lawyer_appointment_efiling.pdf", "sha256": "d16b407d88fc764d30ff2fb24554ebfc726b959bffdba9c1229a28316943e608",
  "url": "https://nktc.coj.go.th/th/content/page/index/id/268826",
  "file_url": "https://nktc.coj.go.th/th/file/get/file/20260122fb3ce31babb9c1f0bdfa24965aac0833094933.pdf", "fetched": "2026-12-25",
  "remark": "ศาลจังหวัดนครปฐมเผยแพร่ ระบุ ใบแต่งทนายความ (หน้าเดียว) สำหรับระบบ e-Filing (ตั้งแต่ 5 ม.ค. 69 เป็นต้นไป) · ไฟล์ทำ 15 ม.ค. 2569 ขึ้นเว็บ 22 ม.ค. 2569 · ผู้ใช้ยืนยัน 25 ธ.ค. 2569 ว่าแบบ E-Filing มีแบบเดียว ใช้ได้"},
]
# ไฟล์รุ่นใหม่กว่าชุดศาลจังหวัดพัทยา — ผู้ใช้ดาวน์โหลดเอง ตรงกับ form_coj_pdf.zip บนเว็บกลาง coj.go.th (ตรวจ 28 ธ.ค. 2569)
SELF = [
("16 ", "(๑๖)", "16_witness_summons", "d200448025dc55bf9c3ba83c302973b656095168139f817022b41d61ddb3dbd7", ["witness_summons"], "ไฟล์ทำ 22 มี.ค. 2566 · เว็บศาลจังหวัดพัทยามีรุ่นปี 2557"),
("17 ", "(๑๗)", "17_doc_summons_criminal", "d0ee1bbab659b6108e0fa35384af22673e5099b545155de5f857a488e8f25858", ["doc_summons_criminal"], "ไฟล์ทำ 22 มี.ค. 2566 · เว็บศาลจังหวัดพัทยามีรุ่นปี 2557"),
("18 ", "(๑๘)", "18_doc_order_civil", "055a683ea5c52f76451bf9605fb119420a1f7ce48239b70c0ce35cd125a47d3d", ["doc_order_civil"], "ไฟล์ทำ 22 มี.ค. 2566 · เว็บศาลจังหวัดพัทยามีรุ่นปี 2557"),
("57 ", "(๕๗)", "57_bail_request", "7d3e76acd23ef50f90a1e8240ea39d925c214215131ddb0192492c989ecaea43", ["bail_request"], "ฉบับ ๓ หน้า ไฟล์ทำ 30 ต.ค. 2565"),
]
SELF_SOURCE = "ชุด form_coj_pdf.zip ของสำนักงานศาลยุติธรรม (sha256 ของ zip 4bf76c7d1cb685d29a868a3256a5ca5384012fb24f65d2e917da737837be22b8) ผู้ใช้ดาวน์โหลดด้วยตนเอง · เทียบ sha256 กับไฟล์ใน zip บนเว็บ 28 ธ.ค. 2569 ตรงทุกไบต์"
CENTRAL = {"url": "https://www.coj.go.th/th/content/category/detail/id/6/cid/21/iid/66", "file_url": "https://www.coj.go.th/th/file/get/file/2025031869e835c9f3bde39914f5054398719674091227.zip"}
def main():
    src = sys.argv[1]
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = os.path.join(root, "originals", "coj"); os.makedirs(out, exist_ok=True)
    names = sorted(os.listdir(src)); files = []
    for pre, no, slug, fid, sha, used in ROWS:
        m = [n for n in names if n.startswith(pre)]
        if len(m) != 1: raise SystemExit(f"หาไฟล์ของ {no} ไม่ได้หรือได้เกินหนึ่ง: {m}")
        data = open(os.path.join(src, m[0]), "rb").read()
        if hashlib.sha256(data).hexdigest() != sha: raise SystemExit(f"sha256 ของ {m[0]} ไม่ตรงกับไฟล์บนเว็บศาล")
        dst = f"originals/coj/{slug}.pdf"
        open(os.path.join(root, dst), "wb").write(data)
        files.append({"no": no, "court_filename": m[0], "used_by": used, "file": dst, "sha256": sha, "bytes": len(data),
                      "url": PAGE, "file_url": FILE + fid + ".pdf", "fetched": FETCHED})
    for pre, no, slug, sha, used, remark in SELF:
        m = [n for n in names if n.startswith(pre)]
        if len(m) != 1: raise SystemExit(f"หาไฟล์ของ {no} ไม่ได้หรือได้เกินหนึ่ง: {m}")
        data = open(os.path.join(src, m[0]), "rb").read()
        if hashlib.sha256(data).hexdigest() != sha: raise SystemExit(f"sha256 ของ {m[0]} ไม่ตรงกับค่าที่บันทึก")
        dst = f"originals/coj/{slug}.pdf"
        open(os.path.join(root, dst), "wb").write(data)
        files.append({"no": no, "court_filename": m[0], "used_by": used, "file": dst, "sha256": sha, "bytes": len(data),
                      "source": SELF_SOURCE, **CENTRAL, "remark": remark, "fetched": FETCHED})
    for x in EXTRA:
        data = open(os.path.join(root, x["file"]), "rb").read()
        if hashlib.sha256(data).hexdigest() != x["sha256"]: raise SystemExit(f'sha256 ของ {x["file"]} ไม่ตรง')
        files.append(dict(x, bytes=len(data)))
    J = {"note": "ไฟล์แบบพิมพ์ทั่วไปของศาลยุติธรรมที่ศาลเผยแพร่บนเว็บทางการ ใช้เป็นฐานกรอกข้อความ (คำสั่งงาน 25 ธ.ค. 2569) · ห้ามแก้ไฟล์ ห้ามสร้างใหม่ · sha256 คิดจากไฟล์บนเว็บศาลในวันที่ดึง และตรงกับชุด form_coj_pdf ของผู้ใช้ทุกไบต์",
         "publisher": "ศาลจังหวัดพัทยา (ptyc.coj.go.th) หน้า แบบฟอร์มศาล · ศาลลงรายการ 15/12/2564",
         "cross_check": "ศาลเยาวชนและครอบครัวจังหวัดสตูล (stnjc.coj.go.th/th/content/category/detail/id/12440/iid/269473) ลงชุดเดียวกัน สุ่ม 8 ไฟล์ sha256 ตรง (25 ธ.ค. 2569)",
         "files": files, "pending": PENDING}
    json.dump(J, open(os.path.join(root, "forms", "sources_coj.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(files), "ไฟล์")
main()
