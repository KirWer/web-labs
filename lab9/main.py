import os, io, json, csv, subprocess
from pathlib import Path
from collections import Counter
import numpy as np
import pymupdf as pdf
from PIL import Image
import pyarrow as pa
import pyarrow.parquet as pq
from apted import APTED, Config
from rapidfuzz.distance import Levenshtein as lev
from rapidocr_onnxruntime import RapidOCR

OUT = Path("results")
HEADER = ["Code", "Units", "Amount"]

def grid(img):
    def centers(mask):
        idx = np.flatnonzero(mask)
        return [int(np.mean(g)) for g in np.split(idx, np.where(np.diff(idx)>1)[0]+1) if len(g)]
    ink = img < 200
    ys = centers(ink.mean(axis=1) > .55)
    if len(ys)<4:
        raise ValueError("table grid not found")
    rows = []
    for a,b in zip(ys,ys[1:]):
        xs = centers(ink[a+5:b-5].mean(axis=0)>.88)
        rows.append([(x+5,a+5,y-5,b-5) for x,y in zip(xs,xs[1:])])
    bounds = sorted({x for row in rows for x,_,_,_ in row})
    spans = [[sum(x<=p<y for p in bounds) for x,_,y,_ in row] for row in rows]
    return rows,spans

def crop(img,box):
    x,y,r,b = box
    cell = img[y:b,x:r]
    a,c = np.where(cell<160)
    if not len(a):
        return np.full((48,70),255,np.uint8)
    return np.pad(cell[a.min():a.max()+1,c.min():c.max()+1],8,constant_values=255)

def tess(cells):
    strip = Image.new("L",(max(c.shape[1] for c in cells)+40,80*len(cells)),255)
    for i,c in enumerate(cells):
        strip.paste(Image.fromarray(c),(15,i*80+10))
    buf=io.BytesIO()
    strip.save(buf,"PNG")
    raw=subprocess.check_output(["tesseract","stdin","stdout","-l","eng","--psm","6","tsv"],
                                input=buf.getvalue(),env=dict(os.environ,OMP_THREAD_LIMIT="1"))
    result=[("",0.) for c in cells]
    for word in csv.DictReader(io.StringIO(raw.decode()),delimiter="\t",quoting=csv.QUOTE_NONE):
        if word["level"]=="5":
            i=int(word["top"])//80
            result[i]=(result[i][0]+word["text"],float(word["conf"])/100)
    return result

def extract(page,engine):
    pix=page.get_pixmap(matrix=pdf.Matrix(2,2),colorspace=pdf.csGRAY)
    img=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
    boxes,spans=grid(img)
    flat=[b for row in boxes for b in row]
    text=[page.get_textbox(pdf.Rect(*[v/2 for v in b])).strip() for b in flat]
    direct=sum(bool(t) for t in text)>=.8*len(flat)
    kind="digital" if direct else ("hybrid" if page.get_text().strip() else "scan")
    if direct:
        values={"parser":[(t,1. if t else 0.) for t in text]}
    else:
        cells=[crop(img,b) for b in flat]
        values={"Tesseract":tess(cells),
                "RapidOCR":engine.text_rec([np.repeat(c[:,:,None],3,axis=2) for c in cells])[0]}
    tables={}
    for name,pairs in values.items():
        it=iter(pairs)
        tables[name]=[[next(it)[0].strip() for _ in row] for row in boxes]
    return kind,tables,spans,{k:round(float(np.mean([v for _,v in p])),5) for k,p in values.items()}

class Node:
    def __init__(self,tag,children=(),text="",span=1):
        self.tag,self.children,self.text,self.span=tag,children,text,span

class Costs(Config):
    valuecls=float
    def rename(self,a,b):
        if (a.tag,a.span)!=(b.tag,b.span):
            return 1.
        return lev.normalized_distance(a.text,b.text)

def tree(rows,spans):
    trs=[Node("tr",[Node("td",text=v,span=k) for v,k in zip(row,ss)])
         for row,ss in zip(rows,spans)]
    return Node("table",[Node("tbody",trs)])

def score(ref,hyp,spans):
    text=lambda rows:"\n".join("|".join(r) for r in rows)
    goldspans=[[1,1,1] for _ in ref[:-1]]+[[2,1]]
    dist=APTED(tree(ref,goldspans),tree(hyp,spans),Costs()).compute_edit_distance()
    size=lambda rows:2+len(rows)+sum(map(len,rows))
    return lev.distance(text(ref),text(hyp))/len(text(ref)),1-dist/max(size(ref),size(hyp))

