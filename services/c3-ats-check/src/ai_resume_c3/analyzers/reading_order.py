from ai_resume_c3.document_model import ExtractedDocument

def analyze_reading_order(doc: ExtractedDocument):
    if doc.layout.layout_type == "single_column":
        doc.layout.reading_order_risk = "low"
        return
        
    if doc.layout.layout_type == "two_column":
        # Check if blocks interleave horizontally
        # If block i is on the left, block i+1 is on the right, block i+2 is on the left, etc.
        # This implies standard linear extraction ruined the column flow
        if not doc.blocks:
            return
            
        left_blocks = 0
        right_blocks = 0
        alternations = 0
        
        # very simple midline
        midline = sum(b.x0 for b in doc.blocks) / len(doc.blocks)
        
        prev_side = "left" if doc.blocks[0].x0 < midline else "right"
        for i in range(1, len(doc.blocks)):
            curr_side = "left" if doc.blocks[i].x0 < midline else "right"
            if curr_side != prev_side:
                alternations += 1
            prev_side = curr_side
            
        # If it alternates frequently (e.g. > 10 times in a document), it's probably reading line-by-line across columns
        if alternations > 10:
            doc.layout.reading_order_risk = "high"
        elif alternations > 3:
            doc.layout.reading_order_risk = "medium"
        else:
            doc.layout.reading_order_risk = "low"
            
    if doc.layout.layout_type == "multi_column":
        doc.layout.reading_order_risk = "high"
