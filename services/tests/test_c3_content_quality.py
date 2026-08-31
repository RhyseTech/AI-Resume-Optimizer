from ai_resume_c3.document_model import ExtractedDocument, Block, Line, Word
from ai_resume_c3.ats.content.aggregator import run_content_quality
from ai_resume_c3.ats.content.bullet_extractor import extract_experience_bullets

def _mock_doc_with_bullets(bullet_texts: list[str]) -> ExtractedDocument:
    doc = ExtractedDocument("pdf", 1, "")
    
    # Header block indicating Experience
    exp_block = Block("Experience\n", [], 0, 0, 0, 0, 1)
    exp_block.lines = [Line("Experience", [], 0, 0, 0, 0)]
    doc.blocks.append(exp_block)
    
    # Add bullets
    for text in bullet_texts:
        b = Block(text + "\n", [], 0, 0, 0, 0, 1)
        b.lines = [Line(text, [], 0, 0, 0, 0)]
        doc.blocks.append(b)
        
    return doc

def test_bullet_extraction():
    doc = _mock_doc_with_bullets(["• Built a fast ETL pipeline that scaled to millions.", "Designed scalable APIs for the backend."])
    bullets = extract_experience_bullets(doc)
    assert len(bullets) == 2
    assert bullets[0].text == "Built a fast ETL pipeline that scaled to millions."
    assert bullets[1].text == "Designed scalable APIs for the backend."

def test_impact_analyzer_date_vs_metric():
    doc = _mock_doc_with_bullets(["Built data pipelines in the year 2022.", "Reduced system latency by exactly 35%."])
    report = run_content_quality(doc)
    assert report.total_bullets == 2

def test_weak_language():
    doc = _mock_doc_with_bullets(["Responsible for maintaining all backend APIs.", "Worked on databases for the team."])
    report = run_content_quality(doc)
    assert report.weak_bullets == 2
    assert report.achievement_bullets == 0
    assert any(c.check_id == "weak_language" and c.status == "fail" for c in report.checks)

def test_repetition():
    doc = _mock_doc_with_bullets([
        "Built APIs for the entire system.",
        "Built databases for the whole platform.",
        "Built infrastructure in the cloud computing layer.",
        "Built pipelines for the data engineering team.",
        "Built frontends using React and modern Javascript.",
        "Led a team of software engineers."
    ])
    report = run_content_quality(doc)
    # 'built' is used 5 times in 6 bullets
    assert any(c.check_id == "repetition_verbs" and c.status == "warning" for c in report.checks)

def test_spelling_grammar_consistency():
    doc = _mock_doc_with_bullets([
        "Built APIs for the backend.",
        "Led a team of five engineers", # No period
        "Optimized queries for the database."
    ])
    report = run_content_quality(doc)
    assert any(c.check_id == "punctuation_consistency" and c.status == "warning" for c in report.checks)

def test_spelling_typos():
    doc = _mock_doc_with_bullets([
        "I was the manger of teh team."
    ])
    report = run_content_quality(doc)
    assert any(c.check_id == "spelling" and c.status == "fail" for c in report.checks)
