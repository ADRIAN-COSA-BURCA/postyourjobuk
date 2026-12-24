# PostYourJobUK — Automated Test Execution Report (`AT01–AT24`)

## 1. Execution Summary

| Metric | Value |
| :--- | :--- |
| **Execution Timestamp (UTC)** | `2026-12-24T22:06:44Z` (Completed `22:07:15Z`, total wall-clock incl. Docker lifecycle: `31s`) |
| **Docker Test Environment** | Docker Engine `29.4.3` — Isolated `test-net` bridge with `mysql:8.0` (`pyj_test_mysql`, seeded via `fixtures/test_seed.sql`) and `php:8.2-apache` (`pyj_test_web` built from `automated_tests/Dockerfile.test` with PHP `8.2.37` & PHPUnit `10.5.67`) |
| **Host Test Runtimes** | Python `3.13.14` (`pytest 9.2.0`, `requests 2.34.2`), Node.js `v24.16.0` |
| **External Cloud Isolation** | **100% Offline / Isolated** — Zero live Azure MySQL writes, zero Azure Blob/Queue traffic, zero Google Gemini API calls |
| **Initial Run Result (Pre-Fix)** | **19 / 24 PASSED**, **5 FAILED / ERROR** (uncovered 4 genuine defects: `DEF-01`–`DEF-04`) |
| **Final Run Result (Post-Fix)** | **24 / 24 PASSED**, **0 FAILED** (`100% Pass Rate`) |

### Exact Execution Duration per Test Layer (Final Run)

| Layer | Runner & Scope | Tests | Process Wall Duration | Runner Internal Duration | Result |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Layer 1** | `pytest` — Python AI Pipeline (`AT01–AT08`) | 8 / 8 | `3.08s` | `0.08s` | **PASS** |
| **Layer 2** | `PHPUnit 10.5.67` — PHP Core, Security & Models (`AT09–AT18`) | 10 / 10 (40 assertions) | `1.18s` | `0.318s` | **PASS** |
| **Layer 3A** | `pytest` + `requests` — HTTP REST API Security (`AT19–AT23`) | 5 / 5 | `2.56s` | `0.67s` | **PASS** |
| **Layer 3B** | `node --check` — Client ES6 JS Syntax (`AT24`, 7 files) | 1 / 1 (7 files) | `0.64s` | `0.64s` | **PASS** |
| **Total** | **All 3 Architectural Tiers** | **24 / 24** | **`7.46s` (tests) / `31s` (incl. Docker)** | — | **24/24 PASS** |

---

## 2. Per-Test Results Table (`AT01–AT24`)

