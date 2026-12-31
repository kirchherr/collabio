# RAG Security Model

## Persistent query endpoint

`POST /v1/rag/query` uses the following profile when `SUITE_RAG_BACKEND=pgvector`.
Production defaults to `disabled`. A disabled endpoint returns HTTP 503 after authentication.
Development retains the demo backend by default.

| Runtime setting | Required value or authority |
| --- | --- |
| Authentication | `SUITE_AUTH_MODE=jwt` or `oidc`, with `SUITE_PRINCIPAL_DIRECTORY_BACKEND=postgres`. JWT requires an explicit signing key distinct from the demo key. |
| Sources | `SUITE_WORKSPACE_SOURCE_OBJECT_REPOSITORY_BACKEND=postgres` and `SUITE_WORKSPACE_SOURCE_OBJECT_CONTENT_STORE_BACKEND=s3-compatible`. Configure the versioned S3 buckets and credentials through the source repository. Use the same application DSN for source metadata and principals. |
| Audit | `SUITE_AUDIT_LOGGER_BACKEND=postgres` and the separate audit-writer DSN. |
| Embedding model | `SUITE_RAG_EMBEDDING_MODEL_ID` and `SUITE_RAG_EMBEDDING_MODEL_VERSION` select an approved, unretired local Ollama cosine model in `collabio.embedding_models`. The app role reads this catalog. Deployment operators manage it. |
| Gateway | Set `OLLAMA_BASE_URL` to the controlled local service and `SUITE_RAG_ANSWER_MODEL_ID` to the answer model. Both model IDs must match their installed Ollama tag names and approved SHA-256 digests in the gateway registry. Restrict changes to the service and installed tags to authorized operators. |
| Tenant policy | Enable AI and RAG for the tenant and allow both model IDs, the query class `ai_prompt` and the applicable source classes. Provision the policy and approved models before starting the API. |

The supported source is the latest persisted version of a root `text/plain` document in
`saved_version` or `business_record` state, up to 1 MiB. The indexer must use the same embedding
model version, plain-text extractor and 1,200-character chunker with zero overlap.
Tenant-scoped pgvector rows supply candidates. Current membership, typed document ACL, grant expiry,
ACL version and hash, classification, retention and legal-hold metadata must match before reading
the exact stored object version. The API recomputes the chunk hash and checks access again after
the read. All selected chunks share one fresh authorization snapshot immediately before the
gateway sends context and another before the API releases the answer. Losing access at either
boundary blocks the response. A tenant with active ABAC bindings receives no source context in this profile.
A query with no authorized chunks returns empty sources and an empty answer. Model or storage
unavailability returns HTTP 503. Policy denials return HTTP 403.

The direct `/v1/ai/inference` route rejects RAG requests and templates that require source
resolution. Use the authorized RAG or Office operation for those templates. Every inference
requires at least one data class. Validation errors on both routes omit the request body.

For Ollama generation, including direct inference and Office, register the exact installed
tag and its SHA-256 digest. The gateway requires exactly one matching tag before transmitting
the prompt. Its inference audit includes the configured model checksum. Limit tag mutation
at the serving layer because inventory lookup and generation are separate requests.
Ollama and vLLM adapters use direct HTTP connections with environment proxies disabled and
reject redirects. Supply endpoint trust in the service's trust configuration. The gateway
requests identity encoding and bounds each inventory, embedding or completion response at
2 MiB before parsing. It rejects duplicate JSON fields, mismatched model names, incomplete
generations and invalid text. A vLLM endpoint must return a single assistant choice with
`finish_reason=stop` under the requested model name.

The dev001 regression uses a signed JWT, PostgreSQL, pgvector and an isolated versioned MinIO
bucket. A synthetic local HTTP service exercises the Ollama inventory, embedding and generation
protocol. Site acceptance requires the approved model artifacts, site identity and storage,
vectors generated with that model, and a load and recovery rehearsal.

## Index a saved document

Run the one-shot worker in the runtime image with the same signed identity, tenant policy,
model registry, source and audit configuration as the persistent query profile. Give the
worker its own `SUITE_WORKER_DATABASE_DSN`. Supply the caller's short-lived bearer token
on standard input from the secret store. The command accepts one explicit tenant, object
and version per invocation.

```sh
python -m suite.operations.rag_index_source \
  --tenant "$tenant" --object "$object_id" --version "$version_id" < "$token_file"
```

Exit zero returns a JSON chunk count. The worker verifies the model digest against the local
Ollama inventory and rechecks token expiry, tenant policy, current version, model approval and
document access before each embedding dispatch. It rechecks authorization at both ends of the
database write transaction. Index replacement and removal of obsolete chunks commit together
under the source-version lock shared with deletion. A retry of an active version can replace its
chunks. A terminal chunk state prevents its reactivation.

