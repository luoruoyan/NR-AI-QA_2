# Release notes

Consolidates PUSCH and LDPC in one evidence-backed offline dashboard with five views, scenario/run filters, recorded-source coverage, model validation, investigation and regression gates. It does not modify PHY oracles, the NVIDIA SDK or historical GPU results. The current consolidated source is marked REQUALIFICATION_REQUIRED.

Validation on the consolidated worktree: 371 Host tests passed with 43 historical-evidence tests deselected; a separate local clone with the current worktree overlaid passed 357 portable tests with GPU disabled and credentials unset. Six additional PUSCH host checks passed; the malformed-IQ node passed separately in the pinned SDK container with GPU devices unavailable. Chromium rendered all five pages and verified both scenario filters, animation controls and reduced-motion behavior. No new GPU cases or Live API calls were executed for this release.
