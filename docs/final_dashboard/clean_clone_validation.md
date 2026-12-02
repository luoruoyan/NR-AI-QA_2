# Clean-clone offline validation

A separate local clone of commit `4fb96fe2a1b8ac119479ba361947f10265ab8642` was tested with `CUDA_VISIBLE_DEVICES` empty and the LLM key environment variables unset. Python dependencies were made available from a separate local cache; the clone did not read the server project or private reports. The portable suites reported **367 passed, 43 historical-evidence deselected**. Streamlit health returned HTTP 200 and Chromium rendered all five pages, scenario switches, pair filter, RV contract and unassessed gate with external browser requests blocked.

The original workspace host suite contains additional explicitly selected LDPC nodes and reported 381 passed, 43 deselected. Neither result is a new GPU execution or a historical-evidence pass.

Clean-clone test log SHA-256: `9c078b0de51884f0d2fdd7ec5aa31a4ca9836329e037fcf8911f0548ed642ad5`.
