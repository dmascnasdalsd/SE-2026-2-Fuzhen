"""用本机 Chrome 和临时数据库演练页面，保存未裁剪的全页截图。"""
import json
import tempfile
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from app import create_app
from verify import SAMPLE, SUN


def exercise(base):
    out = Path('instance/screenshots')
    out.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        page = browser.new_page(viewport={'width': 580, 'height': 550}, device_scale_factor=1.5)
        page.set_default_timeout(4000)
        audit = {}

        def capture(name):
            page.wait_for_load_state('networkidle')
            page.screenshot(path=out/(name+'.png'), full_page=True)
            page.set_viewport_size({'width': 360, 'height': 740})
            audit[name] = page.evaluate("""() => {
                const textEls = Array.from(document.querySelectorAll('body,p,small,.demo,footer,button,input,label,dt,dd,aside,summary'))
                  .filter(el => el.offsetHeight > 0 && el.innerText && el.innerText.trim());
                const fonts = textEls.map(el => parseFloat(getComputedStyle(el).fontSize));
                return {
                    width: document.documentElement.scrollWidth,
                    font: parseFloat(getComputedStyle(document.body).fontSize),
                    minFont: Math.min(...fonts),
                    height: Math.min(...Array.from(document.querySelectorAll('button'))
                     .filter(b => b.offsetHeight).map(b => b.offsetHeight))
                };
            }""")
            page.set_viewport_size({'width': 580, 'height': 550})

        def click(label):
            page.get_by_role('button', name=label, exact=True).click()

        def say(message):
            page.locator('#words').fill(message)
            page.locator('#words').press('Enter')
            page.wait_for_load_state('networkidle')

        page.goto(base)
        capture('01-start')
        say('下周三去市一医院内科复诊')
        capture('02-flex')
        for answer in ['是','是','是','女儿','公交']:
            click(answer)
        capture('03-slot')
        click('14:30')
        capture('04-review')
        click('确认预约并办理')
        assert page.locator('h1').inner_text()=='我的复诊卡'
        capture('05-card')
        click('修改安排')
        capture('06-edit')
        page.locator('select').select_option('day')
        click('修改这一项')
        say(SUN)
        capture('07-sunday')
        click('放弃修改')
        click('取消预约')
        capture('08-cancel')
        click('确认取消预约')
        say('突然胸痛')
        capture('09-stop')
        assert '120' in page.locator('section').inner_text()
        result = dict(chrome=browser.version, pages=audit)
        print(result)
        assert all(v['width']<=360 and v['font']>=20 and v['minFont']>=20 and v['height']>=48 for v in audit.values())
        Path('instance/ui.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        browser.close()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        server = make_server('127.0.0.1', 0, create_app(Path(tmp)/'demo.sqlite'))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            exercise(f'http://127.0.0.1:{server.server_port}/')
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
