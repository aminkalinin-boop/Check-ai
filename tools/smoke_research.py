"""Run from project root with Chromium, Playwright and python-docx."""
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from docx import Document
import shutil,sys,json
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
    b=pw.chromium.launch(executable_path=shutil.which('chromium'))
    for width in [390,1300]:
        p=b.new_page(viewport=dict(width=width,height=820))
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        p.goto(Path('index.html').resolve().as_uri())
        p.set_input_files('#file',str(path))
        p.wait_for_function('RES && document.querySelector("#knowledge").textContent.length>50',timeout=8000)
        print(width,p.evaluate('RES.verdict.text'))
        if '--baseline' not in sys.argv:
            assert p.evaluate('RES.stats.researchV2.total.n')==152
            assert p.evaluate('RES.stats.researchV2.sections.length')==2
            assert p.evaluate('RES.stats.researchV2.economics.length')==10
            assert p.evaluate('document.querySelector("#knowledge").textContent.includes("MTLD")')
        with p.expect_download(timeout=8000) as item:
            p.locator('#export').click()
        doc=Document(item.value.path())
        if '--baseline' not in sys.argv:
            assert any('MTLD' in x.text for x in doc.paragraphs)
        assert not errors,errors
    b.close()
