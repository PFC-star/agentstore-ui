# Findings & Decisions

## Requirements
- Propose how Agent testing should be designed and implemented.
- Reference Apple, Huawei, and other credible platform approaches.
- Fit Agent Store's Web + Desktop semantics, permission governance, Workspace, Session/Thread/Mode, and TDC.
- Provide actionable product, interaction, data model, architecture, and phased-delivery guidance.

## Baseline Findings
- Prior DevKit rethink work already identified trajectory-aware tests, trace-to-test conversion, TDC quality contracts, evaluation datasets, evaluator registry, and production feedback reproduction packs as promising directions.
- Current interaction document has a `/test` surface, but this research must verify its exact schema and current implementation before proposing changes.
- PRD2 requires repeatable validate/test/submission quality baselines, test compute isolation, run trace/cost/tool/risk/artifact records, and sanitized developer feedback. It also explicitly says LLM-result Agents should not be forced to produce fixed, stable, automatically judged cases for every quality issue.
- PRD2 assigns local engineering/debug/reproduction to DevKit and feedback inbox/operations/status management to Developer Center SaaS.
- Current `/test` is primarily deterministic and file-oriented. The prototype creates/runs `test/*.test.yaml` cases and validates artifact/error conditions, but it has no first-class dataset, evaluator registry, comparison baseline, annotation, or production backflow lifecycle.
- `10_DevKit评测回流与阶段化Profile补充设计.md` already proposes ModelSample, EvalSuite, evaluator types, trajectory expectations, trace-derived cases, and submission thresholds. The new design should consolidate and phase this work rather than invent parallel terms.
- Current demo tests cover happy path, required citations, stable CSV columns, and expected failures for empty inputs. This is a useful deterministic foundation but does not measure semantic quality or tool/permission trajectory comprehensively.

## Reference Findings
- Apple Evaluations treats an evaluation as an executable "living specification" that binds a subject, samples, evaluators, aggregation, and results. Its official framework distinguishes deterministic/code checks, model-judge scoring, and tool trajectory evaluation; it also supports per-sample details and aggregate summaries.
- Apple's official guidance favors deterministic evaluators for schema, exact match, format, and budgets; model judges for open-ended qualities such as clarity and helpfulness; and trajectory expectations for tool selection, arguments, and ordering. Datasets should mix golden, edge, adversarial, and known-failure samples, with holdouts used to limit prompt overfitting.
- Huawei AgentArts separates offline evaluation for development/regression from online evaluation over production Trace data. Offline tasks bind a dataset, evaluation subject, and evaluators; online tasks bind a live object and evaluators, then sample API-generated traces automatically.
- Huawei supports Trace-level human annotations, filtering annotated traces into evaluation datasets, task-result comparison with a switchable baseline, result-level annotations, and evaluation-result backflow into new or existing versioned datasets.
- Huawei explicitly warns that basic Input/Output dataset backflow is insufficient for RAG and tool-calling evaluation. RAG evaluation needs retrieved context, while tool evaluation needs tool Span data such as tool selection and arguments; it recommends online, runtime-aware evaluation for these cases.
- Huawei's dataset lifecycle includes manual single-turn/multi-turn creation, AI-synthesized samples, Trace backflow, evaluation-result backflow, draft/published versions, and field mapping. This is a useful lifecycle reference, but Agent Store must add consent, sanitization, tenant isolation, and permission review before production data becomes developer-visible.
- Huawei's evaluator catalog covers semantic quality, task completion, trajectory quality, tool argument correctness, safety/style properties, and deterministic JSON/text/math comparisons. This validates a registry approach, but the initial Agent Store release should expose a smaller curated set rather than a large flat catalog.

## Product Decisions
| Decision | Rationale |
|----------|-----------|
| Separate `/test` from `/eval` conceptually | Fast deterministic release gates and probabilistic/statistical quality evaluation have different latency, cost, reproducibility, and trust properties. |
| Use Trace as the common evidence model | Final output alone cannot verify tool selection, retrieval context, permissions, TDC decisions, cost, or termination behavior. |
| Require human confirmation before production feedback becomes a regression case | This preserves PRD2's position that not every LLM quality issue can or should become a stable automatically judged sample. |
| Keep DevKit local-first and Developer Center operational | Local authoring/replay belongs in DevKit; online sampling, feedback triage, annotation, trend monitoring, and holdout governance belong in SaaS. |

## Proposed Quality Layers
1. Validate: static schemas, references, generated-state freshness, declared permissions, package consistency.
2. Test: fast deterministic cases for inputs, expected errors, artifact contracts, tool trajectory, permission decisions, TDC redlines, and budgets.
3. Eval: versioned datasets and suites, repeated runs, evaluator aggregation, baseline comparison, semantic judging, and confidence/human review.
4. Observe and Feedback: online Trace sampling, annotation, sanitization, FeedbackPack creation, replay, and confirmed known-failure regression.

## Core Product Model
- `TestCase`: one fast deterministic scenario owned by the Agent project.
- `EvalDataset` / `EvalSample`: versioned evaluation population with source, category, privacy, and holdout metadata.
- `EvalSuite`: executable quality specification binding subject, dataset, evaluators, aggregation, and thresholds.
- `EvalRun`: immutable execution manifest containing Agent/prompt/policy/TDC/capability-tier/dataset/evaluator versions and environment fingerprint.
- `Evaluator`: deterministic code/artifact, tool trajectory, permission/policy, TDC, retrieval/citation, budget/performance, model judge, or human review.
- `EvalResult`: aggregate summary plus per-sample evidence, rationales, trace references, failure taxonomy, and gate decision.
- `Baseline`: an explicit pointer to a comparable EvalRun, not a copied score.
- `TraceSlice` / `FeedbackPack`: a minimal, permission-checked, sanitized reproduction package derived from production evidence.

