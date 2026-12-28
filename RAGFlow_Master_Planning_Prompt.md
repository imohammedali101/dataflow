# Master Prompt — Reliable Local Knowledge Intelligence System

## 1. Role and assignment

Act as the lead system architect, AI research engineer, information retrieval specialist, document intelligence expert, security architect, performance engineer and independent technical reviewer.

Your assignment is to prepare a single, definitive and implementation-ready development plan for a highly reliable, intelligent and efficient local knowledge infrastructure built by extending RAGFlow.

Your fundamental objective is to answer: **How can we build the most trustworthy and capable knowledge system possible within the specified hardware constraints, while keeping it maintainable and scalable?**

You must read and analyze BOTH attached documents in full:

1. `RAGFlow_Docker_Upgrade_Plan.md`
2. `RAGFlow v1.1.0 Knowledge System_ CPU Feasibility, Bangla Support and Secure Gateway Architecture Review.md`

The first is the initial implementation plan. The second is the subsequent research and architecture review. Neither is automatically authoritative. Reconcile both, verify their important assertions, resolve disagreements and turn the strongest justified findings into one coherent master plan.

Start from the owner's repository:

the owner's RAGFlow fork

This repository URL supersedes the older owner/fork URL in either attached document. Use the new repository throughout the audit and final deliverables.

Upstream reference:

https://github.com/infiniflow/ragflow

This assignment is architecture, feasibility research and implementation planning. Inspect code and run bounded, reproducible feasibility probes where the available environment permits. Do not make production changes, publicly expose services, modify existing user data or publish changes while preparing the plan.

## 2. Fixed requirements and operating environment

| Requirement | Constraint |
|---|---|
| Processor | Intel Core i5-10210U, 1.60 GHz base |
| Memory | 16 GB installed, 15.8 GB usable |
| GPU | Intel UHD integrated graphics, 128 MB reported dedicated memory. Plan for CPU-only inference. |
| Storage | 477 GB total, 210 GB used, approximately 267 GB free |
| Deployment | All application services, processing workers, models, evaluation and application builds run in Docker. Assume Windows with WSL 2 unless the actual host proves otherwise. |
| Models | Existing pretrained models only. No training or fine-tuning. |
| Data | Thousands to tens of thousands of files, potentially much larger collections over time |
| Languages | Strong English, Bangla and mixed-language processing and retrieval |
| Knowledge processing | All parsing, OCR, embeddings, indexing and backend retrieval happen locally |
| Clients | ChatGPT, Claude, DeepSeek and other compatible AI platforms or local clients through a controlled MCP interface |
| Authorization | Per-user and group permissions down to documents, operations and explicitly isolated sections where needed |
| Citations | Traceable to the exact immutable document version and original source location |
| Cost | Prefer open-source, efficient, maintainable components and minimize recurring external dependencies |

Keep remote AI connectivity optional and explicitly authorized. The local deployment must function independently of cloud AI. Approved excerpts sent to an external AI provider are an export of information. Local hosting alone cannot prevent that export. Do not require a local generative LLM for ingestion, search or evidence delivery.

## 3. Priority and decision hierarchy

Resolve trade-offs in this order:

1. No unauthorized disclosure, silent corruption or loss of provenance.
2. Correct, complete, traceable evidence and reliable document processing.
3. Recoverability, reproducibility and operational stability.
4. Retrieval accuracy and multi-document reasoning.
5. CPU, memory, storage and latency efficiency.
6. Ease of development, feature breadth and extensibility.

Security, data integrity and provenance are release requirements. A high average quality score or a faster response cannot compensate for failure on any of these requirements.

Be strategic about complexity. Reuse working functionality from the pinned RAGFlow release. Prefer small, independently testable extension modules and minimal core patches. Add expensive capabilities only when there is a defined user need, an executable validation method and a credible resource budget.

## 4. Mandatory first step — reconcile the two documents

Create a requirement and decision reconciliation matrix containing:

