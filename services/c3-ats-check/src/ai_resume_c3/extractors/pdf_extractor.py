import io
import re
from collections import defaultdict
from ai_resume_c3.document_model import Word, Line, Block, Table, DocumentLayout, ExtractedDocument

def parse_pdf(content: bytes) -> ExtractedDocument:
    import pdfplumber
    
    blocks = []
    tables = []
    images = []
    links = []
    raw_text_parts = []
    
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        page_count = len(pdf.pages)
        
        for page_idx, page in enumerate(pdf.pages):
            # Extract basic text for fallback
            text = page.extract_text()
            if text:
                raw_text_parts.append(text)
                
            # Extract tables
            page_tables = page.find_tables()
            for t in page_tables:
                cells = t.extract()
                # find bounding box for the table
                bbox = t.bbox
                tables.append(Table(
                    page_num=page_idx,
                    cells=cells,
                    x0=bbox[0],
                    top=bbox[1],
                    x1=bbox[2],
                    bottom=bbox[3]
                ))
                
            # Images
            for img in page.images:
                images.append({"page_num": page_idx, "bbox": (img.get("x0", 0), img.get("top", 0), img.get("x1", 0), img.get("bottom", 0))})
                
            # Extract words
            pdf_words = page.extract_words()
            if not pdf_words:
                continue
                
            # Group words into lines based on approximate 'top' coordinate
            # We cluster words that have a similar top/bottom.
            lines_dict = defaultdict(list)
            for w in pdf_words:
                # Round top to nearest 3 pixels to group roughly on the same line
                top_bucket = round(w["top"] / 3.0) * 3
                lines_dict[top_bucket].append(w)
                
            # Create Line objects
            parsed_lines = []
            for top_bucket, word_list in sorted(lines_dict.items()):
                # sort words by x0
                word_list.sort(key=lambda x: x["x0"])
                line_words = [Word(w["text"], w["x0"], w["top"], w["x1"], w["bottom"]) for w in word_list]
                
                line_text = " ".join([w.text for w in line_words])
                x0 = min(w.x0 for w in line_words)
                top = min(w.top for w in line_words)
                x1 = max(w.x1 for w in line_words)
                bottom = max(w.bottom for w in line_words)
                
                parsed_lines.append(Line(line_text, line_words, x0, top, x1, bottom))
                
            # Group lines into blocks based on vertical spacing
            if not parsed_lines:
                continue
                
            current_block_lines = [parsed_lines[0]]
            
            for i in range(1, len(parsed_lines)):
                prev = current_block_lines[-1]
                curr = parsed_lines[i]
                
                # If vertical gap is small and horizontal overlap exists or left aligned
                vertical_gap = curr.top - prev.bottom
                
                # A heuristic: if vertical gap is less than ~10 points, it's the same block
                if vertical_gap < 10:
                    current_block_lines.append(curr)
                else:
                    # Finalize previous block
                    _finalize_block(current_block_lines, page_idx, blocks)
                    current_block_lines = [curr]
                    
            if current_block_lines:
                _finalize_block(current_block_lines, page_idx, blocks)

    raw_text = "\n".join(raw_text_parts)
    
    # We will compute Layout later in the layout analyzer
    return ExtractedDocument(
        source_type="pdf",
        page_count=page_count,
        raw_text=raw_text,
        blocks=blocks,
        tables=tables,
        images=images,
        links=links
    )

def _finalize_block(lines: list[Line], page_idx: int, blocks: list[Block]):
    block_text = "\n".join([l.text for l in lines])
    x0 = min(l.x0 for l in lines)
    top = min(l.top for l in lines)
    x1 = max(l.x1 for l in lines)
    bottom = max(l.bottom for l in lines)
    blocks.append(Block(
        text=block_text,
        lines=lines,
        x0=x0,
        top=top,
        x1=x1,
        bottom=bottom,
        page_num=page_idx
    ))
