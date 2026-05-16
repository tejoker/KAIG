"""Unit tests for scripts/extract.py pipeline primitives.

Covers paper fetch (mocked urllib), HTML text extractor, quote validation,
candidate validation, and prompt builder. All offline.
"""

from __future__ import annotations

import sys
import unittest
import urllib.error
from io import BytesIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import extract  # noqa: E402


class _FakeResponse:
    """Minimal urllib response stand-in for context-manager use."""

    def __init__(self, body: bytes, status: int = 200):
        self._buf = BytesIO(body)
        self.status = status

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self._buf.close()
        return False


def _mk_ar5iv_html(body_text: str) -> bytes:
    return (
        "<html><head><title>x</title></head><body>"
        "<section><h1>Architecture</h1><p>" + body_text + "</p></section>"
        "</body></html>"
    ).encode("utf-8")


# ---------------------------------------------------------------- fetch_paper

class FetchPaperTests(unittest.TestCase):
    def test_ar5iv_html_success_path(self):
        body = "Llama 2 uses rotary positional embeddings (RoPE). " * 40
        html = _mk_ar5iv_html(body)

        def fake_urlopen(req, timeout=None):  # noqa: ARG001
            self.assertIn("ar5iv.labs.arxiv.org", req.full_url)
            return _FakeResponse(html, status=200)

        with mock.patch("scripts.extract.urllib.request.urlopen", side_effect=fake_urlopen):
            paper = extract.fetch_paper("2307.09288")

        self.assertEqual(paper["source"], "ar5iv HTML")
        self.assertIn("ar5iv.labs.arxiv.org", paper["url"])
        self.assertIn("rotary positional embeddings", paper["text"])
        self.assertGreater(len(paper["text"]), 500)

    def test_falls_back_to_abstract_when_ar5iv_returns_could_not_generate(self):
        ar5iv_body = (
            b"<html><body><p>Could not generate HTML for this paper.</p></body></html>"
        )
        abstract_body = (
            "<html><body><blockquote class='abstract'>"
            "<p>This paper proposes a sparse mixture-of-experts model.</p>"
            "</blockquote></body></html>"
        ).encode("utf-8")

        def fake_urlopen(req, timeout=None):  # noqa: ARG001
            if "ar5iv" in req.full_url:
                return _FakeResponse(ar5iv_body, status=200)
            return _FakeResponse(abstract_body, status=200)

        with mock.patch("scripts.extract.urllib.request.urlopen", side_effect=fake_urlopen):
            paper = extract.fetch_paper("2401.04088")

        self.assertEqual(paper["source"], "arxiv abstract")
        self.assertIn("arxiv.org/abs/", paper["url"])
        self.assertIn("sparse mixture-of-experts", paper["text"])

    def test_falls_back_to_abstract_when_ar5iv_returns_http_error(self):
        abstract_body = b"<html><body><p>Abstract content here.</p></body></html>"

        def fake_urlopen(req, timeout=None):  # noqa: ARG001
            if "ar5iv" in req.full_url:
                raise urllib.error.HTTPError(
                    req.full_url, 404, "Not Found", hdrs=None, fp=BytesIO(b"missing")
                )
            return _FakeResponse(abstract_body, status=200)

        with mock.patch("scripts.extract.urllib.request.urlopen", side_effect=fake_urlopen):
            paper = extract.fetch_paper("9999.99999")

        # 404 from ar5iv -> falls through ar5iv branch, hits abstract path
        self.assertEqual(paper["source"], "arxiv abstract")
        self.assertIn("Abstract content", paper["text"])

    def test_url_error_propagates_as_runtime_error(self):
        def fake_urlopen(req, timeout=None):  # noqa: ARG001
            raise urllib.error.URLError("dns fail")

        with mock.patch("scripts.extract.urllib.request.urlopen", side_effect=fake_urlopen):
            with self.assertRaises(RuntimeError) as cm:
                extract.fetch_paper("2307.09288")
        self.assertIn("fetch failed", str(cm.exception))


# ----------------------------------------------------------- _TextExtractor

