"""
PostYourJobUK — Layer 3 HTTP REST API Automated Test Suite (AT19–AT23)
Target: Isolated Docker test-web container at http://127.0.0.1:18080
"""
import os
import time
import requests

BASE_URL = os.getenv("TEST_WEB_URL", "http://127.0.0.1:18080")


def _login_recruiter(email: str = "alpha@test.local", password: str = "password"):
    s = requests.Session()
    s.headers.update({"User-Agent": "PostYourJobUK-AutomatedTest/1.0"})
    resp = s.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": email, "password": password},
        timeout=10,
    )
    assert resp.status_code == 200, f"Login failed: {resp.status_code} {resp.text}"
    data = resp.json()
    assert data.get("success") is True
    return s, data.get("csrf_token", "")


# ===========================================================================
# AT19: Unauthenticated API Guard (HTTP 401 JSON)
# ===========================================================================
def test_AT19_unauthenticated_api_guard():
    for path in ["/api/dashboard", "/api/applicants?job_id=101", "/api/admin/dashboard"]:
        r = requests.get(f"{BASE_URL}{path}", timeout=10)
        assert r.status_code == 401, f"Expected 401 on {path}, got {r.status_code}"
        body = r.json()
        assert body.get("success") is False


# ===========================================================================
# AT20: Privilege Escalation Guard (Recruiter -> Admin endpoints => HTTP 403)
# ===========================================================================
def test_AT20_privilege_escalation_guard():
    session, _ = _login_recruiter("alpha@test.local", "password")

    for path in ["/api/admin/dashboard", "/api/admin/tenants/detail?id=2"]:
        r = session.get(f"{BASE_URL}{path}", timeout=10)
        assert r.status_code == 403, f"Expected 403 Forbidden for recruiter on {path}, got {r.status_code}: {r.text}"
        body = r.json()
        assert body.get("success") is False


# ===========================================================================
# AT21: CSRF API Guard (POST without X-CSRF-Token => HTTP 403)
# ===========================================================================
def test_AT21_csrf_api_guard():
    session, _ = _login_recruiter("alpha@test.local", "password")

    r1 = session.post(
        f"{BASE_URL}/api/jobs/store",
        json={
            "title": "Unauthorized CSRF Job",
            "description": "A description long enough to pass fifty character validation rule easily.",
            "requirements": "PHP, MySQL",
        },
        timeout=10,
    )
    assert r1.status_code == 403, f"Expected 403 on /api/jobs/store without CSRF, got {r1.status_code}"

    r2 = session.post(
        f"{BASE_URL}/api/applicants/status",
        json={"applicant_id": 1001, "job_id": 101, "status": "interviewing"},
        timeout=10,
    )
    assert r2.status_code == 403, f"Expected 403 on /api/applicants/status without CSRF, got {r2.status_code}"


# ===========================================================================
# AT22: HTTP BOLA Tampering (Tenant 1 mutating Tenant 2 resources => HTTP 403)
# ===========================================================================
def test_AT22_http_bola_tampering():
    session, csrf = _login_recruiter("alpha@test.local", "password")
    headers = {"X-CSRF-Token": csrf}

    # Tenant 1 tries to mutate Tenant 2's applicant 2001
    r1 = session.post(
        f"{BASE_URL}/api/applicants/status",
        headers=headers,
        json={"applicant_id": 2001, "job_id": 201, "status": "rejected"},
        timeout=10,
    )
    assert r1.status_code == 403, f"Expected 403 on cross-tenant applicant status, got {r1.status_code}"

    # Tenant 1 tries to delete Tenant 2's job 201
    r2 = session.post(
        f"{BASE_URL}/api/jobs/delete",
        headers=headers,
        json={"id": 201},
        timeout=10,
    )
    assert r2.status_code == 403, f"Expected 403 on cross-tenant job delete, got {r2.status_code}"


# ===========================================================================
# AT23: SQLi, Bot Trap (Honeypot & <2s Timing), and Error Masking
# ===========================================================================
def test_AT23_sqli_bot_trap_and_error_masking():
    s = requests.Session()
    s.headers.update({"User-Agent": "PostYourJobUK-AutomatedTest/1.0"})

    # 1. SQL Injection attempt on login
    r_sqli = s.post(
        f"{BASE_URL}/api/auth/login",
        json={"email": "' OR '1'='1", "password": "' OR '1'='1"},
        timeout=10,
    )
    assert r_sqli.status_code in (400, 401), f"Unexpected SQLi status: {r_sqli.status_code}"
    raw_lower = r_sqli.text.lower()
    for leak in ("sqlstate", "pdoexception", "syntax error", "/var/www/html", "stack trace"):
        assert leak not in raw_lower, f"Sensitive error detail leaked: {leak}"

    # Seed public session + CSRF token
    r_sess = s.get(f"{BASE_URL}/api/auth/session", timeout=10)
    csrf = r_sess.json().get("csrf_token", "")
    assert csrf

    # 2. Filled Honeypot Trap => HTTP 400
    r_honey = s.post(
        f"{BASE_URL}/api/apply",
        headers={"X-CSRF-Token": csrf},
        data={
            "job_id": "101",
            "name": "Spam Bot",
            "email": "bot@spam.local",
            "candidate_website_url": "https://spam-bot.example",
            "form_rendered_at": str(int(time.time()) - 10),
        },
        timeout=10,
    )
    assert r_honey.status_code == 400, f"Expected 400 on honeypot trigger, got {r_honey.status_code}"

    # 3. <2s Bot Speed Trap => HTTP 429 (or 400)
    r_fast = s.post(
        f"{BASE_URL}/api/apply",
        headers={"X-CSRF-Token": csrf},
        data={
            "job_id": "101",
            "name": "Fast Bot",
            "email": "fast@spam.local",
            "candidate_website_url": "",
            "form_rendered_at": str(int(time.time())),
        },
        timeout=10,
    )
    assert r_fast.status_code in (400, 429), f"Expected 400/429 on <2s bot trap, got {r_fast.status_code}"
    for leak in ("sqlstate", "pdoexception", "/var/www/html", "fatal error"):
        assert leak not in r_fast.text.lower()
