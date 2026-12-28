# Advanced Knowledge Intelligence System: Research, Discovery and Architecture Optimization

Keep RAGFlow v1.1.0 (Go backend, verified commit 43ee1ef) as the core and keep the plan's gateway-first permission model. But the plan has four problems to fix before building: the memory budget leaves out a default ClickHouse service and has no headroom. The Elasticsearch default it assumes (8.11.3) predates int8 vector quantization by default. RAGFlow's lexical path does not handle Bangla properly. And remote AI platforms cannot reach a gateway bound only to 127.0.0.1.

## TL;DR

- **Architecture:** RAGFlow v1.1.0 (Elasticsearch, MySQL, MinIO, Kvrocks, NATS, ClickHouse) stays as the processing and index engine. An authoritative Go policy/evidence gateway sits in front of it and is the only path to evidence. CPU embedding uses `Qwen3-Embedding-0.6B` through RAGFlow's built-in TEI-cpu profile or Ollama, whichever measures better. Ingestion is tiered and quality-gated: native text first, then DeepDoc for scans and layouts, then Tesseract `ben+eng` for Bangla pages.
- **Most important changes:**
  - Upgrade or verify Elasticsearch to a quantization-capable 8.19.x and set int8 or BBQ vector indexing explicitly.
  - Rebudget memory to an 11 GB WSL cap, with separate "ingest" and "serve" modes.
  - Route Bangla and mixed content to its own OCR and lexical path. PaddleOCR's PP-OCR models, RapidOCR and probably DeepDoc's OCR have no Bengali recogniser; only the much heavier PaddleOCR-VL VLM adds Bengali.
  - Add a deterministic quote-verification layer.
  - Plan a public OAuth 2.1 HTTPS endpoint (MCP spec 2026-07-28) if ChatGPT or Claude web connectors are required.
- **Feasibility:** about 10,000 documents fit comfortably on this laptop at query time. About 50,000 is feasible with BBQ vectors but limited by disk and ingestion time. 100,000 exceeds the 267 GB disk under realistic file sizes. Scanned-page OCR, not embedding, dominates ingestion time, so selective OCR and prioritisation matter more than model choice. All throughput figures below are estimates that must be measured on the i5-10210U.

## Executive Summary

**Recommended architecture (one sentence):** an unmodified-where-possible RAGFlow v1.1.0 engine bound to localhost, with a small Go gateway in front that owns identity, grants, revocation, MCP, citations and export policy, plus a durable ingestion manifest that sends each page to the cheapest parser that passes a quality gate.

**Most important changes to the existing plan:**

| # | Change | Class |
|---|---|---|
| 1 | Verify `STACK_VERSION` at the v1.1.0 tag; if it is 8.11.3, move to 8.19.x and set `int8_hnsw` (or `bbq_hnsw`) explicitly | ADOPT (after test) |
| 2 | Add ClickHouse (a default Compose profile) to the memory budget; raise the WSL cap to 11 GB; separate ingest and serve modes | ADOPT |
| 3 | Bangla path: script detection → Tesseract `ben+eng` OCR → NFC normalisation → embedding-weighted hybrid retrieval; do not rely on PaddleOCR, RapidOCR or DeepDoc OCR for Bengali | ADOPT |
| 4 | Test RAGFlow's built-in TEI-cpu embedding profile (its default model is already `Qwen/Qwen3-Embedding-0.6B`) against Ollama before adding Ollama as a new service | EXPERIMENT |
| 5 | Remote MCP needs public HTTPS plus OAuth 2.1 (RFC 9728 metadata, RFC 8707 audience binding); a 127.0.0.1-only gateway serves only local desktop clients | ADOPT (design), EXPERIMENT (deployment) |
| 6 | Hardening defaults: `ENABLE_REGISTER=0`, change `ADMIN_DEFAULT_PASSWORD=admin`, set `RAGFLOW_CONNECTOR_KEY`, unpublish all internal ports, disable agents/canvas | ADOPT |
| 7 | Deterministic citation verification (normalised quote ↔ span match) before any evidence leaves the gateway; NLI-based support checking only as a gated experiment | ADOPT / EXPERIMENT |
| 8 | Budget-aware progressive ingestion: index native text fast, queue OCR/DeepDoc by priority, reprocess selectively | EXPERIMENT |
| 9 | GraphRAG, LightRAG, knowledge compilation, LLM-generated contextual chunks and proposition indexing | DEFER |
| 10 | Separate vector database (Qdrant etc.) or a second search engine | REJECT |

---

## 1. Critical Assessment of the Existing Plan

### 1.1 What the plan gets right

- **The gateway is authoritative.** This is correct and well supported by evidence. RAGFlow's MCP self-host mode authenticates with one `RAGFLOW_MCP_HOST_API_KEY`, so every client acts as that one user. Host mode uses per-client RAGFlow API keys, which only scope to whatever the user's RAGFlow account can reach.\[1\]\[2\] Neither gives central, immediately revocable, document-level grants.
- **Explicit nonempty `dataset_ids`/`document_ids` and "return nothing if scope is empty".** RAGFlow's API reference says `dataset_ids` is required and `document_ids` "Defaults to an empty list" and "Limits the search to specific documents within the datasets".\[3\] This implies that an empty list searches whole datasets, which is the broadening risk the plan anticipated. The docs do not state this behaviour explicitly, so treat it as a test case, not a fact.
- **Defaults off for generation, summaries, graph and agent loops.** This is justified on resource and security grounds. RAGFlow has had four critical or high advisories in agent and parser components in 2026: SSTI→RCE in the prompt generator (≤0.24.0), SSTI in the agent Text Processing component, Zip Slip RCE in MinerUParser (≤0.23.1), and a private-agent authorisation bypass through the OpenAI-compatible endpoint (0.25.2–0.27.2, fixed in 0.27.3).\[4\]\[5\]\[6\]\[7\]
- **Immutable versions, tombstones, opaque evidence IDs, no shared result caches, and a holdout set with unanswerable and permission-restricted questions** are all sound.

### 1.2 Verified facts about the pinned release

