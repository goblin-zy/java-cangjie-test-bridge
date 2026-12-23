# R06 Development State

## Active checkpoint: general Java source access (2026-12-23)

Baseline: 8a6b5d25f8992685cb389bd3753612deb00f09df.
Current branch: codex/jtcc-java-before-20261222. Original R05 workspace untouched.
P0-A: three original failure fixtures saved; old business/custom requests rejected;
old broken-source request reproduced UNKNOWN_SOURCE_FILE from an isolated baseline checkout.
P0-B: independent JDK17 parse-only source catalog, original byte/UTF16 mapping,
business queries, JUnit syntax discovery and java_before role/slot assembly implemented.
Verified: 22 new source tests; 157 original Java/Cangjie/protocol/evidence tests passed.
Full semantics are explicitly unavailable on SOURCE/LIGHT; no invented detail-v1 contracts.
Artifacts: D:/JTCC_experiment_artifacts/general-java-20261223.
In progress: P0-C budget/failure controls and metamorphic checks, followed by actual
project CLI runs and an unfamiliar real-project trial. Eight-project acceptance NOT_RUN yet.
Remote push, models, coverage optimization: NOT_RUN.
Recovery: read source_context/, source-tests-p0b.log, baseline-regression.log,
red.json and broken-baseline-result.json. Historical sections below are prior rounds.

Updated: 2026-12-15 (Asia/Shanghai)
Current stage: R06-MVP frozen
Release status: MVP_READY (bounded support only)
Material knowledge: PARTIAL_STATIC_EFFECTS / WITH_GAPS preserved
Branch: codex/jtcc-r06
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
README for GitHub: docs/mvp/README_GITHUB.md; preview only, no upload.


## Cangjie extension checkpoint — 2026-12-20

Current stage: bounded Cangjie context delivery; stop expansion.
Java MVP remains frozen at a21213d; no D0-D7 or C03 production changes.
PASS: real DiffTest manual API mapping, 20 files / 179 declarations, two layers,
9 default candidate members, 49 queryable members, independent original-source verification.
PASS: 23 SDK integration/negative tests; Java regression 73 tests (196.090s).
PARTIAL: syntax candidates only, no trusted Cangjie type/overload binding;
external orchestration injection is documented but not deployed.
Known gaps: 4 index declaration ranges, empty one-line bodies and literal endpoints;
file fallback retained, expression byte spans unavailable.
NOT_RUN: real model translation, project business runtime, fresh coverage collection.
BLOCKED: original jmustache remains excluded from Java MVP.
Artifacts: D:/JTCC_experiment_artifacts/cj-context-20261220
Next action: user review, then a separately scoped Agent consumption/translation experiment.
Actual commands and failures: actual samples/logs; assessment in docs/cangjie.
Last checkpoint: tool source commit recorded in delivery logs/checkpoint.json.

Tool source Git commit: 6039b31e20008fe45794349e6a3bb2862496b036

## 2026-12-21 quality fixes and bounded trial
Current stage: COMPLETE_BOUNDED_TRIAL; stop expansion and await review.
P0 checkpoint: 414a3ae (mapped-call/material/fallback/size guards).
Verified: 34 no-SDK replay tests, 23 SDK tests, 73 Java regression tests.
Real empty-list test: Java 1/1 and current Codex Cangjie translation 1/1.
Constant-count-assertion negative also passes runtime but fails MANUAL origin review.
Offline assembly and original skeleton checker pass; separate model API calls NOT_RUN.
PARTIAL: target non-null assertion is a type adaptation; type/overload bindings remain syntax-only.
NOT_IMPLEMENTED: automatic cross-language assertion-origin verification.
Final source commit and package verification: D:/JTCC_experiment_artifacts/cj-context-20261221/logs/checkpoint.json
Artifacts and resume evidence: same root, actual samples and logs. Do not expand projects or integrate coverage in this round.