| Test ID | Tier | Status | Verification & Observed Result |
| :--- | :--- | :---: | :--- |
| **AT01** | Serverless AI (Python) | **PASS** | Verified `redact_cv()` strips candidate name, email, phone, DOB, graduation year, Oxford/institution, military, parental leave, and hobbies while preserving technical experience text. |
| **AT02** | Serverless AI (Python) | **PASS** | Verified `extract_cv_data()` accepts verbatim CV evidence quotes in the `experience` section, awarding full `1.0` skill credit and `4.0` merged relevant years with zero rejections. |
| **AT03** | Serverless AI (Python) | **PASS** | Verified the Python Grounding Gate rejects fabricated quotes absent from the raw CV (`"quote not found in CV"`) and ignores unlisted skills (`"not a required skill"`). |
| **AT04** | Serverless AI (Python) | **PASS** | Verified `_is_copied_from_job()` (`difflib >= 0.85` / substring match) rejects job-description copy-pasting and blocks keyword-stuffed quotes from the disallowed `profile` section. |
| **AT05** | Serverless AI (Python) | **PASS** | Verified `compute_score()` produces exact Base-100 deterministic scores (`100`, `50`, `40`, `60`, `0`) with `-60` max skill deduction, `-40` max tenure deduction, and the zero-fit gate. |
| **AT06** | Serverless AI (Python) | **PASS** | Verified skills evidenced only in a non-domain role (`is_role_relevant=False`) receive `0.5` credit (`score = 50`) and inject `[⚠️ Non-Domain Role: Manual Review Recommended]` into `build_summary_html()`. |
| **AT07** | Serverless AI (Python) | **PASS** | Verified two counterfactual CVs with swapped demographic names/contacts produce identical `redact_cv()` output, identical `100` scores (`0.0 pt` delta), and identical `redacted_cv_hash` and `criteria_hash` SHA-256 fingerprints. |
| **AT08** | Serverless AI (Python) | **PASS** | Verified a mocked `503 UNAVAILABLE` Gemini timeout fails cleanly after retry without leaking `GEMINI_API_KEY`, and `_mark_failed()` commits `status = 'processing_failed'` safely. |
| **AT09** | Application Tier (PHP) | **PASS** | Verified `Helpers::csrf_token()` generates unique 64-character hex tokens per session and `Helpers::csrf_verify()` accepts matching tokens while rejecting empty or mismatched values. |
| **AT10** | Application Tier (PHP) | **PASS** | Verified `Auth::checkSessionFingerprint()` returns `true` for matching `User-Agent` and SHA-256 IP hash and returns `false` when either IP address or `User-Agent` is altered. |
| **AT11** | Application Tier (PHP) | **PASS** | Verified `StorageService::validateUpload()` rejects a PHP webshell renamed to `.pdf` (via `finfo_file()`) and rejects a `>5 MB` file while accepting a genuine PDF under `5 MB`. |
| **AT12** | Application Tier (PHP) | **PASS** | Verified Tenant 1 can create, read, update, and delete its own job via `Job`, while `belongsToTenant()`, `updateJobSecure()`, and `deleteJobSecure()` block all access to Tenant 2's Job `201`. |
| **AT13** | Application Tier (PHP) | **PASS** | Verified `Job::search('manager')` matches Job `101` (*Senior Site Project Manager*) and excludes Job `102` (*Data Analyst*, whose description mentions "managers"), while also matching by tenant industry. |
| **AT14** | Application Tier (PHP) | **PASS** | Verified `Applicant::updateStatusSecure()` transitions Tenant 1's Applicant `1001` (`reviewed` → `interviewing`) and returns `null` when Tenant 1 attempts to mutate Tenant 2's Applicant `2001`. |
| **AT15** | Application Tier (PHP) | **PASS** | Verified `Applicant::getJobApplicants(1, 101, 'ai_score', 'DESC')` returns seeded candidates ranked strictly in descending AI score order (`[94, 78, 62]`). |
| **AT16** | Application Tier (PHP) | **PASS** | Verified updating `tenants.status = 'suspended'` causes `Auth::isTenantActive()` to return `false` immediately, and restoring `'active'` re-enables session access. |
| **AT17** | Application Tier (PHP) | **PASS** | Verified `SecurityLogger::logAlert()` persists a `CRITICAL` forensic row into `system_logs` with valid JSON `details` containing the exact event marker and `tenant_id`. |
| **AT18** | Application Tier (PHP) | **PASS** | Verified `StorageService::store()` fails over seamlessly to `local:///var/www/html/uploads/cvs/tenant-1/job-101/...` when Azure Blob credentials are unconfigured, and `StorageService::delete()` cleans up the file. |
| **AT19** | HTTP REST API | **PASS** | Verified unauthenticated `GET` requests to `/api/dashboard`, `/api/applicants?job_id=101`, and `/api/admin/dashboard` all return `HTTP 401` JSON with `success: false`. |
| **AT20** | HTTP REST API | **PASS** | Verified an authenticated standard Recruiter (`alpha@test.local`) requesting `/api/admin/dashboard` and `/api/admin/tenants/detail?id=2` is blocked with `HTTP 403 Forbidden` JSON. |
| **AT21** | HTTP REST API | **PASS** | Verified authenticated `POST` requests to `/api/jobs/store` and `/api/applicants/status` missing `X-CSRF-Token` are rejected with `HTTP 403` JSON. |
| **AT22** | HTTP REST API | **PASS** | Verified authenticated Tenant 1 with a valid CSRF token sending `POST /api/applicants/status` (Applicant `2001`) or `POST /api/jobs/delete` (Job `201`) targeting Tenant 2 receives `HTTP 403` JSON. |
| **AT23** | HTTP REST API | **PASS** | Verified SQLi login probe (`' OR '1'='1`), filled honeypot (`HTTP 400`), and `<2s` bot speed submission (`HTTP 429`) are blocked cleanly with zero leaked SQL, PDO exceptions, or server file paths. |
| **AT24** | Presentation Tier (JS) | **PASS** | Verified `node --check` exited with code `0` across all 7 ES6 modules (`a11y.js`, `admin.js`, `api.js`, `charts.js`, `public.js`, `recruiter.js`, `resume.js`). |

