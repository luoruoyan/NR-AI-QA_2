"""Verify real dashboard downloads against the published manifest, locally only."""
import hashlib
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
manifest = json.loads((ROOT/'evidence/reproducibility/manifest.json').read_text())
entries = {row['public_path']:row for row in manifest['artifacts']}
checks=[]; errors=[]


def download(page, label, relative):
    button=page.get_by_role('button',name=label,exact=True)
    button.wait_for(timeout=15000)
    with page.expect_download(timeout=15000) as info: button.click()
    data=Path(info.value.path()).read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    assert digest == entries[relative]['public_sha256'], relative
    checks.append({'artifact':relative,'sha256':digest,'bytes':len(data)})


def download_coverage(page, scenario):
    button=page.get_by_role('button',name='下载案例原始数组',exact=True)
    button.wait_for(timeout=15000)
    with page.expect_download(timeout=15000) as info: button.click()
    data=Path(info.value.path()).read_bytes();digest=hashlib.sha256(data).hexdigest()
    allowed=[row for row in manifest['artifacts'] if row.get('kind')=='ORIGINAL_COVERAGE_ARRAY'
             and row.get('scenario')==scenario and row['public_sha256']==digest]
    assert len(allowed)==1, scenario
    checks.append({'artifact':allowed[0]['public_path'],'sha256':digest,'bytes':len(data)})


with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
    context=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True)
    context.route('**/*',lambda route:route.continue_() if route.request.url.startswith(('http://127.0.0.1:8501/','ws://127.0.0.1:8501/')) else route.abort())
    page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
    assert page.goto('http://127.0.0.1:8501/',wait_until='domcontentloaded').status==200
    page.get_by_text('项目总览',exact=True).first.wait_for(timeout=30000)
    page.locator('[data-testid="stSidebar"]').get_by_text('AI 辅助',exact=True).click()
    page.get_by_role('tab',name='建议与校验').click()
    page.get_by_text('PUSCH · Live 调用 2e5a6bbf3d0e41ef8de3e6f2f3cdd900',exact=False).first.click()
    download(page,'下载脱敏 Live 调用记录','ai/noise_initial_advice.json')
    page.locator('[data-testid="stSidebar"]').get_by_text('异常调查',exact=True).click()
    download(page,'下载 BG 原始数组包','arrays/ldpc_bg_boundary/scan_and_decoder.npz')
    download(page,'下载 BG 脱敏执行日志','logs/ldpc_bg_boundary/container.txt')
    page.locator('[data-testid="stSelectbox"]').filter(has_text='调查对象').click()
    page.get_by_role('option',name='噪声与 LLR',exact=True).click()
    page.locator('[data-testid="stSelectbox"]').filter(has_text='选择实际实验').click()
    page.get_by_role('option',name='4. pusch-order-process-20261204-r1 · 顺序反转与独立进程对照').click()
    download(page,'下载本实验原始数组','arrays/pusch_noise/order_controls/22-reverse.npz')
    download(page,'下载本实验脱敏日志','logs/pusch_noise/order_controls/22-reverse.txt')
    page.locator('[data-testid="stSidebar"]').get_by_text('覆盖与测试规划',exact=True).click()
    for scenario in ('PUSCH','LDPC'):
        page.locator('[data-testid="stSidebar"] [data-testid="stSelectbox"]').first.click()
        page.get_by_role('option',name=scenario,exact=True).click()
        page.get_by_role('heading',name=scenario+' 测试域',exact=True).wait_for(timeout=15000)
        page.get_by_text('详细执行结果与证据',exact=True).first.click()
        download_coverage(page,scenario)
    assert not errors, errors
    browser.close()
print(json.dumps({'status':'PASS','downloads':checks,'page_errors':errors},ensure_ascii=False,indent=2))
