## [2026-03-23 01:50] Infrastructure: Replace gutenberg-api Repo with v2
**Context:** gutenberg-api-v2 is the active codebase, gutenberg-api (v1) is obsolete on GitHub
**Problem:** Two repos, confusing. EC2 still deploys from ~/gutenberg-api path.
**Solution:** Investigate: rename gutenberg-api-v2 → gutenberg-api on GitHub, update EC2 paths, or just push v2 to the existing gutenbergpbc/gutenberg-api repo (force push or new branch). Need to preserve git history if possible.
**Priority:** HIGH
**Effort:** SMALL
**Tags:** #infrastructure #repo

## [2026-03-22 22:00] Infrastructure: Docker-based EC2 Deployment
**Context:** Currently deploying via rsync + systemd; docker-compose exists for local dev / self-hosting
**Problem:** EC2 deployment should use docker-compose for consistency with self-hosting story
**Solution:** Build + push images, docker-compose up on EC2
**Priority:** MEDIUM
**Effort:** MEDIUM
**Tags:** #infrastructure #deployment

## [2026-03-22 22:00] Infrastructure: Redis + ARQ Worker
**Context:** Background tasks (experiment pipeline) use FastAPI BackgroundTasks
**Problem:** If the process restarts mid-experiment, that job is lost forever
**Solution:** Add Redis + ARQ worker process (like Docent). docker-compose already includes Redis.
**Priority:** MEDIUM
**Effort:** MEDIUM
**Tags:** #infrastructure #reliability
**Notes:** Reference: ~/docent/docent_core/docent/services/monoservice.py

## [2026-03-22 22:00] Sharing: Org-Level Access Control
**Context:** Currently only link-based public sharing (is_public ACL entry)
**Problem:** Teams need to share datasets within an organization
**Solution:** Add organizations table + org_id column to access_control_entries (Docent pattern)
**Priority:** MEDIUM
**Effort:** LARGE
**Tags:** #feature #sharing
**Notes:** Reference: ~/docent/docent_core/docent/db/schemas/tables.py lines 610-720

