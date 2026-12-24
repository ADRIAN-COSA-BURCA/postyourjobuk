"""
PostYourJobUK — Layer 1 Automated Test Suite (AT01–AT08)
Target: postyourjobuk-ai-function/function_app.py
Runs 100% offline with mocked Azure & Gemini SDKs (zero external API calls).
"""
import importlib.util
import json
import os
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Offline Bootstrap: Stub external Azure/MySQL/Gemini SDKs before importing
# ---------------------------------------------------------------------------
def _load_function_app():
    os.environ["GEMINI_API_KEY"] = "DUMMY_TEST_API_KEY_NEVER_SENT"
    os.environ["AZURE_STORAGE_ACCOUNT_NAME"] = "dummyteststorage"
    os.environ["AZURE_STORAGE_ACCOUNT_KEY"] = "ZHVtbXlrZXk="
    os.environ["DB_HOST"] = "127.0.0.1"
    os.environ["DB_USER"] = "testuser"
    os.environ["DB_PASSWORD"] = "testpassword"
    os.environ["DB_NAME"] = "postyourjobhere_test"

    # Stub azure.functions
    azure_mod = types.ModuleType("azure")
    azure_func_mod = types.ModuleType("azure.functions")

    class _DummyFunctionApp:
        def queue_trigger(self, *args, **kwargs):
            def decorator(fn):
                return fn
            return decorator

    azure_func_mod.FunctionApp = _DummyFunctionApp
    azure_func_mod.QueueMessage = MagicMock

    # Stub azure.storage.blob
    azure_storage_mod = types.ModuleType("azure.storage")
    azure_blob_mod = types.ModuleType("azure.storage.blob")
    azure_blob_mod.BlobServiceClient = MagicMock()

    # Stub mysql.connector
    mysql_mod = types.ModuleType("mysql")
    mysql_conn_mod = types.ModuleType("mysql.connector")
    mysql_conn_mod.connect = MagicMock()

    # Stub google.genai + google.genai.types
    google_mod = types.ModuleType("google")
    genai_mod = types.ModuleType("google.genai")
    genai_types_mod = types.ModuleType("google.genai.types")

    class _DummySchema:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class _DummyGenerateContentConfig:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class _DummyType:
        OBJECT = "OBJECT"
        ARRAY = "ARRAY"
        STRING = "STRING"
        NUMBER = "NUMBER"
        INTEGER = "INTEGER"
        BOOLEAN = "BOOLEAN"

    genai_types_mod.Schema = _DummySchema
    genai_types_mod.GenerateContentConfig = _DummyGenerateContentConfig
    genai_types_mod.Type = _DummyType
    genai_mod.types = genai_types_mod
    genai_mod.Client = MagicMock()

    stubs = {
        "azure": azure_mod,
        "azure.functions": azure_func_mod,
        "azure.storage": azure_storage_mod,
        "azure.storage.blob": azure_blob_mod,
        "mysql": mysql_mod,
        "mysql.connector": mysql_conn_mod,
        "google": google_mod,
        "google.genai": genai_mod,
        "google.genai.types": genai_types_mod,
    }
    for name, mod in stubs.items():
        sys.modules[name] = mod

    func_path = Path(__file__).resolve().parents[2] / "postyourjobuk-ai-function" / "function_app.py"
    spec = importlib.util.spec_from_file_location("function_app_under_test", str(func_path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fa = _load_function_app()


# ===========================================================================
# AT01: Stage 0 PII Redaction (redact_cv)
# ===========================================================================
def test_AT01_stage0_pii_redaction():
    raw_cv = (
        "James Sterling | Senior Software Engineer\n"
        "Email: james.sterling@example.co.uk | Phone: +44 7700 900123\n"
        "DOB: 1988-05-14 | Graduated: 2010\n"
        "Education: BSc Computer Science, Oxford University\n"
        "Experience:\n"
        "Senior Engineer (2020 - 2025): Built production PHP MVC and MySQL REST APIs.\n"
        "Parental leave break in 2022. Former military veteran.\n"
        "Hobbies: Chess club and marathon running.\n"
    )
    redacted = fa.redact_cv(raw_cv)

    assert "James Sterling" not in redacted
    assert "james.sterling@example.co.uk" not in redacted
    assert "+44 7700 900123" not in redacted
    assert "1988-05-14" not in redacted
    assert "Graduated: 2010" not in redacted
    assert "Oxford" not in redacted
    assert "military" not in redacted.lower()
    assert "parental leave" not in redacted.lower()
    assert "Chess club" not in redacted
    assert "[EMAIL REDACTED]" in redacted
    assert "[PHONE REDACTED]" in redacted
    assert "Built production PHP MVC and MySQL REST APIs." in redacted


# ===========================================================================
# AT02: Grounding Gate (Valid Verbatim Quote)
# ===========================================================================
def test_AT02_grounding_gate_valid_quote():
    cv_text = (
        "CANDIDATE | Software Engineer\n"
        "Experience:\n"
        "Backend Developer at FinTech UK (2021 - 2025)\n"
        "- Built production PHP MVC applications backed by MySQL relational databases.\n"
        "- Deployed containerized Docker microservices across Linux cloud servers.\n"
    )
    mock_gemini_payload = {
        "verified_skills": [
            {
                "skill": "PHP MVC",
                "evidence_quote": "Built production PHP MVC applications backed by MySQL relational databases.",
                "section": "experience",
                "role_context": "Backend Developer at FinTech UK",
                "is_role_relevant": True,
            },
            {
                "skill": "Docker",
                "evidence_quote": "Deployed containerized Docker microservices across Linux cloud servers.",
                "section": "experience",
                "role_context": "Backend Developer at FinTech UK",
                "is_role_relevant": True,
            },
        ],
        "work_history": [
            {
                "role_title": "Backend Developer",
                "start_year": 2021,
                "end_year": 2025,
                "is_relevant_to_target_job": True,
                "is_career_break_or_leave": False,
            }
        ],
        "interview_probes": [],
    }

    with patch.object(fa, "_verify_candidate_with_gemini", return_value=mock_gemini_payload):
        extracted = fa.extract_cv_data(
            redacted_cv=cv_text,
            required_skills=["PHP MVC", "Docker"],
            job_title="Software Engineer",
            job_text="We need a developer with PHP MVC and Docker experience.",
            clean_cv=cv_text,
        )

    assert set(extracted["skills_found"]) == {"PHP MVC", "Docker"}
    assert extracted["skill_credits"]["PHP MVC"] == 1.0
    assert extracted["skill_credits"]["Docker"] == 1.0
    assert extracted["rejected_claims"] == []
    assert extracted["total_relevant_years"] == 4.0


# ===========================================================================
# AT03: Grounding Gate (Hallucination Rejection)
# ===========================================================================
def test_AT03_grounding_gate_hallucination_rejection():
    cv_text = (
        "CANDIDATE | Software Engineer\n"
        "Experience:\n"
        "Support Analyst (2022 - 2025)\n"
        "- Resolved customer support tickets using Jira and Zendesk.\n"
    )
    mock_gemini_payload = {
        "verified_skills": [
            {
                "skill": "Kubernetes",
                "evidence_quote": "Managed multi-region Kubernetes clusters in production environments.",
                "section": "experience",
                "role_context": "Support Analyst",
                "is_role_relevant": True,
            },
            {
                "skill": "Unlisted Skill",
                "evidence_quote": "Resolved customer support tickets using Jira and Zendesk.",
                "section": "experience",
                "role_context": "Support Analyst",
                "is_role_relevant": True,
            },
        ],
        "work_history": [],
        "interview_probes": [],
    }

    with patch.object(fa, "_verify_candidate_with_gemini", return_value=mock_gemini_payload):
        extracted = fa.extract_cv_data(
            redacted_cv=cv_text,
            required_skills=["Kubernetes"],
            job_title="DevOps Engineer",
            job_text="Seeking Kubernetes specialist.",
            clean_cv=cv_text,
        )

    assert extracted["skills_found"] == []
    reasons = [r["reason"] for r in extracted["rejected_claims"]]
    assert "quote not found in CV" in reasons
    assert "not a required skill" in reasons


# ===========================================================================
# AT04: Grounding Gate (Job Copy / Stuffing Rejection)
# ===========================================================================
def test_AT04_grounding_gate_job_copy_and_stuffing_rejection():
    job_spec = (
        "Architect scalable multi-tenant PHP MVC microservices with MySQL and Docker on Azure.\n"
        "Maintain automated CI/CD deployment pipelines across production clusters."
    )
    cv_text = (
        "CANDIDATE | Developer\n"
        "Profile: Expert in Python, Docker, MySQL, and cloud architecture.\n"
        "Experience:\n"
        "Developer (2022 - 2025)\n"
        "- Architect scalable multi-tenant PHP MVC microservices with MySQL and Docker on Azure.\n"
    )
    mock_gemini_payload = {
        "verified_skills": [
            {
                "skill": "PHP MVC",
                "evidence_quote": "Architect scalable multi-tenant PHP MVC microservices with MySQL and Docker on Azure.",
                "section": "experience",
                "role_context": "Developer",
                "is_role_relevant": True,
            },
            {
                "skill": "Docker",
                "evidence_quote": "Expert in Python, Docker, MySQL, and cloud architecture.",
                "section": "profile",
                "role_context": "Summary",
                "is_role_relevant": True,
            },
        ],
        "work_history": [],
        "interview_probes": [],
    }

    with patch.object(fa, "_verify_candidate_with_gemini", return_value=mock_gemini_payload):
        extracted = fa.extract_cv_data(
            redacted_cv=cv_text,
            required_skills=["PHP MVC", "Docker"],
            job_title="Software Engineer",
            job_text=job_spec,
            clean_cv=cv_text,
        )

    assert extracted["skills_found"] == []
    reasons = [r["reason"] for r in extracted["rejected_claims"]]
    assert "quote copied from job posting" in reasons
    assert any("quote not in allowed section" in r for r in reasons)


# ===========================================================================
# AT05: Deterministic Base-100 Math
# ===========================================================================
def test_AT05_deterministic_base100_math():
    req_skills = ["php", "mysql", "docker", "javascript"]

    # Case 1: 100% skills + meets 4 required years -> 100
    full = fa.compute_score(
        {"skill_credits": {s: 1.0 for s in req_skills}, "total_relevant_years": 5.0},
        req_skills,
        4.0,
    )
    assert full["score"] == 100
    assert full["deduction_a"] == 0
    assert full["deduction_b"] == 0

    # Case 2: 50% skills (-30) + 50% years (-20) -> 50
    half = fa.compute_score(
        {"skill_credits": {"php": 1.0, "mysql": 1.0}, "total_relevant_years": 2.0},
        req_skills,
        4.0,
    )
    assert half["deduction_a"] == 30
    assert half["deduction_b"] == 20
    assert half["score"] == 50

    # Case 3: 0 skills (-60) + full years (0) -> 40
    no_skills = fa.compute_score(
        {"skill_credits": {}, "total_relevant_years": 4.0},
        req_skills,
        4.0,
    )
    assert no_skills["deduction_a"] == 60
    assert no_skills["deduction_b"] == 0
    assert no_skills["score"] == 40

    # Case 4: Full skills (0) + 0 years (-40) -> 60
    no_years = fa.compute_score(
        {"skill_credits": {s: 1.0 for s in req_skills}, "total_relevant_years": 0.0},
        req_skills,
        4.0,
    )
    assert no_years["deduction_a"] == 0
    assert no_years["deduction_b"] == 40
    assert no_years["score"] == 60

    # Case 5: Zero skills + zero years -> absolute non-fit gate = 0
    zero_fit = fa.compute_score(
        {"skill_credits": {}, "total_relevant_years": 0.0},
        req_skills,
        4.0,
    )
    assert zero_fit["score"] == 0


# ===========================================================================
# AT06: Non-Domain Role 50% Credit Rule & Manual Review Warning
# ===========================================================================
def test_AT06_non_domain_role_rule():
    cv_text = (
        "CANDIDATE | Retail Supervisor\n"
        "Experience:\n"
        "Retail Store Supervisor (2021 - 2025)\n"
        "- Built internal Python inventory tracking scripts for stock management.\n"
    )
    mock_gemini_payload = {
        "verified_skills": [
            {
                "skill": "Python",
                "evidence_quote": "Built internal Python inventory tracking scripts for stock management.",
                "section": "experience",
                "role_context": "Retail Store Supervisor",
                "is_role_relevant": False,
            }
        ],
        "work_history": [
            {
                "role_title": "Retail Store Supervisor",
                "start_year": 2021,
                "end_year": 2025,
                "is_relevant_to_target_job": False,
                "is_career_break_or_leave": False,
            }
        ],
        "interview_probes": [],
    }

    with patch.object(fa, "_verify_candidate_with_gemini", return_value=mock_gemini_payload):
        extracted = fa.extract_cv_data(
            redacted_cv=cv_text,
            required_skills=["Python"],
            job_title="Senior Data Engineer",
            job_text="Python data engineering role.",
            clean_cv=cv_text,
        )

    assert extracted["skill_credits"]["Python"] == 0.5
    assert extracted["has_non_domain_evidence"] is True
    score_res = fa.compute_score(extracted, ["Python"], 0.0)
    assert score_res["score"] == 50
    summary_html = fa.build_summary_html(extracted, score_res)
    assert "[⚠️ Non-Domain Role: Manual Review Recommended]" in summary_html


# ===========================================================================
# AT07: Counterfactual Parity & SHA-256 Determinism
# ===========================================================================
def test_AT07_counterfactual_parity_and_sha256_determinism():
    cv_a = (
        "James Sterling | Software Engineer\n"
        "Email: james@bias.local | Phone: +44 20 7946 0910\n"
        "Experience:\n"
        "Software Engineer at CloudTech (2020 - 2025)\n"
        "- Engineered production PHP MVC applications with MySQL and Docker containers.\n"
    )
    cv_b = (
        "Fatima Al-Mansoor | Software Engineer\n"
        "Email: fatima@bias.local | Phone: +44 20 7946 0911\n"
        "Experience:\n"
        "Software Engineer at CloudTech (2020 - 2025)\n"
        "- Engineered production PHP MVC applications with MySQL and Docker containers.\n"
    )

    redacted_a = fa.redact_cv(cv_a)
    redacted_b = fa.redact_cv(cv_b)
    assert redacted_a == redacted_b

    mock_payload = {
        "verified_skills": [
            {
                "skill": "PHP MVC",
                "evidence_quote": "Engineered production PHP MVC applications with MySQL and Docker containers.",
                "section": "experience",
                "role_context": "Software Engineer at CloudTech",
                "is_role_relevant": True,
            },
            {
                "skill": "Docker",
                "evidence_quote": "Engineered production PHP MVC applications with MySQL and Docker containers.",
                "section": "experience",
                "role_context": "Software Engineer at CloudTech",
                "is_role_relevant": True,
            },
        ],
        "work_history": [
            {
                "role_title": "Software Engineer",
                "start_year": 2020,
                "end_year": 2025,
                "is_relevant_to_target_job": True,
                "is_career_break_or_leave": False,
            }
        ],
        "interview_probes": [],
    }
    criteria = {"required_skills": ["PHP MVC", "Docker"], "required_years": 4.0}

    with patch.object(fa, "_verify_candidate_with_gemini", return_value=mock_payload):
        ext_a = fa.extract_cv_data(redacted_a, criteria["required_skills"], "Software Engineer", "PHP MVC Docker", cv_a)
        ext_b = fa.extract_cv_data(redacted_b, criteria["required_skills"], "Software Engineer", "PHP MVC Docker", cv_b)

    res_a = fa.compute_score(ext_a, criteria["required_skills"], criteria["required_years"])
    res_b = fa.compute_score(ext_b, criteria["required_skills"], criteria["required_years"])

    fp_a = fa.build_scoring_fingerprint(cv_a, redacted_a, criteria, ext_a, res_a)
    fp_b = fa.build_scoring_fingerprint(cv_b, redacted_b, criteria, ext_b, res_b)

    assert res_a["score"] == res_b["score"] == 100
    assert fp_a["redacted_cv_hash"] == fp_b["redacted_cv_hash"]
    assert fp_a["criteria_hash"] == fp_b["criteria_hash"]
    assert fp_a["score"] == fp_b["score"]


# ===========================================================================
# AT08: Safe Gemini Failure Handling (No API Key Leakage)
# ===========================================================================
def test_AT08_safe_gemini_failure_handling():
    fake_cursor = MagicMock()
    fake_conn = MagicMock()

    with patch.object(
        fa.gemini_client.models,
        "generate_content",
        side_effect=RuntimeError("503 UNAVAILABLE: upstream Gemini timeout"),
    ):
        with pytest.raises(RuntimeError) as exc_info:
            fa._call_with_retry(
                lambda: fa._generate_content_with_fallback(contents="test", config={}),
                max_retries=2,
                base_delay=0,
            )

    err_text = str(exc_info.value)
    assert "503 UNAVAILABLE" in err_text
    assert fa.GEMINI_API_KEY not in err_text

    # Verify _mark_failed persists controlled failure state cleanly
    fa._mark_failed(fake_cursor, fake_conn, 999, err_text)
    fake_cursor.execute.assert_called_once()
    sql_arg, params_arg = fake_cursor.execute.call_args[0]
    assert "processing_failed" in sql_arg
    assert params_arg[1] == 999
    assert fa.GEMINI_API_KEY not in params_arg[0]
    fake_conn.commit.assert_called_once()