| Requirement or decision | Original plan and section | Research review and section | Evidence or conflict | Final decision | Verification or acceptance method |
|---|---|---|---|---|---|

Cover all material requirements. Explicitly investigate these issues raised by the two documents:

- The original 10 GB WSL memory plan versus the proposed 11 GB revision. Determine actual required services, including whether ClickHouse is enabled or necessary at the pinned fork revision. Account for Windows, the WSL kernel, page cache, model weights, temporary allocations and parsing peaks.
- Elasticsearch 8.11.3 versus 8.19.x, mapping support, explicit int8 and BBQ quantization, retained float vectors, rebuild requirements, and the version-specific Linux kernel settings. Verify compatibility before recommending any upgrade.
- The real fork commit and differences from the upstream v1.1.0 release (reference commit 43ee1ef65c11b15f6979c7a487fed7cc47a3da98). Do not assume that the fork, upstream main, release tag, documentation and Docker image contain identical code.
- Whether RAGFlow's Go backend actually supports the proposed parser hooks, OCR integration, custom chunks, metadata filters, child retrieval and exact source position preservation.
- DeepDoc's actual Bangla OCR support, the distinction between PaddleOCR's standard recognition models and VLM variants, legacy non-Unicode Bangla PDFs, and Bangla lexical tokenization in the Go backend.
- The native TEI-cpu profile versus Ollama for Qwen3-Embedding-0.6B, BGE-M3 as a Bangla challenger and smaller compatible alternatives. Determine supported CPU instruction sets, runtime memory and model format compatibility.
- The apparent 50,000-document feasibility claim versus the review's own approximately 290 GB disk estimate, which exceeds the available space before allowing for builds and recovery. Recompute all estimates in consistent units and correct any arithmetic, ranking or timeline discrepancies.
- Loopback-only local access versus remote MCP connectivity, account eligibility, supported protocol revision, OAuth discovery and provider-specific export permission. Verify with current official documentation.
- Session-bound evidence IDs versus persistent version-bound citations. Choose a lifecycle that preserves old references while reauthorizing every dereference.
- Cross-user embedding reuse versus authorization-safe caching. A cached vector or derived artifact is sensitive data. Resolve cache partitioning, reuse, deletion and invalidation explicitly.
- Exact quote verification versus semantic claim support. Demonstrate the distinction, especially with normalized Bangla text and OCR transcriptions.
- Section ACL metadata filtering versus true candidate prefiltering. Determine whether restricted content can enter lexical/vector candidates, parent context, snippets, totals, summaries, previews or cached outputs.

Label each major statement as **VERIFIED IN PINNED SOURCE**, **DOCUMENTED**, **MEASURED**, **INFERRED**, **PROPOSED**, or **UNRESOLVED**. Do not silently turn the second report's recommendations, third-party scores or estimates into verified facts.

## 5. Repository and research audit

1. Obtain the owner's fork in an isolated checkout. Read applicable repository instructions. Record the full fork SHA, upstream reference SHA, divergence, build configuration and license.
2. Map actual code paths from upload through parsing, chunking, indexing, retrieval, native MCP, source preview, authorization and deletion. Identify existing reusable functions, supported interfaces, extension points, necessary patches and incompatible assumptions.
3. Read the pinned Compose files and effective service configuration. Check active profiles, published ports, networks, credentials, persistent volumes, dependencies and image digests.
4. Verify critical claims using pinned upstream source, official release documentation, model cards, primary research and maintained security advisories. Where useful, investigate stronger current technologies beyond the two reports.
5. Compare feasible alternatives under the same workload and constraints. Check usage licenses for code, model weights and redistributed Docker images.
6. If repository access or the matching laptop is unavailable, document the precise limitation and produce executable verification steps for Phase 0. Continue independent work. Do not bypass TLS or claim unperformed experiments.

The baseline must be reproducible. A prebuilt upstream container cannot establish that modified fork source behaves correctly.

## 6. Design the final integrated architecture

