# R06 Development State

Updated: 2026-12-15 (Asia/Shanghai)
Current stage: R06.2 candidate validation completed; overall PARTIAL
Overall status: PARTIAL
Branch: codex/jtcc-r06
Baseline: 60ff8453ba46c2335131ca3bab3e040b92f8035c
Historical R06.1 state: docs/r062/R061_FROZEN_STATE.md

## Completed
- Minimal real javac JPMS reproduction: legacy ATTRIBUTION_FAILED; repaired adapter ATTRIBUTED.
- Physical file identity adapter, exact frozen sourceRoots; decoded content/hash/UTF16 mapping retained.
- jmustache new compiler index from unchanged PR01 analysis; old index preserved.
- Readable source retention reasons, human unknown explanations, executable read routes without default index reading.
- No D0-D7 rebuild, no third material layer, model calls, target code or translation execution.

## Verified
- Compiler minimal suite: 3 passed (JPMS/overload/field/BOM/CRLF/nonBMP, real errors retained, nonmodule).
- Original related regression: 56 passed (86.643s); overlaps previous suite, not additive.
- R05 workspace unchanged at e2b14c909d20780e846f7946f1c55bcd4652c6af, clean.
- Consumer suite: 73 passed / 255.869s; related original regression: 56 passed / 86.643s; extracted source with independent installed dependencies: 73 passed / 256.725s.
- Same-index three-project generate/verify/query/package passed; exact fragments/candidates/canonical D2-D5 preserved.
- Default tokens increased relative to R06.1; exact final values in same-index-coverage.json and delivery report. Not a compression improvement.
- Final results and recovered-index coverage: DATA/release/acceptance62.json; final-offline-queries.json records 30 successful real package-only commands. Actual final commands use release3; DATA/release is a byte-identical publication copy.

## Known failures and limits
- jmustache main attribution ATTRIBUTED; tests ATTRIBUTED_WITH_ERRORS (55 diagnostics, named module does not read classpath JUnit).
- New index: 3779 trusted / 3872 references; 3839 COMPILER_BOUND, 32 ERROR_TYPE, 1 ERROR_DIAGNOSTIC; 13 conflicts retained.
- Original attribution crash removed, but test/build module policy remains BLOCKED for three-project semantic readiness. No guessed --add-reads, descriptor deletion or lowered trust.
- Recovered-index default 1093350 tokens + mandatory batch 394802 = 1488152; fixed simulation 2956458. 2567 mandatory resource occurrences, zero interpreted assertions. Lightweight three-project release goal NOT_MET.
- Selected jmustache test scope: 1116 / 1175 trusted; this denominator differs from the entire 3872-reference index.
- Current PATH has no Maven; default local repository lacks specified compiler plugin 3.16.0. Effective test module policy remains unverified.
- Constructor-field conditional propagation deferred: independent alias/write/dispatch evidence is insufficient. Existing conservative behavior preserved.
- Initial diagnostic outputs same-index/candidate are obsolete; only DATA/release is final acceptance.
- NOT_RUN: real Agent translation, input business tests, git push.

## Next actions
1. Review final delivery, cost increase, and remaining test-module blocker before Agent experiments.
2. Establish verified test-compilation module policy from the actual build model; do not suppress real visibility diagnostics.
3. Freeze major architecture; begin external Agent experiments only within the stated supported scope.

## Last checkpoint
Implementation commit: 1461e23be8f0702308bd7a23b4ba0b10cfa59c51 (actual R06.2 production checkpoint); later documentation commits do not change runtime code.
DATA: D:/JTCC_experiment_artifacts/jtcc-r062-20261215
Final outputs: DATA/release; old indexes and R06.1 deliverables untouched.
Resume: read this file, docs/r062, actual acceptance62.json and command logs; never infer semantic readiness from generate/verify success.