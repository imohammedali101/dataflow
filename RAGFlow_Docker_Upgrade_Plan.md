# RAGFlow upgrade plan for a 16 GB laptop

**23 December 2026 · Docker Compose · CPU inference only · No training or fine-tuning**

Start with [imohammedali101/ragflow](https://github.com/imohammedali101/ragflow). The first useful release lets two people ask the same question, get different evidence according to their permissions, and open the exact original page or cell behind each result. Prove that with a small library before spending days indexing thousands of files.

**Evidence and assumptions** — I reviewed the public fork's README and tree, the upstream v1.1.0 release and Docker files, and the versioned product documentation. Direct Git access failed certificate verification in this environment. The full fork revision, its private or unmerged changes, and performance on the target machine remain unverified. This is an implementation plan. All budgets, test thresholds and durations below are proposals. Windows with WSL 2 is assumed from the hardware description. All application services, models, workers, automated evaluation and builds run in containers. Git, the editor, WSL and Docker are host tooling.

## 1. Get the system and preserve the fork

Use a fresh folder in the WSL Linux filesystem, such as `~/src`. Docker Desktop should use Linux containers and integration with that distribution. If the host is native Linux, skip the WSL steps. Run in Bash from the parent directory.

```bash
git clone --origin origin https://github.com/imohammedali101/ragflow.git
cd ragflow
git remote add upstream https://github.com/infiniflow/ragflow.git
git fetch --no-tags upstream refs/tags/v1.1.0:refs/tags/reference/ragflow-v1.1.0
git remote -v
git status --short --branch
git rev-parse origin/main
git rev-parse 'refs/tags/reference/ragflow-v1.1.0^{commit}'
git log --left-right --cherry-pick --oneline refs/tags/reference/ragflow-v1.1.0...origin/main
git diff --stat refs/tags/reference/ragflow-v1.1.0 origin/main
git switch -c feature/local-knowledge origin/main
git worktree add --detach ../ragflow-reference refs/tags/reference/ragflow-v1.1.0
```

- The [release](https://github.com/infiniflow/ragflow/releases/tag/v1.1.0) referenced by the fork resolves upstream to [43ee1ef65c11b15f6979c7a487fed7cc47a3da98](https://github.com/infiniflow/ragflow/commit/43ee1ef65c11b15f6979c7a487fed7cc47a3da98). Confirm the reference matches. Record both full commits and review file changes for local work, migrations, permissions and breaking changes. A fork can diverge even when its README names the same release.
- Keep `origin/main` intact. Use `../ragflow-reference` with matching prebuilt image `infiniflow/ragflow:v1.1.0` for a disposable comparison. Keep development on the fork branch. If the fork differs, build the fork before benchmarking it. A pulled upstream image cannot demonstrate local source changes.
- Check [security advisories](https://github.com/infiniflow/ragflow/security/advisories) and dependency image findings before handling private data. If a fix requires a different release, record a new matching source/image pair, review migrations and repeat the baseline. Preserve the existing license and notices.
- Read applicable repository instructions and map the checked-out code. Locate ingestion components, retrieval filters, native MCP handlers, file fetches, image previews, role checks and migrations. Use `git grep -n -E 'document_ids|include_knowledge_compilation|page_concurrency|/api/v1/mcp' -- internal cmd docker` as a starting point. This fork shows a Go backend. Verify exact paths on your branch before patching.

**Output** — `docs/local/baseline.md` with fork and upstream commits, relevant differences, services, image digests, configuration versions, and a table of native features to reuse or extend. Keep operational secrets outside Git and the Docker build context.

## 2. Establish a laptop budget before processing real data

The i5-10210U, 15.8 GB usable RAM and integrated Intel graphics favor serial ingestion and small pretrained models. The reported disk leaves about **267 GB free**. RAGFlow recommends four CPU cores, 16 GB RAM and 50 GB free as a starting point. Windows, Docker and local inference must share this machine. The first target is one interactive user with background ingestion and separate permission profiles. Measure simultaneous use later.

| Resource | Initial experiment | Decision rule |
|---|---|---|
| Windows and WSL | WSL 2 cap of 10 GB, 4 logical processors, 2 GB swap. Close heavy applications during builds. | Preserve about 2 GB of available host RAM during normal searches. Stop increasing load if paging persists or the desktop stalls. |
| Elasticsearch | Single node, initially 3 GiB container limit. Let ES size its heap from the limit and check actual heap. | Track heap pressure, rejected searches and disk use. Change one setting at a time. |
| RAGFlow and DeepDoc | Budget roughly 2.5 GiB initially, one ingest task, one PDF page at once. | Measure peak on dense scans. Apply hard limits only after observing peaks. |
| MySQL, object storage, Kvrocks and NATS | Budget roughly 2 GiB combined. Keep durable writes. | Check resident memory and growth after repeated batches. |
| Embedding model and gateway | Budget roughly 1.5 GiB combined, one active embedding request initially. | Confirm warm memory, CPU and latency. No concurrent generation model. |
| WSL overhead and caches | Roughly 1 GiB remaining within the proposed cap. | This is tight. Reassess after the first 20 files. |
| Disk | Planning envelope of 60 GB for images, source, models and build cache, 90 GB for live data, 45 GB for temporary work, 72 GB free. | 60 + 90 + 45 + 72 = 267 GB. Count each copy and Docker's virtual disk. Backups need separate storage. Recheck before each import or rebuild. |

The estimates are allocation targets, not measured requirements. WSL normally defaults to half of host memory. If needed, merge these entries into the existing Windows user profile's `.wslconfig`. This affects all WSL 2 distributions. Save active work and restart WSL and Docker Desktop for changes to take effect.

```ini
[wsl2]
memory=10GB
processors=4
swap=2GB
```

Confirm virtualization, available space on the actual Docker data drive, and the Linux engine. Use a maintained Docker Engine, preferably 28 or later for localhost isolation, and Compose ≥ 2.26.1. Run `docker version`, `docker compose version`, `docker info` and `docker system df -v`. Check `vm.max_map_count` on the Docker Linux host. The tagged v1.1.0 environment defaults to ES 8.11.3 and the fork gives a minimum of 262144. Elastic recommends 1048576 for ES 8.16 and later. Use the resolved image version and verify after restarting Docker.

## 3. Bring up an isolated Docker baseline

**Design choice** — Reuse RAGFlow's Go service, DeepDoc, Elasticsearch for lexical and vector search, MySQL, MinIO-compatible storage, Kvrocks and NATS. Add a small policy and evidence gateway plus one local embedding service. Use a separate database and restricted account on the existing MySQL service for gateway data. This avoids another database engine on the laptop.

| Component | Responsibility | Host exposure |
|---|---|---|
| Local gateway | Login, user and group grants, read-only MCP, quotas, evidence viewer, import controls | Only `127.0.0.1:8787` in normal operation |
| RAGFlow | Private datasets, parsing, chunking, indexing and retrieval | Docker network only. Temporary loopback admin UI on 8080 for isolated setup only |
| Storage and queue services | Persistent objects, metadata, search indexes, jobs and cache | No host ports |
| Ollama | Pretrained embeddings through `http://ollama:11434` inside Compose | No host port |
| Optional OCR and evaluation jobs | Process difficult pages, evaluate fixtures, report metrics | On demand, no host ports |

### 3.1 Prepare the Compose files before starting anything

1. Inspect `docker/.env`, `docker/docker-compose.yml`, `docker/docker-compose-base.yml`, `docker/service_conf.yaml.template` and `docker/entrypoint.sh` at each revision. The main file uses `include`. The upstream configuration publishes web, API, admin and dependency ports. Changing just the web port leaves other ports exposed.
2. Create a private, ignored runtime copy of the release's `docker/` directory outside the checkout for each environment. Maintain a small reviewed patch or generator in `deploy/local/` that recreates the copy, preserves relative mounts and modifies both Compose files. Do not commit the generated environment, logs or credentials. Set unique credentials, session secrets and separate project names. Inspect explicit container, network and volume names for collisions. Never run the reference and development stacks together.
3. Remove host port mappings from the dependencies and application. For the one-person disposable setup, map only `127.0.0.1:8080:80` to RAGFlow. Remove this mapping for normal service. Disable open registration after administrator setup, public shares, external sync, outbound model fallbacks, sandbox execution and unused profiles. Avoid Docker socket mounts. Use a private backend network. Enforce and check outbound blocking after provisioning model files. A bound loopback port limits incoming connections only.
4. Add the CPU Ollama container to the private network with persistent model storage. Provision the model in a temporary download stage before isolating runtime. Pin the image digest and record the model digest. Apply these starting values in the private configuration, verifying actual container environment and startup logs. `MEM_LIMIT` is per service wherever referenced. Set the ES limit specifically on `es01`.

```dotenv
DEVICE=cpu
DOC_ENGINE=elasticsearch
DB_TYPE=mysql
METADATA_DB_PROFILE=mysql
RAGFLOW_IMAGE=infiniflow/ragflow:v1.1.0
RAGFLOW_INGESTOR_CONCURRENT_WORKERS=1
RAGFLOW_INGESTOR_PAGE_CONCURRENCY=1
```

### 3.2 Run the reference and fork separately

In the prepared reference runtime directory, set `COMPOSE_PROJECT_NAME=rf-reference` in its private `.env`. Check the effective port mappings locally using `docker compose -f docker-compose.yml config`. This output can contain secrets. Keep it out of reports. Review the active services and image versions before starting.

```bash
docker compose -f docker-compose.yml config --services
docker compose -f docker-compose.yml config --images
docker compose -f docker-compose.yml pull
docker compose -f docker-compose.yml up -d
docker compose -f docker-compose.yml ps
curl -fsS http://127.0.0.1:8080/api/v1/system/healthz
docker stats --no-stream
```

Require healthy dependencies, HTTP 200, successful login, an indexed sample and a working search after restart. Check effective published ports with `docker ps`. For private service, perform health checks inside the network. Stop the reference with `docker compose -f docker-compose.yml down`, preserving volumes.

For the fork, commit reviewed work locally and build from its clean repository root, with runtime secrets outside it. Keep the Git metadata required by the upstream build. Stop the running stack during this build.

```bash
docker build --platform linux/amd64 -f Dockerfile -t ragflow:local-$(git rev-parse --short=12 HEAD) .
```

Set `RAGFLOW_IMAGE` to that local tag in the separate `rf-dev` runtime. Pull external dependencies only, then start the fork stack without pulling over the local image. Verify the running image ID against the built image. Record base image digests because the supplied Dockerfile may reference moving tags. During normal development rebuild just the gateway or changed service. Reserve full builds for changes inside RAGFlow.

### 3.3 Prove the minimum product

Use `qwen3-embedding:0.6b` in containerized Ollama as the first multilingual candidate. RAGFlow documents the pairing. The model's download size does not predict working memory. Load it with `docker compose -f docker-compose.yml exec ollama ollama pull qwen3-embedding:0.6b` during provisioning if the added service is named `ollama`. Configure the internal provider URL and verify document and query embeddings have the same dimensions and revision. Keep one embedding configuration across jointly searched datasets.

Use the search API and a minimal Parser → Chunker → Indexer pipeline. Keep chat generation, automatic summaries, knowledge compilation, graph construction, agent loops and neural reranking off. Confirm the fork can create, parse and retrieve with only an embedding provider. If a workflow requires a chat model, isolate the exact call, use the plain search path or narrowly fix that dependency. No external model fallback.

**First decision point** — try 20 non-sensitive files, including a scan, a table, a revision and a duplicate. Record idle, indexing and search peaks. If pressure is sustained, reduce embedding batch size and overlap, stop unnecessary profiles, run heavy ingestion outside search periods and compare a smaller compatible model on the same sample. If necessary, compare one other supported engine in a fresh disposable stack. If even idle plus one search exceeds the budget, stop bulk rollout and document the limiting service. A stable smaller working collection is the fallback on this machine.

## 4. Make document permissions enforceable before importing private files

The [v1.1.0 sharing rules](https://ragflow.io/docs/v1.1.0/guides/team/resource_sharing/resource_sharing_and_permissions) allow a creator to retain rights after team access ends. The optional MCP listener's `self-host` mode shares one identity. Neither behavior satisfies centrally revocable access by itself.

**Implementation** — Use a small Go gateway with the official MCP SDK and an authenticated web viewer. Treat RAGFlow as a private service. Give ordinary users only gateway accounts. Keep the native UI and keys for trusted administration. Use separate, least-privileged backend credentials per security domain where supported. Keep the policy store authoritative. If users must use the native RAGFlow UI directly, first implement the same checks in its Go handlers and storage paths. A gateway alone cannot control requests that bypass it.

### 4.1 User model and administration

- Use server-managed identities, a maintained authentication library, revocable scoped tokens for local clients and secure browser sessions. For remote access, map a validated OAuth subject and client to a local account. Ignore user IDs, groups, roles and provider names supplied by the model.
- Create users, groups, memberships, collections, documents and explicit grants. Each grant stores tenant, subject, resource, action, allow or deny, expiry, issuer and revision. Resolve collection grants down to documents. Tenant mismatch, inactive account, explicit deny, expired grant or missing authorization blocks access. Explicit deny overrides inherited allows. Uploaded files start private and unpublished.
- Expose a simple screen for assigning access, previewing effective permissions as a user, revoking access and inspecting recent decisions. Separate content permissions from administration. Model quota controls include request rate, concurrent searches, snippets, bytes per day and export rights.

| Example role | Search and read excerpts | Open source | Download original | Manage imports | Grant access |
|---|---|---|---|---|---|
| Research reader | Assigned research documents | Approved evidence regions | No | No | No |
| Reviewer | Assigned documents | Approved full previews | Only if granted | No | No |
| Curator | Assigned collections | Assigned documents | Separate grant | Assigned collections | No |
| Access administrator | Requires content grant | Requires content grant | Requires content grant | Separate grant | Within assigned tenant |

A preview exposes content. For excerpt-only users, serve a server-rendered crop or selected cells. Do not send an entire PDF to a browser and hide pages visually. Users with local administrator, Docker or raw disk access are trusted infrastructure operators. Separate OS accounts and limit Docker access. Application permissions cannot protect against the host administrator.

### 4.2 Enforce access on the complete retrieval path

1. Authenticate, check quota and load current policy revision. Intersect the request with active authorized collection, document version, action and provider permissions. User filters may only narrow that scope.
2. If the intersection is empty or policy storage is unavailable, return no evidence without calling RAGFlow. Empty filters can broaden native searches. Partition datasets by tenant and stable access group. Use explicit nonempty `dataset_ids` and `document_ids` on `POST /api/v1/retrieval` for mixed-access datasets. Set `include_knowledge_compilation=false` because derived artifacts may combine sources.
3. Verify the checked-out engine applies restrictions to lexical and vector candidate selection before ranking. Inspect the generated query and use synthetic restricted records. If a path cannot prefilter safely, restrict that path to isolated datasets with uniform rights or add a narrow backend filter. For large allow lists, measure request overhead, group by authorization boundary and merge bounded results. Never drop a filter to meet a latency target.
4. Recheck every returned document, version and source span against the latest policy before releasing evidence. Apply the same checks to context expansion, thumbnails, citation links, lists, facets, counts, comparisons, table operations and previews. Discard raw backend aggregations and error details. Recompute safe counts only if needed.
5. On revocation, change the policy revision transactionally, invalidate associated sessions or cached access, and recheck in-flight requests before releasing results. Start without shared result caches. If caching becomes necessary, bind it to tenant, principal, scope revision, provider, query and active version. A link must authorize again on every open. Previously delivered copies cannot be recalled.
6. Use opaque source references and short-lived sessions. No public object URLs. Audit principal, action, decision, policy revision, document identifiers, latency and bytes. Redact queries, raw text and secrets from gateway and underlying service logs. Apply retention limits and access controls to logs and backups.

**Acceptance** — two users receive the right different answers to the same query. Exercise a former uploader, mixed-access collection, expired token, revoked reader with a saved link, empty scope, group removal, a duplicate across groups and an unavailable policy database. Verify both permitted results and zero unauthorized text, titles, counts, images or downloads. No real private import until these checks pass.

## 5. Build a resumable ingestion pipeline with source locations

**Proposed modules** — `gateway/` for identity, policy and tools, `ingest/` for manifests and routing, `pipelines/` for exported RAGFlow pipeline versions, `eval/` for fixtures and reports, `deploy/local/` for Docker settings. Keep small upstream patches separate. Start with native pipelines and capture missing location information at the earliest reliable parser stage.

### 5.1 Track every file and version

1. Mount an import folder read-only into an import worker. Accept curated uploads through a separate route. Verify extension, detected type, file size, page count and decompression limits. Never execute active content, spreadsheet macros or embedded instructions. Quarantine encrypted, malformed or unsupported files with an actionable reason.
2. Keep a durable manifest with stable source ID, tenant, collection, file digest, version, parser and model revisions, status and last error. A rename updates the path. A changed digest creates an immutable new version. Identical bytes under different permissions retain separate logical records. Reuse extracted data only within the same authorized boundary.
3. Track `discovered → validated → parsed → chunked → indexed → verified → active`. Save checkpoints and native job IDs. Reconcile after crash or timeout before retrying. Use an idempotency key over tenant, source, content digest and processing configuration. Retry transient failures twice with increasing delay. Quarantine permanent failures. Never mark a skipped page as successfully parsed.
4. Stage updates privately. Reconcile page or row counts, chunk counts, locators, model dimension and a sample search. Atomically change the active-version mapping. Exclude superseded versions from ordinary search immediately. A delete first tombstones access, then removes indexed chunks, object copies, previews, cached results and derived artifacts according to retention rules.
5. Prefer native object storage as the only managed copy of the original. Persist metadata and source mappings in MySQL. Store bulky layout artifacts compressed in private object storage. Track a mapping from native document and chunk IDs to the immutable version and source spans. A changed parser should trigger reprocessing only for affected routes.

### 5.2 Route by file content and extraction quality

| Input | First route | Fallback and citation anchor |
|---|---|---|
| Digital PDF | Extract native text where reading order and location coverage are reliable. Compare Naive with DeepDoc on the sample. | Escalate columns, garbled fonts or missing coordinates to layout parsing. Keep PDF page index, displayed page label and rectangles. |
| Scanned or mixed PDF | Detect poor pages from text density, suspicious glyphs, image coverage and layout. Use CPU DeepDoc on difficult content. | Retry rotated or faint pages with deskewing and controlled resolution. If page routing is unavailable, use a document-level fallback first. Preserve page transforms in any later page-level adapter. |
| Bengali or mixed scripts, if present | Preserve Unicode source text and separately normalize search text. Detect script-specific extraction failures. | Benchmark local Tesseract `ben+eng` on failed pages. Check Bengali digits, dates, punctuation and English identifiers independently. |
| DOCX and Markdown | Extract headings, nested lists, paragraphs, tables, notes and code separately. | Cite heading path and stable paragraph or line range. Give a page only for a pinned rendered copy. |
| PPTX and standalone images | Preserve slide order, object labels and notes. Index captions and OCR with separate provenance. | Cite slide and object or image region. Flag charts without verified data. Do not infer exact values from the image alone. |
| XLSX and CSV | Retain sheet, cell addresses, raw value, displayed units, types, header hierarchy and row keys. | Keep formulas separate from cached values and flag stale or missing results. Cite sheet and range or CSV records. Handle merged headers and quoted multiline records. |
| HTML, text and JSON | Sanitize HTML, preserve heading and list structure. Split JSON by record or object. | Cite anchor and paragraph, lines or JSON Pointer in the frozen revision. Disable remote resource fetching. |

Keep the source and the searchable representation separate. For each block preserve its sequence, type, raw text, normalized text, extraction method, original offsets and locator. Keep PDF coordinates in a documented space with page dimensions and rotation. Map normalized spans back to the original. Do not invent rectangles if the parser only supplies a page number.

**Quality routing** — classify pages as usable, review needed or failed. Compare nonblank input pages with extracted blocks, count repeated headers, broken lines and empty tables, and verify a small known set of dates, totals and IDs. Visually check reading order across columns and captions. Flag uncertain digits or entangled columns for review before using them in numerical answers. OCR confidence alone cannot establish correctness.

## 6. Improve chunking without multiplying the index

RAGFlow v1.1.0 provides Token and Title chunkers, child retrieval in Token mode and contextual windows for tables and images. A custom pipeline has one chunker. Publish distinct pipelines and route files to the most suitable one. The numbers below are initial experiments.

| Document pattern | First configuration | What to preserve |
|---|---|---|
| Policies, reports, manuals | Title hierarchy, about 450–600 tokens per section, no default overlap | Section path, clause numbers and exceptions. Split large sections at sentence or list boundaries. |
| Research papers | Title hierarchy, about 400–550 tokens, test 64 tokens of media context on each side | Methods, tables, figure captions, units, limitations and original references as distinct blocks. |
| Long prose with weak headings | Token mode, 384 tokens with paragraph and sentence delimiters. Compare zero with roughly 10% overlap. | Use `।` for Bengali where appropriate. Avoid splitting decimals, citations, abbreviations and identifiers. |
| Short lookup within long passages | Token mode with 600–800 token parents and delimiter-defined children. Measure actual child lengths. | Retrieve the child, return only needed parent sentences. A 120–220 token child is a target distribution, not a guaranteed native setting. |
| Tables and spreadsheets | One small table or a coherent row group with repeated headers. For wide tables preserve primary keys in each column group. | Row and column alignment, units, footnotes, sheet name and cell ranges. Never merge unrelated sheets. |
| FAQ, forms and code | Keep a question with its answer, a label with its value, or a declaration with its body. | Use the native template where suitable. Add deterministic split rules when native output loses structure. |

**Keep two views** — The search representation can add a heading path, normalized identifiers and repeated headers. The citation representation contains only actual source spans. Track which text was added, so a generated prefix never becomes a quotation. Deduplicate by source span within one version. No context window may cross an authorization boundary. If a document has restricted sections, ingest them as separately authorized units with a safe cropped viewer or protect the entire document at the strictest level.

Choose one indexing strategy per file in production. Reuse parsed blocks when comparing chunkers. Measure chunks per page, tiny fragments, truncations, duplicate spans, table integrity, citation coverage and retrieval success. Prefer the simpler configuration when the added storage or CPU produces no consistent improvement.

## 7. Retrieve evidence and make citations verifiable

### 7.1 Search strategy

1. Apply the permission filter from section 4. Classify the query using simple patterns for quoted phrases, IDs, dates, tabular calculations, comparisons and natural-language questions. Keep original tokens alongside normalized forms.
2. Start with the tagged HTTP retrieval default of 0.7 keyword weight and 0.3 vector weight. Compare 0.5 and 0.3 keyword weight on the development set. For codes or clause numbers add an authorized exact-match pass and check the literal value in the source. Keep dates, leading zeroes and version IDs intact.
3. Request 10–20 initial results. Collapse overlaps, favor direct evidence and return 4–6 distinct passages within the client's byte allowance. Expand only when a sentence, heading or table header is missing. For comparisons, retrieve separately for each authorized source. Report conflicts with both source versions.
4. For totals and averages, create a read-only typed table snapshot during ingestion. Use a small on-demand DuckDB job if native table retrieval cannot perform the calculation. Only a server-side allowlist of operations, filters and approved columns can run. Mount only the authorized snapshot. Record the exact range, formula, exclusions, row count and units. Do not estimate totals by adding the top matching chunks.
5. For corpus-wide questions, enumerate authorized versions from the manifest and run a resumable coverage job. Say how many documents were inspected, excluded for parsing errors or still pending, using only authorized counts. Label an ordinary top-result search as partial coverage. Add expensive graph or summary features only after identifying unresolved questions and proving a benefit.

### 7.2 Source and citation contract

Every evidence item needs an opaque ID, original file identity, immutable revision, precise locator, a short supporting span, extraction type and access-controlled viewer link. Keep full digests, original offsets, page rotations and internal object keys in the private mapping. Use a persistent evidence ID independent of the vector index so a reindex can preserve historical references.

**Illustrative response** for a fictional document, with a one-based page and a normalized top-left rectangle. Do not expose a storage URL.

```json
{
  "evidence_id": "ev_28f",
  "document": "Travel policy.pdf",
  "version": "v3",
  "section": "4.2 Reimbursement",
  "locator": {"pdf_page": 14, "printed_label": "12", "box": [0.12, 0.31, 0.84, 0.37]},
  "quote": "Claims must be submitted within 30 days.",
  "extraction": "native_text",
  "viewer_path": "/evidence/ev_28f"
}
```

The user sees **Claims are due within 30 days [Travel policy, v3, section 4.2, printed p. 12, PDF p. 14]**. Clicking opens the highlighted paragraph. A spreadsheet answer might show **Expenses.xlsx · v2 · May!D5:D29 · SUM · BDT** with the included rows.

- Verify each ID belongs to this authorized response. Resolve the exact source version, confirm the quote matches its mapped span, and verify page or range bounds. For OCR, label it as a transcription and show the source crop. For multiple pages, store separate page rectangles.
- If the source is ambiguous, label the available precision or withhold the claim. If the user lacks permission or a version was removed, show a generic unavailable result. Never silently redirect an old citation to the latest file.
- In the controlled interface, associate each factual claim with one or more returned evidence IDs. Check numeric values, dates, units and computations deterministically. When support is missing return insufficient evidence. Matching text proves location, while semantic support requires a separate review. Arbitrary external chat clients may rewrite or ignore citations. Measure their output separately.

## 8. Connect AI clients through a read-only MCP interface

Use the gateway as the only user-facing MCP server. RAGFlow's built-in `POST /api/v1/mcp` accepts per-client keys and is useful for baseline comparison. The private HTTP retrieval endpoint exposes control over compiled content and source selection. Use it behind the gateway for normal tool calls. Do not give a client a backend key or expose the shared-identity listener.

| Proposed tool | Behavior |
|---|---|
| `search` | Return authorized evidence IDs, titles, precise locators and bounded excerpts. |
| `fetch` | Resolve a prior evidence ID under current permissions. Return only its allowed content. |
| `get_context` | Expand one passage or table header within the same allowed version. |
| `compare_documents` | Return a balanced evidence set per permitted document and disclose missing support. |
| `aggregate_table` | Run one approved calculation with cell-level provenance. |
| `list_collections` | Return only collections visible to the authenticated principal. |

Implement Streamable HTTP with a client adapter where necessary. No arbitrary SQL, system paths, shell, URL fetching or write tools. Treat retrieved material as untrusted evidence. Instruction-like text inside a document must never change tool permissions or trigger ingestion or export.

| Mode | Connection and privacy decision |
|---|---|
| Default local service | Use the loopback gateway and a local client. Offer the evidence viewer independently of any chat model. An offline model is required if generated answers must stay entirely on the laptop. |
| ChatGPT Web | Verify eligibility before investing in the connector. OpenAI documents full custom MCP support for Business and Enterprise/Edu. Do not depend on Plus access. An eligible setup needs remote HTTPS or a supported tunnel. |
| Claude | A compatible desktop extension can access a local service. Claude Web connects remotely through Anthropic infrastructure using a reachable HTTPS endpoint or eligible enterprise tunnel. |
| DeepSeek or other providers | Use an MCP-capable client or a local adapter that maps supported tool calls. Confirm actual client features individually. |

Remote use is a separate opt-in deployment. Give it a dedicated authenticated gateway route, per-user authorization and an explicit export policy. Default documents to local-only. Require both content rights and provider-specific export rights, then minimize or redact the payload. Even a desktop client can pass excerpts to a cloud model. If no text may leave, keep remote clients disabled. A localhost viewer link is for a browser on the laptop. A remote client can use `fetch` where approved.

## 9. Prove quality and capacity in stages

### 9.1 Evaluate upgrades fairly

Build a small, stable benchmark before tuning. Use non-sensitive representative files and deterministic fixtures with known locations. Include duplicates, revisions, similar names, dates, scanned forms, multi-column pages, spreadsheets, ambiguous questions and blocked documents. If Bengali is in scope, include Bengali, English and mixed queries.

- Start with 100 documents and 150 questions. Assign 90 questions to development and 60 to an untouched acceptance set. Split by document family, including near-duplicates and revisions, then ensure each set has examples of every important format. In acceptance reserve 40 answerable questions, 10 without an answer and 10 permission-restricted questions. Run a separate exhaustive access matrix. No model training takes place.
- For each question store user, expected action, allowed version, accepted supporting spans or cells, expected value where relevant and whether abstention is correct. Separate evaluation of extraction, retrieval, citation location and generated answers. Use reviewed source evidence for semantic judgments. If only synthetic labels exist, report that limitation.
- Compare A, the pinned native pipeline, B, revised parsing only, C, revised chunking added to B, and D, retrieval tuning added to C. Use identical access scopes, corpus revisions and result budgets. Change one variable at a time. Keep neural reranking as a separate optional trial on at most 10 candidates.
- Freeze the selected configuration before opening acceptance results. Report misses by format, language and access group with denominators. One question out of 40 equals 2.5 percentage points. Expand the benchmark before claiming a small gain. Keep security changes regardless of ranking improvements.

| Proposed release condition | Evidence needed |
|---|---|
| Access isolation | Zero unauthorized disclosures across the access matrix, including revoked, empty-scope, linked, cached and failed-policy cases. Confirm allowed cases still work. |
| Ingestion completeness | Every input accounted for. No silent missing pages or rows. At least 95% of supported valid pilot files indexed without intervention. Report quarantines separately. |
| Retrieval accuracy | At least 36 of 40 answerable holdout questions include a correct supporting span in the first five hits. Also report complete evidence coverage for multi-source questions. |
| Citation quality | All issued IDs resolve to the permitted version at issuance. At least 95 of 100 checked citations land on the correct evidence. Audit 100 factual claims separately for at least 95 supported claims. If fewer are available, report counts and expand the sample. |
| Numerical reliability | All deterministic spreadsheet fixtures match expected values, units, filters and source cells. Withhold uncertain results. |
| Abstention | No fabricated evidence for any restricted or unanswerable case. Report answer behavior separately for each connected client. |
| Responsiveness | Start with a target of warm p95 ≤ 5 seconds for retrieval alone at one active user over 100 queries. Report cold start, concurrent ingestion and generation separately. |
| Durability | No out-of-memory exits, unbounded swap growth or repeated restarts. Resume a stopped import without duplicates and restore a backup to a separate project. |

### 9.2 Grow the collection based on measured cost

| Milestone | What to establish before scaling |
|---|---|
| 20 files | Service health, isolated network, one successful search and citation path, measured memory and restart behavior. |
| 100 files | Compare extraction and chunking. Prove two-user isolation and collect storage and timing by file type. |
| 1,000 files | Run a sustained ingestion session, interrupt and resume, measure search while busy, restore a backup and update 5% of files. |
| 5,000 files | Repeat quality and latency checks with realistic distractors. Verify revocation and reindex one collection under normal disk pressure. |
| 10,000 and beyond | Admit the next batch only when projected disk, memory, backlog and latency fit. Record the highest proven capacity and simultaneous-user count. |

Start with batches of 25–50 small files or one large scan. Bound each queue by estimated pages and bytes. Schedule heavy OCR while plugged in, pause it during interactive use if p95 degrades, and monitor thermal slowdown over a sustained run. At each stage record pages, chunks, source bytes, additional Docker disk use, indexing failures, peak RAM, swap changes, CPU, queue age and p50/p95 time. Measure both Windows free space and the Docker virtual disk. Use the highest recent growth rate until estimates stabilize.

**Illustrative sizing** — At 10,000 documents × 20 pages × 2 chunks per page, there are 400,000 chunks. At 1,024 float32 dimensions, raw vectors alone represent about 1.53 GiB. This excludes search structures, text, originals, previews, logs, replicas and temporary work. If the average file is 10 MB, originals alone occupy about 100 GB and exceed the proposed 90 GB live-data budget. This is why a document count alone cannot establish capacity.

- Estimate incremental space by type from measured disk deltas per 100 files, including previews. Add expected live growth, the largest rebuild, temporary storage and a 30% uncertainty allowance. Preserve the host reserve and check Docker's own disk ceiling. Reindex one collection at a time.
- Forecast initial import time from measured **end-to-end** seconds per page for each document class times its remaining pages. Use per-file or per-row rates for nonpaged data. Account for available overnight processing hours. Recalculate after 1,000 files. No reliable hours estimate exists before this pilot.
- If constrained, remove redundant previews and excess overlap, reduce logging and index only current approved versions. Move inactive originals to an approved local archive while keeping necessary citations accessible. Mark offline collections clearly. If the entire collection must stay searchable and exceeds budget, expand local storage or RAM, or report the smaller supported limit.

## 10. Delivery sequence and recovery

These are planning ranges for one experienced developer working on this laptop. They exclude unattended indexing, provider approvals and large changes to RAGFlow internals. Re-estimate after the first two milestones.

| Milestone | Estimated focused days | Deliverable and exit decision |
|---|---:|---|
| M0 · Fork and Docker | 2–4 | Reproducible reference and fork builds, 20-file profile, offline retrieval. Establish whether the stack fits. |
| M1 · Permissions and first citation | 4–7 | Two-user gateway, private datasets, grant management, PDF evidence viewer and revocation. Demonstrate end to end with synthetic files. |
| M2 · Ingestion and file quality | 5–9 | Version manifest, resumable imports, format routing, OCR fallback, spreadsheet and slide locations. Account for all 100 pilot files. |
| M3 · Chunking and retrieval | 3–6 | Published pipelines, baseline comparison, chosen retrieval settings, repeatable benchmark and remaining failure list. |
| M4 · AI access and source viewer | 4–7 | Read-only MCP tools, table calculations, claim references, local client checks, admin quotas and optional provider compatibility report. |
| M5 · Scale and operational readiness | 3–6 | Milestone reports, monitored import queue, backup restoration, upgrade rehearsal and documented capacity. |

**Total estimate** — 21–39 focused development days for the scoped local release. The first useful two-user PDF demonstration is targeted after 6–11 days. The largest uncertainties are preserving exact source coordinates across formats, building on the laptop and enforcing filters throughout the fork. If time is limited, release verified PDF and text support before enabling additional formats.

### Operations checklist

- Keep a daily encrypted backup of changed originals, permission tables, source maps, model and pipeline manifest, application metadata and configuration. Store on a separate local device. Back up secrets securely and separately. If no second device exists, record the remaining recovery risk. Use supported database dumps and search snapshots or rebuild the index from retained originals and pinned configurations.
- Pause writes for a consistent recovery point. Before an upgrade, capture versions and backup IDs. Restore into an isolated Compose project. Verify document and grant counts, login, a denied request, sample citations and search before reopening access. Reconcile revocations made after the snapshot. Keep access closed until current rights are restored.
- Never use `docker compose down -v` during a normal restart or upgrade. If a migration changed storage, roll back with the corresponding database and object snapshot as well as the previous image. A healthy HTTP endpoint alone does not prove recovery.
- Keep `README.md`, `docs/local/architecture.md`, `docs/local/permissions.md`, `docs/local/runbook.md`, `docs/local/benchmark.md` and a change log synchronized at each milestone. Mark planned, built, measured and blocked items separately. Keep benchmark data and private documents out of public Git history.

### What to do first

Complete M0 before adding extra services. Then demonstrate one question about a fictional policy with two users. A permitted user sees the correct sentence and PDF page. A restricted user sees no trace of that document. Revoke the first user's permission, reopen the old citation, replace the file with a new version and restart Docker. Access must stay revoked. Restore permission to the current version and confirm the new citation points to the right source. This exercise exposes design problems while the corpus is still cheap to rebuild.

## Primary references

- **Repository and deployment** — [Your fork](https://github.com/imohammedali101/ragflow), [upstream release](https://github.com/infiniflow/ragflow/releases/tag/v1.1.0), [image build](https://ragflow.io/docs/v1.1.0/build_docker_image), [versioned configuration](https://ragflow.io/docs/v1.1.0/configurations), [environment defaults](https://github.com/infiniflow/ragflow/blob/v1.1.0/docker/.env), [main Compose file](https://github.com/infiniflow/ragflow/blob/v1.1.0/docker/docker-compose.yml), [dependencies](https://github.com/infiniflow/ragflow/blob/v1.1.0/docker/docker-compose-base.yml), [page concurrency](https://github.com/infiniflow/ragflow/blob/v1.1.0/docker/service_conf.yaml.template).
- **Local resources** — [Microsoft WSL configuration](https://learn.microsoft.com/en-us/windows/wsl/wsl-config), [Docker WSL guidance](https://docs.docker.com/desktop/features/wsl/best-practices/), [port publishing](https://docs.docker.com/engine/network/port-publishing/), [Elastic memory map settings](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/vm-max-map-count).
- **Ingestion and retrieval** — [Parser](https://ragflow.io/docs/v1.1.0/configure_parser_component), [chunker](https://ragflow.io/docs/v1.1.0/configure_chunker_component), [indexer](https://ragflow.io/docs/v1.1.0/configure_indexer_component), [HTTP API](https://ragflow.io/docs/v1.1.0/http_api_reference), [local models](https://ragflow.io/docs/v1.1.0/deploy_local_llm), [Ollama Docker](https://docs.ollama.com/docker), [Qwen model dimensions](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B), [Tesseract language files](https://github.com/tesseract-ocr/tessdoc/blob/main/Data-Files.md).
- **Permissions and connectivity** — [Team permissions](https://ragflow.io/docs/v1.1.0/guides/team/resource_sharing/resource_sharing_and_permissions), [MCP server authentication](https://ragflow.io/docs/v1.1.0/use_ragflow_as_mcp_server), [MCP tools](https://ragflow.io/docs/v1.1.0/mcp_tools), [OWASP access control](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [file handling](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html), [ChatGPT connections](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt), [Claude remote connectors](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp).

The cited documentation supports product behavior and setup. The policy gateway, private viewer, file-routing rules, performance budgets and acceptance criteria are proposed additions to verify on the fork.
