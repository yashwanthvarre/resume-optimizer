"""Unit tests for the guardrails that run on model output (ro/analyzer.py). No API calls are made."""
import pytest

from ro import analyzer as a

PARAS = [
    {"id": "p0", "text": "ALEX SAMPLE", "kind": "text", "section": "Header"},
    {"id": "p1", "text": "• Built services in Python.", "kind": "bullet", "section": "Experience"},
    {"id": "p2", "text": "Cut incidents by 30%.", "kind": "bullet", "section": "Experience"},
    {"id": "p3", "text": "Python, Flask, SQL", "kind": "text", "section": "Skills"},
]


class TestValidateChanges:
    def test_drops_unknown_duplicate_empty_and_no_op_edits(self):
        raw = {"changes": [
            {"target_id": "p9", "new_text": "x"},
            {"target_id": "p3", "new_text": "Python, Flask, SQL, AWS"},
            {"target_id": "p3", "new_text": "Python, Flask, SQL, Docker"},
            {"target_id": "p2", "new_text": "   "},
            {"target_id": "p0", "new_text": "ALEX SAMPLE"},
        ]}
        out = a.validate_changes(raw, PARAS)
        assert [c["target_id"] for c in out["changes"]] == ["p3"]
        reasons = " | ".join(out["dropped"])
        for why in ("doesn't exist", "same paragraph twice", "is empty", "doesn't change anything"):
            assert why in reasons

    def test_restores_bullet_glyph_the_model_dropped(self):
        raw = {"changes": [{"target_id": "p1", "new_text": "Built REST services in Python."}]}
        (change,) = a.validate_changes(raw, PARAS)["changes"]
        assert change["new_text"] == "• Built REST services in Python."

    def test_flags_numbers_that_are_not_in_the_resume(self):
        raw = {"changes": [
            {"target_id": "p2", "new_text": "Cut incidents by 30% across 12 services."},
        ]}
        (change,) = a.validate_changes(raw, PARAS)["changes"]
        assert any("12" in w for w in change["warnings"])
        assert not any("30%" in w for w in change["warnings"])

    def test_numbers_from_known_text_are_trusted(self):
        raw = {"changes": [{"target_id": "p2", "new_text": "Cut incidents by 30% across 12 services."}]}
        (change,) = a.validate_changes(raw, PARAS, known_text="I ran 12 services")["changes"]
        assert change["warnings"] == []

    def test_flags_edits_much_longer_than_the_original(self):
        raw = {"changes": [{"target_id": "p3", "new_text": "Python, Flask, SQL, " + "Kubernetes, " * 10}]}
        (change,) = a.validate_changes(raw, PARAS)["changes"]
        assert any("longer" in w for w in change["warnings"])

    def test_respects_edit_limit(self):
        raw = {"changes": [
            {"target_id": "p2", "new_text": "Cut incidents by 30%, fast."},
            {"target_id": "p3", "new_text": "Python, Flask, SQL, AWS"},
        ]}
        out = a.validate_changes(raw, PARAS, limit=1)
        assert len(out["changes"]) == 1
        assert any("limit" in d for d in out["dropped"])

    def test_sorts_changes_into_resume_order(self):
        raw = {"changes": [
            {"target_id": "p3", "new_text": "Python, Flask, SQL, AWS"},
            {"target_id": "p1", "new_text": "• Built APIs in Python."},
        ]}
        assert [c["target_id"] for c in a.validate_changes(raw, PARAS)["changes"]] == ["p1", "p3"]


class TestSpelling:
    KWS = [{"term": "JavaScript", "variants": ["JS"]}, {"term": "Kubernetes", "variants": ["k8s"]},
           {"term": "Node.js"}]

    def test_rewrites_variants_to_the_jd_spelling(self):
        text, fixed = a.fix_spelling("Wrote javascript and JS, deployed on k8s with nodejs", self.KWS)
        assert text == "Wrote JavaScript and JavaScript, deployed on Kubernetes with Node.js"
        assert ("k8s", "Kubernetes") in fixed and ("nodejs", "Node.js") in fixed

    def test_leaves_correct_spelling_alone(self):
        text, fixed = a.fix_spelling("Shipped Node.js services", self.KWS)
        assert text == "Shipped Node.js services" and fixed == []

    def test_variant_inside_another_keyword_is_not_rewritten(self):
        # Regression: the "JS" variant of JavaScript used to turn "Node.js" into "Node.JavaScript"
        text, fixed = a.fix_spelling("Used JS and Node.js", self.KWS)
        assert text == "Used JavaScript and Node.js"
        assert fixed == [("JS", "JavaScript")]

    def test_spelling_changes_skip_header_and_headings(self):
        paras = [
            {"id": "h", "text": "nodejs dev", "kind": "text", "section": "Header"},
            {"id": "s", "text": "SKILLS", "kind": "heading", "section": "Skills"},
            {"id": "b", "text": "Built nodejs services", "kind": "bullet", "section": "Experience"},
        ]
        out = a.spelling_changes([], paras, {"keywords": self.KWS})
        assert [c["target_id"] for c in out] == ["b"]
        assert out[0]["new_text"] == "Built Node.js services"

    @pytest.mark.parametrize("short,term,ok", [
        ("k8s", "Kubernetes", True), ("JS", "JavaScript", True), ("xyz", "Kubernetes", False),
        ("Kubernetes", "k8s", False),
    ])
    def test_abbreviation_detection(self, short, term, ok):
        assert a._abbrev(short, term) is ok


class TestMentions:
    def test_plural_and_singular_match_each_other(self):
        assert a.mentions("Built REST APIs", "REST API")
        assert a.mentions("Built a REST API", "REST APIs")

    def test_exact_vs_loose(self):
        assert not a.mentions("javascript", "JavaScript")
        assert a.mentions_loose("javascript", "JavaScript")


class TestCoverLetter:
    BODY = ("I build reliable backend services in Python and have cut incidents by 30% at Acme. " * 25).strip()

    def test_fills_defaults_and_counts_words(self):
        out = a.validate_cover_letter({"paragraphs": [self.BODY]}, "Cut incidents by 30%.")
        assert out["greeting"] == "Dear Hiring Team,"
        assert out["closing"] == "Sincerely,"
        assert out["word_count"] == len(self.BODY.split())
        assert out["warnings"] == []

    def test_warns_on_short_letters_stock_phrases_and_new_numbers(self):
        raw = {"paragraphs": ["I am writing to express interest. I grew revenue 45%."]}
        warnings = " ".join(a.validate_cover_letter(raw, "nothing numeric")["warnings"])
        assert "short" in warnings
        assert "stock phrase" in warnings
        assert "45%" in warnings

    def test_drops_blank_paragraphs_and_normalises_whitespace(self):
        out = a.validate_cover_letter({"paragraphs": ["  Hello\n  world  ", "", "   "]}, "")
        assert out["paragraphs"] == ["Hello world"]
