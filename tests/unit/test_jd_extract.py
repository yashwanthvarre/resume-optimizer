"""Tests for job-description extraction helpers (ro/jd_fetch.py). No network access."""
import json

import pytest

from ro import jd_fetch as jf


def test_html_to_text_keeps_structure():
    html = "<h2>Role</h2><p>Build &amp; ship</p><ul><li>Python</li><li>AWS</li></ul>"
    assert jf.html_to_text(html) == "Role\nBuild & ship\n\n• Python\n• AWS"


def test_html_to_text_handles_empty_input():
    assert jf.html_to_text("") == ""
    assert jf.html_to_text(None) == ""


@pytest.mark.parametrize("url,expected", [
    ("https://www.linkedin.com/jobs/view/senior-engineer-at-acme-3812345678/", "3812345678"),
    ("https://www.linkedin.com/jobs/view/3812345678", "3812345678"),
    ("https://www.linkedin.com/jobs/search/?currentJobId=3999999999", "3999999999"),
    ("https://example.com/jobs/view/1234567", None),
    ("https://www.linkedin.com/in/someone", None),
])
def test_linkedin_id(url, expected):
    assert jf._linkedin_id(url) == expected


def _page(node):
    return f'<html><script type="application/ld+json">{json.dumps(node)}</script></html>'


def test_reads_jobposting_structured_data():
    desc = "<p>" + "Build backend services in Python. " * 20 + "</p>"
    page = _page({"@context": "https://schema.org", "@type": "JobPosting", "title": "Backend Engineer",
                  "hiringOrganization": {"@type": "Organization", "name": "Globex"}, "description": desc,
                  "skills": "Python, AWS"})
    out = jf._from_jsonld(page)
    assert out["title"] == "Backend Engineer"
    assert out["company"] == "Globex"
    assert out["text"].startswith("Backend Engineer — Globex")
    assert "Skills:\nPython, AWS" in out["text"]


def test_finds_jobposting_nested_in_a_graph():
    desc = "x " * 300
    page = _page({"@graph": [{"@type": "WebPage"}, {"@type": ["JobPosting"], "title": "SRE", "description": desc}]})
    assert jf._from_jsonld(page)["title"] == "SRE"


def test_ignores_short_or_missing_descriptions_and_bad_json():
    assert jf._from_jsonld(_page({"@type": "JobPosting", "title": "T", "description": "too short"})) is None
    assert jf._from_jsonld('<script type="application/ld+json">{not json</script>') is None
    assert jf._from_jsonld("<html></html>") is None
