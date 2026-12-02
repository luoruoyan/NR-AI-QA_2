# Regression and quality gates

The real BG candidate remains `PENDING_REVIEW`. The historical LDPC gate (`WARN`, `NO_BASELINE`, `NOT_ASSESSED`) is tied to its historical run; it is not the gate of the current two coverage batches. The current batches have no separate formal three-layer gate: `CURRENT_RUN`, `DIFFERENTIAL` and `CHANGE_QUALIFICATION` remain `NOT_ASSESSED`. A passed GPU pytest is not a product-change qualification.

Automatic interrupted GPU batch resume remains unverified. Historical evidence reassessment does not establish automatic restart after a GPU crash.
