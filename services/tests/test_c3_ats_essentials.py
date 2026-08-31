import base64
from ai_resume_c3.app.main import ATSScoringEngine, ATSRequest
from ai_resume_c3.ats.essentials.aggregator import run_ats_essentials
from ai_resume_c3.document_model import ExtractedDocument, DocumentLayout

def _mock_doc() -> ExtractedDocument:
    doc = ExtractedDocument("pdf", 1, "")
    doc.layout = DocumentLayout()
    return doc

def test_file_integrity_corrupt():
    # zero-byte file
    report = run_ats_essentials(b"", "resume.pdf", None, {}, {})
    # Should fail for file size
    assert any(c.check_id == "file_empty" and c.status == "fail" for c in report.checks)

def test_file_integrity_mismatch():
    # PDF bytes with a docx extension
    raw = b"%PDF-1.4 \n dummy"
    report = run_ats_essentials(raw, "resume.docx", _mock_doc(), {}, {})
    assert any(c.check_id == "file_extension_mismatch" and c.status == "fail" for c in report.checks)

def test_filename_unprofessional():
    raw = b"%PDF-1.4 \n dummy"
    report = run_ats_essentials(raw, "final_final_v7.pdf", _mock_doc(), {}, {})
    assert any(c.check_id == "filename_professionalism" and c.status == "fail" for c in report.checks)

def test_filename_generic():
    raw = b"%PDF-1.4 \n dummy"
    report = run_ats_essentials(raw, "resume.pdf", _mock_doc(), {}, {})
    assert any(c.check_id == "filename_professionalism" and c.status == "warning" for c in report.checks)

def test_layout_broken_column():
    raw = b"%PDF-1.4 \n dummy"
    doc = _mock_doc()
    doc.layout.layout_type = "two_column"
    doc.layout.reading_order_risk = "high"
    report = run_ats_essentials(raw, "john_doe.pdf", doc, {}, {})
    assert any(c.check_id == "multi_column" and c.status == "fail" for c in report.checks)

def test_layout_safe_column():
    raw = b"%PDF-1.4 \n dummy"
    doc = _mock_doc()
    doc.layout.layout_type = "two_column"
    doc.layout.reading_order_risk = "low"
    report = run_ats_essentials(raw, "john_doe.pdf", doc, {}, {})
    assert any(c.check_id == "multi_column" and c.status == "warning" for c in report.checks)

def test_tables_high_risk():
    raw = b"%PDF-1.4 \n dummy"
    doc = _mock_doc()
    doc.layout.tables_present = True
    doc.layout.table_risk = "high"
    report = run_ats_essentials(raw, "john_doe.pdf", doc, {}, {})
    assert any(c.check_id == "tables" and c.status == "fail" for c in report.checks)

def test_contacts_unprofessional():
    raw = b"%PDF-1.4 \n dummy"
    report = run_ats_essentials(raw, "john_doe.pdf", _mock_doc(), {}, {"emails": ["sexyboy99@gmail.com"]})
    assert any(c.check_id == "email_contact" and c.status == "warning" for c in report.checks)

def test_links_placeholder():
    raw = b"%PDF-1.4 \n dummy"
    report = run_ats_essentials(raw, "john_doe.pdf", _mock_doc(), {}, {"links": ["http://yourwebsite.com"]})
    assert any(c.check_id == "links" and c.status == "fail" for c in report.checks)

def test_dates_reversed():
    raw = b"%PDF-1.4 \n dummy"
    report = run_ats_essentials(raw, "john_doe.pdf", _mock_doc(), {}, {"dates": ["2023 - 2020"]})
    assert any(c.check_id == "date_consistency" and c.status == "fail" for c in report.checks)

def test_engine_integration():
    req = ATSRequest(resume_json={}, raw_file_bytes_b64=base64.b64encode(b"%PDF-1.4 %%EOF").decode(), storage_key="resume.pdf")
    engine = ATSScoringEngine(req)
    # forcefully inject a mocked doc because the raw bytes are invalid PDF
    engine.doc = _mock_doc()
    engine.doc.layout.layout_type = "single_column"
    res = engine.score()
    
    issues = res["issues"]
    
    assert any(iss["check_id"] == "file_format" for iss in issues)
    assert any(iss["check_id"] == "filename_professionalism" for iss in issues)
    assert any(iss["check_id"] == "multi_column" for iss in issues)
    assert any(iss["check_id"] == "tables" for iss in issues)
    
    assert res["categories"]["ats_essentials"] <= 100.0