---

## 3. Defects & Edge Cases Discovered

The initial automated execution (`19/24 passed`, `5 failed/errored`) uncovered **4 genuine defects** across the Python AI scoring function, PHP storage layer, and Admin authorization middleware. All 4 were resolved and re-verified (`24/24 passed`):

| Defect ID | Related Test(s) | Affected File & Line | Root Cause | Resolution | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **DEF-01** | `AT06`, `AT07` | `postyourjobuk-ai-function/function_app.py` (L628–L634) | **Case-sensitivity key mismatch in `compute_score()`:** `extract_cv_data()` returned `skill_credits` keyed by original-case required skill names (e.g., `"PHP MVC"`, `"Python"`), whereas `compute_score()` lowercased `required_skills` via `_normalise_skill_name()` before looking up `skill_credits.get(skill, 0.0)`. Mixed-case inputs missed every key and incurred a full `-60` skill penalty (`score = 40` instead of `100` in `AT07`, `0` instead of `50` in `AT06`). | Normalised `skill_credits` keys inside `compute_score()` via `{_normalise_skill_name(k): v for k, v in raw_credits.items()}` so lookups are strictly case-insensitive. | **Resolved** |
| **DEF-02** | `AT11` | `server/Services/StorageService.php` (L22–L72) & `server/Controllers/ApplicantController.php` (L248–L268) | **Missing service-layer binary validation & permissive `application/octet-stream` MIME rule:** Extension, 5 MB cap, and `finfo_file()` MIME checks existed only in `ApplicantController::store()` (not in `StorageService`), and `ApplicantController` permitted `application/octet-stream`, which could accept disguised executables. | Added `StorageService::validateUpload(array $file): array` enforcing `.pdf`/`.docx` extension, 5 MB limit, and strict `finfo_file()` MIME allowlist (`application/pdf`, `application/vnd.openxmlformats-officedocument.wordprocessingml.document`, `application/zip`), and updated `ApplicantController::store()` to delegate to it. | **Resolved** |
| **DEF-03** | `AT18` | `server/Services/StorageService.php` (L27, L86) | **Hard HTTP-upload coupling blocking CLI/test failover execution:** `StorageService::store()` and `storeLocal()` unconditionally called `is_uploaded_file()` and `move_uploaded_file()`, which PHP restricts exclusively to HTTP multipart uploads, throwing `RuntimeException` during CLI/PHPUnit failover tests. | Preserved strict `is_uploaded_file()` / `move_uploaded_file()` for web requests (`PHP_SAPI !== 'cli'`) while supporting verified local files (`is_file()` + `copy()`) under `PHP_SAPI === 'cli'`. | **Resolved** |
| **DEF-04** | `AT20` | `server/Middleware/AdminAuth.php` (L16–L28) | **Incorrect HTTP `401` instead of `403` on recruiter privilege escalation:** `AdminAuth::checkApi()` returned `HTTP 401 Unauthorized` even when an authenticated standard recruiter (`$_SESSION['tenant_id'] > 0`) attempted to access `/api/admin/*` endpoints. | Updated `AdminAuth::checkApi()` to return `HTTP 403 Forbidden` (`"Forbidden: Super-Admin privileges required."`) for authenticated non-admin recruiter sessions while keeping `HTTP 401` for unauthenticated guests. | **Resolved** |