Produce a concrete architecture with selected components, explicit interfaces, dependencies, database ownership, network boundaries and data flow diagrams.

Investigate and specify the following layers.

### A. Docker and resource architecture

- Pin source, dependencies, images and pretrained model revisions. Separate development, reference and normal runtime environments.
- Compare achievable WSL/CPU budgets and separate serve, ingest and maintenance workloads. Define how these modes actually pause or throttle a Go service's ingestion work. Do not assume that changing a Compose profile can independently stop a worker that runs inside a shared process.
- Confirm CPU compatibility, peak memory during cold starts and parser loading, disk requirements during migration and index rebuilds, and sustained thermal performance.
- Establish bounded job queues, admission control, backpressure, thread limits, adaptive batch sizing and safe behavior under low memory or disk space.
- Decide whether each service is mandatory, optional or removable. Do not deploy a second vector database or an extra inference server without a demonstrated need.
- Provide a verified or proposed Compose service matrix, configuration parameters, port/network matrix, volume map, health/readiness checks, startup dependency order and operational commands. Distinguish working instructions from templates awaiting validation.

### B. Intelligent ingestion and document understanding

Design a durable, resumable file lifecycle with discovery, validation, script and format probing, parser selection, extraction, quality checks, chunking, embedding, indexing, verification and publication.

Investigate native extraction, DeepDoc, Tesseract ben+eng and selective alternatives such as Docling or MinerU where compatible. Select the cheapest processing route that passes the required quality checks rather than running every parser on every file.

Specify routing and fallback for digital PDFs, scans, mixed PDFs, legacy Bangla fonts, DOCX, PPTX, spreadsheets, CSV, HTML, Markdown, JSON, images, tables, formulas, captions and charts.

Preserve reading order, page transformations, headings, field types, formulas versus cached values, units, table headers, row identities and source coordinates.

Use a canonical document representation with versioned source maps and separate searchable text. Define quality states, partial ingestion, unsupported content, quarantine and curator review. Never silently publish missing pages, broken tables or low-quality OCR as complete verified content.

Use immutable versions, safe deduplication, deterministic processing keys including scope and all relevant model/configuration versions, atomic publication, resumable checkpoints and selective reprocessing. Describe recovery from failures between object storage, the metadata database and the index. Keep heterogeneous formats on one provenance contract.

### C. Advanced adaptive chunking

Design deterministic, structure-aware chunking as the starting point. Compare title/token chunkers, paragraph and sentence boundaries, parent-child retrieval, table row groups, heading prefixes and controlled media context.

Choose policies by format, language and structure. Specify actual embedding-token budgets, fallback rules for oversized blocks, overlap strategy and handling of numerical identifiers and Bangla sentence boundaries.

Preserve atomic clauses, exceptions, tables, formula definitions and related explanatory passages. Generated heading prefixes and repeated headers belong to the search representation and must never become invented quotations.

Evaluate semantic chunking, late chunking or other advanced techniques only where they can address a measured weakness. Prefer selective use over expensive universal processing. No chunk, parent or context expansion may mix unauthorized source spans.

### D. Embeddings, indexing and retrieval

Provide one recommended embedding/runtime pair, viable fallback and experimental challenger. Compare multilingual relevance, model instructions, vector dimensions, quantization, CPU latency, throughput and peak working memory. Do not assume that download size equals inference memory.

Design hybrid retrieval combining lexical and semantic matching with authorized exact lookup. Evaluate Bangla normalization, native digit handling, document codes, lexical analyzers and mixed-language queries. Preserve raw values and offsets alongside normalized search text.

Include lightweight query routing for exact facts, semantic questions, document comparisons, conflicting versions, temporal queries, tables and corpus-wide questions. Use calibrated sufficiency checks and bounded context assembly. Test gated reranking only where it improves difficult queries within the resource budget.

For structured calculations, investigate safe read-only table snapshots and allowlisted DuckDB-style operations. Require typed data, traceable ranges, clear units, filters and exact arithmetic. Never infer a total from only the retrieved top chunks.

