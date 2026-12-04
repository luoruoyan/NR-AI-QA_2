from playwright.sync_api import sync_playwright
from pathlib import Path
import json, hashlib
root=Path(__file__).resolve().parents[2]
out=root/'docs/final_completion/investigation_presentation_screenshots'
out.mkdir(exist_ok=True)
errors=[]; shots=[]
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
    context=browser.new_context(viewport={'width':1440,'height':900})
    context.route('**/*',lambda r:r.continue_() if r.request.url.startswith('http://127.0.0.1:8501/') or r.request.url.startswith('ws://127.0.0.1:8501/') else r.abort())
    page=context.new_page();page.on('pageerror', lambda error:errors.append(str(error)))
    assert page.goto('http://127.0.0.1:8501/',wait_until='domcontentloaded').status==200
    page.get_by_text('项目总览',exact=True).first.wait_for(timeout=30000)
    for label in ['项目总览','覆盖与测试规划','AI 辅助','异常调查','回归与质量门禁']:
        page.locator('[data-testid="stSidebar"]').get_by_text(label,exact=True).click()
        page.wait_for_timeout(900)
        assert page.locator('[data-testid="stException"]').count()==0, label
    page.locator('[data-testid="stSidebar"]').get_by_text('AI 辅助',exact=True).click();page.wait_for_timeout(700)
    for tab in ['建议与校验','阻塞与下一步','实际执行与反馈']:
        page.get_by_role('tab',name=tab).click();page.wait_for_timeout(300)
        if tab=='阻塞与下一步':page.get_by_text('DIAGNOSTIC_UNAVAILABLE',exact=False).first.wait_for(timeout=10000)
        if tab=='实际执行与反馈':
            for run_id in ('noise-live-redesign-20261203-r1', 'v22-20261127', 'bg-component-controls-20261203-r1'):
                page.get_by_text(run_id,exact=False).locator('visible=true').first.wait_for(timeout=10000)
        path=out/({'建议与校验':'live_validation.png','阻塞与下一步':'live_blocked.png','实际执行与反馈':'live_executions.png'}[tab]);page.screenshot(path=str(path),full_page=False);shots.append(str(path))
    page.locator('[data-testid="stSidebar"]').get_by_text('异常调查',exact=True).click();page.wait_for_timeout(700)
    page.get_by_text('逐点实验配置与原始证据',exact=True).wait_for(timeout=10000)
    page.get_by_text('bg-component-controls-20261203-r1',exact=False).locator('visible=true').first.wait_for(timeout=10000)
    page.get_by_text('逐点实验配置与原始证据',exact=True).scroll_into_view_if_needed()
    path=out/'bg_scan.png';page.screenshot(path=str(path),full_page=False);shots.append(str(path))
    page.locator('[data-testid="stSelectbox"]').filter(has_text='调查对象').click()
    page.get_by_role('option',name='噪声与 LLR',exact=True).click();page.wait_for_timeout(700)
    page.get_by_text('实际实验时间线与结果',exact=True).wait_for(timeout=10000)
    selector=page.locator('[data-testid="stSelectbox"]').filter(has_text='选择实际实验')
    selector.click();page.get_by_role('option',name='4. pusch-order-process-20261204-r1 · 顺序反转与独立进程对照').click();page.wait_for_timeout(700)
    page.get_by_text('3 个顺序反转任务与 6 个独立进程任务',exact=False).wait_for(timeout=10000)
    page.get_by_text('实际实验时间线与结果',exact=True).scroll_into_view_if_needed()
    path=out/'noise_order.png';page.screenshot(path=str(path),full_page=False);shots.append(str(path))
    selector=page.locator('[data-testid="stSelectbox"]').filter(has_text='选择实际实验')
    selector.click();page.get_by_role('option',name='5. pusch-llr-replay-20261204-r2 · 保存的 LLR 及近似缩放回放').click();page.wait_for_timeout(700)
    page.get_by_text('9 个真实 GPU Decoder 回放任务',exact=False).wait_for(timeout=10000)
    page.get_by_text('实际实验时间线与结果',exact=True).scroll_into_view_if_needed()
    path=out/'noise_llr.png';page.screenshot(path=str(path),full_page=False);shots.append(str(path))
    for size in [(1280,800),(390,844)]:
        page.set_viewport_size({'width':size[0],'height':size[1]});page.wait_for_timeout(500)
        assert not page.evaluate('document.documentElement.scrollWidth > window.innerWidth + 2'),size
    assert not errors,errors
    browser.close()
print(json.dumps({'status':'PASS','screenshots':[{'path':str(Path(s).relative_to(root)),'sha256':hashlib.sha256(Path(s).read_bytes()).hexdigest()} for s in shots],'page_errors':errors},ensure_ascii=False))