def validate(rows,spans):
    if len(rows)<3 or any(len(r)!=3 for r in rows[:-1]) or len(rows[-1])!=2 or spans[-1]!=[2,1]:
        raise ValueError("columns / colspan")
    if rows[0]!=HEADER or rows[-1][0]!="Total":
        raise ValueError("header / total label")
    if not all(v.isascii() and v.isdigit() for r in rows[1:-1] for v in r) or not rows[-1][1].isdigit():
        raise ValueError("non-numeric field")
    if sum(int(r[2]) for r in rows[1:-1])!=int(rows[-1][1]):
        raise ValueError("incorrect total")
    return rows[1:-1]

def write(name,obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf8")

def main():
    OUT.mkdir(exist_ok=True)
    engine=RapidOCR(intra_op_num_threads=1,inter_op_num_threads=1)
    gold={}
    for line in Path("gold/manual.txt").read_text().splitlines():
        num,*data,total=line.split()
        gold[f"order_{num}.pdf"]=[HEADER]+[r.split(",") for r in data]+[["Total",total]]
    metrics=[]
    docs=[]
    for path in sorted(Path("pdf").glob("*.pdf")):
        with pdf.open(path) as doc:
            for page in doc:
                try:
                    kind,variants,spans,conf=extract(page,engine)
                except ValueError as exc:
                    print(path.name,page.number+1,str(exc))
                    kind,variants,spans,conf="unknown",{"parser":[]},[],{"parser":0.0}
                docs.append((path.name,page.number+1,kind,variants,spans,conf))
                print(path.name,page.number+1,kind,"parser" if kind=="digital" else "OCR")
                if path.name in gold and page.number==0:
                    for m in ["Tesseract","RapidOCR"]:
                        cer,teds=score(gold[path.name],variants.get(m,variants.get("parser")),spans)
                        metrics.append(dict(source=path.name,model=m,cer=cer,teds=teds))
    assert len(metrics)==20
    summary={}
    for m in ["Tesseract","RapidOCR"]:
        subset=[r for r in metrics if r["model"]==m]
        summary[m]={k:round(sum(r[k] for r in subset)/len(subset),6) for k in ["cer","teds"]}
    for m in summary:
        passed=0
        for name,page,kind,variants,spans,conf in docs:
            try:
                validate(variants.get(m,variants.get("parser")),spans)
                passed+=1
            except ValueError:
                pass
        summary[m]["passed"]=passed
    best=max(summary,key=lambda m:(summary[m]["teds"],-summary[m]["cer"],summary[m]["passed"]))
    with (OUT/"metrics.csv").open("w",newline="",encoding="utf8") as f:
        writer=csv.DictWriter(f,fieldnames=["model","cer","teds","passed"])
        writer.writeheader()
        for m,stats in summary.items():
            writer.writerow(dict(model=m,**stats))
    accepted,bad,log=[],[],[]
    for name,page,kind,variants,spans,confidence in docs:
        m="parser" if "parser" in variants else best
        meta=dict(source=name,page=page,kind=kind,method=m,confidence=confidence[m])
        log.append(dict(meta,variants=variants,spans=spans))
        try:
            rows=validate(variants[m],spans)
        except ValueError as exc:
            bad.append(dict(meta,reason=str(exc),rows=variants[m]))
            continue
        for code,qty,amount in rows:
            accepted.append(dict(meta,code=code,units=int(qty),amount=int(amount),total=int(variants[m][-1][1])))
    schema=pa.schema([(k,pa.string()) for k in ["source","kind","method","code"]]+
                     [(k,pa.int64()) for k in ["page","units","amount","total"]]+[("confidence",pa.float64())])
    pq.write_table(pa.Table.from_pylist(accepted,schema=schema),OUT/"tables.parquet")
    report=dict(metrics=summary,selected=best,types=Counter(d[2] for d in docs),
                routes=Counter("parser" if d[2]=="digital" else "OCR" for d in docs),
                accepted=len(docs)-len(bad),rows=len(accepted),quarantine=len(bad))
    for file,obj in [("summary.json",report),("pages.json",log),("quarantine.json",bad),("metrics.json",metrics)]:
        write(file,obj)
    print(report)

if __name__=="__main__":
    main()
