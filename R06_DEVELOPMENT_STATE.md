# R06 Development State

Updated: 2026-12-15 (Asia/Shanghai)
Current stage: R06-MVP frozen
Release status: MVP_READY (bounded support only)
Material knowledge: PARTIAL_STATIC_EFFECTS / WITH_GAPS preserved
Development branch: codex/jtcc-r06
Publication branch: 蒋逸舟week13
Production commit: a21213d817342727963bc7630601d14006d16f7f
Baseline: R06.2 1461e23; prior documentation checkpoint 949ef39

## Completed and verified
- Existing CLI generate/catalog/read/query/verify/package retained.
- Only lookup command parameter repetition and repeated retention explanation display changed.
- D0-D7, selection, FULL/OPTIONAL/EXCERPT, gaps, facts, trust, query routes and independent verifier unchanged.
- DiffTest: 5 fragments, 20 assertions; Levenshtein: 10 fragments, 56 assertions. Frozen source scope, selection, gaps and canonical D2-D5 facts equal R06.2.
- Existing helper/fixture: fields, calculate/normalize, setup/prepare, inherited parentSetup, changed/adjust initialization checked in default source and complete lookup.
- Production suite: 73 passed. Related original regressions: 56 passed. Extracted minimal source-package smoke: 4 passed after retry; suites overlap and are not summed.
- Actual compact PowerShell query blocks executed for all three cases from independent source package; all returned zero.
- First source-package Java analysis attempt failed with empty stderr; no cause asserted. Identical code/dependencies passed isolated retry; failed log retained.

## Frozen limits / not release gates
- jmustache BLOCKED; excluded from MVP acceptance, no rebuild/full-output experiment this round.
- General slicing, constructor-field propagation, full fixture effects, new frameworks and architecture research PAUSED.
- Runtime effects remain unknown where marked; no necessary source or gaps hidden to save tokens.
- Real Agent translation NOT_RUN. Input business test execution NOT_RUN. Push NOT_RUN.

## Stop condition
MVP support gates passed. End this development round. Do not reopen research backlog as MVP release gates.

## Recovery
DATA: D:/JTCC_experiment_artifacts/jtcc-mvp-20261215
Read acceptance.json, tests.log, regression.log, source-smoke-retry.log and markdown-query-check.json.
Final delivery has only tool source, usage, actual examples, assessment and development log.
README for GitHub: README.md. Source-only publication follows the frozen MVP acceptance; original NOT_RUN push status describes that acceptance checkpoint.
