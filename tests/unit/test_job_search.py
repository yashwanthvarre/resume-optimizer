"""Tests for the freshness / dedupe filter applied to job search results (ro/job_search.py)."""
from datetime import datetime, timedelta, timezone

from ro.job_search import MAX_AGE_MIN, WANT, validate_jobs

NOW = datetime(2026, 12, 12, 18, 0, tzinfo=timezone.utc)


def job(**kw):
    base = {"title": "Backend Engineer", "company": "Globex", "url": "https://boards.greenhouse.io/globex/jobs/1",
            "posted_age_minutes": 30}
    base.update(kw)
    return base


def test_keeps_a_fresh_valid_posting():
    out = validate_jobs({"jobs": [job()]}, NOW)
    assert len(out["jobs"]) == 1 and out["dropped"] == []
    assert out["jobs"][0]["age_minutes"] == 30
    assert out["jobs"][0]["source"] == "boards.greenhouse.io"


def test_uses_iso_timestamp_when_present():
    posted = (NOW - timedelta(minutes=45)).isoformat()
    out = validate_jobs({"jobs": [job(posted_at=posted, posted_age_minutes=None)]}, NOW)
    assert out["jobs"][0]["age_minutes"] == 45


def test_drops_stale_unknown_and_future_postings():
    raw = {"jobs": [
        job(posted_age_minutes=MAX_AGE_MIN + 1, url="https://a.example/1"),
        job(posted_age_minutes=None, url="https://a.example/2"),
        job(posted_at=(NOW + timedelta(hours=1)).isoformat(), url="https://a.example/3"),
    ]}
    out = validate_jobs(raw, NOW)
    assert out["jobs"] == []
    reasons = " | ".join(out["dropped"])
    assert "minutes ago" in reasons and "unknown" in reasons and "future" in reasons


def test_drops_search_pages_and_bad_links():
    raw = {"jobs": [
        job(url="https://www.linkedin.com/jobs/search?keywords=python"),
        job(url="ftp://example.com/job", company="Initech"),
        job(url="", company="Hooli"),
    ]}
    out = validate_jobs(raw, NOW)
    assert out["jobs"] == []
    assert any("search page" in d for d in out["dropped"])
    assert sum("no valid link" in d for d in out["dropped"]) == 2


def test_drops_missing_title_or_company():
    out = validate_jobs({"jobs": [job(title=""), job(company="  ")]}, NOW)
    assert out["jobs"] == [] and len(out["dropped"]) == 2


def test_dedupes_by_url_and_by_company_title():
    raw = {"jobs": [
        job(),
        job(url="https://www.boards.greenhouse.io/globex/jobs/1/"),  # same URL, different form
        job(url="https://lever.co/globex/abc", title="backend  engineer"),  # same role elsewhere
    ]}
    out = validate_jobs(raw, NOW)
    assert len(out["jobs"]) == 1
    assert out["dropped"].count("Backend Engineer at Globex: duplicate") == 1


def test_caps_results_at_want():
    raw = {"jobs": [job(company=f"Co{i}", url=f"https://x.example/{i}") for i in range(WANT + 3)]}
    assert len(validate_jobs(raw, NOW)["jobs"]) == WANT


def test_ignores_malformed_entries():
    out = validate_jobs({"jobs": ["not a dict", None, job()]}, NOW)
    assert len(out["jobs"]) == 1