class TextExtractorTests(unittest.TestCase):
    def test_basic_paragraph_text(self):
        html = "<html><body><p>Hello world.</p><p>Second line.</p></body></html>"
        parser = extract._TextExtractor()
        parser.feed(html)
        text = parser.get_text()
        self.assertIn("Hello world.", text)
        self.assertIn("Second line.", text)

    def test_script_and_style_tags_are_stripped(self):
        html = (
            "<html><body>"
            "<script>alert('XSS payload should not appear');</script>"
            "<style>body{color:red;background:'STYLE TOKEN'}</style>"
            "<p>Visible content here.</p>"
            "<noscript>NOSCRIPT TOKEN</noscript>"
            "</body></html>"
        )
        parser = extract._TextExtractor()
        parser.feed(html)
        text = parser.get_text()
        self.assertIn("Visible content here.", text)
        self.assertNotIn("XSS payload", text)
        self.assertNotIn("STYLE TOKEN", text)
        self.assertNotIn("NOSCRIPT TOKEN", text)

    def test_heading_inserts_newline_separator(self):
        html = "<html><body><h2>Section A</h2><p>Body A.</p><h2>Section B</h2><p>Body B.</p></body></html>"
        parser = extract._TextExtractor()
        parser.feed(html)
        text = parser.get_text()
        # The transitions between heading and body should be on separate lines
        self.assertIn("Section A", text)
        self.assertIn("Body A.", text)
        self.assertNotIn("Section ABody A.", text)

    def test_whitespace_collapsed(self):
        html = "<html><body><p>too      many    spaces</p></body></html>"
        parser = extract._TextExtractor()
        parser.feed(html)
        text = parser.get_text()
        self.assertIn("too many spaces", text)


# ----------------------------------------------------------- quote_in_text

class QuoteInTextTests(unittest.TestCase):
    def test_exact_match(self):
        paper = "We use grouped query attention with 8 key-value heads."
        self.assertTrue(extract.quote_in_text("grouped query attention", paper))

    def test_whitespace_collapsed_match(self):
        paper = "We use\ngrouped query   attention\nwith 8 KV heads."
        # Quote has different internal whitespace; should still match after normalize
        self.assertTrue(extract.quote_in_text("grouped query attention with 8 KV heads.", paper))

    def test_case_insensitive_match(self):
        paper = "Rotary Positional Embeddings (RoPE) are used."
        self.assertTrue(extract.quote_in_text("rotary positional embeddings (rope)", paper))

    def test_false_negative_on_different_content(self):
        paper = "We use grouped query attention."
        self.assertFalse(extract.quote_in_text("multi head attention with bias", paper))

    def test_empty_quote_returns_false(self):
        self.assertFalse(extract.quote_in_text("", "some paper text"))

    def test_empty_paper_returns_false(self):
        self.assertFalse(extract.quote_in_text("a quote", ""))


# -------------------------------------------------------- validate_candidates

