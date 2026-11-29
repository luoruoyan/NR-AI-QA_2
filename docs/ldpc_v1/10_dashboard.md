# Dashboard

The unified Streamlit dashboard shows PUSCH and LDPC together on the project overview. Select `覆盖与测试规划` to inspect both domains on one page, including the LDPC evidence tabs. The application reads `data/replay/ldpc/snapshot.json` only after checking its SHA-256 file, with `DATA_MISSING` on invalid or absent data. The tabs show requirement records, gaps, case status, fault results, AI/investigation and regression/gates. This is offline replay and does not launch an LLM or GPU. Run `PYTHONPATH=src streamlit run src/nr_ai_qa/dashboard/app.py` after installing dashboard dependencies. Access a remote loopback service through an authorized SSH local port forward.

The verified combined run rendered in Chromium and the reviewed screenshot is [dashboard.png](dashboard.png). Its source data is the hash-checked sanitized snapshot, not a live GPU session.
