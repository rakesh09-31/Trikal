"""Modular Gemini AI structured document classification and extraction provider."""

import json
import logging
from typing import Any

from pydantic import ValidationError

from app.core.config import Settings
from app.schemas.extraction import GeminiExtractionOutput

logger = logging.getLogger("tracex.extractor")

REQUIRED_FIELDS_BY_TYPE: dict[str, list[str]] = {
    "purchase_order": ["po_number", "buyer_name", "supplier_name", "po_date", "total_amount", "currency"],
    "delivery_challan": ["dc_number", "related_po_number", "buyer_name", "delivery_date"],
    "acceptance_record": ["acceptance_reference", "related_po_number", "buyer_name", "acceptance_date"],
    "invoice": ["invoice_number", "related_po_number", "buyer_name", "invoice_date", "total_amount", "currency"],
    "payment_record": ["payment_reference", "related_invoice_number", "payment_date", "amount_paid", "currency"],
    "other": [],
}

SYSTEM_PROMPT = """You are an accurate B2B trade document extraction engine for TRACEX AI.
Analyze the provided document text and return ONLY valid JSON matching this structure:
{
  "detected_doc_type": "purchase_order" | "delivery_challan" | "acceptance_record" | "invoice" | "payment_record" | "other",
  "classification_confidence": 0.0 to 1.0,
  "fields": { ...relevant extracted key-value pairs using null if absent... },
  "field_traces": [
    {
      "field_name": "string",
      "field_value": "string or null",
      "page_number": 1,
      "source_snippet": "exact short excerpt from document",
      "confidence": 0.0 to 1.0
    }
  ],
  "line_items": [
    {
      "line_index": 0,
      "sku_or_code": "string or null",
      "description": "string",
      "hsn_sac": "string or null",
      "quantity": 0.0,
      "unit": "string or null",
      "unit_price": 0.0,
      "tax_rate": 0.0,
      "line_total": 0.0
    }
  ],
  "document_references": {
    "po_number": "string or null",
    "dc_number": "string or null",
    "invoice_number": "string or null",
    "payment_reference": "string or null"
  },
  "missing_fields": ["list of expected fields missing from the source text"],
  "warnings": ["list of ambiguities or extraction caveats"]
}

Rules:
- NEVER fabricate or guess missing values. Always use null when not explicitly present.
- Never assume a payment is settled just because a payment reference appears.
- Provide exact short source_snippet excerpts from the text where available.
- Return raw JSON only (no markdown fences).
"""


class AIExtractionError(RuntimeError):
    """Raised when Gemini extraction fails or returns invalid structured output."""


def _strip_code_fences(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def parse_and_validate_ai_json(raw_text: str) -> GeminiExtractionOutput:
    """Parse raw model output and validate against the Pydantic extraction schema."""
    cleaned = _strip_code_fences(raw_text)
    try:
        parsed: Any = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIExtractionError(f"AI returned invalid JSON: {exc}") from exc

    try:
        result = GeminiExtractionOutput.model_validate(parsed)
    except ValidationError as exc:
        raise AIExtractionError(f"AI JSON failed schema validation: {exc}") from exc

    # Ensure required fields for detected type are explicitly noted in missing_fields
    required = REQUIRED_FIELDS_BY_TYPE.get(result.detected_doc_type, [])
    existing_missing = set(result.missing_fields)
    for field_name in required:
        val = result.fields.get(field_name)
        if val is None or (isinstance(val, str) and not val.strip()):
            existing_missing.add(field_name)
    result.missing_fields = sorted(existing_missing)
    return result


class GeminiExtractor:
    """Google Gemini extraction provider using the official google-genai SDK."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def extract(self, document_text: str, hint_category: str | None = None) -> GeminiExtractionOutput:
        if not self._settings.is_gemini_configured:
            raise AIExtractionError(
                "Gemini API is not configured. Set GEMINI_API_KEY in backend/.env."
            )

        try:
            from google import genai  # type: ignore[import-untyped]
            from google.genai import types  # type: ignore[import-untyped]
        except ImportError as exc:
            raise AIExtractionError(
                "google-genai package is not installed in the backend environment."
            ) from exc

        truncated_text = document_text[:28000]
        user_prompt = (
            f"User-selected category hint (verify independently): {hint_category or 'none'}\n\n"
            f"Document text:\n{truncated_text}"
        )

        client = genai.Client(api_key=self._settings.GEMINI_API_KEY)
        last_error: Exception | None = None

        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=self._settings.GEMINI_MODEL,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.0,
                        response_mime_type="application/json",
                    ),
                )
                raw = getattr(response, "text", None) or ""
                if not raw.strip():
                    raise AIExtractionError("Gemini returned an empty response.")
                return parse_and_validate_ai_json(raw)
            except AIExtractionError as exc:
                last_error = exc
                logger.warning("Gemini validation attempt %d failed: %s", attempt + 1, exc)
            except Exception as exc:
                last_error = exc
                logger.warning("Gemini API attempt %d failed: %s", attempt + 1, exc)

        raise AIExtractionError(f"Gemini extraction failed after retry: {last_error}")
