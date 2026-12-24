# PostYourJobUK — Isolated Automated Test Suite (`AT01–AT24`)

This directory contains a 100% isolated, repeatable automated verification suite covering all three tiers of **PostYourJobUK** (`client/`, `server/`, `postyourjobuk-ai-function/`) with **zero** live Azure MySQL writes, **zero** Azure Blob uploads, and **zero** Google Gemini API calls.

## Quick Start

```bash
bash automated_tests/run_all.sh
```

Or on Windows PowerShell:

```powershell
.\automated_tests\run_all.ps1
```

## Test Matrix (`AT01–AT24`)

| Layer | Runner | Test IDs | Scope |
| :--- | :--- | :--- | :--- |
| **Layer 1: Python AI Pipeline** | `pytest` (`automated_tests/python/test_ai_pipeline.py`) | `AT01–AT08` | Stage 0 PII Redaction, Grounding Gate (valid/hallucinated/plagiarized quotes), Base-100 math, Non-domain 50% rule, Counterfactual SHA-256 parity, Safe Gemini error handling |
| **Layer 2: PHP Core, Security & Models** | `PHPUnit 10.5` (`automated_tests/php/SecurityAndModelTest.php`) | `AT09–AT18` | CSRF lifecycle, Zero-Trust session fingerprinting, Binary CV validation, Tenant-scoped Job CRUD, Scoped Job Search, BOLA status mutation, AI ranking, Tenant suspension, Forensic logging, Local storage failover |
| **Layer 3: HTTP REST API & Client JS** | `pytest` + `node --check` (`automated_tests/api/test_http_endpoints.py`) | `AT19–AT24` | Unauthenticated 401 guard, Privilege escalation 403 guard, CSRF 403 guard, HTTP BOLA 403 guard, SQLi/Honeypot/Timing/Error masking, Client ES6 syntax verification across all 7 JS files |
