"""Secondary analysis of two difficult cases, separate from the golden set."""
from main import OUT, HEADER, score, validate
import json
import pyarrow.parquet as pq
from pathlib import Path
import unittest

def read(name):
    return json.loads((OUT/name).read_text())

def stress():
    pages={d["source"]:d for d in read("pages.json")}
    scores=[]
    for line in Path("gold/stress.txt").read_text().splitlines():
        num,*data,total=line.split()
        ref=[HEADER]+[r.split(",") for r in data]+[["Total",total]]
        doc=pages[f"order_{num}.pdf"]
        for model,rows in doc["variants"].items():
            cer,teds=score(ref,rows,doc["spans"])
            scores.append(dict(page=num,model=model,cer=round(cer,6),teds=round(teds,6)))
    (OUT/"stress.json").write_text(json.dumps(scores,indent=2))
    print(scores)

class Checks(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(read("summary.json")["routes"],{"parser":10,"OCR":20})
    def test_quarantine(self):
        self.assertEqual([x["source"] for x in read("quarantine.json")],
                         [f"order_{i}.pdf" for i in [22,25,28]])
    def test_output(self):
        rows=pq.read_table(OUT/"tables.parquet").to_pylist()
        self.assertEqual(len(rows),96)
        names={r["source"] for r in rows}
        self.assertEqual(len(names),27)
        for name in names:
            items=[r for r in rows if r["source"]==name]
            self.assertEqual(sum(r["amount"] for r in items),items[0]["total"])
            self.assertTrue(all(0<=r["confidence"]<=1 for r in items))
    def test_metrics(self):
        ref=[HEADER,["12","2","40"],["Total","40"]]
        self.assertEqual(score(ref,ref,[[1]*3,[1]*3,[2,1]]),(0,1))
        self.assertLess(score(ref,ref,[[1]*3,[1]*3,[1,1]])[1],1)
    def test_reject(self):
        for row in [["12","1","NA"],["12","1","30"],["12","1"]]:
            with self.assertRaises(ValueError):
                validate([HEADER,row,["Total","40"]],[[1]*3,[1]*3,[2,1]])

if __name__=="__main__":
    stress()
    unittest.main(verbosity=2)
