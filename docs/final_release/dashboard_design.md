# Unified offline dashboard design

A single integrity-checked, allowlisted replay registry supplies five Streamlit pages: overview, coverage, AI testing, investigations, and regression. Scenario and curated-run controls never merge PUSCH and LDPC denominators. Historical run IDs, original hashes and qualification scope remain available in evidence details.

Coverage uses recorded obligation matrices and separates feasibility, selection, execution and qualification. AI visualization uses recorded events; animation controls only change presentation and never invoke a model or GPU. Investigation panels distinguish independent observations, model hypotheses, controlled injections and unresolved questions. Regression panels separate current, differential and change verdicts; unknown data fails closed.

The old PUSCH snapshot and current LDPC snapshot remain independently hash-verified inputs to the publication builder. Missing original server records remain missing or historical, not manufactured. The dashboard executes without GPU, API credentials or network access.

## Browser verification

Five pages and the separate PUSCH/LDPC coverage filters were rendered in local Chromium with all external requests blocked. Play, pause, step, reset, speed and reduced-motion behavior were exercised; no browser page errors were observed. Seven real screenshots are under `screenshots/`. Chinese rendering used WenQuanYi Zen Hei from a locally downloaded, checksum-verified Ubuntu package; the font files are not included in the repository. The package identifies GPL-2 with a font embedding exception and the M+ Fonts license.
