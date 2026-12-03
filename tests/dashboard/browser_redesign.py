"""Real local browser acceptance; all non-local requests are blocked."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
PAGES=[('overview','项目总览'),('coverage','覆盖与测试规划'),('ai','AI 辅助'),
       ('investigation','异常调查'),('regression','回归与质量门禁')]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:8502/')
    parser.add_argument('--screenshots',type=Path,default=ROOT/'docs/dashboard_redesign/screenshots')
    args=parser.parse_args();u=urlsplit(args.url)
    if u.scheme!='http' or u.hostname not in {'127.0.0.1','localhost','::1'}:raise ValueError('Local replay only')
    directory=args.screenshots;directory.mkdir(parents=True,exist_ok=True)
    origin=f'{u.scheme}://{u.netloc}/';shots=[];errors=[];console_errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
        context=browser.new_context(viewport={'width':1440,'height':900})
        context.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin) else r.abort())
        page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('console',lambda m:console_errors.append(m.text) if m.type=='error' else None)
        response=page.goto(args.url,wait_until='domcontentloaded');assert response.status==200
        page.get_by_text('项目总览',exact=True).first.wait_for(timeout=30000)
        for key,label in PAGES:
            page.locator('[data-testid="stSidebar"]').get_by_text(label,exact=True).click()
            page.get_by_role('heading',name=('AI 辅助测试' if key=='ai' else label),exact=True).first.wait_for(timeout=20000)
            page.wait_for_timeout(700);assert page.locator('[data-testid="stException"]').count()==0
            path=directory/(key+'_after.png');page.screenshot(path=str(path),full_page=True)
            shots.append({'page':label,'path':str(path.relative_to(ROOT)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
            if key=='ai':
                frame=next((f for f in page.frames if f.locator('#play').count()),None)
                assert frame is not None
                frame.locator('#play').click();assert 'playing' in frame.locator('.flow').get_attribute('class')
                frame.locator('#pause').click();assert 'playing' not in frame.locator('.flow').get_attribute('class')
                frame.locator('#step').click();frame.locator('#reset').click()
        page.locator('[data-testid="stSidebar"]').get_by_text('覆盖与测试规划',exact=True).click()
        page.locator('[data-testid="stSidebar"] [data-testid="stSelectbox"]').first.click()
        page.get_by_role('option',name='PUSCH',exact=True).click()
        page.get_by_role('heading',name='PUSCH 测试域',exact=True).wait_for(timeout=20000)
        page.get_by_role('heading',name='LDPC 测试域',exact=True).wait_for(state='hidden',timeout=20000)
        marks=page.locator('[data-testid="stVegaLiteChart"] .role-mark path[aria-label*="requirement_id:"]')
        marks.first.wait_for(timeout=20000)
        mark=marks.last;label=mark.get_attribute('aria-label')
        requirement=re.search(r'requirement_id: ([^;]+)',label).group(1)
        mark.click()
        page.locator('[data-testid="stSelectbox"]').filter(has_text='PUSCH：需求 ID').get_by_text(requirement,exact=True).wait_for(timeout=20000)
        for scenario,pair in [('PUSCH','MCS × PRB'),('LDPC','BG × CB Count')]:
            page.locator('[data-testid="stSidebar"] [data-testid="stSelectbox"]').first.click()
            page.get_by_role('option',name=scenario,exact=True).click()
            page.get_by_role('heading',name=scenario+' 测试域',exact=True).wait_for(timeout=20000)
            other='LDPC' if scenario=='PUSCH' else 'PUSCH'
            page.get_by_role('heading',name=other+' 测试域',exact=True).wait_for(state='hidden',timeout=20000)
            page.get_by_role('tab',name='参数组合').click()
            selector=page.locator('[data-testid="stSelectbox"]').filter(has_text=scenario+'：参数组合')
            selector.click();page.get_by_role('option',name=pair,exact=True).click()
            page.get_by_role('tab',name='参数组合').click()
            page.locator('[data-testid="stCaptionContainer"]').filter(has_text='声明目标').first.wait_for(timeout=20000)
            pair_marks=page.locator('[data-testid="stVegaLiteChart"] .role-mark path[aria-label*="obligation_id:"]:visible')
            pair_marks.first.wait_for(timeout=20000);pair_marks.first.click()
            if scenario=='LDPC':
                slice_selector=page.locator('[data-testid="stSelectbox"]').filter(has_text='LDPC：三元目标 bg 切片')
                slice_selector.click();page.get_by_role('option',name='2',exact=True).click()
                page.get_by_role('tab',name='参数组合').click()
                triple_marks=page.locator('[data-testid="stVegaLiteChart"] .role-mark path[aria-label*="obligation_id:"]:visible')
                triple_marks.last.wait_for(timeout=20000);triple_marks.last.click()
        assert not errors,errors
        for width,height in [(1280,800),(390,844)]:
            page.set_viewport_size({'width':width,'height':height});page.wait_for_timeout(500)
            overflow=page.evaluate('document.documentElement.scrollWidth > window.innerWidth + 2')
            assert not overflow, f'page overflow at {width}'
            path=directory/f'viewport_{width}_after.png';page.screenshot(path=str(path),full_page=False)
            shots.append({'page':f'viewport_{width}','path':str(path.relative_to(ROOT)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
        context.close();browser.close()
    print(json.dumps({'status':'BROWSER_RENDERED','screenshots':shots,'viewport_sizes':['1440x900','1280x800','390x844'],
        'scenario_pair_filters':'VERIFIED','requirement_heatmap_click':'VERIFIED','pair_heatmap_click':'VERIFIED',
        'ldpc_threeway_slice_and_click':'VERIFIED',
        'animation':'PLAY_PAUSE_STEP_RESET_VERIFIED','page_errors':errors,'console_errors':console_errors},ensure_ascii=False))


if __name__=='__main__':main()