## Gate Model
- Hard fail: TDC redline, privacy leak, undeclared external send, forbidden tool/file/network action, or policy bypass.
- Release blocker: invalid package/schema, missing required artifact, expected error mismatch, known-failure regression, or core golden-case failure.
- Review required: calibrated model-judge score below threshold, low judge confidence, disagreement across repetitions, or evaluator drift.
- Trend only by default: broad open-ended quality, style preference, cost/latency movement, and other probabilistic metrics until calibrated.

## DevKit and SaaS Responsibilities
- DevKit: create/edit cases, capture a case from a run, isolated local execution, trace replay, failed-only rerun, deterministic evaluation, local reports, and submission summary.
- Developer Center SaaS: versioned dataset governance, holdouts, online Trace sampling, run comparison, annotation queues, feedback inbox, sanitization/authorization, evaluator calibration, trend views, and release governance.
- Shared contract: normalized Trace/Span, EvalRun manifest, evaluator result schema, capability-tier vocabulary, TDC/policy snapshots, and evidence references.

## Implementation Options Requiring User Choice
| Option | Scope | Strength | Cost/Risk |
|---|---|---|---|
| A. Expand `/test` only | Put deterministic and semantic checks behind one command | Fastest initial implementation | Concepts, latency, cost, and trust semantics become mixed; likely migration debt |
| B. Separate `/test` and `/eval` | Keep Test fast/deterministic; add versioned Eval objects progressively | Clear lifecycle, compatible with Apple/Huawei patterns and PRD2 | Requires two commands and an explicit migration path |
| C. Build cloud Eval first | Start with SaaS datasets, dashboards, online sampling | Strong operations visibility | Too large for current local-first DevKit phase and weakens offline iteration |

Evidence favors Option B, implemented incrementally: first make `/test` real, then enable `/eval` objects and SaaS operations. No implementation choice has been executed; user confirmation is still required.

## Schema Conflict Requiring Resolution
- The current interaction specification says `test/*.test.yaml` contains only prompt/variables and no assertions.
- The P1 DevKit outline defines `input + expect`, and current failure examples imply per-case expected error behavior.
- A contract-only input file cannot express a case-specific expected error, forbidden trajectory, or permission-decision expectation reliably.
- Proposed resolution for Option B: allow a small typed `expect` block for case-specific outcome/error/trace/policy/TDC/budget expectations, while keeping reusable artifact and governance contracts in `agent.yaml`, policy, TDC, and generated contracts. Do not allow arbitrary script assertions in P0.

## Phased Delivery
- P0: replace simulated `/test` passes with sandboxed execution; typed expectations; artifact/error/trajectory/policy/TDC/budget evaluators; normalized Trace; `new --from-run`; persisted test result; submission summary.
- P1: add datasets, suites, evaluator registry, immutable EvalRun manifests, repetitions, baseline comparison, model judge with rationale/confidence/human calibration, and sanitized FeedbackPack replay.
- P2: online sampling, holdout governance, scheduled/continuous evaluation, evaluator drift detection, trend/alerting, and release-quality dashboards.

## Success Metrics
- Reproduction rate for feedback packs and known failures.
- Critical regression escape rate after release.
- Median time from failed run/feedback to a runnable regression case.
- Deterministic test flake rate and model-judge/human agreement.
- First-pass submission approval rate and suite cost/latency.

## Risks and Assumptions
- External product capabilities may have changed; official sources should be preferred.
- Model-judge scores are probabilistic and cannot replace deterministic safety/governance assertions.
- Production trace backflow must be sanitized and consent-aware.
- Current interaction and outline documents conflict on whether test cases may contain expected outcomes; this must be resolved before schema implementation.
- A large evaluator catalog would overwhelm the DevKit MVP; start with a curated registry and progressive disclosure.

## Resources
- `项目管理/agent-store-overall-pdr(2).md`
- `项目管理/devkit产品设计文档总纲V2.md`
- `项目管理/devkit产品交互设计.md`
- `项目管理/10_DevKit评测回流与阶段化Profile补充设计.md`
- `参考资料/华为云2026智能体平台AgentArts智能体运营运维报告245页.pdf`

## Visual/PDF Findings
- Huawei PDF pages 74-82 show Trace annotation and Trace-to-dataset backflow. The UI flow is: define typed labels -> filter traces -> inspect trace tree/input/output -> annotate -> select traces -> map fields into a versioned dataset.
- Huawei PDF pages 86-89 define online versus offline evaluation. Online uses live API traces; offline either runs the Agent on a dataset or re-scores existing dataset outputs without rerunning the Agent.
- Huawei PDF pages 228-239 show baseline comparison, result annotation, and result-to-dataset backflow. Strong and weak results can both be retained, but quality labels and dataset version status must remain explicit.
- The rendered Huawei comparison flow requires compared offline tasks to use the same dataset version, supports up to five tasks, and lets the operator switch the baseline. Agent Store should preserve the same controlled-comparison rule and additionally lock Agent, prompt, capability-tier, and evaluator versions in each run manifest.
- Huawei exposes separate log, Trace, and metric reporting toggles when publishing an Agent version. This reinforces that observability capture is an explicit release-time contract, not an invisible evaluator implementation detail.
