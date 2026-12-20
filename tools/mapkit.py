#!/usr/bin/env python3
"""ชุดเครื่องมือทำแผนที่ช่องจากผล detect_fields.py (ใช้ร่วมกันใน build_maps_cccm5.py และ build_maps_word.py)
ช่อง: เลข = id ของเส้นที่ detect พบ · ("g", id, k[, dy]) = ช่องว่างลำดับ k ในเส้น id จากภาพ (ink_gaps) ·
[x0, x1, y] = ช่วงที่วัดเอง · ช่องกา = [x, y, w, h] หรือเลขลำดับใน det["boxes"]"""
import json, os
import ink_gaps

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SIGN = "ช่องลงชื่อ เว้นไว้ให้ลงลายมือชื่อจริง"
CHECK_NOTE = "ช่องกาทุกช่องต้องได้จากผู้ใช้ ห้ามกาเอง"


class Form:
    def __init__(self, DET, OUT, court, fid, det, pdf, title, pages, page_size, center=()):
        self.DET, self.OUT, self.court, self.center = DET, OUT, court, set(center)
        self.id, self.title, self.pages, self.pdf, self.page_size = fid, title, pages, os.path.join(ROOT, pdf), page_size
        self.det = {p: json.load(open(os.path.join(DET, f"{det}_{p}.json"))) for p in range(1, pages + 1)
                    if os.path.exists(os.path.join(DET, f"{det}_{p}.json"))}   # หน้าที่ไม่มีช่องกรอกไม่ต้อง detect
        self.extra = {}   # คีย์เพิ่มของแผนที่ เช่น output_pages
        self.img = {}
        self.F, self.unfilled = {}, [SIGN]

    def seg(self, p, i):
        if isinstance(i, list): return [round(v, 1) for v in i]
        if isinstance(i, tuple):
            _, sid, k, *dy = i
            s = next(s for s in self.det[p]["segs"] if s[0] == sid)
            if p not in self.img: self.img[p] = ink_gaps.page_img(self.pdf, p)
            gx = ink_gaps.gaps(self.img[p], s[1], s[2], s[3])
            return [gx[k][0], gx[k][1], round(s[3] + (dy[0] if dy else 0), 1)]
        return [round(v, 1) for v in next(s for s in self.det[p]["segs"] if s[0] == i)[1:]]

    def join(self, p, a, b):
        """เส้นไข่ปลาเส้นเดียวที่ detect แยกเป็นสองท่อน (ช่วงจุดเข้มต่างกัน)"""
        sa, sb = self.seg(p, a), self.seg(p, b)
        return [sa[0], sb[1], round((sa[2] + sb[2]) / 2, 1)]

    def add(self, name, label, ids, p=1, **kw):
        f = dict(label=label, p=p, segs=[self.seg(p, i) for i in ids])
        if name in self.center or name.endswith("_baht"): f["align"] = "center"
        f.update(kw); self.F[name] = f; return self

    def check(self, name, label, box, p=1):
        if isinstance(box, int): box = [round(v, 1) for v in self.det[p]["boxes"][box]]
        self.F[name] = dict(label=label, p=p, kind="check", box=box); return self

    def idboxes(self, name, label, ks, p=1):
        boxes = [[round(v, 1) for v in self.det[p]["boxes"][k]] for k in ks]
        assert len(boxes) == 13
        self.F[name] = dict(label=label, p=p, kind="boxes", boxes=boxes); return self

    def same(self, name, master, ids, p=1, **kw):
        return self.add(name, self.F[master]["label"] + f" (ซ้ำ หน้า {p})", ids, p, same=master, **kw)

    def write(self):
        M = dict(form=self.id, title=self.title, court=self.court, page_size=self.page_size, pages=self.pages, font_pt=16,
                 unfilled=self.unfilled, fields=self.F, **self.extra)
        json.dump(M, open(os.path.join(self.OUT, self.id + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(self.id, len(self.F), "ช่อง")
