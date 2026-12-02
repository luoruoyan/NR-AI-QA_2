# Evidence-first implementation plan

1. Verify previous PUSCH DMRS raw evidence and record irrecoverable gaps; do not upgrade old pytest evidence.
2. Build explicit scenario/requirement/obligation/case evidence joins and scope-aware view models with host tests.
3. Rework five Streamlit pages using the design tokens and existing offline snapshot; retain source and gate boundaries.
4. Freeze code and run narrowly scoped PUSCH / LDPC GPU qualification against the new authorized budget; preserve all earlier evidence.
5. Generate sanitized snapshot from validated results; run Host, AppTest and real Chromium viewports; review security and prepare a local commit.