## 2026-12-21 new feature round — historical P1 checkpoint
Baseline: 91234c2. New authorization: task-driven reusable API mappings and bounded assertion lineage.
P1 implemented: task selection, per-call assertion uses, source deduplication, scoped queries,
reviewed registry, external range identity and existing slot validator reuse.
P1 verified: 10 new task tests + 57 prior context tests = 67 passing runs (shared cases noted).
Actual two tasks selected 2/3 calls and 2 unique API declarations with one registry.
Fresh Java local-renaming analysis/extraction reused unchanged API rules (new snapshot/call IDs).
In progress: AST-based Cangjie origin evaluator, positive/negative translated variants and runtime checks.
NOT_RUN this round yet: complete variant runtime matrix and optional coverage comparison.
Artifacts: D:/JTCC_experiment_artifacts/cj-feature-20261221
Next: finish P2 without pausing; independent expected, SDK/no-SDK tests, real runtime matrix, package replay.

## 2026-12-21 new feature round — bounded feature freeze

Current stage: COMPLETE_BOUNDED_FEATURE_TRIAL; STOP expansion and await review.
Baseline: 91234c228e1db46d3093a0abe09f81d8cbda3808.
P1 commit: 33cdf07e0714fbb51daee371684c8ec036deabfd.
PASS: reusable reviewed API registry, Java fragment-driven multi-call selection, per-call uses,
source deduplication, two-layer lookup and complete role input assembly.
PASS: bounded SDK-AST assertion-origin checking; straight-line aliases, reviewed chains,
count/first, argument direction, expected values and constant dependency loss.
PASS: 85 context/feature tests = 62 no-SDK replay + 23 SDK integration; Java regressions 73.
PASS: fresh local-renamed Java index/extraction reused unchanged API rules.
PASS: 12 Cangjie compilations/runs (10 passes, 2 expected failures); Java original tests 2/2.
PASS: offline coverage comparison; same 23 business native-function hits / 109 line hits,
but constant count assertion independently detected as LOST_DEPENDENCY.
PARTIAL: syntax-only Cangjie binding; reviewed assertion pairing, non-null/type adaptations;
no exact runtime-class, complete effects, mutability, identity or general slicing proof.
UNKNOWN: unknown helpers, reassignment, control flow, unsupported namespace/import/overload cases.
NOT_RUN: two independent model service calls. Current Codex consumed both roles sequentially.
BLOCKED: jmustache remains outside the MVP gates.
Unchanged: original Java production analysis and C03; no formal coverage integration.
Docs: docs/cangjie/新增功能使用说明.md, 新增功能开发评估.md, 新增功能开发日志.md.
Artifacts: D:/JTCC_experiment_artifacts/cj-feature-20261221.
Last code checkpoint: 14c240efcb15a5aa6244508da522c48a1d016600.
PASS: independently extracted source + samples; all archived hashes verified, no-SDK 62 tests;
fresh index, selection, expected verification, complete input assembly, 12 fresh fills/audits,
12 Cangjie runtime variants and 2 original Java tests replayed successfully.
Replay evidence: release-14c240e/package-no-sdk.log and package-replay/replay-result.json under artifacts.
Next action: final document-only freeze/export with actual commit in RELEASE_MANIFEST and delivery log;
no further feature work. Final outer ZIP verification is recorded in the delivery log.
The source manifest records the actual release SHA; do not substitute an old package.

## 2026-12-21 optional dual-end coverage evidence — bounded freeze

Current stage: COVERAGE_A_B_IMPLEMENTED_VERIFIED; stop at optional evidence consumption.
Baseline: ef98715d2cbfab06dfc478b538f9378fba45822f, branch codex/jtcc-r06.
PASS: offline JaCoCo/cjcov/optional gcov readers, unified schema, trusted-run checks,
descriptor/range linking, single-test and member queries, final UTF-8 response limits.
PASS: missing/corrupt/stale/cross-task/cross-build/merged/zero/skipped/Class-ID negatives.
PASS: collector disabled before config/tool I/O; old/default assembly byte-identical;
static bundle file hashes unchanged. D0-D7 and static selection/origin logic untouched.
PASS: actual Java original single test with JaCoCo0.8.12; actual Cangjie1.2.0 normal,
constant, intermediate single tests; four fresh builds, no skipped cases.
PASS: three Cangjie binary hit sets equal (23 native symbols,109 lines); getDeltas
start-line candidate counts 2/1/1; only independent static origin audit rejects constant.
PASS: 26 new +85 existing context tests =111; Java regressions73. No-SDK subset88.
PASS: optional role overlays, before-translation Java only, current-Cj-source hash check,
missing/stale evidence degrades without blocking static assembly.
PARTIAL: native candidate not compiler binding; no assertion/call-site attribution,
Java catalogue limited to declarations in existing facts; bounded external build profiles.
NOT_RUN: C fixed-model benefit experiment, new model translation calls.
BLOCKED: jmustache unchanged. No coverage service or general build-system integration.
Docs: docs/coverage/使用说明.md, 开发评估报告.md, 开发日志.md.
Artifacts: D:/JTCC_experiment_artifacts/coverage-20261221; final-runs is the strict live set.
Next: source freeze, independent extracted-package archive/live replay, unified five-part
ZIP verification recorded in delivery log; then await review, no feature expansion.

