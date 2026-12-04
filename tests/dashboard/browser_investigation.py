"""Local browser checks for investigation follow-up and historical controls."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/final_investigation/screenshots'


def main():
    OUT.mkdir(parents=True,exist_ok=True);errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':900})
        page.route('**/*',lambda r:r.continue_() if r.request.url.startswith('http://127.0.0.1:8501/') else r.abort())
        page.on('pageerror',lambda e:errors.append(str(e)))
        assert page.goto('http://127.0.0.1:8501/',wait_until='domcontentloaded').status==200
        nav=page.locator('[data-testid="stSidebar"]')
        nav.get_by_text('AI 辅助',exact=True).click()
        page.get_by_text('调查跟进',exact=True).wait_for(timeout=20000)
        page.get_by_text('EXPERIMENT_BLOCKED',exact=False).first.wait_for(timeout=20000)
        page.get_by_text('8/8 检测',exact=False).first.wait_for(timeout=20000)
        page.get_by_text('真实 H20 几何扫描 9 点',exact=False).first.wait_for(timeout=20000)
        page.screenshot(path=str(OUT/'ai_followup.png'),full_page=True)
        nav.get_by_text('异常调查',exact=True).click()
        page.get_by_text('历史组件扫描：9 个实际 GPU 扫描点',exact=False).wait_for(timeout=20000)
        page.get_by_text('历史非调度组件 Decoder 对照',exact=False).wait_for(timeout=20000)
        page.screenshot(path=str(OUT/'bg_boundary_decoder.png'),full_page=True)
        page.locator('[data-testid="stSelectbox"]').filter(has_text='调查对象').click()
        page.get_by_role('option',name='噪声与 LLR',exact=True).click()
        page.get_by_text('3 对样本出现未偏置失败',exact=False).wait_for(timeout=20000)
        page.get_by_text('三个反向样本与指标',exact=True).click()
        page.get_by_text('McNemar',exact=False).first.wait_for(timeout=20000)
        page.screenshot(path=str(OUT/'pusch_noise.png'),full_page=True)
        nav.get_by_text('覆盖与测试规划',exact=True).click()
        page.get_by_text('测试生成与覆盖方法',exact=True).click()
        page.get_by_text('候选经过约束校验',exact=False).wait_for(timeout=20000)
        nav.get_by_text('回归与质量门禁',exact=True).click()
        page.get_by_text('当前运行尚未生成正式质量门禁',exact=False).first.wait_for(timeout=20000)
        assert not page.locator('[data-testid="stException"]').count()
        assert not errors,errors
        page.screenshot(path=str(OUT/'gates.png'),full_page=True)
        browser.close()
    print(json.dumps({'status':'BROWSER_INTERACTIONS_VERIFIED','page_errors':errors,'new_gpu_executions':0}))


if __name__=='__main__':main()
