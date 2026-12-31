import tempfile,unittest,json
from pathlib import Path
from corpus_v2 import scan,excess,compare
from evaluate_v2 import evaluate
from model_v2 import scores,discrepancy
import numpy as np

class LocalTests(unittest.TestCase):
    def test_probabilities(self):
        r=scores([np.zeros(12)],[3])
        self.assertAlmostEqual(r['ppl'],12)
        self.assertIsNone(r['fast'])
        r=scores([np.log([.75,.25])],[0])
        self.assertAlmostEqual(r['fast'],1/np.sqrt(3))
        self.assertEqual(discrepancy(-1,[-3,-1]),1)
        self.assertIsNone(discrepancy(1,[2,2]))
        self.assertIsNone(scores([np.arange(1002)],[0])['ppl'])
        self.assertEqual(scores([np.arange(1002)],[0])['gltr'],[0,0,0,1])
    def test_corpus(self):
        from docx import Document
        import fitz
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'input'
            for s in ('05','10','20','25'):(root/s).mkdir(parents=True)
            for s in ('05','10'):(root/s/'a.txt').write_text('текст для теста',encoding='utf8')
            d=Document()
            d.add_paragraph('Данные исследования')
            d.save(root/'20/b.docx')
            with fitz.open() as pdf:
                pdf.new_page().insert_text((50,50),'Research paper')
                pdf.save(root/'25/c.pdf')
            with fitz.open() as pdf:
                pdf.new_page()
                pdf.save(root/'25/empty.pdf')
            out=Path(tmp)/'out'
            scan(root,out)
            rows=[json.loads(s) for s in (out/'manifest.jsonl').read_text(encoding='utf8').splitlines()]
            self.assertEqual([x['status'] for x in rows].count('review'),3)
            self.assertEqual([x['status'] for x in rows].count('needs OCR / empty'),1)
            self.assertEqual(rows[1]['status'],'duplicate')
    def test_trend(self):
        rows=[dict(year=2019+i,vocabulary={'test':1} if i==3 else {},features={'cv':i},id=i,origin='human',author='A') for i in range(4)]
        self.assertEqual(list(excess(rows,['test']))[0]['excess'],1)
        self.assertEqual(compare(rows,3,'A')['reference_count'],3)
    def test_split(self):
        rows=[dict(split='train' if i<6 else 'test',author=str(i),family=str(i),id=str(i),
                   origin=['machine','human'][i%2],approved=True,evidence='fixture',
                   features=dict.fromkeys('cv delta wordH charH ttr service word3 start end wordLength'.split(),i%2)) for i in range(10)]
        self.assertEqual(evaluate(rows)['logistic']['matrix'],[[2,0],[0,2]])
        with self.assertRaisesRegex(ValueError, 'Duplicate document'):
            evaluate([*rows, rows[-1]])
        with self.assertRaisesRegex(ValueError, 'Each row needs split'):
            evaluate([*rows, dict(rows[-1], split='')])
        rows[-1]['family']='0'
        with self.assertRaises(ValueError):evaluate(rows)
if __name__=='__main__':unittest.main()