- v1.1.0 was released on 7 Dec 2026 at commit `43ee1ef65c11b15f6979c7a487fed7cc47a3da98` (GitHub-verified signature). It is the latest stable release; `main` was 160 commits ahead when checked, and nightly images were published up to 20 Dec 2026.\[8\]\[9\]
- Advisory GHSA-cfjj-2hf7-hpvc (published 21 Dec 2026, CVSS 6.5) affects "0.26.0 before 0.27.3", so on the published range it does not affect v1.1.0.\[10\] **Recommendation:** stay on v1.1.0, subscribe to repository security advisories, and adopt v1.1.x patch releases after rerunning the leakage test suite. Do not track nightly.
- New in v1.1.0 and relevant here: a standalone single-process mode ("simplifies deployment and uses fewer resources"), Docling JSON import, TOC-guided PDF splitting, an Elasticsearch 9 vector fix (#22557), OpenSearch 3.9 engine support for the Go backend, a "Deploy without EXPOSE_X_PORT" option (#22735), connector-credential encryption at rest, and new auth verification and ingestion hooks.\[8\]\[11\]

### 1.3 Weaknesses and challenged assumptions

1. **The memory budget is infeasible as written.** The components sum to exactly 10 GB and leave out:
   - **ClickHouse.** It is hard-coded into `COMPOSE_PROFILES` on `main`, and the README says "The default Go profile uses Elasticsearch, MySQL, MinIO, Kvrocks, NATS, and ClickHouse."\[12\]\[13\]
   - **Page cache** for Elasticsearch's off-heap vector and postings files.
   - **Burst memory** for DeepDoc model loading.

   Also, a 0.6B-parameter embedding model in FP32 needs about 2.4 GB for weights alone (0.6 × 10⁹ × 4 bytes). The 1.5 GiB embedding budget therefore only works with 8-bit or 16-bit weights, which is true of Ollama's GGUF builds but not necessarily of TEI-cpu.
2. **The Elasticsearch version is uncertain, and it matters.** The `docker/.env` file on `main` reads `STACK_VERSION=${STACK_VERSION:-8.11.3}`,\[13\] but the current "DEV" configuration docs say "Defaults to 8.19.4".\[13\]\[14\] This conflict could not be resolved against the v1.1.0 tag. If the deployment is 8.11.3, float vectors are indexed as plain HNSW: Elastic Search Labs says it was 8.14 that "defaulted dense vector fields to use int8_hnsw". That means about 3.87 GiB of RAM per million 1,024-dimension vectors instead of about 1.02 GiB (int8) or 0.19 GiB (BBQ).\[15\]
3. **Bangla lexical retrieval is weaker than assumed.** RAGFlow tokenises text itself into `content_ltks`/`content_sm_ltks` fields rather than using Elasticsearch language analyzers.\[16\]\[17\] An open issue (#20826) states "The query side always uses the English stemmer," and multilingual stemming was added through Snowball (PR #14140).\[18\]\[19\] Snowball has no Bengali stemmer. Elasticsearch's own `bengali` analyzer (indic and Bengali normalisation plus a stemmer) exists, but RAGFlow's pipeline does not use it.\[20\]\[21\] Expect Bangla lexical matching to be exact-surface-form only. The plan's 0.7 keyword / 0.3 vector default is likely wrong for Bangla queries.
4. **OCR for Bengali needs a different engine family.**
   - PaddleOCR's PP-OCR models have no Bengali recogniser. In Discussion #17776 on 30 Mar 2026, PaddleOCR maintainer liuhongen1234567 replied, "We will consider adding support for Bengali in a future version." Only the much heavier PaddleOCR-VL VLM adds Bengali.
   - RapidOCR (Paddle-derived) defaults to Chinese and English, and MinerU's pipeline OCR is PP-OCRv6.
   - Whether DeepDoc's OCR models (from the same lineage) read Bengali could not be verified; assume they do not.

   The plan's "Tesseract `ben+eng` on failed pages" is directionally right, but Bangla pages will fail DeepDoc OCR systematically, so route them by script up front instead of waiting for failure.
5. **External AI access cannot work from 127.0.0.1 alone.** ChatGPT and Claude web connectors call MCP servers from the provider's cloud, so a localhost-only listener serves only local clients such as desktop apps and local bridges. Remote connectors need a public HTTPS endpoint. Under the MCP authorization spec that endpoint "MUST implement OAuth 2.0 Protected Resource Metadata (RFC9728)", and clients "MUST implement Resource Indicators for OAuth 2.0 as defined in RFC 8707".\[22\] The latest revision, 2026-07-28, also makes the protocol stateless and adds issuer validation (RFC 9207).\[23\]\[24\] Plan statements about ChatGPT plan eligibility conflict across sources (see §8.6).
6. **Default exposure and credentials.** `main`'s `.env` sets `ENABLE_REGISTER=1` and `ADMIN_DEFAULT_PASSWORD=admin`, and publishes ports for Elasticsearch (1200), MinIO (9000/9001), MySQL (3306), Kvrocks (6379), NATS (4222/8222), ClickHouse (8123/9900), the API (9380), admin (9381) and MCP (9382).\[13\] Each of these bypasses the gateway. The plan's "gateway only at 127.0.0.1" is necessary but not sufficient.
7. **The timeline is optimistic.** With the Bangla path, the Elasticsearch upgrade test, OAuth/remote MCP and capacity testing, 28–48 focused days is more realistic than 21–39 (see §12).
8. **Fork status is unverified.** `github.com/imohammedali101/ragflow` could not be fetched or found in search. Its revision, its divergence from upstream, and any private changes remain **unverified**. The same account publicly hosts `bangla_ocr` (Bangla handwritten word recognition).\[25\] It might be useful for handwritten material, but it is not a printed-document OCR engine and was not evaluated.

---

## 2. Technology and Research Landscape

### 2.1 Document parsing and OCR (state as of December 2026)

| Tool | Licence (code / weights) | Bengali? | CPU feasibility on 16 GB | Notes |
|---|---|---|---|---|
| RAGFlow DeepDoc | Apache-2.0 (with RAGFlow) | **Unverified; assume no** for OCR | Yes (built in) | Layout, table structure and reading order; already integrated |
| Native text (pdfium/pypdfium2, RAGFlow "plain/naive") | Permissive | Text layer only (no OCR needed) | Excellent | Fastest path for digital PDFs; needs a quality gate |
| Tesseract 5.5.x | Apache-2.0 / Apache-2.0 | **Yes** (`ben`, Bengali script model) | Excellent | Flat output and no layout; latest 5.5.5, 26 Nov 2026\[26\] |
| EasyOCR | Apache-2.0 | **Yes** | Slow | One integrator measured 5.3–5.8 s versus 0.76 s for a PaddleOCR page (their hardware, not this laptop)\[27\] |
| PaddleOCR PP-OCRv5/v6 | Apache-2.0 | **No** Bengali recogniser | Good | Strong for English and Chinese layouts\[28\] |
| RapidOCR | Apache-2.0 / Paddle weights | **No** (Chinese and English default) | Good | Docling's default OCR plug-in\[29\] |
| Docling | MIT / per model | Through the OCR plug-in (Tesseract or EasyOCR) | Heavy | Docling Technical Report (arXiv:2408.09869v5, Table 1, 225-page test set, OCR off): 1.27 pages/s and 6.20 GB peak on an Apple M3 Max with 4 threads (native backend); 2.18 pages/s and 2.56 GB with the pypdfium backend |
| MinerU 4.x | MinerU Open Source License (Apache-2.0 plus scale and attribution terms) since 3.1.0 (Apr 2026); older releases AGPL | No (PP-OCRv6) | Pipeline/basic tier "2 GB RAM, CPU works" | Pipeline backend 86.47 on OmniDocBench v1.6; VLM tiers need a GPU or llama.cpp\[29\]\[30\] |
| Surya 2.5 (689M VLM) | Apache-2.0 code / modified OpenRAIL-M weights (free under $5M revenue; must not compete with Datalab's API) | Yes, but Bengali 55.3% on their internal benchmark (Surya 2: 82.7%) | Very slow on CPU | Licence plus speed rule it out here\[31\]\[32\] |
| Small document VLMs (PaddleOCR-VL, Granite-Docling, Unlimited-OCR-2) | Varies | PaddleOCR-VL-1.5 yes: per its Jan 2026 model card, coverage was "extended to include China's Tibetan script and Bengali" (111 languages). The PP-OCRv6 pipeline still lacks Bengali | Impractical at scale on a 15 W CPU | Granite-Docling 2B: 22.8 s/page on an Apple M4, 9.4 s/page on an RTX 5090 (third-party harness) |
| OpenDataLoader | Not researched | **Insufficient evidence** | — | Evaluate only if the other options fail |

**Key evidence on CPU OCR quality versus cost.** Harshith Raju's benchmark of 8 PDF extractors on 27 documents (DEV Community) was run on 4 vCPU Kaggle CPU notebooks. The author warns that the CPU figures are "±50%". It found:
- Tesseract 5.5.1 at 300 dpi: 3.1 s/page, up to 535 MB, best retrieval hit@5 (0.80–0.82).
- PyMuPDF4LLM with Tesseract: 1.1 s/page, up to 1.2 GB.
- Docling (on a T4 GPU): best table TEDS (0.83).

This supports **multi-parser routing**: cheap text for retrieval, and expensive table models only where tables matter.

### 2.2 Embeddings

| Model | Params / dims | Evidence | Licence | CPU notes |
|---|---|---|---|---|
| Qwen3-Embedding-0.6B | 0.6B / 1024 | MMTEB 64.33, MTEB-Eng v2 70.70, MMTEB retrieval 64.64; Bengali in the supported-language list | Apache-2.0 | Default `TEI_MODEL` in RAGFlow's `.env`; Ollama `qwen3-embedding:0.6b`\[13\]\[33\]\[34\] |
| multilingual-e5-large-instruct | 0.6B / 1024 | MMTEB 63.22 (same table) | MIT | Mature ONNX path\[34\] |
| BGE-M3 | 0.57B / 1024 dense + sparse | MMTEB 59.56; **MIRACL Bengali nDCG@10 (Chen et al., M3-Embedding, arXiv:2402.03216, MIRACL dev): 80.0 dense, 80.7 dense+sparse, 81.5 all modes** | MIT | Only candidate with published Bengali retrieval scores and a learned sparse head |
| EmbeddingGemma-300m | 308M / 768 (MRL 512/256/128) | MTEB-Eng v2 69.67 (sources disagree on MMTEB: 61.15 vs 61.36); Q4_0/Q8_0 QAT checkpoints lose little (69.31/69.49) | Gemma terms (gated) | Smaller and faster; Matryoshka truncation cuts index size\[35\]\[36\] |
| EmbeddingGemma 2 | 270M | Google docs: Apache-2.0, 8,192-token context, MRL 128–768 | Apache-2.0 | New; no independent retrieval benchmarks found; **insufficient evidence**\[37\] |
| Nemotron 3.5 Embed (1B) | 1B | RTEB private 81.50 (Qwen3-0.6B: 71.17) | Not verified | Too large for comfortable CPU ingestion; DEFER\[38\] |

**No source reported Qwen3-Embedding-0.6B's Bengali-specific retrieval score.** Bangla adequacy of the shared model is therefore an untested assumption and must be measured (see §11). BGE-M3 is the evidence-backed Bangla challenger.

### 2.3 Index engines

- **Elasticsearch.**
  - Float vectors default to `int8_hnsw` (about 4× less RAM) from 8.14; Elastic Search Labs says 8.14 "defaulted dense vector fields to use int8_hnsw".
  - `bbq_hnsw` (about 32× less) is available from 8.16. Elastic's dense_vector docs (stack 9.1) state "bbq_hnsw is the default index type for float vectors with greater than or equal to 384 dimensions".
  - Quantized indexes still keep the float originals on disk for rescoring, so disk use rises while RAM falls.\[39\]
  - It offers a native Bengali analyzer.\[21\]
- **Infinity** (RAGFlow's own engine). Language-specific full-text index fixes are still being merged (PR #22228 says "Keyword matches for those datasets are lost in the mixed search" under certain language settings).\[40\] DEFER.
- **OpenSearch.** v1.1.0 requires OpenSearch 2.19 or later and adds a 3.9 Go engine.\[11\] It offers no benefit over Elasticsearch here.
- **Qdrant or any separate vector database.** It would duplicate storage and create a second place where permissions must be enforced. REJECT.

### 2.4 Retrieval and reasoning

- RAGFlow's retrieval API already provides weighted hybrid fusion, `metadata_condition`, `knn_top_k` (example 1024), `knn_num_candidates` (2048), `rerank_candidates_count` (64), `similarity_threshold` (default 0.2), `highlight`, and `include_knowledge_compilation`.\[3\]\[41\]
- Neural reranking, NLI verification and graph construction are all feasible in principle on CPU. Their latency on this laptop is **unmeasured**.
- LLM-dependent methods (GraphRAG, LightRAG, contextual retrieval with LLM-written context, proposition extraction) need a local generator model, which is the most expensive thing this hardware could run.

---

## 3. Ranked Technology Comparison Matrix

Scores are 1–5. Weighted score = 0.25·Accuracy + 0.25·CPU/RAM + 0.15·Compatibility + 0.15·Security/Reliability + 0.10·Scalability + 0.10·Maintainability/Licence. "†" marks a score resting on insufficient evidence.

| Rank | Technology / approach | Acc | CPU | Compat | Sec | Scal | Maint | **Score** | Decision |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Gateway with embedded policy store (MySQL/SQLite tables) | 5 | 5 | 4 | 4 | 4 | 4 | **4.50** | ADOPT |
| 2 | Native text extraction + quality gate (digital PDFs/Office) | 3.5 | 5 | 5 | 4 | 5 | 5 | **4.48** | ADOPT |
| 3 | Tesseract 5.5 `ben+eng` (Bangla/mixed scans) | 3† | 5 | 4 | 5 | 5 | 5 | **4.35** | ADOPT |
| 4 | DuckDB over read-only typed table snapshots | 5 | 4 | 3 | 4 | 4 | 5 | **4.20** | EXPERIMENT→ADOPT |
| 5 | Elasticsearch 8.19.x with explicit int8/BBQ | 4 | 4 | 5 | 4 | 4 | 4 | **4.15** | EXPERIMENT→ADOPT |
| 5 | Qwen3-Embedding-0.6B (shared model) | 5 (Eng) / 3† (Bn) | 3 | 5 | 4 | 3 | 5 | **4.15** | ADOPT (baseline) |
| 7 | Deterministic contextual headers (title + heading path in the search representation) | 4† | 5 | 4 | 4 | 4 | 4 | **4.20*** | ADOPT |
| 8 | OpenFGA/SpiceDB-style ReBAC service | 5 | 3† | 3 | 5 | 5 | 3 | **4.00** | DEFER |
| 9 | DeepDoc (scans, complex English layouts) | 4 | 3 | 5 | 4 | 3 | 4 | **3.80** | ADOPT (tier 2) |
| 10 | RAGFlow v1.1.0 engine as a whole | 4 | 3 | 5 | 3 | 4 | 4 | **3.75** | ADOPT |
| 10 | BGE-M3 (Bangla challenger) | 4 | 3 | 4 | 4 | 3 | 5 | **3.75** | EXPERIMENT |
| 10 | EmbeddingGemma-300m / EmbeddingGemma 2 | 4† | 4 | 3 | 4 | 4 | 3 | **3.75** | EXPERIMENT |
| 13 | Infinity engine | 4† | 4† | 4 | 3 | 3 | 3 | **3.65** | DEFER |
| 14 | MinerU pipeline (CPU, English tables/formulas) | 4.5 | 3 | 4 | 3 | 3 | 3 | **3.53** | EXPERIMENT |
| 15 | Docling (DOCX/tables; Docling JSON import) | 4 | 2 | 4 | 4 | 3 | 5 | **3.50** | EXPERIMENT |
| 16 | Separate vector DB (Qdrant) | 4 | 4 | 2 | 3 | 4 | 3 | **3.45** | REJECT |
| 17 | CPU cross-encoder reranker (Qwen3-Reranker-0.6B, bge-reranker-v2-m3) | 4† | 2 | 4 | 4 | 2 | 5 | **3.40** | EXPERIMENT (gated) |
| 18 | Elasticsearch 8.11.3 as pinned in the plan | 4 | 2 | 5 | 3 | 2 | 3 | **3.20** | REJECT if confirmed |
| 19 | EasyOCR Bengali fallback | 3† | 2 | 3 | 4 | 2 | 4 | **2.90** | EXPERIMENT |
| 20 | GraphRAG / LightRAG / knowledge compilation | 3† | 1 | 4 | 2 | 1 | 3 | **2.30** | DEFER |
| 21 | Surya 2.5 | 3 | 1 | 2 | 4 | 1 | 2 | **2.20** | REJECT |
| 22 | PaddleOCR/RapidOCR for Bengali | 1 | 4 | 4 | 4 | 4 | 5 | **3.10** (fails the Bengali requirement) | REJECT for Bangla |
| — | RAGFlow native MCP as the external surface | 4 | 5 | 5 | 2 | 4 | 4 | **4.10** (fails the security gate) | REJECT externally |

\*Computed: 1.0 + 1.25 + 0.6 + 0.6 + 0.4 + 0.4 = 4.25, rounded down to 4.20 because the accuracy gain is unproven.

**Sensitivity:**
- Uncertain scores could change three decisions:
  - If Qwen3's Bangla retrieval is materially below BGE-M3's on the Bangla dev set, the shared-model choice flips to BGE-M3 (index size and speed are similar).
  - If the reranker's p95 on CPU is under about 1.5 s for 20 candidates, it moves to ADOPT for low-confidence queries.
  - If Elasticsearch 8.19 cannot be used with RAGFlow v1.1.0's mappings, 8.11.3 becomes a forced choice, and the 50k-document scenario becomes RAM-bound.
- Security-gated items (native MCP externally, GraphRAG) are rejected or deferred regardless of their numeric score.

---

## 4. Best Approaches per Document Type

**Assumption (stated, not measured):** mostly born-digital PDFs and Office files, a meaningful share (about 30%) of scans, and some mixed Bangla/English. File size is assumed to average 1.5 MB for digital files and 8 MB for scans.

| Type | Default path | Escalation | Locator kept |
|---|---|---|---|
| Digital PDF (English) | Native text layer → Title/Token chunker | Quality gate fails or table density is high → DeepDoc; table-heavy reports → EXPERIMENT MinerU pipeline or Docling JSON import | Page, printed page label, normalised bbox, char offsets |
| Digital PDF (Bangla/mixed) | Native text **only if the text layer passes Bangla checks**. Legacy non-Unicode Bangla fonts (e.g. Bijoy-era encodings) produce ASCII garbage; detect via a script-ratio check | Rasterise → Tesseract `ben+eng` at 300 dpi → DeepDoc layout boxes reused for reading order where available | Page, bbox from hOCR/TSV |
| Scanned PDF (English) | DeepDoc OCR + layout (CPU), deskew retry | Tesseract `eng` as a second opinion when DeepDoc confidence is low; agreement check (§10) | Page, OCR line boxes |
| Scanned PDF (Bangla/mixed) | Script detection on a low-res OCR probe → Tesseract `ben+eng` | EasyOCR Bengali on failed regions (EXPERIMENT); otherwise mark "review needed" | Page, line boxes, OCR confidence |
| DOCX | Native parser with heading paths, lists, tables | Docling for complex nested tables (EXPERIMENT) | Heading path, paragraph index, table/row/cell |
| PPTX | Slide → shapes in reading order, notes separately | Rasterise the slide + OCR for image-only slides | Slide number, shape ID, region |
| XLSX/CSV | Typed table extraction (both formula and cached value), header detection, row groups with repeated headers → DuckDB snapshot | Merged-cell expansion; multi-row headers flagged for review | Sheet, A1 cell range, row ID |
| HTML | Sanitise (strip scripts and hidden text, as a prompt-injection defence) → heading tree | — | CSS/XPath-like path + char offsets |
| JSON | Flatten to JSON Pointer paths; large arrays as row groups | — | JSON Pointer |
| Images | Tesseract/DeepDoc OCR; captions only if text exists | VLM captioning DEFER | Image ID, bbox |
| Equations, charts, figures | Preserve as figure regions with caption and nearby text; no formula recognition by default | MinerU pipeline (formula) EXPERIMENT for STEM collections only | Figure ID, page, bbox |

**Can multi-parser routing beat a single parser?** Probably yes, but this is a hypothesis to validate. The evidence: in Raju's 27-document benchmark, the parser with the best retrieval score (Tesseract) was not the one with the best tables (Docling). A router that uses native text for clean pages and escalates only failing or table-heavy pages should match a single heavy parser on retrieval at a fraction of the CPU time. Its main risk is citation-locator inconsistency across parsers, so every parser's output must be normalised into one page/bbox/offset schema.

---

## 5. Recommended Embedding, Chunking and Retrieval Strategies

### 5.1 Embedding (ADOPT baseline; EXPERIMENT challengers)

- **Baseline:** `Qwen3-Embedding-0.6B`, 1,024 dimensions, one shared model for English and Bangla. Query instructions follow the model card; documents are encoded without instructions.
- **Serving:**
  - Benchmark RAGFlow's `tei-cpu` profile (`TEI_IMAGE_CPU=infiniflow/text-embeddings-inference:cpu-1.8`, default `TEI_MODEL=Qwen/Qwen3-Embedding-0.6B`) against Ollama's 8-bit GGUF.\[13\]
  - Pick the faster one at equal recall, and measure peak RSS.
  - Prefer the native profile if it is within about 20% of Ollama, because it removes a custom integration.
- **CPU reality on the i5-10210U.** Intel ARK lists its "Instruction Set Extensions" as only "Intel® SSE4.1, Intel® SSE4.2, Intel® AVX2"; there is no AVX-512 and no VNNI. INT8 GEMM therefore runs through AVX2 integer paths. Expect smaller INT8 speedups than vendor VNNI benchmarks claim, and measure ONNX Runtime INT8 or OpenVINO only if the baseline is too slow. The 15 W TDP (configurable 10–25 W) means sustained throughput falls below short-burst figures, so benchmark after 10+ minutes of load.
- **Challengers:**
  - BGE-M3 for Bangla (MIRACL-bn nDCG@10 80.0 dense, per Chen et al., arXiv:2402.03216).
  - EmbeddingGemma (768d, or 512d with MRL) if index RAM becomes binding.\[35\]
  - Switch only if the Bangla dev-set recall@5 difference exceeds about 5 points, or English recall stays within 1 point at a measurably lower cost.
- **Batching:** 8–32 chunks per batch, sorted by length. Run embedding in the "ingest" mode window, and keep at most one interactive query embedding in flight in "serve" mode.
- **Incremental indexing:** the content hash of the normalised chunk text plus the model ID is the embedding cache key. Unchanged chunks are never re-embedded across document versions.

### 5.2 Chunking

- Keep the plan's Title and Token chunkers and its size ranges, but **measure sizes in the embedding model's tokens**. Bangla consumes more subword tokens per word, so character-based limits under-fill Bangla chunks.
- **ADOPT deterministic contextual headers.** Prepend "Document title › Section path › Table/slide label" to the *search representation* only, never to the citation representation. This needs no LLM.
- **Parent-child (ADOPT for long structured documents).** Index 120–220-token children and expand to their 600–800-token parent inside the gateway, re-checking authorisation on the parent before release.
- **Tables:** row groups with repeated headers (search) plus a DuckDB snapshot (exact answers).
- **Automatic strategy selection (EXPERIMENT):** a rule table keyed on file type, heading density, table density, average sentence length, and script. Examples:
  - heading density above threshold → Title chunker;
  - table share above 30% → table path;
  - Bangla script → Token 300–384 with 10% overlap.

  Thresholds are tuned on the dev set; this is configuration search, not model training.
- **DEFER:** late chunking (long-context passes are costly on CPU), LLM-written contextual chunks, and proposition indexing (needs a generator). **REJECT for now:** semantic chunking driven by embedding-similarity breakpoints for every document. It roughly doubles embedding cost at ingestion, for gains that are unproven on structured documents.

### 5.3 Retrieval (rule-routed, budget-aware)

| Query signal (rules, no LLM) | Strategy |
|---|---|
| Contains codes, IDs, section numbers, quoted phrases | Exact-match pass first (keyword weight about 0.9), then hybrid |
| Bangla script ≥30% of the query | Hybrid with vector weight raised (start at 0.6–0.7 vector; tune), plus a Bangla-normalised exact pass |
| English natural language | Hybrid (compare 0.7/0.3, 0.5/0.5 and 0.3/0.7 keyword/vector on the dev set) |
| Numeric aggregate ("total", "average", "how many") over tables | DuckDB job over authorised table snapshots |
| "Compare X and Y" / multi-document | Per-document fan-out with explicit `document_ids`, then a merged evidence set |
| Corpus-wide ("which documents mention…") | Manifest-driven coverage job, with results paged and audited |
| Temporal ("latest", "as of 2025") | Active-version filter or a date metadata condition |

- Retrieve 10–20 candidates and return 4–6, as planned.
- **Evidence sufficiency (ADOPT, heuristic):** declare "insufficient evidence" when the top score is below a calibrated threshold, or when keyword-only and vector-only top-10 lists share no documents and no span matches the query's key entities.
- **Reranking:** run it only when that confidence check is low (§10).
- **RRF:** RAGFlow fuses by weights, not RRF.\[42\] Gateway-side RRF over two calls (keyword-only and vector-only) is an EXPERIMENT; it doubles retrieval calls.

---

## 6. Proposed Intelligent Knowledge Processing Architecture

**Layout (all inside WSL 2 on the 16 GB Windows host; cap 11 GB, 4 vCPU, 2 GB swap):**
- **Gateway (Go):** authentication, policy store, MCP, citation verifier, export policy, audit. It is the sole holder of the RAGFlow API key. Local MCP clients connect directly; remote MCP comes through an HTTPS tunnel with OAuth 2.1 (phase 2, optional).
- **RAGFlow v1.1.0** (Go API/ingestor, DeepDoc) with Elasticsearch 8.19.x (int8/BBQ), MySQL, MinIO, Kvrocks, NATS, ClickHouse, and embedding (TEI-cpu or Ollama).
- **Sidecar workers (ingest mode only):** Tesseract `ben+eng`, the quality probe, DuckDB.

**Ingestion state machine (extends the plan):**

`discovered → validated → probed (script, text-layer quality, scan?) → routed (tier 0/1/2/3) → parsed → quality-gated (usable / review / failed) → chunked → embedded → indexed → verified (sample-retrieval self-test) → active`

- **Tier 0:** native text.
- **Tier 1:** native text plus DeepDoc tables.
- **Tier 2:** full DeepDoc OCR.
- **Tier 3:** Tesseract `ben+eng` (and EasyOCR experimentally).
- Failed pages are re-queued at the next tier, up to the configured budget.
- The idempotency key is SHA-256(file bytes) + parser configuration version + chunker version + embedding model ID.

**Operating modes (ADOPT):**
- **Serve mode:** ingestion workers paused; Elasticsearch and embedding prioritised.
- **Ingest mode:** one DeepDoc/OCR worker, batched embedding, and interactive queries allowed but slower.

Switching is a Compose profile or scale change, not a code change. This resolves the plan's budget contradiction by not running peak ingestion and peak serving at the same time.

---

## 7. Citation and Evidence Verification Architecture

1. **Evidence record:** opaque evidence ID → (document ID, immutable version ID, parser version, locator, char span in the canonical text, extraction type [native/OCR/table], OCR confidence, content hash).
2. **Locators by type:**
   - PDF: page + printed label + normalised bbox.
   - DOCX: heading path + paragraph index.
   - PPTX: slide + shape.
   - XLSX: sheet + A1 range + cached/formula flag.
   - HTML: path + offsets.
   - JSON: JSON Pointer.
3. **Deterministic verification (ADOPT).** Before release, the gateway re-reads the canonical span from storage and checks that the quoted excerpt matches after Unicode **NFC** normalisation, whitespace collapsing, and Bangla-specific handling (ZWJ/ZWNJ, nukta and vowel-sign variants, which can render identically but differ in code points). Any mismatch means the evidence is withheld and the event logged.
4. **Fabrication prevention:** MCP tools return only evidence IDs the gateway minted for that session. Any citation an external model produces can be resolved through `fetch(evidence_id)`, which re-runs authorisation and verification. Unknown or expired IDs return "not found", with no hint of whether the document exists.
5. **Version invalidation:** citations pin a version. When a newer version becomes active, `fetch` returns the pinned version's text if the user may still see it, plus a "superseded by" notice. The citation is never silently redirected.
6. **Contradiction detection (EXPERIMENT):**
   - Cheap tier: for numeric facts, compare values attached to the same entity and attribute across documents (from table snapshots and regex-extracted "X is N" patterns).
   - Expensive tier: a small multilingual NLI cross-encoder on pairs of top evidence, only on request. Its CPU latency and Bangla accuracy are **unmeasured (insufficient evidence)**.
7. **Claim-support checking by external AIs:** expose `verify_quote(evidence_id, quote)` as a read-only MCP tool. The external model can then confirm that a quote exists verbatim before presenting it. This is deterministic and cheap.
8. **Previews:** server-rendered page crops with highlight boxes for excerpt-only users; no original download without a `download` grant.

---

## 8. Document Authorization and Security Architecture

### 8.1 Genuine gaps in native RAGFlow (for this use case)

- Sharing is tenant/team-scoped, and the plan's v1.1.0 review found that creators keep rights after team access ends.
- MCP self-host mode uses one shared identity; host mode uses per-user RAGFlow API keys without document-level grants or central revocation.\[1\]\[43\]
- The release adds auth "verification hooks" and admin role assignment to tenants (#22235).\[8\] These could become integration points, but they do not give document-level ABAC.

### 8.2 Policy model (ADOPT, embedded)

- Grants: (tenant, subject [user/group], resource [collection/document/section-tag], action [search, read_excerpt, view_page, download, export:<provider>], effect, expiry, issuer, revision).
- Deny overrides allow, and uploads start private.
- **Section-level permissions:** implemented as chunk tags (`acl_tag`) written at ingestion and passed to RAGFlow as a `metadata_condition`, *plus* a post-filter recheck in the gateway. Verify through the leakage tests that metadata conditions prefilter both the keyword and vector candidates. If they do not, isolate restricted sections into separate datasets.
- **Policy engines:**
  - The embedded store (2 tables plus an in-memory evaluator) is enough for tens of users and thousands of grants.
  - OpenFGA/SpiceDB (ReBAC with ListObjects-style queries) are well suited to "which documents can user X see", but add a service and RAM. DEFER until users exceed about 50 or nested group sharing appears.
  - Cedar (as an embeddable policy language) is EXPERIMENT if policy complexity grows.
  - Casbin/OPA bring no clear benefit over the embedded store at this scale.

  These assessments are architectural reasoning; resource figures for these engines were **not verified** in this research.

### 8.3 Enforcement points

1. Before candidate retrieval: scope intersection, then explicit nonempty `dataset_ids`/`document_ids` (plus `acl_tag` conditions).
2. During expansion: parent/neighbour chunks are re-authorised.
3. Before release: every chunk is rechecked against the current policy revision, and quotes are verified.
4. On export: provider-specific `export:<provider>` rights; default local-only.

### 8.4 All access paths

| Path | Control |
|---|---|
| RAGFlow web UI/API (80/443/9380), admin (9381) | Bind to 127.0.0.1 only; admin-only accounts; `ENABLE_REGISTER=0`; change the default admin password |
| Native MCP (9382) | Disabled |
| ES 1200, MinIO 9000/9001, MySQL 3306, Kvrocks 6379, NATS 4222/8222, ClickHouse 8123/9900, Kibana | Do not publish these ports (use v1.1.0's deploy-without-EXPOSE option); Compose-internal network only |
| Previews/downloads | Gateway only, signed short-lived URLs bound to user and evidence |
| Caches | No cross-user result cache; the embedding cache is keyed by content (not sensitive across users, since it stores no results) |
| Backups | Encrypted, on separate storage; restore drills in the release gate |
| WSL networking | Confirm that Windows port forwarding and firewall do not expose WSL ports to the LAN |

### 8.5 Revocation, quotas, audit, injection

- Access tokens last 5–15 minutes. Every request checks the current policy revision, so revocation takes effect on the next call.
- Per-user rate and volume quotas (excerpts per hour, characters exported per provider per day).
- An append-only audit log of query hash, scope, returned evidence IDs and provider; query text is redacted by default.
- **Document-based prompt injection:**
  - Sanitise HTML/Office hidden text at ingestion.
  - Wrap excerpts in a structured "untrusted document content" envelope.
  - Keep MCP tools read-only.
  - Cap excerpt length.
  - Never let document text change tool behaviour.

  Injection cannot be fully prevented on the external model's side, which is why the export rights matter.

### 8.6 MCP to external providers

- **Phase 1 (ADOPT):** local clients only, Streamable HTTP on 127.0.0.1 with per-user tokens.
- **Phase 2 (EXPERIMENT):** a public HTTPS endpoint (reverse tunnel), with the gateway as an OAuth resource server under spec 2026-07-28. Keycloak documents MCP integration but lists RFC 8707 as "Experimental",\[44\] and it adds a JVM service, so weigh it against a minimal hosted authorization server. The tunnel itself is an external dependency; document it as such.
- **ChatGPT eligibility is contradictory as of December 2026.** OpenAI's help page (as quoted on 18 Dec 2026) says custom MCP servers "are available for ChatGPT Business and Enterprise/Edu customers on ChatGPT web", while its pricing page lists Developer mode for Plus and Pro.\[45\] Third-party guides report read/fetch-only custom connectors on Plus/Pro.\[46\]\[47\] Verify against your account. The read-only tool design works under every tier.

---

## 9. Hardware Feasibility and Resource Estimates

**Everything in this section is a theoretical estimate. No figure was measured on the i5-10210U.**

### 9.1 Revised memory budget (WSL cap 11 GB)

| Component | Serve mode | Ingest mode |
|---|---|---|
| Elasticsearch (heap 1.5 GB; rest is page cache) | 3.5 GiB | 3.0 GiB |
| RAGFlow Go services (+DeepDoc when ingesting) | 1.0 GiB | 2.5 GiB |
| MySQL / MinIO / Kvrocks / NATS | 1.4 GiB | 1.4 GiB |
| ClickHouse (verify whether it can be minimised) | 0.6 GiB | 0.6 GiB |
| Embedding (8-bit/16-bit weights) | 1.2 GiB | 1.5 GiB |
| Gateway + DuckDB | 0.4 GiB | 0.3 GiB |
| Tesseract worker | — | 0.5 GiB |
| WSL kernel / free headroom | 2.9 GiB | 1.2 GiB |
| **Total** | **11 GiB** | **11 GiB** |

Windows keeps about 5 GB. Close browsers during long ingestion runs.

### 9.2 Formulas

- Chunks C = D (documents) × P (pages per document) × k (chunks per page).
- Vector RAM (HNSW, m=16) per million 1,024-d vectors: float32 ≈ 3.87 GiB, int8 ≈ 1.02 GiB, BBQ ≈ 0.19 GiB.\[15\] Scale linearly with dimension (×0.75 at 768d, ×0.5 at 512d).
- Vector disk ≈ C × (4·d + quantized bytes + graph).\[48\] For int8 at 1,024d that is about 5.2 KB per vector (floats are retained).
- Text and inverted index in Elasticsearch: assume about 10 KB per chunk (canonical text + RAGFlow's tokenised fields + positions). This is an unvalidated assumption.
- Originals O = D × average size. Assumed average 3.45 MB = 0.7 × 1.5 MB + 0.3 × 8 MB.
- Derived artefacts (page crops/images in MinIO, OCR hOCR, DuckDB snapshots): assume 0.5 × O.

### 9.3 Capacity table (P = 20, k = 2 ⇒ 40 chunks per document; 1,024d)

| Docs | Chunks | Vector RAM float / int8 / BBQ | Vector disk (int8) | ES text/index | Originals | Derived | **Total disk** |
|---|---|---|---|---|---|---|---|
| 1,000 | 40k | 0.15 / 0.04 / 0.01 GiB | 0.2 GiB | 0.4 GiB | 3.5 GB | 1.7 GB | **≈6 GB** |
| 10,000 | 400k | 1.55 / 0.41 / 0.08 GiB | 2.0 GiB | 3.8 GiB | 34.5 GB | 17 GB | **≈58 GB** |
| 50,000 | 2M | 7.7 / 2.0 / 0.38 GiB | 9.7 GiB | 19 GiB | 172 GB | 86 GB | **≈290 GB ✗** |
| 100,000 | 4M | 15.5 / 4.1 / 0.76 GiB | 19 GiB | 38 GiB | 345 GB | 172 GB | **≈580 GB ✗** |

Sensitivity: with small documents (P = 5, 1 MB average), 100k documents give 1M chunks and about 150 GB, which is feasible. With large documents (P = 50), 10k documents give 1M chunks, and int8 still fits in RAM.

**Interpretation:**
- **10k documents:** comfortable even with float vectors.
- **50k documents:** needs int8 or BBQ, plus originals moved to external or archival storage. Elasticsearch could serve originals by reference, keeping only page crops locally.
- **100k typical documents:** beyond the 267 GB disk. The plan's own example (10 MB average) already overflowed the 90 GB live budget at 10k; under the 3.45 MB assumption it fits.

### 9.4 Ingestion time (hypothetical per-unit costs, to be measured)

T ≈ Σpages_native × t_native + Σpages_scan × t_ocr + C × t_embed, with t_native ≈ 0.3–1 s/page, t_ocr ≈ 3–8 s/page, and t_embed ≈ 0.1–0.4 s per 400-token chunk for a 0.6B model on 4 cores (assumption). For comparison, Raju's 27-document benchmark measured Tesseract at 3.1 s/page on a 4-vCPU Kaggle CPU, with the author warning of ±50%.

For 10k documents (140k native pages, 60k scan pages, 400k chunks), midpoints give about 19 h + 92 h + 28 h ≈ **140 h (≈6 days continuous)**. **Scans dominate.** At 100k documents this becomes about 60 days. Hence the recommendations for progressive indexing, OCR only where the text layer fails, and running ingestion overnight in "ingest mode".

---

## 10. Promising Innovations and Validation Requirements

| Idea | Maturity | Mechanism | Validation (pass criterion) |
|---|---|---|---|
| Page-quality triage + selective reprocessing | Established parts, novel combination | Text-layer checks: chars per page, replacement-character ratio, script ratio, English/Bangla wordlist hit rate, OCR mean confidence | Triage flags ≥90% of the pages a human marks bad on 200 sampled pages, with ≤10% false alarms |
| Cross-parser agreement routing | Emerging/hypothesis | On a sampled page, compare native text with a fast OCR; CER above a threshold → escalate the whole document | Escalated set contains ≥80% of the documents where DeepDoc beats native text on span recall |
| Progressive-fidelity indexing | Hypothesis | Index tier-0 text immediately (marked "provisional"), upgrade pages later; citations pin versions | Time-to-first-searchable falls ≥5× and final recall is unchanged |
| Priority scheduler | Established (scheduling) | Priority = user request > recently accessed collections > new > backlog; budget tokens per hour | Median time-to-searchable for requested documents is under 10 min during a backlog |
| Uncertainty-gated reranking | Emerging | Confidence = top-score margin + keyword/vector overlap; rerank only the low-confidence ~20–30% | Recall@5 within 1 point of always-reranking at ≤35% of its CPU time |
| Knowledge-gap detection | Established | Log "insufficient evidence" queries, cluster them lexically, report to curators | Curators confirm ≥50% of clusters as real gaps |
| Lightweight relationship graph | Established IE | Regex/rule extraction of document codes, references, dates and entities into MySQL edge tables; "documents citing X" via SQL | Precision ≥0.9 on 100 sampled edges |
| Per-collection weight self-tuning | Established (grid search) | Choose hybrid weights and top-k per collection from the dev split | Holdout gain ≥2 points with no regression elsewhere |
| Bangla normalisation pipeline | Established | NFC, ZWJ/ZWNJ policy, digit folding (০–৯ ↔ 0–9), legacy-font detection | Exact-match recall on 50 Bangla code/number queries ≥95% |

---

## 11. Reproducible Benchmarking Methodology

**Experiments were not run in this research.** No CPU measurements exist. The user must run this procedure.

1. **Environment capture.** `lscpu` (confirm `avx2` and the absence of `avx512*`/`avx_vnni` in the flags), `docker info`, image digests, the `.env` diff, WSL `.wslconfig`, Windows power plan ("Best performance", on AC power), and ambient temperature. Log `docker stats` and CPU frequency every 5 s.
2. **Corpora:**
   - **English parsing:** 40 public PDFs (reports, papers, forms) + 20 scans produced by printing and scanning them, or by synthetic degradation (blur, skew, JPEG).
   - **Bangla:** 20 Bangla/mixed documents (government notices, news PDFs, scanned pages), including at least 5 with legacy fonts. Hand-transcribe 30 pages as ground truth.
   - **Retrieval:** the plan's 100-document, 150-question set, plus a Bangla slice of at least 40 questions. Optionally use the MIRACL-bn dev queries over a 20k-passage subsample to sanity-check embeddings.
3. **Parsing metrics:** CER/WER per page (English, Bangla), table TEDS on 30 tables, reading-order errors, pages per hour, and peak RSS per parser.
4. **Embedding metrics:** recall@5/10, nDCG@10 and MRR on English and Bangla, separately. Also chunks/s at batch 8/16/32 (cold, then after 10 minutes of sustained load), peak RSS, and index size.
5. **Retrieval configurations:** A (native), B (+routing), C (+chunking), D (+weights/routing), E (+gated rerank). Use a paired bootstrap over questions (10,000 resamples) and report 95% CIs.
6. **Security tests:**
   - 10 permission-restricted questions × every access path in §8.4.
   - Revocation mid-session (the next call must fail).
   - An empty-scope request (RAGFlow must not be called).
   - `document_ids=[]` behaviour probed directly against RAGFlow on a test tenant.
   - Metadata-filter prefiltering verified by planting a restricted chunk that is the best lexical *and* vector match.
7. **Latency:** warm p50/p95 over 200 queries at concurrency 1 and 3, retrieval only.
8. **Reporting:** a CSV per run plus a manifest of configuration hashes. All scripts live in the repository; reruns must reproduce results within ±5%.

---

## 12. Prioritized Development Roadmap

| Milestone | Scope | Days (focused) |
|---|---|---|
| M0 | Clone the v1.1.0 tag, diff the fork, confirm `STACK_VERSION`/ClickHouse/ports, harden `.env`, build the 11 GB profile, and run the benchmark harness skeleton | 3–5 |
| M1 | Gateway: identity, policy store, scope intersection, empty-scope guard, first verified citation; leakage tests | 5–8 |
| M2 | Ingestion manifest, probe/router, tiers 0–2, quality gate, idempotency/versioning | 5–9 |
| M2b | Bangla path: script detection, Tesseract `ben+eng`, normalisation, Bangla eval slice; Qwen3 vs BGE-M3 decision | 3–5 |
| M3 | Chunking policies, contextual headers, parent-child, weight tuning, Elasticsearch 8.19 int8/BBQ test | 4–7 |
| M4 | MCP tools (local), `verify_quote`, viewer with crops, export policy, audit | 4–7 |
| M5 | Scale steps (1k → 10k), DuckDB aggregates, progressive indexing, backup/restore drill | 3–6 |
| M6 (optional) | Remote MCP: tunnel + OAuth 2.1, provider-specific export rights | 1–3 |
| **Total** | | **28–48 days** |

---

## 13. Revised, Consolidated Implementation Plan

1. **Baseline (ADOPT).**
   - RAGFlow v1.1.0 tag only.
   - `DEVICE=cpu`, `DOC_ENGINE=elasticsearch`, `RAGFLOW_INGESTOR_CONCURRENT_WORKERS=1`, `RAGFLOW_INGESTOR_PAGE_CONCURRENCY=1` (the latter may rise to 2 in ingest mode if measured RSS allows).
   - `ENABLE_REGISTER=0`, a new admin password, `RAGFLOW_CONNECTOR_KEY` set, native MCP off, agents/canvas unused, no published internal ports.
   - The reference stack and the fork stack never run together.
2. **Elasticsearch (EXPERIMENT → ADOPT).** Confirm the version at the tag. Test 8.19.x with explicit `int8_hnsw` on a copy; move to `bbq_hnsw` only if recall@5 drops by ≤1 point. Keep `vm.max_map_count=262144` and disable swapping for Elasticsearch.\[49\]
3. **Embedding (ADOPT baseline).** Qwen3-Embedding-0.6B through whichever of TEI-cpu or Ollama is faster at equal recall. Run the BGE-M3 Bangla bake-off in M2b.
4. **Ingestion (ADOPT).** Manifest states as in §6; tiered routing as in §4; page quality classes; selective reprocessing; content-hash embedding cache; tombstone deletes; atomic active-version switch.
5. **Chunking (ADOPT).** The plan's sizes, measured in model tokens; contextual headers on the search representation; parent-child for long documents; tables as row groups plus DuckDB.
6. **Retrieval (ADOPT).** The rule router in §5.3; 10–20 candidates → 4–6; sufficiency check; gated rerank (EXPERIMENT).
7. **Citations (ADOPT).** Evidence records, normalised quote verification, version pinning, `verify_quote` tool, server-rendered crops.
8. **Security (ADOPT).** Embedded grants with deny-overrides; `acl_tag` metadata conditions plus post-filter; checks at all four enforcement points; short-lived tokens; quotas; redacted audit.
9. **MCP (ADOPT local; EXPERIMENT remote).** Tools: `search`, `fetch`, `get_context`, `compare_documents`, `aggregate_table`, `list_collections`, `verify_quote` — all read-only, all gateway-mediated.
10. **Release gates.** The plan's gates (zero unauthorised disclosures; ≥95% indexed; ≥36/40 with a correct span in the top 5; ≥95/100 citations correct; warm p95 ≤5 s; restore proven), **plus**:
    - Bangla slice ≥75% correct span in the top 5 (initial target; revise after the first measurement).
    - Zero quote-verification bypasses.
    - Sustained 8-hour ingest run without OOM-kills.
11. **DEFER list.** GraphRAG/LightRAG/knowledge compilation, local generation, LLM contextual chunking, proposition indexing, VLM parsing, OpenFGA. Revisit with a GPU or more than 32 GB of RAM.

---

## 14. Verified Research References and Official Sources (evidence register)

| Source | Established |
|---|---|
| infiniflow/ragflow v1.1.0 release page; Security Advisories; OSV | Release, commit, advisories and affected ranges |
| RAGFlow `docker/.env` (`main`), Configuration, HTTP API, MCP and Native Go MCP docs; issues #20826, #8989; PRs #14140, #19996, #22228 | Defaults, STACK_VERSION conflict, retrieval parameters, MCP modes, tokenizer limits |
| Intel ARK i5-10210U | AVX2 only, 15 W |
| Elastic dense_vector, kNN tuning and language-analyzer docs; Elastic Search Labs | Quantization defaults and RAM; Bengali analyzer |
| Qwen3-Embedding (arXiv 2506.05176), BGE-M3 / M3-Embedding (arXiv 2402.03216) MIRACL tables, EmbeddingGemma card (arXiv 2509.20354) | Embedding scores and licences |
| PaddleOCR #17776 and PaddleOCR-VL-1.5 model card; Surya model card; Docling Technical Report (arXiv 2408.09869); MinerU licence summaries; community CPU OCR benchmarks (secondary) | Bengali OCR support, licences, CPU costs |
| MCP Authorization spec 2025-11-25 and the 2026-07-28 revision; Keycloak MCP guide | OAuth requirements |

---

## Caveats

- **Not verified:** the fork's contents; `STACK_VERSION`, mappings and retrieval API wording at the exact v1.1.0 tag; DeepDoc's Bengali OCR capability; Qwen3-Embedding's Bengali retrieval quality; CPU latency of every model on the i5-10210U; resource use of OpenFGA, Cedar, Keycloak and ClickHouse under this workload.
- **Secondary sources:** several licence and benchmark facts (MinerU licence history, OCR benchmarks) come from third-party summaries. Re-check the primary LICENSE files before deployment.
- **Estimates:** all capacity and time figures are formula-based estimates with stated assumptions, not measurements. Ingestion time in particular could be off by 2–3× in either direction.
- **Fast-moving areas:** ChatGPT and Claude connector eligibility and the MCP spec changed several times in 2026. Verify against your accounts before committing to remote access.

## Sources

1. [Deploy & Host RAGFlow MCP](https://railway.com/deploy/ragflow-mcp--deploy-ragflow-mcp-server)
2. [ragflow/docs/develop/mcp/launch\_mcp\_server.md at main · infiniflow/ragflow · GitHub](https://github.com/infiniflow/ragflow/blob/main/docs/develop/mcp/launch_mcp_server.md)
3. [HTTP API](https://ragflow.io/docs/http_api_reference)
4. [Security Advisories · infiniflow/ragflow · GitHub](https://github.com/infiniflow/ragflow/security/advisories)
5. [Server-Side Template Injection in Prompt Generator leads to Remote Code Execution · Advisory · infiniflow/ragflow · GitHub](https://github.com/infiniflow/ragflow/security/advisories/GHSA-wpg4-h5g2-jxm6)
6. [OSV - Open Source Vulnerabilities](https://osv.dev/vulnerability/CVE-2026-119337)
7. [CVE-2026-24770: RAGFlow Affected by Zip Slip Remote Code Execution (RCE) in…](https://vulnerable.now/CVE-2026-24770)
8. [Release v1.1.0 · infiniflow/ragflow](https://github.com/infiniflow/ragflow/releases/tag/v1.1.0)
9. [infiniflow/ragflow on Docker Hub](https://releasealert.dev/dockerhub/infiniflow/ragflow)
10. [GHSA-cfjj-2hf7-hpvc: RAGFlow 0.26.0 before 0.27.3 contains…](https://echelongraph.io/pulse/vendor-advisories/github/GHSA-cfjj-2hf7-hpvc)
11. [ragflow v1.1.0 Release Notes](https://starstruk.ai/repository/infiniflow/ragflow/release/v1.1.0)
12. [ragflow/docker/README.md at main · infiniflow/ragflow · GitHub](https://github.com/infiniflow/ragflow/blob/main/docker/README.md)
13. [ragflow/docker/.env at main · infiniflow/ragflow](https://github.com/infiniflow/ragflow/blob/main/docker/.env)
14. [Configuration](https://ragflow.io/docs/configurations)
15. [Hybrid Retrieval on One Box: Cheap and Better](https://shamspias.com/posts/2026/08/many-retrievers-one-box/)
16. [\[Question\]: Search Failure Due to Tokenizer Splitting Keywords · Issue #8989 · infiniflow/ragflow · GitHub](https://github.com/infiniflow/ragflow/issues/8989)
17. [Multilingual Search Tokenization](https://app.dosu.dev/49f9a533-7254-4314-b3e9-a7313bc58cc8/documents/62a45ab8-fd43-4472-930f-ba056ecca14e)
18. [\[Feature Request\]: Russian (Cyrillic) keyword search: case folding and stemming in the Go/C++ analyzer · Issue #20826 · infiniflow/ragflow · GitHub](https://github.com/infiniflow/ragflow/issues/20826)
19. [feat: add native Dutch language support for BM25 tokenization by rwb-truelime · Pull Request #14140 · infiniflow/ragflow · GitHub](https://github.com/infiniflow/ragflow/pull/14140)
20. [Language, Harmony, and Unpacking—A Year in the Life of a Search Nerd](https://diff.wikimedia.org/2023/04/28/language-harmony-and-unpacking-a-year-in-the-life-of-a-search-nerd/)
21. [elasticsearch/docs/reference/analysis/analyzers/lang-analyzer.asciidoc at master · elastic/elasticsearch · GitHub](https://github.com/elastic/elasticsearch/blob/master/docs/reference/analysis/analyzers/lang-analyzer.asciidoc)
22. [Authorization - Model Context Protocol](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
23. [Model Context Protocol](https://en.wikipedia.org/wiki/Model_Context_Protocol)
24. [Authorization in MCP](https://landing.complexqa.com/en/wiki/mcp/mcp-authorization)
25. [GitHub - imohammedali101/bangla\_ocr · GitHub](https://github.com/imohammedali101/bangla_ocr)
26. [The best open source OCR engines in 2026, licence fine print included - Guides - Holofin](https://holofin.ai/guides/best-open-source-ocr-engines/)
27. [feat(ocr): read Bengali, opt-in like Devanagari by zamansheikh · Pull Request #8 · xevrion/gyotaku · GitHub](https://github.com/xevrion/gyotaku/pull/8)
28. [Add Bengali (Bangla) language support to PaddleOCR · PaddlePaddle/PaddleOCR · Discussion #17776 · GitHub](https://github.com/PaddlePaddle/PaddleOCR/discussions/17776)
29. [PaddleOCR vs EasyOCR, Tesseract, Docling, MinerU (2026)](https://paddleocr.dev/compare)
30. [MinerU Review: Pricing, Pros and Cons](https://www.francisokafor.com/tools/mineru)
31. [datalab-to/surya-ocr-2.5 · Hugging Face](https://huggingface.co/datalab-to/surya-ocr-2.5)
32. [GitHub - datalab-to/surya: OCR, layout analysis, reading order, table recognition in 90+ languages · GitHub](https://github.com/datalab-to/surya)
33. [Qwen3 Embedding: Advancing Text ...](https://www.arxiv.org/pdf/2506.05176v2)
34. [GitHub - QwenLM/Qwen3-Embedding · GitHub](https://github.com/QwenLM/Qwen3-Embedding)
35. [google/embeddinggemma-300m · Hugging Face](https://huggingface.co/google/embeddinggemma-300m)
36. [Best Embedding Models 2026: 12 for RAG, Priced From \$0.02](https://www.ayautomate.com/blog/best-embedding-models)
37. [EmbeddingGemma model overview - Gemma Docs](https://ai.google.dev/gemma/docs/embeddinggemma)
38. [Nemotron 3.5 Embed and Rerank: Open State-of-the-Art Models for Multimodal and Multilingual Retrieval](https://arxiv.org/pdf/2612.02850)
39. [Optimize approximate kNN search performance and accuracy](https://www.elastic.co/docs/solutions/search/vector/knn/optimize-performance-accuracy)
40. [fix(infinity): refresh language-specific full-text indexes by ZKunZhang · Pull Request #22228 · infiniflow/ragflow · GitHub](https://github.com/infiniflow/ragflow/pull/22228)
41. [HTTP API](https://ragflow.io/docs/v1.0.0-rc1/http_api_reference)
42. [HTTP API](https://ragflow.docs-hub.com/docs/v0.20.5/http_api_reference/)
43. [RAGFlow MCP Server for Claude - DeepDoc Dataset Retrieval for RAG — HeyClaude](https://heyclau.de/entry/mcp/ragflow-mcp-server)
44. [Integrating with Model Context Protocol (MCP) - Keycloak](https://www.keycloak.org/securing-apps/mcp-authz-server)
45. [ChatGPT Developer Mode: How to Turn It On, What It Unlocks](https://pozy.ai/blog/chatgpt-developer-mode)
46. [OpenAI ChatGPT setup and configuration](https://help.boomi.com/docs/Atomsphere/Connect/MCPSetup/Connect_chatgpt_setup)
47. [ChatGPT Connectors: The Complete App Integration List (2026)](https://www.usecarly.com/blog/chatgpt-connectors/)
48. [Sizing Elasticsearch for Search - by Michael B. Cizmar](https://plaigroundaiadvisory.substack.com/p/sizing-elasticsearch-for-search)
49. [Quickstart](https://ragflow.io/docs/)
