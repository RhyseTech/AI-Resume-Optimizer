from ai_resume_c1.app.main import _chunk_text, _merge_intermediate_results, _map_to_final_schema

def test_chunk_text_basic():
    text = "A" * 5000
    chunks = _chunk_text(text, max_chars=4000, overlap=500)
    assert len(chunks) == 2
    assert len(chunks[0][0]) == 4000
    # Next chunk starts at 4000 - 500 = 3500, so it takes from 3500 to 5000 (length 1500)
    assert len(chunks[1][0]) == 1500

def test_merge_intermediate_results():
    chunk1_result = {
        "experience": [
            {
                "title": "Data Engineer",
                "organization": "Info Services",
                "start_date": "March 2023",
                "end_date": "Present",
                "bullets": ["Bullet 1", "Bullet 2"]
            }
        ],
        "skills": ["Python", "SQL"]
    }
    
    chunk2_result = {
        "experience": [
            {
                "title": "Data Engineer",
                "organization": "Info Services",
                "start_date": "March 2023",
                "end_date": "Present",
                "bullets": ["Bullet 2", "Bullet 3"]
            },
            {
                "title": "Software Engineer",
                "organization": "Tech Corp",
                "start_date": "Jan 2020",
                "end_date": "Dec 2022",
                "bullets": ["Wrote code"]
            }
        ],
        "skills": ["SQL", "Docker"]
    }
    
    merged = _merge_intermediate_results([(chunk1_result, 0, 4000), (chunk2_result, 3500, 7500)])
    
    # Check deduplication and merging of experience
    assert len(merged["experience"]) == 2
    
    data_engineer = next(e for e in merged["experience"] if e["title"] == "Data Engineer")
    # Bullet 2 should be deduplicated
    assert data_engineer["bullets"] == ["Bullet 1", "Bullet 2", "Bullet 3"]
    
    software_engineer = next(e for e in merged["experience"] if e["title"] == "Software Engineer")
    assert software_engineer["bullets"] == ["Wrote code"]
    
    # Check deduplication of skills
    assert [s[0] for s in merged["skills"]] == ["Python", "SQL", "Docker"]

def test_map_to_final_schema():
    merged = {
        "experience": [
            {
                "title": "Data Engineer",
                "organization": "Info Services",
                "start_date": "March 2023",
                "end_date": "Present",
                "bullets": ["Bullet 1"]
            }
        ],
        "skills": [("Python", 0, 50)],
        "summary": [("This is a summary", 0, 50)],
        "contact_info": {"full_name": "John Doe"}
    }
    
    sections, conf, contact, skills = _map_to_final_schema(merged, "raw text here")
    
    assert contact["full_name"] == "John Doe"
    assert len(skills) == 1
    assert skills[0]["name"] == "Python"
    
    section_types = [s["type"] for s in sections]
    assert "experience" in section_types
    assert "skills" in section_types
    assert "summary" in section_types
    
    exp_section = next(s for s in sections if s["type"] == "experience")
    assert len(exp_section["entries"]) == 1
    assert exp_section["entries"][0]["title"] == "Data Engineer"
    assert exp_section["entries"][0]["organization"] == "Info Services"