## Native follow-up in progress (dc5464a review)

Artifacts: D:/JTCC_experiment_artifacts/native-context-20261221.
P0 implemented: ci>0 hit lines; dynamic object checks, empty-report rejection,
expected test identity from validated slot/Java contract, SYNTHETIC excluded,
archive log conflict checks and atomic role-input publication; cross-drive root fallback.
Verified: unmodified supplied review/probes.py has no CRASH; all optional failures
still publish complete static inputs. Java reimport has9 members, XML ci>0 differences0.
P0 no-SDK tests92 passed (original88 retained +4 focused regressions).
Native implementation: cj_native generate/list/read/verify, fresh SDK1.2 bridge,
file/range-scoped cases, value DAG, both assertion sides, count/index0..3 and
diff/getDeltas/getOriginal/getRevised/getLines syntax/type candidate chains.
Actual original four diff01 files discovered4 cases/19 assertions; 141 original/revised
object queries work. Fixing implicit default package display; still need final regeneration.
Supplied guide/native fixture7 cases/22 assertions NOT_AVAILABLE_YET; requested path.
Do not alter original tests to claim the missing7/22 reference scope passed.
Next: independent native regression fixtures + no-Java isolation, exact141 delivery,
then five-Java/twenty-assertion comparison; document partials with concrete causes.
Coverage remains DISABLED during all native work. Frozen dc5464a files untouched.

## Native follow-up checkpoint — implemented, reference scope PARTIAL

PASS: supplied probes.py unchanged, no CRASH; reimported all4 evidence bundles,
Java9 members match raw XML ci>0 exactly. Original frozen inputs not modified.
PASS: native generate/list/read/verify; original4/19, both141 object chains;
minimal no-Java/no-coverage module isolation; only fresh SDK/bridge processes.
PASS: explicitly DERIVED regression scope4 files/7 cases/22 assertions, SDK9 tests;
same classes, identical bodies, both assertion sides, indices0..3 and rehashed deletion.
PASS: combined124 tests; Java original73 regression passed (see java-regression.log).
PASS: five native translated tests/20 assertions generated; Cangjie no-coverage runtime5/5.
PARTIAL: external reviewed comparison20/20 structural origins (5 direct,15 adapted);
null/type/exact-class and object-equals adaptations do not establish full equivalence.
BLOCKED_REFERENCE_INPUT: user-mentioned independent guide/native7/22 not supplied;
available original four diff01 files are4/19. Derived fixture is not a substitute.
PARTIAL: full old AST replay trust proof and general compiler binding not implemented;
new native CLI rejects cache inputs by having no cache-import interface.
NOT_RUN: coverage sorting, model benefit experiments, new model calls.
Next: freeze source, independently unpack/replay native4/19 and dual5/20, publish five
parts with actual Git SHA and verification log; wait for missing reference sample.

## Night integration 2026-12-22 — A/B/C checkpoint

