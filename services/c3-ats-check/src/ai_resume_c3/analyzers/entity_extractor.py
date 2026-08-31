import re
from ai_resume_c3.document_model import ExtractedDocument

def extract_entities(doc: ExtractedDocument) -> dict:
    entities = {
        "emails": [],
        "phones": [],
        "links": [],
        "dates": [],
        "bullets": 0
    }
    
    text = doc.raw_text
    
    # Extract emails
    email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b"
    entities["emails"] = list(set(re.findall(email_pattern, text)))
    
    # Extract phones (basic international/national)
    phone_pattern = r"\b(?:\+\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"
    entities["phones"] = list(set(re.findall(phone_pattern, text)))
    
    # Extract links (linkedin, github, portfolio)
    link_pattern = r"\b(?:https?://)?(?:www\.)?(linkedin\.com|github\.com|[a-zA-Z0-9.-]+\.(com|org|net|io))\b"
    matches = re.findall(link_pattern, text)
    entities["links"] = list(set([m[0] for m in matches]))
    
    # Extract dates (Years like 2018-2022, or 2018 - Present)
    date_pattern = r"\b(?:19|20)\d{2}\s*[-–to]+\s*(?:(?:19|20)\d{2}|Present|Current)\b"
    entities["dates"] = list(set(re.findall(date_pattern, text, re.I)))
    
    # Extract bullets
    # We count physical bullet characters (•, -, ▪, *, ➢) at the start of lines
    bullet_pattern = r"^[ \t]*(?:•|-|▪|\*|➢|·)[ \t]+.+"
    for line in text.split("\n"):
        if re.match(bullet_pattern, line):
            entities["bullets"] += 1
            
    return entities
