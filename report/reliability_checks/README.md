# Independent fresh-generation reliability trials

These folders contain rejected trial manuscripts and review evidence, not submission reports. Every trial used a new Solar Pro4 session with downloaded GitHub inputs and no previous manuscript as input. Operational, scientific and editorial judgments are recorded separately.

- `pre_repair_A` and `pre_repair_B` used commit `8262f41`. A misstated a comparison direction and extraction scope and omitted reproduction details. B exposed drafting instructions in a table note. Both passed the original automated checks but were rejected in independent review.
- `revision_1_C` and `revision_1_D` used the first repair. C omitted required drug-gene evidence from the prose and exposed drafting instructions. D incorrectly applied abstract-review scope to a label-derived result. The second repair passed 116 regression tests ([record](repair_2_validation.json)).
- `revision_2_E` passed execution checks but was rejected for an unsupported identity-robustness inference and incomplete source-scope presentation. `revision_2_F` was rejected automatically before PDF creation because a caption exposed drafting instructions. Rejected outputs are retained as evidence, not submission reports.

These repeat trials deliberately reused a verified Python environment and OpenCode executable. Two initial installation attempts and A's first PDF preflight failed before any model call; their records are retained. The earlier trial that included a successful fresh installation is documented in the [grader audit](../grader_checks/summary.json). These are separate scopes of verification on the same Windows machine, not tests on an independently provisioned operating system.

The third repair projects neutral evidence facts into model input, distinguishes four analysis units, and validates structured clinical-table sources and measurements against frozen data. Scientific values and source files are unchanged. Two prospective trials will evaluate this frozen repair; failed attempts will remain in the record.
