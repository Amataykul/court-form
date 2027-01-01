# ไล่ทุกแผนที่ช่อง: มีตัวพิมพ์ของศาล (ไม่ใช่จุด/เส้น) อยู่ในช่องกรอกหรือไม่
import json, sys, os, warnings; warnings.simplefilter('ignore')
import fitz
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","")
reg=json.load(open(R+'forms/registry.json')); E=[]
def w(o):
    if isinstance(o,dict):
        if o.get('map') and o.get('id'): E.append(o)
        else: [w(v) for v in o.values()]
    elif isinstance(o,list): [w(v) for v in o]
w(reg); n=0
for e in E:
    f=(e.get('render') or {}).get('file') or e['original'].get('file'); p=R+f
    if not f.endswith('.pdf') or not os.path.exists(p): continue
    M=json.load(open(R+'forms/'+e['map'])); D=fitz.open(p); C={}
    for k,v in M['fields'].items():
        pn=v.get('p',1)-1
        if pn>=len(D) or v.get('src'): continue
        if pn not in C:
            C[pn]=[c for b in D[pn].get_text('rawdict')['blocks'] for l in b.get('lines',[]) for s in l['spans'] for c in s['chars'] if c['c'].strip() and c['c'] not in '.…_-–·,:‥' and not '\ufb50'<=c['c']<='\ufdff' and '\u0e31'!=c['c'] and not '\u0e34'<=c['c']<='\u0e3a' and not '\u0e47'<=c['c']<='\u0e4e']
        for x0,x1,y in v.get('segs') or []:
            hit=[c for c in C[pn] if abs(c['origin'][1]-y)<7 and c['bbox'][0]<x1-2.5 and c['bbox'][2]>x0+2.5]
            if hit: n+=1; print(e['id'],k,[x0,x1,y],''.join(h['c'] for h in hit)[:40])
print('แบบ',len(E),'จุดทับ',n)
