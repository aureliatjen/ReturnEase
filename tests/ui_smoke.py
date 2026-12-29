"""Browser checks, on an unconfigured local backend. --save creates one synthetic ticket."""
import os,sys
from pathlib import Path
from playwright.sync_api import expect,sync_playwright
with sync_playwright() as pw:
    options={'args':['--disable-dev-shm-usage','--no-sandbox']} if os.getenv('BROWSER_PATH') else {}
    if os.getenv("BROWSER_PATH"):options['executable_path']=os.environ['BROWSER_PATH']
    elif os.name=='nt':options['channel']='msedge'
    browser=pw.chromium.launch(**options)
    page=browser.new_page(viewport={'width':1440,'height':900})
    page.set_default_timeout(12000)
    page.on('pageerror',lambda err:print('JS',err))
    page.goto(os.getenv("UI_URL","http://localhost:8501"))
    q=page.locator
    def button(n):q('[data-do="'+n+'"]').first.click()
    def snap(n):
        if os.getenv('CAPTURE'):
            page.wait_for_timeout(330)
            page.screenshot(path=os.path.join(os.environ['CAPTURE'],n+'.png'))
    try:
        expect(q("#money")).to_be_visible(timeout=27000)
        expect(q('.mode')).to_contain_text('Local mode')
        expect(q('#money')).to_have_value('')
        expect(q('#demo,#order_id,.wheel')).to_have_count(0)
        expect(q('#claim select:invalid')).to_have_count(2)
        snap('empty')
        q('#money').fill('348.27')
        q('#product_category').select_option('Electronics')
        q('#return_reason').select_option('Defective/Broken')
        q('#days_to_return').fill('4')
        q('#previous_dispute_count').fill('3')
        q('[name="photo_evidence_provided"]').check()
        snap('form')
        q('#claim button[type="submit"]').click()
        expect(q('.wheel')).to_be_visible(timeout=16000)
        snap('prediction')
        button('expand')
        expect(q('.factor')).to_have_count(8)
        snap('factors')
        button('agent')
        if '--save' in sys.argv:q('[name="save"]').check()
        snap('agent')
        q('#request button[type="submit"]').click()
        expect(q('.result')).to_contain_text('Local extract',timeout=15000)
        expect(q('.source')).to_have_count(1)
        snap('guidance')
        q('.draft').scroll_into_view_if_needed()
        snap('draft')
        if '--save' in sys.argv:
            ticket=q('.result .tag.ok').inner_text().split()[-1]
            button('tab2')
            expect(q('summary').first).to_contain_text(ticket,timeout=10000)
            q('summary').first.click()
            snap('history')
            q('select[data-ticket]').first.select_option('Awaiting evidence')
            expect(q('summary').first).to_contain_text('Awaiting evidence',timeout=10000)
            snap('status')
        button('tab1')
        q('#query').fill('Who pays return shipping for a defective item?')
        q('#library button[type="submit"]').click()
        expect(q('.source')).to_have_count(3,timeout=12000)
        snap('library')
        button('ask')
        expect(q('.result')).to_contain_text('Local extract',timeout=12000)
        snap('answer')
        button('tab0')
        q('#money').fill('199')
        expect(q('.wheel')).to_have_count(0)
        expect(q('[data-do=agent]')).to_be_disabled()
        button('reset')
        expect(q('#money')).to_have_value('')
        expect(q('#claim :checked[type=checkbox],.wheel,.result')).to_have_count(0)
        button('moon')
        expect(q('#desk.dark')).to_be_visible()
        page.set_viewport_size({'width':390,'height':844})
        expect(q('#claim')).to_be_visible()
        assert q('#desk').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        snap('mobile')
        print('PASS | Blank form, scoring, SHAP, agent, policy retrieval, reset, theme and mobile width', 'including save and status' if '--save' in sys.argv else '')
    except Exception:
        snap('error')
        print(q('#desk').all_inner_texts()[0][:500] if q('#desk').count() else page.locator('body').inner_text()[:500])
        raise
    finally:browser.close()