## [2026-03-22 22:00] Sharing: User-Level Sharing
**Context:** Currently only public sharing, no user-to-user sharing
**Problem:** Need to share datasets with specific users by email
**Solution:** Add user_id ACL entries with READ/WRITE/ADMIN levels (Docent's collaborator upsert pattern)
**Priority:** LOW
**Effort:** MEDIUM
**Tags:** #feature #sharing

## [2026-03-22 22:00] Sharing: Console UI
**Context:** Sharing is API-only right now
**Problem:** Users need a UI to toggle public sharing and manage collaborators
**Solution:** Add "Make Public" toggle on dataset page, ShareViewPopover component (Docent reference)
**Priority:** MEDIUM
**Effort:** MEDIUM
**Tags:** #feature #frontend #sharing

## [2026-03-22 22:00] Billing: Wire Credits to API Usage
**Context:** Credits system exists in DB (customers.credits_balance, credit_transactions) but is not connected
**Problem:** API usage is not metered or charged
**Solution:** Deduct credits on job creation, activation calls; add top-up mechanism
**Priority:** HIGH
**Effort:** MEDIUM
**Tags:** #feature #billing

## [2026-03-22 22:00] Auth: Custom Email/Password
**Context:** Currently OAuth-only (Google) for console. For self-hosting, users need standalone auth.
**Problem:** Self-hosters can't set up Google OAuth easily
**Solution:** Add email/password auth (reference Docent's implementation). Use bcrypt/argon2, rate limiting.
**Priority:** MEDIUM
**Effort:** LARGE
**Tags:** #feature #auth #self-hosting
**Notes:** Be responsible: hash properly, rate limit login, handle password reset securely

## [2026-03-22 22:00] Auth: Gate /v1/explanations Behind Auth
**Context:** /v1/explanations endpoint is currently public (no API key required)
**Problem:** Should require authentication like other data endpoints
**Solution:** Add require_api_key dependency to the explanations router
**Priority:** LOW
**Effort:** SMALL
**Tags:** #security

## [2026-03-22 22:00] Infrastructure: GPU Flexibility for Self-Hosters
**Context:** GPU compute requires Modal (cloud service)
**Problem:** Self-hosters may not have Modal accounts; need local GPU option
**Solution:** Add local extraction mode (direct GPU on host) as alternative to Modal
**Priority:** LOW
**Effort:** LARGE
**Tags:** #feature #self-hosting

## [2026-03-22 22:00] Data Quality: Founder Biodata Results Mismatch
**Context:** Running same dataset through saege vs gutenberg-api produces different experiment results
**Problem:** saege (console.gutenberg.ai dataset 03f42d4e / experiment 185fa2a3) and gutenberg-api (api.gutenberg.ai dataset 02f3f474 / experiment 62b40867) do NOT match
**Solution:** Likely different SAE (saege uses different model/layer config). Verify by checking which SAE each used. Low priority — not a bug, just different configs.
**Priority:** LOW
**Effort:** SMALL
**Tags:** #bugfix #data-quality
**Notes:** Could be subtle differences in target column parsing, tokenization, or SAE version

## [2026-03-22 22:00] Product: Import Saege Data as Test Dataset
**Context:** Saege has existing datasets and experiment results
**Problem:** Would be useful to have saege data available in gutenberg-api for comparison and testing
**Solution:** Import saege datasets into gutenberg-api, compare pipeline outputs
**Priority:** LOW
**Effort:** SMALL
**Tags:** #feature #testing

## [2026-03-22 23:30] Security: Auth Gaps Audit
**Context:** Auth audit revealed several gaps in the API
**Problem:** Multiple endpoints and patterns need hardening
**Solution:** Address each:
  1. `/v1/explanations` is public (no API key) — gate behind auth
  2. No rate limiting on any endpoint — add per-key rate limits
  3. ADMIN_API_KEY pattern — console uses a single hardcoded admin key for all API calls instead of per-user tokens. Replace with proper session-based internal auth.
  4. ACL enforcement — when user-level sharing is added, every data endpoint needs ACL checks (not just `WHERE customer_id`)
  5. Modal experiment endpoint (new) must use shared secret like `/activate` and `/batch`
**Priority:** HIGH
**Effort:** MEDIUM
**Tags:** #security #auth

## [2026-03-22 23:30] Explanations: Query Neuronpedia API Directly
**Context:** Currently explanations come from a parquet file cached on our S3
**Problem:** Self-hosters with open-weight SAEs can't get explanations without our S3 bucket
**Solution:** Query Neuronpedia's API directly for feature descriptions. Makes self-hosting work out of the box for any SAE that Neuronpedia covers.
**Priority:** MEDIUM
**Effort:** SMALL
**Tags:** #feature #self-hosting

## [2026-03-22 23:30] Explanations: Proprietary Gutenberg Explanations (Future Moat)
**Context:** Neuronpedia explanations are commodity (open, anyone can query)
**Problem:** Need differentiation / business model
**Solution:** Build Gutenberg-owned feature explanations (higher quality, more coverage). Gate behind auth + billing. Free tier = Neuronpedia, paid tier = Gutenberg proprietary explanations. This is the moat.
**Priority:** FUTURE
**Effort:** LARGE
**Tags:** #business #feature #billing
**Notes:** Requires: billing wired up, explanation generation pipeline, quality > Neuronpedia

## [2026-03-22 22:00] Frontend: Console Polish
**Context:** Console is functional but rough
**Problem:** Needs visual polish and UX improvements
**Solution:** Reference Docent and saege frontend patterns; improve navigation, experiment visualization
**Priority:** LOW
**Effort:** LARGE
**Tags:** #frontend #polish

## [2026-03-23 01:40] Frontend: Experiment Visualization Improvements
**Context:** Experiment results are shown as a table of features with scores
**Problem:** Needs richer visualization — charts, better token highlighting, interactive exploration
**Solution:** Add score distribution charts, interactive feature exploration, better token highlight rendering. Reference Docent's chart components.
**Priority:** MEDIUM
**Effort:** MEDIUM
**Tags:** #frontend #visualization

## [2026-03-23 01:40] Product: Docs Site + Example Notebooks
**Context:** No documentation beyond API /docs (auto-generated OpenAPI)
**Problem:** Developers need quickstart guide, SDK reference, real-world examples to adopt
**Solution:** mkdocs or similar docs site in repo. Include: quickstart, SDK reference, API reference, example Jupyter notebooks (founder biodata, sentiment analysis, custom use cases). Deploy alongside app.
**Priority:** HIGH
**Effort:** MEDIUM
**Tags:** #product #docs

## [2026-03-23 01:40] Product: Streaming/Incremental Experiment Results
**Context:** Large experiments can take minutes; user sees nothing until completion
**Problem:** No feedback during long-running experiments
**Solution:** Send partial results via webhook as scoring progresses (e.g., top features so far). Console shows live updating results.
**Priority:** LOW
**Effort:** MEDIUM
**Tags:** #feature #ux

## [2026-03-23 01:40] Product: Multi-Model Comparison
**Context:** Currently run one model/SAE per experiment
**Problem:** Users want to compare which model's features are most predictive for their hypothesis
**Solution:** Comparison view: run same dataset through different models/SAEs, side-by-side feature rankings
**Priority:** FUTURE
**Effort:** LARGE
**Tags:** #feature #product

## [2026-03-23 01:40] Product: Webhook Notifications for Job Completion
**Context:** Users must poll or check console to know when jobs finish
**Problem:** No proactive notification when long jobs complete
**Solution:** Let users configure a webhook URL, email, or Slack notification for job/experiment completion
**Priority:** LOW
**Effort:** SMALL
**Tags:** #feature #ux

## [2026-03-23 01:40] Autointerp: Improve Interpretation Quality
**Context:** Current autointerp is single-shot LLM call with basic prompt
**Problem:** Explanations are often generic ("common function words") rather than actionable
**Solution:** Multi-step interpretation pipeline: (1) initial label, (2) compare activating vs non-activating examples, (3) refine with contrastive reasoning, (4) human-in-the-loop correction. Better prompts, curated few-shot examples.
**Priority:** HIGH
**Effort:** LARGE
**Tags:** #core #autointerp #moat
**Notes:** This is THE differentiator. Quality explanations = why people pay.

## [2026-03-23 02:30] Auth: Drop Google OAuth → Email/Password + Merge Users
**Context:** Currently Google OAuth (NextAuth) for console, separate customers table for API. Two identity systems.
**Problem:** Self-hosters can't use Google OAuth easily. customers vs users tables are confusing. Need unified identity.
**Solution:** One atomic migration: (1) drop NextAuth + Google OAuth, (2) add email/password auth (Docent pattern: bcrypt, custom sessions), (3) merge customers table into users, (4) drop NextAuth tables, (5) add organizations + user_organizations tables.
**Priority:** HIGH
**Effort:** LARGE
**Tags:** #auth #infrastructure #self-hosting
**Notes:** Reference Docent: ~/docent/docent_core/docent/db/schemas/tables.py (SQLAUser, SQLAOrganization, SQLASession). Be responsible with password handling (bcrypt/argon2, rate limiting).

## [2026-03-23 02:30] Product: jimini_demo Integration
**Context:** jimini_demo exists as a separate workflow/demo
**Problem:** Should be integrated into the Gutenberg API workflow
**Solution:** Investigate jimini_demo, determine how it fits into the activation analysis pipeline, integrate as appropriate
**Priority:** MEDIUM
**Effort:** MEDIUM
**Tags:** #product #integration

## [2026-03-23 02:30] Frontend: Sophia's Hypotheses-Refinement UI Patterns
**Context:** Sophia's repo (github.com/thesophiaxu/hypotheses-refinement) has rich visualization for hypothesis testing / SAE analysis
**Problem:** Our console experiment visualization is basic (table + token highlights)
**Solution:** Study Sophia's repo for UI patterns: charts, interactive exploration, hypothesis refinement workflows. Port relevant components.
**Priority:** MEDIUM
**Effort:** MEDIUM
**Tags:** #frontend #visualization
**Notes:** Repo is private. Access granted via iyanjo GitHub account.

## [2026-03-24 00:30] Infrastructure: Monorepo Consolidation
**Context:** Currently ~/gutenberg-api is separate from ~/masterclass. Eventually want one monorepo.
**Problem:** Multiple repos adds friction. Want ~/masterclass → ~/code as the monorepo with gutenberg-api inside it.
**Solution:** Phase 1: merge gutenberg-api into ~/masterclass. Phase 2: rename ~/masterclass → ~/code. Won't affect current deployment (rsync from wherever the code lives).
**Priority:** LOW
**Effort:** SMALL
**Tags:** #infrastructure #repo

## [2026-03-24 00:30] Product: TEE for Enterprise Autointerp
**Context:** Enterprise customers may not want to send data to our servers for autointerp
**Problem:** Premium autointerp requires processing their text data through our models
**Solution:** Run autointerp in a Trusted Execution Environment (AWS Nitro Enclaves, Azure Confidential VMs). Customer data is encrypted, we never see plaintext, cryptographic attestation proves this. Enables "our models, your data, nobody sees it" tier.
**Priority:** FUTURE
**Effort:** LARGE
**Tags:** #enterprise #security #autointerp
**Notes:** Nobody in AI eval space does this yet. Big differentiator for regulated industries.