Authorized A-E plus bounded spare queue. Baseline2d41889; artifacts D:/JTCC_experiment_artifacts/night-20261222.
A PASS: provided candidate patch checked in external baseline;17 negatives rejected,
original reference freshly generated7/22 and external accept.py passed. Missing input resolved.
B discovery PASS:24 files/35 cases/101 assertion source expressions matched independent inventory.
Fields and explicit support-index implemented;231/232 and341/342 track class initializers,
SubEqualizer01/02 and three-parameter DiffUtils candidates via direct AST superTypes.
PARTIAL: checked casts, unknown mutations/control/effect boundaries remain explicit.
C: all14 source variants freshly extracted,compiled,executed. Original review rejected;
experimental rebinding explicitly labelled, not promoted to manual approval.
01 constant mismatch,02 alias no false positives; missing/extra assertions preserved.
D in progress: focused primary with necessary fields/sorting/support; brief queries;
atomic review_task native/before/after, relative request paths,JSON stdout.
E pending: final-source regressions, expanded semantic matrix, independent package replay.
Initial130-test run had one test-harness wrong root path; fixed targeted17 regression passes;
remaining129 passed. Do not report the initial run as fully green.
No remote push,paid model,coverage collection or global configuration changes.

## Night D/E freeze candidate

A original7/22 SDK PASS; original17 negative regressions PASS.
B24/35/101 independent source inventory PASS; fields/support/AST superTypes added.
Native input and support scopes isolated; empty/missing/conflicting paths rejected.
C14 real source variants extracted+compiled+executed; old mappings rejected, experimental
rebinding with source-test snapshot and API/operation digests;01 loss,02 no false positives;
11 missing,12 extra;05/06/14 UNKNOWN (not retained), remain semantic limitations.
D unified atomic review_task native/before/after tested incl Chinese-space requests;
fresh-Java before input succeeded after independently locating new task ID (old ID rejected).
Brief queries measured on141/232; no token or model-benefit claims.
Spare holdout frozen before generation: Chunk getLines and Patch getDeltas,2 cases/3 assertions,
Array/ArrayList overloads traced without gaps. No assertion-expected feedback into selection.
Fresh Java analysis generated from unchanged source, original test runtime5/5.
Remaining E: final130+1-test collection,73 Java regressions, current-source packets,
four final reading samples and clean package replay; explicit PARTIAL semantics.

## Night acceptance before final export

Release-source tests131 PASS (131/0 skip in release-tests.log); Java original73 PASS.
Fresh Java and Cangjie baseline5/20 comparison:5 direct,15 adapted; both source-side
runtime paths executed (Java5/5, Cangjie variants separately with exact logs).
Source variants14 final matrix and per-assertion original snippets refreshed under
modern protocol; no unaffected-case false positives in known fixtures; UNKNOWN remains.
Actual constant diagnosis MISMATCH/LOST_BUSINESS_DEPENDENCY vs alias preserved.
New focused layout retains package/imports,fields,constructors,visible comparator;
V1/V2 read compatibility maintained, V3 is current. Explicit catalog query provides
all original project declarations and full-file fallback for unresolved scopes.
Remaining final export: regenerate current-code V3 packets, read four samples,
unpack portable source and replay new SDK/reference/inventory/variant comparisons.
Final status remains PARTIAL for general semantics, no model benefit claims.

Night final gate: added independent same-file/different-class identity SDK regression,
and concrete generic mismatch on a single visible method. Native profile3 now applies
type compatibility even for a single candidate; legacy profile2 remains readable.
Prior131 suite passed; the two added focused SDK tests pass separately. Final combined
collection expected133, actual result must be read from final-suite.log before delivery.
Current package work must use post-profile3 generated packets, not old cached snapshots.

## Night final source checkpoint

Current stage: E / final independent export replay.
Completed: A reference7/22 and17 negatives; B24/35/101 inventory; C14 real source variant compile/runtime; D native/before/after integration; focused V3 packets.
Verified: final-render-tests.log133 PASS,0 skipped; java-tests.log73 PASS. Modern material hash positive and resealed negative PASS. Optional archive4 PARTIAL, damaged evidence UNAVAILABLE, static comparison unchanged.
PARTIAL:10 assertions contain unknown nodes across9 tests; variants05/06/14 UNKNOWN, not counted as proven mismatch. Full semantic equivalence not claimed.
NOT_RUN: new coverage collection, model/translation-benefit experiment, coverage sorting.
Next: package current commit with final-packets (never delivery-packets), independently extract and rebuild7/22 and35/101, run17 negatives and constant/alias comparisons; record actual outcome in final delivery logs and stop feature work.
Artifacts: D:/JTCC_experiment_artifacts/night-20261222. Last code checkpoint before this commit: b995221. Actual final commit is release manifest commit, not a placeholder self-hash.

