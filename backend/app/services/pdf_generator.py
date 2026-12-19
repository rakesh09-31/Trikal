"""ReportLab A4 Transaction Evidence Passport PDF generator."""

from datetime import datetime, timezone
import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#0B1220")
NAVY_LIGHT = colors.HexColor("#1B2A4A")
EMERALD = colors.HexColor("#059669")
SLATE = colors.HexColor("#475569")
BORDER = colors.HexColor("#CBD5E1")
ROW_ALT = colors.HexColor("#F8FAFC")

DISCLAIMER_TEXT = (
    "This Transaction Evidence Passport is an informational record generated from "
    "documents and data available in TRACEX AI. It is not a legal certificate, "
    "payment guarantee, or independent audit opinion. AI-extracted information and "
    "unresolved discrepancies require appropriate human review."
)


def _fmt_val(value: Any, fallback: str = "Unavailable") -> str:
    if value is None or str(value).strip() == "":
        return fallback
    return str(value)


def _make_footer(report_code: str, generated_at: str):
    def _draw(canvas: Any, doc: Any) -> None:
        canvas.saveState()
        width, _ = A4
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, 14 * mm, width - 18 * mm, 14 * mm)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(SLATE)
        canvas.drawString(
            18 * mm,
            9.5 * mm,
            f"TRACEX AI • Evidence Passport {report_code} • Generated {generated_at}",
        )
        canvas.drawRightString(width - 18 * mm, 9.5 * mm, f"Page {doc.page}")
        canvas.restoreState()

    return _draw


