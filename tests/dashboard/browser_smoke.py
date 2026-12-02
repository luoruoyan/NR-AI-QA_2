"""Real Chromium smoke test for the offline dashboard. Playwright is an optional test tool."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PAGES = [('overview','项目总览'),('coverage','覆盖与测试规划'),('ai','AI 辅助'),
         ('investigation','异常调查'),('regression','回归与质量门禁')]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default='http://127.0.0.1:18502/')
    parser.add_argument('--screenshots',type=Path,default=ROOT/'docs/final_release/screenshots')
    args=parser.parse_args();parsed=urlsplit(args.url)
    if parsed.hostname not in {'127.0.0.1','localhost','::1'} or parsed.scheme!='http':
        raise ValueError('Browser test only accepts a local offline server')
    args.screenshots.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':1440,'height':1000},device_scale_factor=1)
        origin=f'{parsed.scheme}://{parsed.netloc}/'
        ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin) else route.abort())
        page=ctx.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        response=page.goto(args.url,wait_until='domcontentloaded',timeout=30000)
        assert response and response.status==200
        page.get_by_text('项目总览',exact=True).first.wait_for(timeout=30000)
        results=[]
        for name,label in PAGES:
            page.locator('[data-testid="stSidebar"]').get_by_text(label,exact=True).click()
            page.get_by_role('heading',name=('AI 辅助测试' if name=='ai' else label),exact=True).first.wait_for(timeout=20000)
            page.wait_for_timeout(800)
            assert page.locator('[data-testid="stException"]').count()==0,label
            target=args.screenshots/(name+'.png');page.screenshot(path=str(target),full_page=False)
            results.append({'page':label,'screenshot':str(target.relative_to(ROOT)),
                            'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
            if name=='ai':
                frame=None
                for _ in range(30):
                    frame=next((f for f in page.frames if f.locator('#play').count()),None)
                    if frame:break
                    page.wait_for_timeout(300)
                assert frame is not None,'animation iframe missing'
                frame.locator('#play').click();assert 'playing' in frame.locator('.flow').get_attribute('class')
                frame.locator('#pause').click();assert 'playing' not in frame.locator('.flow').get_attribute('class')
                frame.locator('#step').click();assert frame.locator('.node.active').count()==1
                frame.locator('#reset').click();assert frame.locator('.node').first.get_attribute('class').endswith('active')
                frame.locator('#speed').select_option('800')
                source=page.locator('[data-testid="stSelectbox"]').filter(has_text='模型来源')
                source.click();page.get_by_role('option',name='MOCK',exact=True).click()
                page.get_by_role('heading',name='LDPC · Mock 夹具',exact=True).wait_for(timeout=20000)
                page.get_by_role('heading',name='PUSCH · 已记录的模型调用',exact=True).wait_for(state='hidden',timeout=20000)
                source=page.locator('[data-testid="stSelectbox"]').filter(has_text='模型来源')
                source.click();page.get_by_role('option',name='ALL',exact=True).click()
        page.locator('[data-testid="stSidebar"]').get_by_text('覆盖与测试规划',exact=True).click()
        page.get_by_role('heading',name='覆盖与测试规划',exact=True).wait_for(timeout=20000)
        for scenario in ('PUSCH','LDPC'):
            page.locator('[data-testid="stSidebar"] [data-testid="stSelectbox"]').first.click()
            page.get_by_role('option',name=scenario,exact=True).click()
            page.get_by_role('heading',name=scenario+' 测试域',exact=True).wait_for(timeout=20000)
            page.wait_for_timeout(500)
            assert page.get_by_role('heading',name=('LDPC' if scenario=='PUSCH' else 'PUSCH')+' 测试域',exact=True).count()==0
            target=args.screenshots/('coverage_'+scenario.lower()+'.png');page.screenshot(path=str(target),full_page=False)
            results.append({'page':'覆盖与测试规划 · '+scenario,'screenshot':str(target.relative_to(ROOT)),
                            'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
        page.get_by_role('tab',name='组合覆盖').click()
        pair=page.locator('[data-testid="stSelectbox"]').filter(has_text='LDPC：参数组合')
        pair.click();page.get_by_role('option',name='BG × CB Count',exact=True).click()
        page.get_by_role('tab',name='组合覆盖').click()
        page.locator('[data-testid="stCaptionContainer"]').filter(has_text='声明目标').first.wait_for(timeout=20000)
        page.locator('[data-testid="stSidebar"]').get_by_text('异常调查',exact=True).click()
        page.get_by_role('heading',name='异常调查',exact=True).wait_for(timeout=20000)
        page.get_by_text('RV 测试契约复核',exact=False).first.click()
        page.get_by_text('HARQ_COMBINING_NOT_VERIFIED',exact=False).first.wait_for(timeout=20000)
        page.locator('[data-testid="stSidebar"]').get_by_text('回归与质量门禁',exact=True).click()
        page.get_by_role('heading',name='回归与质量门禁',exact=True).first.wait_for(timeout=20000)
        page.get_by_text('当前运行',exact=True).first.wait_for(timeout=20000)
        assert not errors,errors
        ctx.close()
        reduced=browser.new_context(viewport={'width':1440,'height':1000},reduced_motion='reduce')
        reduced.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin) else route.abort())
        rp=reduced.new_page();rp.goto(args.url,wait_until='domcontentloaded');rp.get_by_text('AI 辅助',exact=True).first.wait_for(timeout=30000)
        rp.locator('[data-testid="stSidebar"]').get_by_text('AI 辅助',exact=True).click()
        rp.get_by_role('heading',name='AI 辅助测试',exact=True).wait_for(timeout=20000)
        frame=None
        for _ in range(30):
            frame=next((f for f in rp.frames if f.locator('#play').count()),None)
            if frame:break
            rp.wait_for_timeout(300)
        assert frame is not None
        frame.locator('#play').click();assert 'playing' not in frame.locator('.flow').get_attribute('class')
        reduced.close();browser.close()
    print(json.dumps({'status':'BROWSER_RENDERED','pages':results,
                      'animation_controls':'PLAY_PAUSE_STEP_RESET_SPEED_VERIFIED',
                      'reduced_motion':'VERIFIED','scenario_filters':'PUSCH_LDPC_VERIFIED',
                      'ai_source_filter':'MOCK_DISTINGUISHED_FROM_LIVE',
                      'pair_filter':'VERIFIED','rv_contract':'HARQ_NOT_VERIFIED_DISPLAYED',
                      'current_gate':'ACTUAL_GATE_RENDERED','page_errors':errors},ensure_ascii=False))

if __name__=='__main__':main()