## Night clean-source replay completed — frozen stage delivery

Current stage: FROZEN / PARTIAL_SEMANTICS.
Independent code replay checkpoint:1c2f7e9 (source unzipped to release-1c2f7e9/unpacked-source).
PASS: fresh SDK reference7/22 plus --cjc rebuild; expanded24/35/101; external accept.py both exit0; original17 negatives UNEXPECTED0; new constant MISMATCH and alias NO_FALSE_POSITIVE; unified after DIFFERENCES;141/232 brief reads. replay.py exit0.
PASS: final-freeze-tests.log133/0skip in37.036s; original Java73 regression.
No production code changes after that replay: final commit updates delivery documentation only. Source RELEASE_MANIFEST.json contains the actual final Git commit. Final outer-package/source/sample hash verification is recorded in delivery logs; portable before inputs are freshly assembled in the exported sample directory.
PARTIAL:9 expanded tests with gaps,10 assertions with unknown value nodes;05/06/14 variant UNKNOWN. Historical dynamic imports4 PARTIAL; new collection NOT_RUN. Model benefit NOT_RUN.
No further feature work scheduled. Next actions: independently review five-part delivery; choose next semantic gaps based on real consumption, do not restart D0-D7 or broaden projects.

## Architecture MVP checkpoint — current development

Baseline51dd80e, branchcodex/jtcc-java-before-20261222. Prioritize module wiring, defer general semantics.
Implemented: bad captured SHA shape -> UNAVAILABLE; actual review label; shared materials navigation; prepare_java reuses existing source tools; lookup dispatches existing queries; after task view validates full review; optional explicit assembly/translated source handoff.
Verified:139 related tests PASS after legacy output compatibility correction. Original exact17-negative control retained.35 archived CLI requests PASS. Fresh DiffTest source preparation5/20; shared5-slot skeleton and reused translations; native extraction and comparison; compile/runtime5/5 with coverage off. Final source flow logs in D:/JTCC_experiment_artifacts/architecture-20261222.
Known initial failures: first demo wrote CRCRLF body fixtures via Windows text newline conversion (fixed fixture byte writing); first regression added a legacy output field breaking archived exact control (fixed legacy-compatible response, rerun139PASS). Neither original frozen input nor oracle changed.
PARTIAL: source/type/effect semantics unchanged; sparse review remains unsupported, selected task view requires complete reviewed plan. Model generation/benefit NOT_RUN, prior translations explicitly reused. General propagation,fixture/inherited effects,module/encoding generality,cache/new coverage collection deferred.
Next: final targeted handoff/query verification, independent extraction and versioned five-part delivery; stop feature expansion.

Architecture final gate: fresh flow-final source preparation5/20 and shared5-slot fill PASS; native extraction and actual compile/runtime5/5 PASS, coverageDISABLED. Five after requests verify source/slot/final-file identity.139 regression PASS plus6 final architecture tests PASS (3 overlap, do not add as145 unique).35 archived production requests PASS. No r06 algorithm changes; prior73 regression explicitly reused. Packaging-only work remains; final Git commit and independent archive verification recorded in RELEASE_MANIFEST and delivery logs. General semantics/sparse review remainPARTIAL/DEFERRED.


## Reliability/shared detail checkpoint (234d251 follow-up)
Baseline234d251; branchcodex/jtcc-java-before-20261222; raw release and review kit read-only.
ArtifactsD:/JTCC_experiment_artifacts/reliable-detail-20261223. PythonConda3.13.13,jsonschema; JDK17 C:/Program Files/Java/jdk-17; SDK1.2 E:/cangjie.
StageA: original13 boundary failures reproduced; all16 check_fixes controls nowPASS; five original after handoffs remainVERIFIED. Original45 reviewPASS via external in-memory Windows path-key adapter (raw hashes verified; kit unchanged). Candidate45 review running against independently copied code.
Implemented exact dynamic flag/types validation, source re-extraction checks, slot source range types, protected raw target+slot records, legacy independent reconstruction, paired after inputs, strict scoped queries and CWD-independent launcher.
StageB: jtcc-detail-v1 same schema/validator/reader, independent export5JAVA/20 and5CANGJIE/20. Four golden testsPASS incl byte spans,exact class vs subtype,explicit equals direction,resealed missing field/cross-task/source/duplicate negatives,shuffled routing,isolated consumer without native modules,static export determinism. Original native formats retained. No comparison/review inputs required.
Next: candidate45+16 validation, finish bounds tests; only then StageC bounded fresh source/SDK and second-project trial. No model,remote push,CJ coverage or general slicing.