---

## 4. Raw Terminal Output (Final `24/24` Run)

```text
========================================================================
  PostYourJobUK — Isolated Automated Test Suite (AT01-AT24)
========================================================================
Started (UTC): 2026-12-24T22:06:44Z

>>> [Setup] test-web is healthy!

>>> [Layer 1] Running Python AI Pipeline & Grounding Gate (AT01-AT08)...
automated_tests/python/test_ai_pipeline.py::test_AT01_stage0_pii_redaction PASSED [ 12%]
automated_tests/python/test_ai_pipeline.py::test_AT02_grounding_gate_valid_quote PASSED [ 25%]
automated_tests/python/test_ai_pipeline.py::test_AT03_grounding_gate_hallucination_rejection PASSED [ 37%]
automated_tests/python/test_ai_pipeline.py::test_AT04_grounding_gate_job_copy_and_stuffing_rejection PASSED [ 50%]
automated_tests/python/test_ai_pipeline.py::test_AT05_deterministic_base100_math PASSED [ 62%]
automated_tests/python/test_ai_pipeline.py::test_AT06_non_domain_role_rule PASSED [ 75%]
automated_tests/python/test_ai_pipeline.py::test_AT07_counterfactual_parity_and_sha256_determinism PASSED [ 87%]
automated_tests/python/test_ai_pipeline.py::test_AT08_safe_gemini_failure_handling PASSED [100%]
======================== 8 passed, 2 warnings in 0.08s ========================

>>> [Layer 2] Running PHPUnit Core, Security & Model Integration (AT09-AT18)...
PHPUnit 10.5.67 by Sebastian Bergmann and contributors.
Runtime:       PHP 8.2.37
..........                                                        10 / 10 (100%)
Time: 00:00.318, Memory: 33.04 MB
OK (10 tests, 40 assertions)

>>> [Layer 3A] Running HTTP REST API Security & BOLA Suite (AT19-AT23)...
automated_tests/api/test_http_endpoints.py::test_AT19_unauthenticated_api_guard PASSED [ 20%]
automated_tests/api/test_http_endpoints.py::test_AT20_privilege_escalation_guard PASSED [ 40%]
automated_tests/api/test_http_endpoints.py::test_AT21_csrf_api_guard PASSED [ 60%]
automated_tests/api/test_http_endpoints.py::test_AT22_http_bola_tampering PASSED [ 80%]
automated_tests/api/test_http_endpoints.py::test_AT23_sqli_bot_trap_and_error_masking PASSED [100%]
======================== 5 passed, 2 warnings in 0.67s ========================

>>> [Layer 3B] Running Client ES6 JS Syntax Verification (AT24)...
  PASS: a11y.js
  PASS: admin.js
  PASS: api.js
  PASS: charts.js
  PASS: public.js
  PASS: recruiter.js
  PASS: resume.js

========================================================================
  Layer 1 (pytest AT01-AT08) : exit=0 | duration=3.08s
  Layer 2 (PHPUnit AT09-AT18): exit=0 | duration=1.18s
  Layer 3A (HTTP AT19-AT23)  : exit=0 | duration=2.56s
  Layer 3B (node AT24)       : exit=0 | duration=0.64s
  OVERALL RESULT             : 24/24 AUTOMATED TESTS PASSED
========================================================================

>>> Tearing down isolated Docker test containers...
 Container pyj_test_web Stopped / Removed
 Container pyj_test_mysql Stopped / Removed
 Network automated_tests_test-net Removed
```