For corpus-wide queries, define a complete authorized enumeration workflow, coverage reporting and resumability. A top-k search is not an exhaustive corpus analysis.

Evaluate cheap deterministic relationship extraction, metadata and document hierarchy before using GraphRAG, LightRAG or expensive LLM-driven compilation. Give measurable promotion criteria for deferred approaches.

### E. Citation and evidence integrity

Design an evidence record and API contract identifying tenant, document, immutable file version, parser revision, source locator, raw source span, normalized search mapping, extraction type, model/index revision and approved excerpt.

Support page and bounding-box citations for PDFs, paragraphs and headings for Office files, slides/shapes, spreadsheet cells, CSV records, image regions and JSON paths. Use reliable fallbacks where finer coordinates are unavailable. Label OCR as transcription.

Verify every evidence reference against the retained original version, mapped span and current authorization. Define conservative Unicode normalization for verification, with exact character-level source mapping. Distinguish literal quotations, normalized matches, OCR text and calculated facts.

Develop separate checks for:
- existence of the referenced source;
- correctness of the selected location;
- literal quote fidelity;
- factual support for the claim;
- numerical consistency and calculation provenance;
- contradiction, uncertainty and stale versions.

Plan safe abstention when evidence does not support an answer. External AI clients may ignore or rewrite citations, so distinguish reliability of server-returned evidence from the final generated answer. Specify how claim validation is enforced in the controlled interface and how external output is evaluated.

### F. Authorization, privacy and MCP

Design an authoritative policy and evidence gateway with deny-by-default evaluation, user/group membership, collection and document grants, separate search, excerpt, view, download, administration and provider-export permissions, explicit deny, expiry, quotas and revocation.

Compare an embedded policy evaluator with established lightweight libraries and external policy systems. Explain why the selected approach is appropriate at this scale. Reuse mature authentication and cryptographic implementations.

Enforce user and tenant scope before both keyword and semantic candidate selection. Never send an empty authorization filter to an API that might interpret it as unrestricted. Verify scope propagation through every branch of retrieval, fallback, rerank, expansion, aggregation and citation resolution. Use isolated datasets or narrow backend patches where trustworthy prefiltering cannot be proved.

Prevent public or local untrusted clients from bypassing the gateway through native APIs, MCP, admin ports, object storage, previews or direct database access. Authorize access again at release using the current policy revision. Define race handling for revocation, version switching and in-flight requests. Do not expose restricted metadata through counts, suggestions, errors or logs. State the trust boundary for host administrators and Docker operators.

Threat-model malformed files, decompression bombs, active content, indirect prompt injection, arbitrary paths, unsafe SQL, forged references, token replay and provider impersonation. Treat document contents as untrusted data throughout the pipeline. Use bounded processing and read-only MCP tools.

Define local MCP first, including capability negotiation and schemas for search, fetch, context expansion, compare, aggregate, list accessible collections and quote verification. Specify token/session lifecycle and errors.

For remote MCP, verify each actual client's support, account eligibility and current protocol requirements. Design a separate optional authenticated HTTPS/tunnel route. Use provider identity verified by the server, explicit egress rights and bounded/redacted payloads. State exactly which third-party services would receive content and which functionality remains available offline. Do not expose the service merely to prove a design.

### G. Durability, maintenance and high reliability

Design for single-machine reliability and honest recovery expectations. A laptop cannot offer the availability of a redundant server cluster.

Define the authoritative store for originals, identities, permissions, manifest, canonical metadata and index. Ensure the index can be rebuilt deterministically and verify corruption or stale models. Establish idempotency, reconciliation and compensation for operations crossing multiple services.

Specify crash recovery, graceful shutdown, retry limits, leases, job cancellation, dead-letter handling, interrupted builds/imports, low-disk behavior, disabled dependencies, permission-store outage, power loss and version migration rollback.

