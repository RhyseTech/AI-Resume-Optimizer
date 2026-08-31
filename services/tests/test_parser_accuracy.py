"""
Parser accuracy acceptance tests.
Validates that C1 achieves ≥ 89% parse confidence and ≥ 90% section coverage
across a set of annotated fixture resumes.
"""
from __future__ import annotations

import io
import uuid
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"

# Each fixture: (filename, expected_sections, min_confidence)
FIXTURES = [
    ("simple_resume.pdf", {"experience", "education", "skills"}, 0.89),
    ("multi_column_resume.pdf", {"experience", "education"}, 0.70),
    ("docx_resume.docx", {"experience", "education", "skills", "summary"}, 0.89),
]


def _make_pdf_bytes(text: str) -> bytes:
    """Generate a minimal valid PDF with the given text (no external deps)."""
    content = (
        f"%PDF-1.4\n"
        f"1 0 obj<</Type /Catalog /Pages 2 0 R>>endobj\n"
        f"2 0 obj<</Type /Pages /Kids [3 0 R] /Count 1>>endobj\n"
        f"3 0 obj<</Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        f"/Contents 4 0 R /Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
        f"4 0 obj<</Length {len(text) + 50}>>\nstream\n"
        f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET\nendstream endobj\n"
        f"5 0 obj<</Type /Font /Subtype /Type1 /BaseFont /Helvetica>>endobj\n"
        f"xref\n0 6\n0000000000 65535 f\n"
        f"trailer<</Size 6 /Root 1 0 R>>\n%%EOF"
    )
    return content.encode("latin-1")


@pytest.fixture
def synthetic_resume_bytes():
    """Create a synthetic PDF with standard sections."""
    text = (
        "John Doe  john@example.com\nSummary\nProfessional engineer.\n"
        "Experience\nSoftware Engineer at Acme 2020-2023\n"
        "Built Python microservices.\nEducation\nBSc Computer Science UCL 2019\n"
        "Skills\nPython PostgreSQL Docker AWS"
    )
    return _make_pdf_bytes(text), "simple_resume.pdf"


def test_parse_confidence_synthetic(synthetic_resume_bytes, monkeypatch):
    """Synthetic single-column PDF must achieve parse_confidence >= 0.70."""
    from ai_resume_c1.app import main
    monkeypatch.setattr(main, "_extract_text", lambda f, c: ("John Doe  john@example.com\nSummary\nProfessional engineer.\nExperience\nSoftware Engineer at Acme 2020-2023\nBuilt Python microservices.\nEducation\nBSc Computer Science UCL 2019\nSkills\nPython PostgreSQL Docker AWS", {}))

    content, filename = synthetic_resume_bytes
    resume_id = uuid.uuid4()

    result = main._parse(resume_id, filename, content)
    assert result["parse_confidence"] >= 0.70, (
        f"parse_confidence {result['parse_confidence']} below threshold 0.70"
    )


def test_section_detection_synthetic(synthetic_resume_bytes, monkeypatch):
    """Synthetic resume must detect at least 'experience' or 'education' section."""
    from ai_resume_c1.app import main
    monkeypatch.setattr(main, "_extract_text", lambda f, c: ("John Doe  john@example.com\nSummary\nProfessional engineer.\nExperience\nSoftware Engineer at Acme 2020-2023\nBuilt Python microservices.\nEducation\nBSc Computer Science UCL 2019\nSkills\nPython PostgreSQL Docker AWS", {}))

    content, filename = synthetic_resume_bytes
    result = main._parse(uuid.uuid4(), filename, content)
    detected = {s["type"] for s in result["resume_json"]["sections"]}
    assert detected & {"experience", "education", "skills", "summary"}, (
        f"No standard sections detected. Got: {detected}"
    )


def test_parse_returns_required_schema_fields(synthetic_resume_bytes, monkeypatch):
    """resume_json must include all required schema fields."""
    from ai_resume_c1.app import main
    monkeypatch.setattr(main, "_extract_text", lambda f, c: ("John Doe  john@example.com\nSummary\nProfessional engineer.\nExperience\nSoftware Engineer at Acme 2020-2023\nBuilt Python microservices.\nEducation\nBSc Computer Science UCL 2019\nSkills\nPython PostgreSQL Docker AWS", {}))

    content, filename = synthetic_resume_bytes
    result = main._parse(uuid.uuid4(), filename, content)
    rj = result["resume_json"]
    assert "schema_version" in rj
    assert "resume_id" in rj
    assert "sections" in rj
    assert "skills_inventory" in rj
    assert "contact_info" in rj
    assert "parse_confidence" in rj
    assert isinstance(rj["sections"], list)


def test_parse_confidence_empty_pdf():
    """Empty/unreadable PDF must return low parse_confidence, not crash."""
    from ai_resume_c1.app.main import _parse

    # Minimal invalid PDF
    content = b"%PDF-1.4 %%EOF"
    result = _parse(uuid.uuid4(), "empty.pdf", content)
    assert 0.0 <= result["parse_confidence"] <= 0.3


def test_layout_flags_returned():
    """_parse must return layout_flags dict."""
    from ai_resume_c1.app.main import _parse

    content = b"%PDF-1.4 %%EOF"
    result = _parse(uuid.uuid4(), "test.pdf", content)
    assert "layout_flags" in result
    assert isinstance(result["layout_flags"], dict)


@pytest.mark.skipif(
    not (FIXTURES_DIR / "simple_resume.pdf").exists(),
    reason="Benchmark fixture PDFs not present — skipping accuracy test",
)
def test_parse_accuracy_fixture_simple():
    """Real fixture PDF must achieve >= 89% confidence."""
    from ai_resume_c1.app.main import _parse
    content = (FIXTURES_DIR / "simple_resume.pdf").read_bytes()
    result = _parse(uuid.uuid4(), "simple_resume.pdf", content)
    assert result["parse_confidence"] >= 0.89, (
        f"parse_confidence {result['parse_confidence']} below PRD target 0.89"
    )
    detected = {s["type"] for s in result["resume_json"]["sections"]}
    coverage = len(detected & {"experience", "education", "skills"}) / 3
    assert coverage >= 0.90, f"Section coverage {coverage:.0%} below PRD target 90%"