## Reliable detail final candidate
StageA PASS: external16 all green; original35+10 via read-only Windows adapter PASS; original5 legacy and5 new protected handoffsVERIFIED. Exact flag types and fourteen malformed flag-shape trialsPASS; valid127/107/7 unchanged; clean-CWD real-member,wrong/conflicting/bounded queriesPASS.
StageB PASS: same schema/reader/ref validator independent5/20 each; golden4testsPASS incl reordered tasks,isolated reader,resealed field/cross-task/source/duplicate negatives,static determinism. Ordered argument multiplicity retained.
StageC PASS_BOUNDED: freshJava5/20 via compatiblePython3.12+JDK17; freshSDK extraction; helper/fixture original-source preparation and overload negativePASS; Levenshtein9/56 frozen static exportPASS. One class skeleton1625bytes reused across5tasks. No live coverage/new model: archived replay only. Python3.13/rpds ABI initial failure retained with readable failure artifact.
Final146 regression PASS58.892s,0skip. Initial error-code ordering test failure retained; moved actual translated-source identity check earlier, no relaxed checks. Native compile/runtime currently verified separately; inspect runtime-result.json before final report.
Next: final commit, five-part package; independently unpack both source/details,run original45 and16 checks again; preserve kit/oracle and original234d251 read-only. No further scope expansion.


## FROZEN — reliability and common-detail delivery
StageA PASS, StageB PASS, StageC PASS_BOUNDED. Production checkpoint09a6313 independently unpacked:470 source files,818 sample files hash-complete; externalreference/static/accept35 and10 extra requestsPASS; check_fixes16/16PASS against unchanged234d251 sample; isolated common-detail golden4/4PASS again. Native actual compile/runtime5/5PASS. Regression146/146PASS,0skip.
This final commit changes recovery documentation only. Final export must bind its actual Git SHA and prove production files byte-identical to independently tested09a6313; outer CRC/source/sample/query verification recorded in FINAL_DELIVERY_VERIFICATION.json.
No further development scheduled. PARTIAL general semantics; Levenshtein is bounded frozen-static9/56, not a newly rebuilt full project. CoverageARCHIVE_REPLAY_ONLY; model/new live collectionNOT_RUN. No remote push or paid model.
Resume only for a new user task; do not restartD0-D7 or expand projects.


## Parameter fidelity revision
Baseline34102e9, sourcepatch check/applyPASS, no --source substitution. Candidate15 protocol testsPASS; related157 testsPASS,0skip. FreshDiffTest5/20,helper1/1,CJ5/20 independently rebuilt/reexported; duplicate selector/source negatives retained. Reader observation gained precise expression availability status. Timing fields only machine result, never static detail.
P1PARTIAL: independent consumer and compiled layouts4tests/3supported assertions; actual chain explicitly unsupported. Levenshtein full-source buildBLOCKED after host runtime interruption/negative-timeout log (40110.58 wall seconds, not claimed active CPU); frozen9/56 remains read-only reference.
P2PASS_MEASUREMENT_ONLY:80 runs,cold+3 repeats in4conditions,127/107/7 valid; actual display changes; static detail byte-identical. No new cache. Failed first cost run retained; successful cost2 results authoritative.
ArtifactsD:/JTCC_experiment_artifacts/revision-34102e9. Next final regression/independent45+16 and five-part source release; no model,remote push,CJ coverage,translation/equivalence algorithm.