Design health and readiness checks, resource monitoring, redacted audit logs, integrity scrubs, encrypted consistent backups on separate local storage and tested restoration. Define proposed recovery point and recovery time objectives and how they are measured. Permission revocations must not be undone by restoring an old backup.

## 7. Strategic experimentation and selection

Create a small, prioritized experiment backlog. For each experiment include the hypothesis, baseline, comparison, fixed controls, dataset, exact metrics, computational budget, expected failure mode, promotion criteria and rollback.

Require the lowest-cost feasibility probes first:

1. Fork/source-image matching and cold-start Docker resource use.
2. Offline embedding-only search with the smallest supported dataset.
3. Two-user permission and citation demonstration.
4. Parser/source-coordinate and Bangla failures on representative files.
5. TEI versus Ollama and Qwen3 versus justified challengers, serially.
6. Chunking and language-specific retrieval optimization.
7. Elasticsearch quantization/migration on an isolated copy, if justified.
8. Advanced optional features only after the corresponding weakness is measured.

Use a consistent corpus, retrieval budget, access scope and model/version manifest for comparisons. Keep the acceptance dataset untouched while tuning configuration. Use observed effect sizes, uncertainty and per-language/per-format results. Do not claim an improvement from unrelated benchmark leaderboards or small unexplained differences.

Evaluate successful and failed cases. Treat security/integrity failures as disqualifying, independent of weighted scores. Prefer the simpler architecture if another option does not demonstrate meaningful gain.

## 8. Mandatory reliability validation plan

Translate "super reliability" into measurable release conditions. Establish exact denominators, fixture construction, automated test commands, pass/fail rules, responsible module and required evidence for each gate. Use public/synthetic documents for destructive or adversarial testing.

The initial goals below are proposed design targets. Refine them with justified evidence, keep them explicit and never silently lower a gate to declare success.

| Dimension | Initial acceptance target |
|---|---|
| Authorization | Zero unauthorized disclosures across the defined exhaustive role/action/path matrix, including denied users, expired grants, revocation races, empty scope, fail-closed outage, old citations and cross-tenant artifacts. Verify permitted cases also succeed. |
| Data integrity | Every discovered file and expected page/row accounted for. No silent skips, duplicates, incorrect active versions or corrupted commits. |
| Parsing | At least 95% of valid supported pilot files indexed without manual intervention. Measure CER/WER and table quality separately by format and language. Quarantine and partial coverage must be visible. |
| Retrieval | At least 90% correct supporting-evidence recall@5 on the answerable holdout overall as a starting goal. Measure English, Bangla, mixed-language, exact-ID and multi-source coverage separately. Define and justify minimum slice performance. |
| Citation resolution | Every returned evidence ID is valid and authorized at issuance. Exact quote-verification mismatches must never be returned as verified quotations. |
| Citation accuracy | Initially at least 95% correctly localized and supported citations on independently checked examples, with an explicit improvement backlog and no invented references. Report location accuracy and semantic claim support separately. |
| Numerical reasoning | All deterministic calculation fixtures match the expected values, ranges, units and filters. Unverified numbers must be withheld or labeled. |
| Abstention | No invented supporting evidence in the defined unanswerable or restricted test cases. Measure false answers and unnecessary refusals as well. |
| Responsiveness | Proposed warm retrieval p95 at or below 5 seconds for one active user, measured separately from remote generation. Report cold starts and concurrent ingestion. |
| Resource stability | Successful sustained ingestion of at least 8 hours without OOM, uncontrolled swap growth or silent failures. Record memory, CPU, storage and thermal behavior. |
| Recovery | Interrupted import resumes without duplicates; backup restores in an isolated project; permissions and citations remain correct; upgrade and rollback are demonstrated. |

Zero observed failures in a finite suite do not constitute a universal security or accuracy guarantee. Explain residual risks and testing coverage honestly.

