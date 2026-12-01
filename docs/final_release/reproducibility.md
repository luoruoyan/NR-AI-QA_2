# Reproducibility

Install `requirements-dashboard.txt` and `environment/requirements-ai.txt`, then run `PYTHONPATH=src python -m streamlit run src/nr_ai_qa/dashboard/app.py`. The published replay needs no GPU, API key, old server directory or network. For host tests use the command in the README. Rebuilding the curated snapshot requires the authorized server evidence archive and `PYTHONPATH=src python scripts/build_final_replay.py --archive <archive-root>`; this reads, does not copy, private raw reports.

GPU reproduction requires the official SDK, pinned commit, image, driver, budget and `scripts/run_qa_container.sh`. Do not bypass provenance. Do not run GPU tests without an explicit budget.

For an optional real browser check, start the local dashboard and run `python tests/dashboard/browser_smoke.py --url http://127.0.0.1:8501/` after installing Playwright and its Chromium browser separately. This test restricts its browser to the local server. Screenshots are produced from the sanitized replay; font availability is a local rendering dependency.
