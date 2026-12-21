from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True)
    page=b.new_page(offline=True)
    errors=[]
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto(Path(__file__).resolve().with_name('dashboard.html').as_uri())
    page.set_default_timeout(3000)
    for width in [1280,375]:
        page.set_viewport_size({'width':width,'height':950})
        for i in range(3):
            page.locator('.tile').nth(i).click()
            assert page.locator('#list .rule').count()==10
            assert page.locator('#day option').count()==252
            page.select_option('#day',value='251')
            assert page.locator('#prev').is_disabled()
            assert '待确认' not in page.locator('#replayText').inner_text()
            assert 'undefined' not in page.locator('#replayText').inner_text()
            page.locator('#next').click()
            assert page.locator('#day').input_value()=='250'
            page.locator('#reset').click()
            assert page.locator('#day').input_value()=='0'
            page.select_option('#segment', '活跃股')
            page.select_option('#lower','ad')
            assert page.locator('#widths .bgrid strong').count()==4
            page.locator('#list button').first.click()
            assert page.locator('#rule0').is_visible()
            for j in ('-2','-1','5','7','9'):
                page.select_option('#metric',j)
                page.locator('#ranges button').nth(i).click()
                page.locator('#chart').hover()
                assert page.locator('#tip').is_visible()
                page.locator('#chart').click()
                assert int(page.locator('#day').input_value())>0
            page.select_option('#period','5')
            assert page.locator('#comparison tr').count()>=4
            assert not page.locator('svg [d*="NaN"]').count()
            assert 'null' not in page.locator('main').inner_text()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.locator('.tile').first.click()
        page.select_option('#metric','-2')
        page.evaluate('window.scrollTo(0,0)')
        import tempfile; page.screenshot(path=tempfile.gettempdir()+'/regime-check'+str(width)+'.png')
    assert not errors,errors
    b.close()
    print('Offline UI passed')