The query ranks eligible chunks after joining the current version and authoritative access
metadata. With `top_k=1`, a superseded version cannot consume the current version's only slot.
The [development proof](operations/PRODUCTION_V1.md#development-candidate-97e63d40)
includes an initial index, a CLI retry and revocation during indexing.

## Required flow

```text
user query
  -> tenant context
    -> policy engine
      -> keyword/vector search candidates
        -> authoritative ACL check
          -> authorized chunk repository
            -> exact chunk fetch
            -> redaction
              -> authorized context contract
                -> inference execution boundary
                  -> prompt build
                -> local LLM
                  -> answer with source citations
                    -> audit
```

## Non-negotiable rules

- Keyword and vector search return candidates only.
- Candidate metadata is not sufficient authorization.
- Search responses must not return raw source text, snippets, prompts, answers, or embeddings from the index.
- Keyword search candidate responses are user-visible only after authoritative ACL validation.
- Keyword search audit events store candidate counts, authorized candidate refs, policy IDs, and hashes, never raw query text in metadata or source snippets.
- Source chunks are fetched only through the Authorized ChunkRepository after tenant, ACL, and candidate/chunk metadata validation.
- RAG context must contain exact authorized chunks, not whole source documents.
- Vector metadata must carry the authoritative ACL hash and ACL version that were current at indexing time.
- Index jobs with stale expected ACL versions must fail before writing vector metadata.
- Reindex workers must not mix multiple ACL hashes or ACL versions in one source-version reindex.
- RAG answers must cite source object IDs and versions.
- Prompt injection content in documents is treated as untrusted data.
- Authorized source text is rendered inside explicit untrusted source blocks before prompting.
- Inference data classes must include `ai_prompt` plus the classifications of all authorized source objects used in context.
- RAG must be blocked when the tenant policy, model policy, or prompt policy does not allow any source classification in the final context.
- Deleted or cryptographically destroyed sources must disappear from retrieval context.

## CRM/ERP source resolver ACL trace

`POST /v1/platform/search/crm-erp/source-resolver-acl-trace` is the metadata-only bridge between ACL-first CRM/ERP search candidates and any future RAG context builder.

- The request accepts object IDs only, not query text, snippets, prompts, or source bodies.
- The server resolves candidate metadata from canonical CRM/ERP repositories, not from client-supplied metadata.
- Each resolved source ref is revalidated against the current tenant context and readable object IDs.
- Blocked or unresolved refs are reported by object ID only and do not include classification, hashes, titles, snippets, or source text.
- The response is not RAG context and must keep `content_included=false`, `ai_used=false`, and `rag_context_created=false`.
- CRM/ERP RAG readiness may satisfy the source-resolver ACL-trace gate only after this endpoint and its audit coverage are present.

## CRM/ERP source citation contract

`POST /v1/platform/search/crm-erp/source-citation-contract` is the metadata-only proof that authorized CRM/ERP refs can be cited before any prompt or retrieval context exists.

- The request accepts object IDs only and reuses the server-side source resolver ACL trace.
- Client-supplied source metadata is not trusted; citation refs are created only from authoritative resolved source refs.
- Each citation carries tenant ID, source object ID, source object type, source version ID, source chunk ID, classification, retention policy ID, legal hold state, ACL version, ACL hash, and content hash.
- Blocked or unresolved refs are reported by object ID only and do not include citation metadata.
- The response is not RAG context and must keep `content_included=false`, `ai_used=false`, and `rag_context_created=false`.
- CRM/ERP RAG readiness may satisfy the source-citation gate only after this endpoint and its audit coverage are present.

## CRM/ERP prompt audit contract

`POST /v1/platform/search/crm-erp/prompt-audit-contract` is the metadata-only proof that future CRM/ERP RAG inference can be bound to audit hash requirements before any prompt or retrieval context exists.

- The request accepts object IDs plus model and prompt-template IDs only.
- The server reuses the source-citation contract and does not trust client-supplied source metadata.
- The contract requires `model_id`, `prompt_template_id`, source object IDs, `input_hash`, `output_hash`, context hash, retrieval audit event ID, source-citation audit event ID, authorized chunk refs, source classifications, tool-call hashes, and redaction policy metadata for future inference events.
- Prompt bodies, retrieved source text, generated outputs, and tool-call bodies are not included in the response and remain forbidden in normal application logs.
- The response is not RAG context and must keep `content_included=false`, `prompt_body_included=false`, `output_body_included=false`, `ai_used=false`, and `rag_context_created=false`.
- CRM/ERP RAG readiness may satisfy the prompt-audit gate only after this endpoint and its audit coverage are present; redaction remains a separate required gate before RAG context creation.

## CRM/ERP redaction contract

`POST /v1/platform/search/crm-erp/redaction-contract` is the metadata-only proof that authorized CRM/ERP source refs have a redaction policy boundary before any prompt or retrieval context exists.

- The request accepts object IDs, model and prompt-template IDs, and a redaction policy ID only.
- The server reuses the prompt-audit contract and does not trust client-supplied source metadata.
- The contract requires classification-aware redaction, personal-data minimization, secret and credential masking, legal-hold marker preservation, untrusted source block wrapping, redacted context hash evidence, and a redaction audit event.
- Raw source text, redacted text, prompts, outputs, snippets, and embeddings are not included in the response.
- The response is not RAG context and must keep `content_included=false`, `redacted_content_included=false`, `prompt_body_included=false`, `output_body_included=false`, `ai_used=false`, and `rag_context_created=false`.
- CRM/ERP RAG readiness may satisfy the redaction gate only after this endpoint and its audit coverage are present; authorized context assembly remains a separate required gate before RAG context creation.

## CRM/ERP authorized context contract

`POST /v1/platform/search/crm-erp/authorized-context-contract` is the metadata-only proof that future CRM/ERP RAG can bind exact authorized chunk refs to a redaction contract before any prompt, answer, or context body exists.

- The request accepts object IDs, model and prompt-template IDs, and a redaction policy ID only.
- The server reuses the redaction contract and does not trust client-supplied source metadata.
- The contract returns authorized chunk refs, source object IDs, source versions, source chunk IDs, source classifications, the redaction contract hash, and upstream audit event IDs only.
- Raw source text, redacted text, prompts, outputs, snippets, embeddings, and context bodies are not included in the response.
- The response is not RAG context and must keep `content_included=false`, `redacted_content_included=false`, `prompt_body_included=false`, `output_body_included=false`, `ai_used=false`, `rag_context_created=false`, and `context_body_created=false`.
- CRM/ERP RAG readiness may satisfy the authorized-context gate only after this endpoint and its audit coverage are present; actual inference and answer generation remain separate gated work.

## CRM/ERP inference execution boundary

`POST /v1/platform/search/crm-erp/inference-execution-boundary` is the metadata-only proof that a future CRM/ERP RAG answer can pass tenant, model, prompt, source, data-class, human-confirmation, and audit-hash gates before any provider call is made.

- The request accepts object IDs, model and prompt-template IDs, a redaction policy ID, risk level, and optional human-confirmation reference only.
- The server reuses the authorized-context contract and derives inference data classes from authorized source classifications plus `ai_prompt`.
- The boundary checks tenant AI/RAG policy, allowed model IDs, model purpose approval, prompt-template approval, source readability, and data-class compatibility through the same policy engine used by the Local LLM Gateway.
- High-risk boundaries require an explicit human-confirmation reference before readiness can be true.
- The response and audit event contain hashes, policy decisions, upstream audit event IDs, counts, and required inference step names only.
- Raw source text, redacted text, context bodies, prompt bodies, outputs, snippets, embeddings, and generated answers are not included.
- The boundary must keep `provider_call_executed=false`, `answer_generation_executed=false`, `ai_used=false`, `rag_context_created=false`, and all side-effect flags false.
- Actual prompt construction, provider execution, and answer return remain separate work and must continue to cite source object IDs and versions.

## Model admission and direct object references (2026-12-15)

Each worker shares a tenant counter across gateway instances, providers, generation and
both embedding paths. Tenant policy sets `max_parallel_model_calls` (default 4, range 1–64)
and `model_timeout_seconds` (default 30, positive up to 300). The shorter provider timeout
also applies. Exhausted capacity fails immediately with HTTP 429 and a one-second retry hint.
A finally block releases the slot on success, provider errors or revoked access.
The counter is process-local. Count replicas and workers when sizing the deployment.
Measure with the approved endpoint before finalizing capacity. Separate embedding and
generation calls have separate budgets.

One monotonic deadline covers the Ollama inventory and generation or embedding HTTP calls.
The [asyncio timeout](https://docs.python.org/3/library/asyncio-task.html#timeouts) cancels
slow HTTP reads even while data continues to arrive. A synchronous ACL check consumes the
remaining budget. Its own database execution and remote model computation are outside HTTP
cancellation. Expired budgets prevent a subsequent prompt dispatch.

Direct inference accepts at most 16 distinct source IDs. Their latest working or saved versions
must be readable and free of legal hold. PostgreSQL uses the same latest-version ACL and
membership query as persistent retrieval. Only metadata is projected. The gateway authorizes
the union of the declared and stored classifications, records the effective classes and
rechecks version, ACL version, manifest and classification before dispatch. Free text without
a reference still depends on the caller's classification. Use the dedicated source workflow
for retrieval, quotes and citations.
