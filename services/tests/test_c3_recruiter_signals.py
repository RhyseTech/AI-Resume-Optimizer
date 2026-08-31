import pytest
from ai_resume_c3.ats.recruiter.models import RecruiterReport, CareerGap
from ai_resume_c3.ats.recruiter.engine import analyze_recruiter_signals
from ai_resume_c3.document_model import ExtractedDocument, Block, Line, Word

def _make_doc(text: str) -> ExtractedDocument:
    lines = text.split("\n")
    blocks = []
    for ln in lines:
        blocks.append(Block(text=ln, lines=[Line(text=ln, words=[], x0=0, top=0, x1=0, bottom=0)], x0=0, top=0, x1=0, bottom=0, page_num=1))
    return ExtractedDocument(source_type="pdf", page_count=1, raw_text=text, blocks=blocks)

def test_recruiter_timeline_and_gaps():
    resume_json = {
        "sections": [
            {
                "type": "experience",
                "entries": [
                    {
                        "title": "Software Engineer",
                        "start_date": "2020-01",
                        "end_date": "2021-12",
                        "text": "Worked."
                    },
                    {
                        "title": "Senior Software Engineer",
                        "start_date": "2022-06", # 6 month gap
                        "end_date": "2023-06",
                        "text": "Worked."
                    }
                ]
            }
        ]
    }
    doc = _make_doc("Experience\nWorked.\nWorked.")
    report = analyze_recruiter_signals(doc, resume_json)
    
    assert report.career.roles == 2
    assert report.career.total_years > 2.8 # ~3 years
    assert len(report.career.gaps) == 1
    assert report.career.gaps[0].duration_months > 5.0
    
def test_recruiter_overlapping_roles():
    resume_json = {
        "sections": [
            {
                "type": "experience",
                "entries": [
                    {
                        "title": "Role A",
                        "start_date": "2020-01",
                        "end_date": "2021-12"
                    },
                    {
                        "title": "Role B (Concurrent)",
                        "start_date": "2020-06", 
                        "end_date": "2021-06"
                    }
                ]
            }
        ]
    }
    doc = _make_doc("Experience\nRole A\nRole B")
    report = analyze_recruiter_signals(doc, resume_json)
    
    # Should not double count. Total should be exactly 2020-01 to 2021-12 (24 months = 2 years)
    assert abs(report.career.total_years - 2.0) < 0.1
    
def test_adversarial_seniority_title_vs_evidence():
    # 1. Junior title with strong senior evidence
    resume_a = {
        "sections": [{"type": "experience", "entries": [{"title": "Junior Developer"}]}]
    }
    doc_a = _make_doc("Experience\nArchitected distributed systems and led a team of 10 engineers, driving $5M in revenue.")
    rep_a = analyze_recruiter_signals(doc_a, resume_a)
    
    assert rep_a.seniority.title_level == "junior"
    assert rep_a.seniority.evidence_level in ["senior", "principal"]
    assert rep_a.seniority.alignment == "weak"
    assert "Evidence" in rep_a.seniority.signals[0]
    
    # 2. Senior title with weak evidence
    resume_b = {
        "sections": [{"type": "experience", "entries": [{"title": "Principal Architect"}]}]
    }
    doc_b = _make_doc("Experience\nAssisted with python scripts.")
    rep_b = analyze_recruiter_signals(doc_b, resume_b)
    
    assert rep_b.seniority.title_level == "principal"
    assert rep_b.seniority.evidence_level in ["junior", "mid"]
    assert rep_b.seniority.alignment == "weak"
    assert "inflated" in rep_b.seniority.signals[0]

def test_hallucination_protection():
    # Resume JSON hallucinates leadership, but source document doesn't have it
    resume_json = {
        "sections": [
            {
                "type": "experience",
                "entries": [
                    {"title": "Engineer", "text": "Led 50 engineers and reduced cost by $10M."}
                ]
            }
        ]
    }
    # Raw document actually says:
    doc = _make_doc("Experience\nWorked on python scripts.")
    
    report = analyze_recruiter_signals(doc, resume_json)
    
    # Because engine uses doc bullets, not resume_json text!
    assert report.leadership.level == "none"
    assert report.leadership.team_size is None
    assert report.impact.level == "none"

def test_ownership_vs_leadership():
    # Strong ownership, no leadership
    doc_a = _make_doc("Experience\nOwned the end-to-end data platform migration.")
    rep_a = analyze_recruiter_signals(doc_a, {})
    assert rep_a.ownership.level == "strong"
    assert rep_a.leadership.level == "none"
    
    # Strong leadership, no ownership
    doc_b = _make_doc("Experience\nManaged a team of 8 engineers.")
    rep_b = analyze_recruiter_signals(doc_b, {})
    assert rep_b.ownership.level == "none"
    assert rep_b.leadership.level == "strong"
    assert rep_b.leadership.team_size == 8

def test_scope_and_complexity():
    doc = _make_doc("Experience\nBuilt distributed systems across 4 regions handling 10M transactions.")
    rep = analyze_recruiter_signals(doc, {})
    assert rep.complexity.level in ["moderate", "strong"]
    assert rep.scope.level in ["moderate", "strong"]

def test_missing_signals_are_neutral():
    doc = _make_doc("Experience\nDeveloped software.")
    rep = analyze_recruiter_signals(doc, {})
    
    # Absence of leadership should be "none", NOT a negative score
    assert rep.leadership.level == "none"
    # It should not generate a warning for lacking leadership
    warn_ids = [w.signal_id for w in rep.warnings]
    assert "no_leadership" not in warn_ids

def test_business_vs_technical_impact():
    doc = _make_doc("Experience\nReduced query latency by 40%.\nGenerated $5M in new revenue.")
    rep = analyze_recruiter_signals(doc, {})
    
    assert len(rep.impact.technical) >= 1
    assert len(rep.impact.business) >= 1
    assert rep.impact.level in ["moderate", "strong"]
