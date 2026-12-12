"""Unit tests for resume parsing, file naming and keyword matching (ro/resume_io.py)."""
import pytest

from ro import resume_io as r


# ---------- parsing ----------

class TestParseResume:
    def test_parses_docx_into_typed_paragraphs(self, sample_resume):
        parsed = r.parse_resume(sample_resume)
        assert parsed["source_type"] == "docx"
        kinds = {p["text"]: p["kind"] for p in parsed["paragraphs"]}
        assert kinds["SUMMARY"] == "heading"
        assert kinds["EXPERIENCE"] == "heading"
        assert kinds["Helped teammates with code reviews."] == "bullet"

    def test_assigns_sections_in_reading_order(self, sample_resume):
        paras = r.parse_resume(sample_resume)["paragraphs"]
        by_text = {p["text"]: p["section"] for p in paras}
        assert by_text["ALEX SAMPLE"] == "Header"
        assert by_text["Built services in Python and Flask that handled customer orders."] == "Experience"
        assert by_text["Python, Flask, SQL, AWS, Git, Docker"] == "Skills"

    def test_paragraph_ids_are_unique(self, sample_resume):
        ids = [p["id"] for p in r.parse_resume(sample_resume)["paragraphs"]]
        assert len(ids) == len(set(ids))

    def test_keeps_text_from_formatted_runs(self, sample_resume):
        texts = [p["text"] for p in r.parse_resume(sample_resume)["paragraphs"]]
        # "AWS" is an italic run in the middle of the bullet
        assert "Worked on AWS deployments and fixed bugs, cutting incidents by 30%." in texts

    def test_contact_header_is_name_plus_contact_line(self, sample_resume):
        paras = r.parse_resume(sample_resume)["paragraphs"]
        assert r.contact_header(paras) == [
            "ALEX SAMPLE",
            "alex@example.com | (555) 010-2000 | linkedin.com/in/alexsample",
        ]


# ---------- output file names ----------

class TestFileNames:
    def test_name_words_splits_and_title_cases(self):
        assert r.name_words("ALEX J. SAMPLE") == ["Alex", "J", "Sample"]

    def test_name_words_handles_missing_header(self):
        assert r.name_words(None) == []

    @pytest.mark.parametrize("role,expected", [
        ("Senior Software Engineer II - Remote", ["Senior", "Software", "Engineer", "II"]),
        ("Full-time Backend Engineer, Hybrid", ["Backend", "Engineer"]),
    ])
    def test_role_words_drops_work_arrangement_noise(self, role, expected):
        assert r.role_words(role) == expected

    @pytest.mark.parametrize("company,expected", [
        ("Acme Corp, Inc.", ["Acme"]),
        ("Globex LLC", ["Globex"]),
    ])
    def test_company_words_drops_legal_suffixes(self, company, expected):
        assert r.company_words(company) == expected

    def test_file_stem_combines_parts(self):
        stem = r.file_stem(["Alex", "Sample"], ["Senior", "Engineer"], "Resume", ["Acme"])
        assert stem == "Alex_Sample_Acme_Senior_Engineer_Resume"

    def test_file_stem_without_role_or_company(self):
        assert r.file_stem(["Alex", "Sample"], [], "Cover_Letter") == "Alex_Sample_Cover_Letter"

    def test_file_stem_is_filesystem_safe(self):
        stem = r.file_stem(r.name_words("Zoë O'Brien"), r.role_words("C++ / Rust Dev"), "Resume",
                           r.company_words("Ünïcode & Co"))
        assert stem == "Zoe_OBrien_Unicode_CPP_Rust_Dev_Resume"
        assert all(ch.isascii() and (ch.isalnum() or ch == "_") for ch in stem)

    def test_output_path_never_overwrites(self, tmp_path):
        first = r.output_path(tmp_path, "Alex_Resume")
        first.write_text("x")
        second = r.output_path(tmp_path, "Alex_Resume")
        assert second != first and not second.exists()


# ---------- keyword matching ----------

class TestKeywords:
    @pytest.mark.parametrize("term,base", [("APIs", "API"), ("pipelines", "pipeline"), ("AWS", "AWS")])
    def test_kw_base_singularises_plurals_only(self, term, base):
        assert r.kw_base(term) == base

    def test_exact_match_respects_jd_spelling(self):
        assert r.kw_regex("Node.js").search("Built on Node.js")
        assert not r.kw_regex("Node.js").search("Built on nodejs")

    def test_loose_match_ignores_case_and_punctuation(self):
        assert r.kw_regex("Node.js", loose=True).search("Built on nodejs")

    def test_matches_whole_words_only(self):
        assert not r.kw_regex("Java").search("JavaScript developer")

    def test_keyword_spans_finds_each_occurrence(self):
        text = "Built REST APIs on AWS using Node.js"
        spans = r.keyword_spans(text, ["REST API", "AWS", "Node.js"])
        assert [text[a:b] for a, b in spans] == ["REST APIs", "AWS", "Node.js"]

    def test_loose_only_reports_misspellings_not_exact_hits(self):
        hits = r.loose_only("Experience with nodejs and Node.js", "Node.js")
        assert [m.group(0).strip() for m, _ in hits] == ["nodejs"]


class TestJustify:
    LONG = "Designed and shipped a service in Python and Flask that handled customer orders for many regions."

    def test_long_body_bullet_is_justified(self):
        assert r.justify_ok("bullet", self.LONG)

    @pytest.mark.parametrize("kind,text", [
        ("heading", LONG),
        ("bullet", "Short bullet."),
        ("text", "Acme Corp\tSoftware Engineer\tJan 2022 – Present" + " filler" * 10),
        ("bullet", LONG.replace("Flask", "Flask\nand")),
    ])
    def test_rows_headings_and_short_lines_are_not_justified(self, kind, text):
        assert not r.justify_ok(kind, text)


def test_split_new_bullets_separates_added_lines():
    first, extra = r.split_new_bullets({"kind": "bullet", "text": "a"}, "First\n• Second\n- Third")
    assert first == "First"
    assert extra == ["• Second", "- Third"]
