import json
from types import SimpleNamespace

import pytest

from fundreport.extractors import claude, rules
from fundreport.fields import FIELD_NAMES, is_close


def test_rules_reads_the_table_layout_correctly(dataset):
    out, truth = dataset
    for t in (t for t in truth if t["layout"] == "table"):
        ex = rules.extract(out / t["file"], t["report_id"])
        for f in FIELD_NAMES:
            assert is_close(f, ex.values[f], t["figures"][f]), (t["report_id"], f)
            assert ex.pages[f] == t["pages"][f]
        assert ex.quarter_end == t["quarter_end"]
        assert ex.currency == t["currency"]


def test_rules_finds_nothing_in_other_layouts(dataset):
    out, truth = dataset
    for t in (t for t in truth if t["layout"] != "table"):
        ex = rules.extract(out / t["file"], t["report_id"])
        assert all(v is None for v in ex.values.values())


# --- Claude extractor, with a fake client (no API key, no network) ----------


def _fake_response(figures, stop_reason="end_turn"):
    payload = {
        "fund_name": "Test Fund",
        "quarter_end": "2026-06-30",
        "currency": "EUR",
        "figures": figures,
    }
    return SimpleNamespace(
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=json.dumps(payload))],
    )


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.requests = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        return self.response


def _all_found(value=1.0):
    return {f: {"found": True, "value": value, "page": 2} for f in FIELD_NAMES}


def test_claude_request_sends_the_pdf_and_the_schema(tmp_path):
    pdf = tmp_path / "r.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    client = FakeClient(_fake_response(_all_found()))
    claude.extract(pdf, "R01", "v2", client=client)
    req = client.requests[0]
    assert req["model"] == "claude-opus-5-5"
    assert req["output_config"]["format"]["schema"] == claude.SCHEMA
    doc = req["messages"][0]["content"][0]
    assert doc["type"] == "document" and doc["source"]["media_type"] == "application/pdf"
    assert req["system"] == claude.PROMPTS["v2"]


def test_claude_response_is_parsed_and_not_found_becomes_none(tmp_path):
    pdf = tmp_path / "r.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    figures = _all_found(12.5)
    figures["net_irr"] = {"found": False, "value": 0, "page": 0}
    ex = claude.extract(pdf, "R01", "v1", client=FakeClient(_fake_response(figures)))
    assert ex.extractor == "claude-v1"
    assert ex.values["nav"] == 12.5 and ex.pages["nav"] == 2
    assert ex.values["net_irr"] is None and ex.pages["net_irr"] is None
    assert ex.error is None


def test_claude_refusal_is_recorded_not_raised(tmp_path):
    pdf = tmp_path / "r.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    ex = claude.extract(pdf, "R01", client=FakeClient(_fake_response(_all_found(), stop_reason="refusal")))
    assert ex.error and "declined" in ex.error
    assert all(v is None for v in ex.values.values())


def test_schema_requires_every_field():
    assert claude.SCHEMA["properties"]["figures"]["required"] == FIELD_NAMES
    assert claude.SCHEMA["additionalProperties"] is False


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_prompts_exist(version):
    assert claude.PROMPTS[version]


def test_claude_asks_for_one_fund_and_caches_the_document(tmp_path):
    pdf = tmp_path / "r.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    client = FakeClient(_fake_response(_all_found()))
    claude.extract(pdf, "P01", "v2", client=client, fund="Advent International GPE VII-B, L.P.")
    content = client.requests[0]["messages"][0]["content"]
    assert content[0]["cache_control"] == {"type": "ephemeral"}
    assert "Advent International GPE VII-B, L.P." in content[1]["text"]