class ValidateCandidatesTests(unittest.TestCase):
    def setUp(self):
        self.paper = (
            "Section 2.2. We use rotary positional embeddings (RoPE, Su et al.). "
            "We apply RMSNorm pre-normalization. "
            "SwiGLU activation function is adopted for the FFN."
        )
        self.known = {"rope", "rms-norm", "swiglu-ffn"}

    def _claim(self, **overrides):
        base = {
            "rel": "REUSES",
            "component_uid": "rope",
            "proposed_new_component": False,
            "section": "Section 2.2",
            "quote": "rotary positional embeddings (RoPE, Su et al.)",
        }
        base.update(overrides)
        return base

    def test_all_valid_claims_pass(self):
        cands = {
            "claims": [
                self._claim(),
                self._claim(component_uid="rms-norm", quote="RMSNorm pre-normalization"),
                self._claim(component_uid="swiglu-ffn",
                            quote="SwiGLU activation function is adopted"),
            ]
        }
        out = extract.validate_candidates(cands, self.paper, self.known)
        self.assertEqual(len(out), 3)
        for c in out:
            self.assertTrue(c["validation"]["passed"], c["validation"])
            self.assertEqual(c["validation"]["issues"], [])

    def test_flags_quote_not_in_paper(self):
        cands = {"claims": [self._claim(quote="This phrase does not appear at all")]}
        out = extract.validate_candidates(cands, self.paper, self.known)
        self.assertFalse(out[0]["validation"]["passed"])
        self.assertTrue(any("quote not found" in i for i in out[0]["validation"]["issues"]))

    def test_flags_unknown_component_uid(self):
        cands = {"claims": [self._claim(component_uid="not-a-real-component")]}
        out = extract.validate_candidates(cands, self.paper, self.known)
        self.assertFalse(out[0]["validation"]["passed"])
        self.assertTrue(any("not in known vocabulary" in i for i in out[0]["validation"]["issues"]))

    def test_flags_bad_rel_value(self):
        cands = {"claims": [self._claim(rel="DELETES")]}
        out = extract.validate_candidates(cands, self.paper, self.known)
        self.assertFalse(out[0]["validation"]["passed"])
        self.assertTrue(any("rel" in i for i in out[0]["validation"]["issues"]))

    def test_flags_missing_section(self):
        cands = {"claims": [self._claim(section="")]}
        out = extract.validate_candidates(cands, self.paper, self.known)
        self.assertFalse(out[0]["validation"]["passed"])
        self.assertTrue(any("section" in i for i in out[0]["validation"]["issues"]))

    def test_proposed_new_component_skips_uid_vocab_check(self):
        cands = {
            "claims": [
                self._claim(
                    component_uid=None,
                    proposed_new_component=True,
                    quote="rotary positional embeddings (RoPE, Su et al.)",
                )
            ]
        }
        out = extract.validate_candidates(cands, self.paper, self.known)
        # quote + section + rel are fine; uid-vocab branch is skipped when proposed_new_component=True
        self.assertTrue(out[0]["validation"]["passed"], out[0]["validation"])


# --------------------------------------------------------- build_user_prompt

class BuildUserPromptTests(unittest.TestCase):
    def test_prompt_contains_required_markers(self):
        components = [
            {"uid": "rope", "name": "RoPE", "type": "positional"},
            {"uid": "rms-norm", "name": "RMSNorm", "type": "normalization"},
            {"uid": "swiglu-ffn", "name": "SwiGLU", "type": "ffn"},
        ]
        prompt = extract.build_user_prompt(
            model_name="LLaMA-2",
            arxiv_id="2307.09288",
            paper_source="ar5iv HTML",
            paper_text="Paper body goes here.",
            components=components,
            parent_hint="LLaMA",
        )
        self.assertIn("LLaMA-2", prompt)
        self.assertIn("2307.09288", prompt)
        self.assertIn("ar5iv HTML", prompt)
        self.assertIn("<<<PAPER>>>", prompt)
        self.assertIn("<<<END>>>", prompt)
        # vocab block: components grouped by type, must contain uids
        self.assertIn("rope", prompt)
        self.assertIn("rms-norm", prompt)
        self.assertIn("swiglu-ffn", prompt)
        # parent hint
        self.assertIn("LLaMA", prompt)
        # paper body is embedded
        self.assertIn("Paper body goes here.", prompt)

    def test_no_parent_hint_block_when_absent(self):
        prompt = extract.build_user_prompt(
            model_name="X",
            arxiv_id="0000.00000",
            paper_source="ar5iv HTML",
            paper_text="t",
            components=[{"uid": "a", "name": "A", "type": "x"}],
            parent_hint=None,
        )
        self.assertNotIn("Known/expected parent model", prompt)

    def test_paper_text_truncated_to_cap(self):
        # Use a sentinel char that cannot appear in the boilerplate (Z works).
        big_text = "Z" * (extract.PAPER_MAX_CHARS + 5000)
        prompt = extract.build_user_prompt(
            model_name="Y",
            arxiv_id="0000.00000",
            paper_source="ar5iv HTML",
            paper_text=big_text,
            components=[{"uid": "a", "name": "A", "type": "z-type"}],
        )
        # Body uses Z only; cap is PAPER_MAX_CHARS.
        self.assertEqual(prompt.count("Z"), extract.PAPER_MAX_CHARS)
        # And the full prompt must be smaller than naive (full text + boilerplate)
        self.assertLess(len(prompt), len(big_text) + 10_000)


if __name__ == "__main__":
    unittest.main()
