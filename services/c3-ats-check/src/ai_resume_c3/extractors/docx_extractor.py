import io
from ai_resume_c3.document_model import Block, Line, Word, Table, DocumentLayout, ExtractedDocument

def parse_docx(content: bytes) -> ExtractedDocument:
    import docx
    
    blocks = []
    tables = []
    images = []
    headers = []
    footers = []
    raw_text_parts = []
    
    doc = docx.Document(io.BytesIO(content))
    
    # Process sections (headers/footers)
    for i, section in enumerate(doc.sections):
        if section.header:
            hdr_text = "\n".join(p.text for p in section.header.paragraphs if p.text.strip())
            if hdr_text:
                headers.append(hdr_text)
                raw_text_parts.append(hdr_text)
        if section.footer:
            ftr_text = "\n".join(p.text for p in section.footer.paragraphs if p.text.strip())
            if ftr_text:
                footers.append(ftr_text)
                raw_text_parts.append(ftr_text)
                
    # Detect images in inline shapes
    for rel in doc.part.rels.values():
        if "image" in rel.target_ref:
            images.append({"ref": rel.target_ref})
            
    # Keep track of vertical position via index
    y_idx = 0
    
    # Process elements in order? python-docx doc.paragraphs and doc.tables are separate collections.
    # To get true document order requires iterating over doc.element.body
    from docx.text.paragraph import Paragraph
    from docx.table import Table as DocxTable
    
    for element in doc.element.body:
        if element.tag.endswith('}p'):
            p = Paragraph(element, doc)
            if p.text.strip():
                # create a block
                line = Line(text=p.text, words=[Word(p.text, 0, y_idx, 100, y_idx+10)], x0=0, top=y_idx, x1=100, bottom=y_idx+10)
                blocks.append(Block(
                    text=p.text,
                    lines=[line],
                    x0=0,
                    top=y_idx,
                    x1=100,
                    bottom=y_idx+10,
                    page_num=0
                ))
                raw_text_parts.append(p.text)
                y_idx += 20
        elif element.tag.endswith('}tbl'):
            tbl = DocxTable(element, doc)
            cells_data = []
            for row in tbl.rows:
                row_data = []
                for cell in row.cells:
                    row_data.append(cell.text)
                    if cell.text.strip():
                        raw_text_parts.append(cell.text)
                cells_data.append(row_data)
            tables.append(Table(
                page_num=0,
                cells=cells_data,
                x0=0,
                top=y_idx,
                x1=500,
                bottom=y_idx+50
            ))
            y_idx += 100

    raw_text = "\n".join(raw_text_parts)
    
    return ExtractedDocument(
        source_type="docx",
        page_count=1, # docx page count is harder to determine exactly
        raw_text=raw_text,
        blocks=blocks,
        tables=tables,
        images=images,
        links=[],
        headers=headers,
        footers=footers
    )
