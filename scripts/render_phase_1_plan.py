from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "pdf" / "expert-phase-1-plan.pdf"


def paragraph(value: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(value, style)


def build() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="DocumentTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=24,
        leading=29, textColor="#000000", spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        name="DocumentSubtitle", parent=styles["BodyText"], fontName="Helvetica", fontSize=11,
        leading=16, textColor="#000000", spaceAfter=18,
    ))
    styles.add(ParagraphStyle(
        name="DocumentHeading", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=14,
        leading=18, textColor="#000000", spaceBefore=14, spaceAfter=7,
    ))
    styles.add(ParagraphStyle(
        name="DocumentBody", parent=styles["BodyText"], fontName="Helvetica", fontSize=10.2,
        leading=14.5, textColor="#000000", spaceAfter=7,
    ))
    styles.add(ParagraphStyle(
        name="DocumentSmall", parent=styles["BodyText"], fontName="Helvetica", fontSize=8.4,
        leading=11.5, textColor="#000000",
    ))
    styles.add(ParagraphStyle(
        name="DocumentCallout", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=10.2,
        leading=14.5, textColor="#000000", borderColor="#000000", borderWidth=0.7,
        borderPadding=8, spaceBefore=7, spaceAfter=12,
    ))
    body = styles["DocumentBody"]
    small = styles["DocumentSmall"]
    table_style = TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.6, "#000000"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ])
    story = [
        paragraph("eXpert", styles["DocumentTitle"]),
        paragraph("Phase 1 implementation plan - trustworthy customer support assistants", styles["DocumentSubtitle"]),
        paragraph("The goal", styles["DocumentHeading"]),
        paragraph(
            "Phase 1 delivers a private staging version of a multi-tenant customer support assistant. "
            "It answers general enquiries from approved public information, cites the source behind an answer, "
            "and says clearly when it cannot verify something.", body),
        paragraph(
            "A school admissions assistant is the first demonstration, not the product limit. The same foundation can support "
            "enquiries for universities, training centres, tech hubs, hospitals' public information, and other organizations.",
            styles["DocumentCallout"]),
        paragraph("What the assistant will and will not do", styles["DocumentHeading"]),
        Table([
            [paragraph("It will", small), paragraph("It will not", small)],
            [paragraph("Use approved public pages or documents, retrieve relevant evidence, answer in English, show citations, abstain when evidence is weak, and record bounded usage.", body),
             paragraph("Handle student or patient records, provide medical advice, make admissions or eligibility decisions, take actions for an organization, or promise unlimited usage.", body)],
        ], colWidths=[83 * mm, 83 * mm], style=table_style),
        paragraph("Trust rules", styles["DocumentHeading"]),
        paragraph("The LLM is never the source of truth. eXpert retrieves approved evidence first, applies deterministic policies for stale or conflicting information, validates cited source IDs, and abstains when it cannot safely support an answer.", body),
        PageBreak(),
        paragraph("Phase 1 technology and deployment", styles["DocumentHeading"]),
        Table([
            [paragraph("Component", small), paragraph("Platform", small), paragraph("Role", small)],
            [paragraph("Dashboard", body), paragraph("Azure Static Web Apps Free", body), paragraph("Host the static Next.js dashboard.", body)],
            [paragraph("API", body), paragraph("Azure Container Apps", body), paragraph("Run FastAPI with scale-to-zero for development.", body)],
            [paragraph("Database and vectors", body), paragraph("Azure PostgreSQL", body), paragraph("Use PostgreSQL, pgvector, and row-level security; free tier depends on subscription and region.", body)],
            [paragraph("Identity", body), paragraph("Entra External ID", body), paragraph("Provide OAuth 2.0 / OIDC identity; API also checks organization membership.", body)],
            [paragraph("Development LLM", body), paragraph("Deterministic mock", body), paragraph("Keep routine development free; use a live model only for controlled quality checks.", body)],
            [paragraph("Live LLM", body), paragraph("OpenAI API", body), paragraph("Optional server-side provider; billed separately from Azure.", body)],
        ], colWidths=[44 * mm, 47 * mm, 75 * mm], style=table_style),
        paragraph("Deployment decision", styles["DocumentHeading"]),
        paragraph(
            "Azure is the deployment target. The Bicep scaffold provisions the API and static dashboard; PostgreSQL is created separately after confirming free-tier eligibility and region. Review subscription costs and set a budget alert before deploying.", body),
        paragraph("LLM decision", styles["DocumentHeading"]),
        paragraph(
            "Mock generation is the default. Direct OpenAI can be enabled for deliberate quality checks, with usage and cost reviewed separately from Azure. Keep the provider interface replaceable.", styles["DocumentCallout"]),
        paragraph("Key safety", styles["DocumentHeading"]),
        paragraph("OpenAI keys, Entra configuration, and database URLs stay in server-side configuration or Azure secrets. They never appear in dashboard code, widget code, GitHub, or logs.", body),
        PageBreak(),
        paragraph("Completion path", styles["DocumentHeading"]),
        Table([
            [paragraph("Step", small), paragraph("Outcome", small)],
            [paragraph("1. Foundation", body), paragraph("Run health checks; verify mock mode and review controlled live-model configuration.", body)],
            [paragraph("2. Staging data", body), paragraph("Create an eligible Azure PostgreSQL server, enable pgvector, and apply the versioned migration after review.", body)],
            [paragraph("3. Authorization", body), paragraph("Implement Entra sign-in, organization roles, API-side authorization, and cross-tenant tests.", body)],
            [paragraph("4. Knowledge", body), paragraph("Implement safe ingestion, chunking, configurable embeddings, source freshness, and tenant-scoped retrieval.", body)],
            [paragraph("5. Chat", body), paragraph("Create the public chat API with origin checks, quotas, rate limits, citations, and abstention.", body)],
            [paragraph("6. Experience", body), paragraph("Connect the dashboard and replace the placeholder with an accessible, text-only widget.", body)],
            [paragraph("7. Evaluation", body), paragraph("Review at least 100 enquiry cases, including missing answers, conflicts, stale sources, injection, and tenant boundaries.", body)],
            [paragraph("8. Staging release", body), paragraph("Deploy to Azure staging and test on a private website before any public pilot.", body)],
        ], colWidths=[43 * mm, 123 * mm], style=table_style),
        paragraph("Ready for a public pilot only when", styles["DocumentHeading"]),
        paragraph(
            "The organization has approved public sources; citations and abstentions are correct; quotas and rate limits work; RLS and authorization tests pass; staged backups, retention, deletion, and incident procedures are documented; and a human has reviewed the evaluation results.", body),
        paragraph("What happens next", styles["DocumentHeading"]),
        paragraph(
            "Connect the tested provider adapter to a controlled developer-only backend service, then create the Azure staging environment. "
            "Do not place the widget on a public website until ingestion, retrieval, public chat, and staging evaluation are complete.", body),
    ]
    document = SimpleDocTemplate(
        str(OUTPUT), pagesize=A4, leftMargin=19 * mm, rightMargin=19 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm, title="eXpert Phase 1 implementation plan",
    )

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor("#000000")
        canvas.line(19 * mm, 12 * mm, A4[0] - 19 * mm, 12 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor("#000000")
        canvas.drawString(19 * mm, 7.5 * mm, "eXpert - Phase 1 implementation plan")
        canvas.drawRightString(A4[0] - 19 * mm, 7.5 * mm, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    build()
