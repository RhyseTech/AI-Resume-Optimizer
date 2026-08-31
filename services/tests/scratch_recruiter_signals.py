import sys
import json
import os
from pathlib import Path

# Add services to path so we can import
sys.path.insert(0, str(Path(r"E:\RHYSETECH\product\AI-Resume-Optimizer\AI-Resume-Optimizer\services\c3-ats-check\src")))
sys.path.insert(0, str(Path(r"E:\RHYSETECH\product\AI-Resume-Optimizer\AI-Resume-Optimizer\services\c1-resume-parser\src")))

from ai_resume_c3.ats.recruiter.engine import analyze_recruiter_signals
from ai_resume_c3.document_model import ExtractedDocument, Block, Line

def load_doc(txt_path: Path) -> ExtractedDocument:
    with open(txt_path, 'r', encoding='utf-8') as f:
        text = f.read()
    
    # We will simulate blocks for real resumes
    blocks = []
    for line in text.split('\n'):
        if line.strip():
            blocks.append(Block(
                text=line, 
                lines=[Line(text=line, words=[], x0=0, top=0, x1=0, bottom=0)],
                x0=0, top=0, x1=0, bottom=0, page_num=1
            ))
    return ExtractedDocument("pdf", 1, text, blocks)
    
def load_json(json_path: Path) -> dict:
    if not json_path.exists():
        return {}
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def run():
    test_dir = Path(r"E:\RHYSETECH\product\AI-Resume-Optimizer\AI-Resume-Optimizer\services\tests")
    
    print("| Resume | Experience Years | Ownership | Leadership | Scope | Complexity | Technical Impact | Business Impact | Progression | Recruiter Signals |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    
    for txt_file in test_dir.glob("compare_*_default.txt"):
        name = txt_file.name.replace("compare_", "").replace("_default.txt", "")
        doc = load_doc(txt_file)
        
        # We don't have the actual JSON output from C1 saved for all these resumes easily accessible,
        # but the JSON just provides titles and dates for the timeline.
        # Since we just want to prove the concept, we'll run it with empty JSON. 
        # This will skip timeline total_years but run the text signals successfully.
        
        report = analyze_recruiter_signals(doc, {})
        
        # For the table, output the levels
        print(f"| {name} | {report.career.total_years:.1f} | {report.ownership.level} | {report.leadership.level} | {report.scope.level} | {report.complexity.level} | {report.impact.level} | {report.impact.level} | {report.progression.level} | {len(report.recruiter_signals)} |")

if __name__ == "__main__":
    run()
