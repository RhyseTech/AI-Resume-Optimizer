from ai_resume_c3.document_model import ExtractedDocument

def analyze_layout(doc: ExtractedDocument):
    if doc.source_type == "pdf":
        _analyze_pdf_layout(doc)
    else:
        _analyze_docx_layout(doc)

def _analyze_pdf_layout(doc: ExtractedDocument):
    # Detect columns by clustering the left-x coordinates of all blocks
    if not doc.blocks:
        return
        
    left_margins = [b.x0 for b in doc.blocks]
    
    # Very naive clustering of x0 coordinates (within ~20 points is the same column)
    clusters = []
    for x in left_margins:
        found = False
        for c in clusters:
            if abs(c["center"] - x) < 20:
                c["count"] += 1
                # recalculate center roughly
                c["center"] = (c["center"] * (c["count"] - 1) + x) / c["count"]
                found = True
                break
        if not found:
            clusters.append({"center": x, "count": 1})
            
    # filter out clusters that only have 1 or 2 blocks (could be dates or random right-aligned text)
    major_clusters = [c for c in clusters if c["count"] > 3]
    major_clusters.sort(key=lambda c: c["center"])
    
    if len(major_clusters) == 1:
        doc.layout.layout_type = "single_column"
        doc.layout.column_count = 1
    elif len(major_clusters) == 2:
        # check if it's a sidebar (one cluster is very far left or right)
        doc.layout.column_count = 2
        # if x is very large for second cluster, might be dates. 
        # But if the word count inside that column is high, it's a structural column.
        doc.layout.layout_type = "two_column"
    elif len(major_clusters) > 2:
        doc.layout.layout_type = "multi_column"
        doc.layout.column_count = len(major_clusters)
        
    if doc.tables:
        doc.layout.tables_present = True
        # Assess if tables bear content
        _assess_tables(doc)

    if doc.images:
        doc.layout.images_present = True
        
    if doc.headers or doc.footers:
        doc.layout.headers_footers_present = True
        
def _analyze_docx_layout(doc: ExtractedDocument):
    doc.layout.layout_type = "single_column" # Docx block extraction currently flattens
    if doc.tables:
        doc.layout.tables_present = True
        _assess_tables(doc)
    if doc.images:
        doc.layout.images_present = True
    if doc.headers or doc.footers:
        doc.layout.headers_footers_present = True

def _assess_tables(doc: ExtractedDocument):
    # A table is content-bearing if cells have significant text
    content_cells = 0
    total_words = 0
    for t in doc.tables:
        for row in t.cells:
            for cell in row:
                if cell and isinstance(cell, str):
                    words = len(cell.split())
                    if words > 3:
                        content_cells += 1
                    total_words += words
                    
    if total_words > 20:
        doc.layout.content_bearing_tables = True
        # If it's heavily content-bearing, recoverability is lower if the reading order is bad.
        # But if the text is perfectly linear (extracted nicely), it's recoverable.
        # We assume 80% recoverability for DOCX tables, 50% for PDF tables.
        doc.layout.table_recoverability = 80.0 if doc.source_type == "docx" else 50.0
        doc.layout.table_risk = "medium" if doc.layout.table_recoverability > 60 else "high"
    else:
        doc.layout.content_bearing_tables = False
        doc.layout.table_recoverability = 100.0
        doc.layout.table_risk = "low"
