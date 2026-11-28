"""Extract report figures with Claude.

Each PDF is sent to the Claude API as a document. Claude must answer in a fixed
JSON format (structured outputs), so the result can be checked and stored
without any text parsing. For every figure Claude also says whether it found
it and on which page, so a person can check the source quickly.

Two prompt versions exist so they can be compared fairly with ``compare``.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

import anthropic

from ..fields import FIELDS, FIELD_NAMES
from .base import Extraction

MODEL = "claude-opus-5-5"

PROMPTS = {
    "v1": "Extract the key fund figures from this GP quarterly report.",
    "v2": (
        "You read private equity and venture capital fund reports: quarterly reports that fund managers "
        "(GPs) send to their investors, and portfolio reports in which investors list their funds. "
        "Extract the figures exactly as printed in the report.\n\n"
        "Rules:\n"
        "- Money amounts: give them in millions of the report's currency, as a plain number.\n"
        "- Reports may use German number format: '1.234,5' means 1234.5.\n"
        "- Use the cumulative (inception-to-date) figures for this investor.\n"
        "- Copy what is printed. Do not recalculate or correct a figure, even if it looks wrong.\n"
        "- If a figure is not printed, set found to false and value to 0. Never guess and never calculate it "
        "from other figures.\n"
        "- A dash (-) in a numeric table column means zero: set found to true and value to 0.\n"
        "- page is the PDF page the figure is printed on, counting from 1.\n"
        "- TVPI and DPI are multiples (e.g. 1.45). Net IRR is in percent (e.g. 12.3).\n"
        "- quarter_end is the reporting date in YYYY-MM-DD format.\n\n"
        "What the figures mean:\n" + "\n".join(f"- {name}: {label}" for name, label, _ in FIELDS)
    ),
}

FIGURE_SCHEMA = {
    "type": "object",
    "properties": {
        "found": {"type": "boolean"},
        "value": {"type": "number"},
        "page": {"type": "integer"},
    },
    "required": ["found", "value", "page"],
    "additionalProperties": False,
}

SCHEMA = {
    "type": "object",
    "properties": {
        "fund_name": {"type": "string"},
        "quarter_end": {"type": "string"},
        "currency": {"type": "string"},
        "figures": {
            "type": "object",
            "properties": {name: FIGURE_SCHEMA for name in FIELD_NAMES},
            "required": FIELD_NAMES,
            "additionalProperties": False,
        },
    },
    "required": ["fund_name", "quarter_end", "currency", "figures"],
    "additionalProperties": False,
}


class RefusedError(RuntimeError):
    pass


def build_request(pdf_bytes: bytes, prompt_version: str, fund: str | None = None) -> dict:
    question = "Extract the figures from this report."
    if fund:
        # Portfolio reports list many funds; ask for one row only.
        question = f"This document lists several funds. Extract the figures for this fund only: {fund}"
    return {
        "model": MODEL,
        "max_tokens": 16000,
        # If a safety check declines the request, the API retries on a suitable
        # fallback model instead of failing.
        "betas": ["server-side-fallback-2026-07-01"],
        "fallbacks": "default",
        "thinking": {"type": "adaptive"},
        "output_config": {
            "effort": "medium",
            "format": {"type": "json_schema", "schema": SCHEMA},
        },
        "system": PROMPTS[prompt_version],
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "document",
                        "source": {
                            "type": "base64",
                            "media_type": "application/pdf",
                            "data": base64.standard_b64encode(pdf_bytes).decode("ascii"),
                        },
                        # Cache the document: several funds are read from the same PDF.
                        "cache_control": {"type": "ephemeral"},
                    },
                    {"type": "text", "text": question},
                ],
            }
        ],
    }


def parse_response(response, report_id: str, extractor: str) -> Extraction:
    if response.stop_reason == "refusal":
        raise RefusedError(f"Claude declined to process {report_id}")
    if response.stop_reason == "max_tokens":
        raise RuntimeError(f"Response for {report_id} was cut off (max_tokens)")
    text = next(block.text for block in response.content if block.type == "text")
    data = json.loads(text)
    result = Extraction(
        report_id=report_id,
        extractor=extractor,
        fund_name=data["fund_name"],
        quarter_end=data["quarter_end"],
        currency=data["currency"],
    )
    for name in FIELD_NAMES:
        fig = data["figures"][name]
        result.values[name] = float(fig["value"]) if fig["found"] else None
        result.pages[name] = int(fig["page"]) if fig["found"] else None
    return result


def extract(pdf_path: Path, report_id: str, prompt_version: str = "v2", client=None, fund: str | None = None) -> Extraction:
    client = client or anthropic.Anthropic()
    extractor = f"claude-{prompt_version}"
    request = build_request(Path(pdf_path).read_bytes(), prompt_version, fund)
    try:
        response = client.beta.messages.create(**request)
        return parse_response(response, report_id, extractor)
    except (anthropic.APIStatusError, anthropic.APIConnectionError, RefusedError, RuntimeError) as exc:
        # Record the failure and keep going with the other reports.
        empty = Extraction(report_id=report_id, extractor=extractor, error=f"{type(exc).__name__}: {exc}")
        empty.values = {name: None for name in FIELD_NAMES}
        empty.pages = {name: None for name in FIELD_NAMES}
        return empty