def build_evidence_passport_pdf(
    *,
    report_code: str,
    organization_name: str,
    chain: dict[str, Any],
    buyer: dict[str, Any] | None,
    documents: list[dict[str, Any]],
    links: list[dict[str, Any]],
    missing_categories: list[str],
    reconciliation: dict[str, Any] | None,
    receivables: dict[str, Any],
    audit_logs: list[dict[str, Any]],
) -> bytes:
    """Build a multi-page A4 PDF Evidence Passport and return raw PDF bytes."""
    buffer = io.BytesIO()
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title=f"TRACEX AI Evidence Passport {report_code}",
        author="TRACEX AI",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TracexTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.white,
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "TracexSubtitle",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#CBD5E1"),
    )
    section_style = ParagraphStyle(
        "TracexSection",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=5,
        borderPadding=(0, 0, 2, 0),
    )
    body_style = ParagraphStyle(
        "TracexBody",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#1E293B"),
        leading=12,
    )
    small_style = ParagraphStyle(
        "TracexSmall",
        parent=styles["Normal"],
        fontSize=7.5,
        textColor=SLATE,
        leading=10,
    )

    elements: list[Any] = []

    # Header Banner
    header_table = Table(
        [
            [
                Paragraph("TRACEX AI", title_style),
                Paragraph(
                    f"<b>EVIDENCE PASSPORT</b><br/>{report_code}",
                    ParagraphStyle("HdrRight", parent=subtitle_style, alignment=2),
                ),
            ],
            [
                Paragraph(
                    "Intelligent Transaction Evidence &amp; Receivables Platform",
                    subtitle_style,
                ),
                Paragraph(
                    f"Generated: {generated_at}",
                    ParagraphStyle("HdrDate", parent=subtitle_style, alignment=2),
                ),
            ],
        ],
        colWidths=[110 * mm, 64 * mm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("LINEBELOW", (0, -1), (-1, -1), 3, EMERALD),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 10),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    elements.append(header_table)
    elements.append(Spacer(1, 8))

    def _styled_table(rows: list[list[Any]], col_widths: list[float]) -> Table:
        t = Table(rows, colWidths=col_widths, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY_LIGHT),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 8),
                    ("FONTSIZE", (0, 1), (-1, -1), 7.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        return t

    # Section 1: Transaction Overview
    elements.append(Paragraph("1. Transaction Overview", section_style))
    overview_rows = [
        ["Field", "Value"],
        ["Organization", _fmt_val(organization_name)],
        ["Transaction Code", _fmt_val(chain.get("chain_code"))],
        ["Title", _fmt_val(chain.get("title"))],
        ["Buyer", _fmt_val(buyer.get("name") if buyer else None)],
        ["Buyer Company / GSTIN", f"{_fmt_val(buyer.get('company_name') if buyer else None, '—')} / {_fmt_val(buyer.get('gstin') if buyer else None, '—')}"],
        ["Transaction Date", _fmt_val(chain.get("transaction_date"))],
        ["Status", _fmt_val(chain.get("status"))],
    ]
    elements.append(_styled_table(overview_rows, [54 * mm, 120 * mm]))

    # Section 2: Document Inventory
    elements.append(Paragraph("2. Document Inventory", section_style))
    doc_rows: list[list[Any]] = [
        ["Type", "Document #", "Date", "Verification", "Document ID / File"],
    ]
    if documents:
        for d in documents:
            doc_rows.append(
                [
                    Paragraph(_fmt_val(d.get("doc_type")), body_style),
                    Paragraph(_fmt_val(d.get("document_number"), "—"), body_style),
                    Paragraph(_fmt_val(d.get("document_date"), "—"), body_style),
                    Paragraph(_fmt_val(d.get("verification_status"), "pending"), body_style),
                    Paragraph(f"{_fmt_val(d.get('file_name'))}<br/><font size='6' color='#64748B'>{d.get('id')}</font>", body_style),
                ]
            )
    else:
        doc_rows.append(["—", "—", "—", "—", "No documents attached."])
    elements.append(_styled_table(doc_rows, [32 * mm, 28 * mm, 24 * mm, 26 * mm, 64 * mm]))

    # Section 3: Evidence Relationships
    elements.append(Paragraph("3. Evidence Relationships", section_style))
    link_rows: list[list[Any]] = [["Source Doc ID", "Target Doc ID", "Type", "Status", "Confidence"]]
    if links:
        for lk in links:
            status_label = str(lk.get("status") or "suggested")
            if status_label == "suggested":
                status_label = "suggested (unconfirmed)"
            conf = f"{int(round(float(lk['confidence']) * 100))}%" if lk.get("confidence") is not None else "—"
            link_rows.append(
                [
                    Paragraph(str(lk.get("source_document_id", ""))[:13] + "…", small_style),
                    Paragraph(str(lk.get("target_document_id", ""))[:13] + "…", small_style),
                    Paragraph(_fmt_val(lk.get("link_type")), body_style),
                    Paragraph(status_label, body_style),
                    Paragraph(conf, body_style),
                ]
            )
    else:
        link_rows.append(["—", "—", "—", "No relationships recorded.", "—"])
    elements.append(_styled_table(link_rows, [38 * mm, 38 * mm, 26 * mm, 48 * mm, 24 * mm]))
    if missing_categories:
        elements.append(Spacer(1, 4))
        elements.append(
            Paragraph(
                f"<b>Missing expected documents:</b> {', '.join(missing_categories)}",
                small_style,
            )
        )

    # Section 4: Reconciliation Results
    elements.append(Paragraph("4. Reconciliation Results", section_style))
    if reconciliation:
        elements.append(
            Paragraph(
                f"Overall Status: <b>{_fmt_val(reconciliation.get('overall_status'))}</b> • "
                f"Completeness: {reconciliation.get('completeness_score', 0)}%",
                body_style,
            )
        )
        elements.append(Spacer(1, 4))
        comp_rows: list[list[Any]] = [["Comparison", "Expected", "Actual", "Difference", "Status"]]
        for c in reconciliation.get("comparisons") or []:
            comp_rows.append(
                [
                    Paragraph(_fmt_val(c.get("title")), body_style),
                    Paragraph(_fmt_val(c.get("expected_value"), "—"), body_style),
                    Paragraph(_fmt_val(c.get("actual_value"), "—"), body_style),
                    Paragraph(_fmt_val(c.get("difference"), "—"), body_style),
                    Paragraph(_fmt_val(c.get("status")), body_style),
                ]
            )
        elements.append(_styled_table(comp_rows, [56 * mm, 29 * mm, 29 * mm, 29 * mm, 31 * mm]))

        discs = reconciliation.get("discrepancies") or []
        if discs:
            elements.append(Spacer(1, 6))
            disc_rows: list[list[Any]] = [["Severity", "Code", "Review", "Explanation"]]
            for disc in discs:
                disc_rows.append(
                    [
                        Paragraph(_fmt_val(disc.get("severity")), body_style),
                        Paragraph(_fmt_val(disc.get("rule_code")), small_style),
                        Paragraph(_fmt_val(disc.get("review_status"), "open"), body_style),
                        Paragraph(_fmt_val(disc.get("message")), small_style),
                    ]
                )
            elements.append(_styled_table(disc_rows, [24 * mm, 42 * mm, 22 * mm, 86 * mm]))
    else:
        elements.append(Paragraph("Reconciliation has not yet been executed for this transaction.", body_style))

    # Section 5: Receivables Summary
    elements.append(Paragraph("5. Receivables Summary", section_style))
    rec_rows = [
        ["Metric", "Value"],
        ["Total Invoiced", f"INR {receivables.get('total_invoiced', 0):,.2f}"],
        ["Verified Payments Received", f"INR {receivables.get('total_verified_payments', 0):,.2f}"],
        ["Outstanding Balance", f"INR {receivables.get('outstanding_amount', 0):,.2f}"],
        ["Missing Payment Evidence", "Yes" if receivables.get("missing_payment_evidence") else "No"],
        ["Summary", Paragraph(_fmt_val(receivables.get("summary_explanation")), body_style)],
    ]
    elements.append(_styled_table(rec_rows, [54 * mm, 120 * mm]))

    # Section 6: Audit & Verification Information
    elements.append(Paragraph("6. Audit &amp; Verification Information", section_style))
    elements.append(
        Paragraph(
            "AI-extracted fields remain unverified until explicitly approved by an authorized user. "
            "Recent audit events recorded for this transaction are listed below.",
            small_style,
        )
    )
    elements.append(Spacer(1, 4))
    audit_rows: list[list[Any]] = [["Timestamp", "Action", "Actor ID"]]
    if audit_logs:
        for log in audit_logs[:25]:
            audit_rows.append(
                [
                    Paragraph(_fmt_val(log.get("created_at"), "—")[:19], small_style),
                    Paragraph(_fmt_val(log.get("action")), small_style),
                    Paragraph(str(log.get("actor_id", ""))[:18] + "…", small_style),
                ]
            )
    else:
        audit_rows.append(["—", "No audit events recorded.", "—"])
    elements.append(_styled_table(audit_rows, [40 * mm, 82 * mm, 52 * mm]))

    # Disclaimer Box
    elements.append(Spacer(1, 12))
    disclaimer_tbl = Table([[Paragraph(f"<b>DISCLAIMER:</b> {DISCLAIMER_TEXT}", small_style)]], colWidths=[174 * mm])
    disclaimer_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#D97706")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(disclaimer_tbl)

    footer_fn = _make_footer(report_code, generated_at)
    doc.build(elements, onFirstPage=footer_fn, onLaterPages=footer_fn)
    return buffer.getvalue()