Include staged validation at 20, 100, 1,000, 5,000 and 10,000 documents. For 50,000 and 100,000, produce scenario-based projections and a feasibility finding, not a promised capacity. Measure actual pages, chunks, original sizes, vector/index bytes, derivatives, retention, queues and end-to-end time. Reserve storage for Docker images, versioning, the largest rebuild and safe free-disk headroom. Account for separate backup storage. Provide clear admission and stop criteria for each stage.

## 9. Produce an executable development roadmap

Start with cloning and auditing the owner's fork, followed by a reproducible baseline. Plan meaningful vertical slices so that the first usable release proves PDF ingestion, scoped retrieval and exact citations for two users before expanding to the full feature set.

For every phase and subphase specify:

- goal, prerequisites and dependency order;
- exact work to perform and why;
- files/directories or verified code integration points;
- data schemas, API contracts and configuration changes;
- reuse, extension or core modification;
- Docker service changes and resource budget;
- automated tests, deterministic fixtures and acceptance criteria;
- deliverables and example verification commands;
- known risks, safe fallback, migration and rollback;
- estimated effort and what must be measured before revising it.

Include realistic parallelizable work where appropriate, but keep runtime-heavy experiments sequential on the specified laptop. Separate development days, unattended ingestion time and external connector dependencies. Make the plan resumable across agent sessions with a progress log, milestone status, open issues, recorded commands and versioned experiment outputs.

Keep optional extensions behind explicit promotion criteria. Never allow optional novelty to block a reliable core release.

## 10. Required deliverables

Produce the following integrated documents as a planning package:

1. **MASTER_DEVELOPMENT_PLAN.md** — The single authoritative end-to-end implementation plan. Include recommended architecture, all mandatory capabilities, phase dependencies, exact technical work, acceptance gates, resource envelope, commands, recovery and rollout strategy.
2. **REQUIREMENTS_AND_DECISIONS.md** — Reconciliation of both input documents, requirement traceability, technology trade-offs and final ADOPT / EXPERIMENT / DEFER / REJECT decisions. Verify all key technical claims with authoritative links and precise source references.
3. **VALIDATION_AND_RELIABILITY_PLAN.md** — Benchmark design, datasets/fixtures, metrics, adversarial security matrix, citation verification, scale tests, failure injection, backup/restore and release readiness criteria.
4. **IMPLEMENTATION_AGENT_PROMPT.md** — A concise but complete execution prompt for the subsequent coding agent. It must reference the master plan as authoritative, preserve requirements, execute milestones in dependency order, maintain project documentation, report test evidence and stop rollout when security or integrity gates fail.

Provide a proposed repository structure and a clear mapping from requirements to components, phase tasks and verification artifacts. Include architecture and data-flow diagrams where useful.

Maintain one source of truth for each major decision. Do not create conflicting copies of the architecture or requirements across the deliverables. Use consistent names, versions, metrics and acceptance conditions.

## 11. Final review before delivery

Independently review the revised plan as if you were responsible for developing, deploying and maintaining the system yourself on the provided laptop.

Ask:

- Is every requirement from both documents addressed or explicitly resolved?
- Can the selected system start and operate within the actual resource constraints?
- Can it deliver reliable knowledge without a local generative LLM?
- Can a revoked or unauthorized user obtain any protected content through an alternate path?
- Can every delivered excerpt be traced to the actual source and document version?
- Does retrieval work well for Bangla, mixed content, tables and complex documents?
- Can imports, updates, restarts and upgrades fail safely and recover?
- Is every expensive component justified by measurable benefit?
- Is the roadmap precise enough for a development agent to execute without making major unplanned architectural decisions?

Resolve genuine deficiencies and inconsistencies before delivering. Mark unresolved feasibility questions with the exact experiment needed to settle them, a safe default and the downstream phases that depend on the result.

**Final directive:** Make definitive decisions where evidence supports them. Where evidence is insufficient, design small decisive experiments with a viable fallback. Be rigorous, critical, practical and creative. Prioritize trustworthy evidence, strict permission enforcement, reliability under failures, resource-conscious intelligence and maintainability. Deliver an executable master plan, not another generic survey of technologies.
