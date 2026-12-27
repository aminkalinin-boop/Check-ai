"""Run from project root with Chromium, Playwright and python-docx."""
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from docx import Document
import argparse
import json
import re
import shutil

parser = argparse.ArgumentParser()
parser.add_argument('--baseline', action='store_true')
parser.add_argument('--browser', type=Path, help='Path to a local Chromium-based browser')
args = parser.parse_args()
with TemporaryDirectory() as tmp, sync_playwright() as pw:
    path=Path(tmp)/'demo.docx'
    d=Document()
    d.add_heading('Введение',1)
    for i in range(10):
        d.add_paragraph('Доля выросла с 10% до 15% на 5%. Изменение спроса зависит от уровня доходов населения и условий договора.')
    d.add_table(1,1).cell(0,0).text='Таблица не входит в профиль.'
    d.add_heading('Заключение',1)
    d.add_paragraph('Получены данные.')
    d.save(path)
    b=pw.chromium.launch(executable_path=args.browser or shutil.which('chromium'))
    for width in [390,1300]:
        p=b.new_page(viewport=dict(width=width,height=820))
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        p.goto(Path('index.html').resolve().as_uri())
        p.set_input_files('#file',str(path))
        p.wait_for_function('RES && document.querySelector("#knowledge").textContent.length>50',timeout=8000)
        print(width,p.evaluate('RES.verdict.text'))
        if not args.baseline:
            assert p.evaluate("RES.findings.find(f => f.id === 'meta:gen')?.level") == 'info'
            assert p.evaluate("RES.stats.counts.strong") == 0
            metadata = p.evaluate(r"""async () => {
                const original = document.querySelector('#file').files[0];
                const zip = await JSZip.loadAsync(await original.arrayBuffer());
                zip.remove('docProps/app.xml');
                const settings = await zip.file('word/settings.xml').async('string');
                zip.file('word/settings.xml', settings.replace(/<w:rsid\s[^>]*\/>/g, ''));
                const edited = new File([await zip.generateAsync({type: 'uint8array'})], 'edited.docx');
                const result = await analyzeFile(edited);
                return Object.fromEntries(result.findings.filter(f => f.id.startsWith('meta:')).map(
                    f => [f.id, f.level]
                ));
            }""")
            assert metadata['meta:noapp'] == metadata['meta:norsid'] == 'info'
            assert p.evaluate('RES.stats.researchV2.total.n')==152
            assert p.evaluate('RES.stats.researchV2.sections.length')==2
            assert p.evaluate('RES.stats.researchV2.economics.length')==10
            assert p.evaluate('document.querySelector("#knowledge").textContent.includes("MTLD")')
        with p.expect_download(timeout=8000) as item:
            p.locator('#export').click()
        doc=Document(item.value.path())
        if not args.baseline:
            assert any('MTLD' in x.text for x in doc.paragraphs)
            with p.expect_download(timeout=8000) as profile_item:
                p.locator('#knowledge-export').click()
            payload = profile_item.value.path().read_text(encoding='utf-8')
            profile = json.loads(payload)
            assert profile['known_origin'] == 'unknown'
            assert profile['research_v2'] == p.evaluate('RES.stats.researchV2.total')
            for key, value in profile['research_v2'].items():
                if key in ('lengths', 'wordBins'):
                    assert re.fullmatch(r'\d+( / \d+)+', value)
                else:
                    assert value is None or isinstance(value, (int, float))
            assert 'Введение' not in payload and 'demo.docx' not in payload
            with p.expect_event('worker', timeout=8000):
                result = p.evaluate("""async () => {
                    const rows = Array.from({length: 150}, (_, i) => ({
                        i, text: 'Текст для проверки вычисления профиля.'
                    }));
                    const expected = ResearchV2.analyze(rows);
                    const NativeWorker = window.Worker;
                    let delivered = false;
                    window.Worker = class extends NativeWorker {
                        constructor(url) {
                            super(url);
                            this.addEventListener('message', () => { delivered = true; });
                        }
                    };
                    try {
                        const actual = await localResearchProfile(rows);
                        return delivered && JSON.stringify(actual) === JSON.stringify(expected);
                    } finally {
                        window.Worker = NativeWorker;
                    }
                }""")
            assert result
        assert not errors,errors
    b.close()