## FROZEN parameter-fidelity release
P0PASS: protocol15/15, related157/157(0skip,69.982s), independently unpacked old45 and16 boundariesPASS; immutable native sources rebuilt5JAVA/20,1helper/1,5CJ/20; fixed-snapshot proof15+1 position repairs and zero unrelated semantic changes. Standalone packaged consumerPASS. Static-detail equality is tied to actual valid/off assembly routes, valid evidence and changed primary.
P1PARTIAL: compiled layouts4tasks,3supported assertions; fluent terminal explicitly unsupported. Levenshtein full-sourceBLOCKED with negative-timeout/host-interruption evidence, no false frozen-replay promotion.
P2MEASUREMENT_COMPLETE:80 runs,phase medians/raw cold and3 repeats,4conditions; mapping dominates (about3.30s),verify about0.079s; no new caching. Archive replay only, model/CJ coverage NOT_RUN.
Code checkpoint7ffc62e independently tested; this final documentation-only commit must retain identical production bytes. Final SHA in RELEASE_MANIFEST; independent final archive proof in D:/JTCC_experiment_artifacts/revision-34102e9/FINAL_DELIVERY_VERIFICATION.json. Stop expanding scope; next task may revisit Levenshtein environment/timing independently.

## 2026-12-23 general Java phase delivery
P0-B PASS; P0-C PARTIAL (Windows enhancement cleanup/fault matrix). New source tests 25 PASS; original regression baseline157 PASS; combined181 FAIL at teardown WinError32. Five existing projects79 selected tests readable; three NOT_PRESENT. Unfamiliar Commons CLI14/14 and relocated-root trial14. Fresh FULL Diff5/20. Source-first slot assembly5/5 after CRLF fix. See docs/general_java_assessment.md and D:/JTCC_experiment_artifacts/general-java-20261223. No push/models/coverage. Stop scope expansion; recovery checkpoint is the commit containing this entry.

## 2026-12-23 Windows lifecycle repair — latest active state
Baseline974d204; current branch codex/jtcc-java-before-20261222.
PASS: gated Windows Job Object, descendant drain verification, separate enhancement workspace,
confirmed FULL publication, bounded sharing-violation retry and explicit retained work.
PASS: 30 targeted tests;187 combined regressions;50 repeated process tests (overlap noted).
PASS: actual fresh LIGHT/source/assembly/query on3 projects,56 selected tests;
3 actual2-second enhancement timeouts each leave0 active processes and REMOVED workspace.
PASS: fresh DiffTest AUTO->FULL,5tests/20assertions,normal tree exit and REMOVED work.
NOT_PRESENT:04-chardet,06-caverphone,08-base32 unchanged.
NOT_RUN: model effects,POSIX acceptance,remote fetch/push/merge. No scope expansion.
Artifacts:D:/JTCC_experiment_artifacts/windows-cleanup-20261223.
Recovery:docs/windows_cleanup_assessment.md,enhancement-results.json,combined-regression.log,
stress-result.json,final delivery-result.json. Source commit is the commit containing this entry.

## Latest: final static-tool boundary convergence — 2026-12-23
Baseline d2c441c. Unified jtcc query PASS across seven direct/run material forms;
old static readers/CLIs and response schemas retained. New publicPythonArgv navigation.
527 historical files moved out; collector replaced with disabled compatibility stub.
Full original d2c441c archive outside repo, hash in docs/legacy_migration.md.
196 combined tests PASS;3 real Java projects56 selected tests PASS;fresh FULL Diff5/20.
Failures retained: first query fixture setup; first regression missing load import, fixed.
NOT_PRESENT3 unchanged; no new semantics, model/runtime dispatch,coverage collection or push.
Artifacts D:/JTCC_experiment_artifacts/final-convergence-20261223.
Recovery docs/convergence_assessment.md, regression-final.log, legacy-archive.json,
query-samples-latest.json, enhancement-results.json and final delivery-result.json.
Source checkpoint is the commit containing this entry. Independent package check follows.

## Week15 Git delivery
User authorized publication to 蒋逸舟week15 after final convergence fb3effa.
Documentation-only update: separate Java/Cangjie usage guides; reader navigation;
humanizer review of8files/32sections, no uncovered sections; original executable blocks preserved.
PASS: both guide workflows actually run, Java preparation/query/slot assembly/business mode;
Cangjie business/native/source/detail queries;24relative links and5JSON examples checked.
Production Python/Java/Cangjie bytes unchanged; prior196regression remains applicable.
Only README, source/dependencies/tests and current docs are tracked; no output ZIP/logs/old controller.
Publication checkpoint is the commit containing this entry. Remote hash verification and push result:
D:/JTCC_experiment_artifacts/week15-git-release/git-release.json.
