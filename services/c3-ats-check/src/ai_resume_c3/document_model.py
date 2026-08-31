from dataclasses import dataclass, field
from typing import Literal

@dataclass
class Word:
    text: str
    x0: float
    top: float
    x1: float
    bottom: float

@dataclass
class Line:
    text: str
    words: list[Word]
    x0: float
    top: float
    x1: float
    bottom: float

@dataclass
class Block:
    text: str
    lines: list[Line]
    x0: float
    top: float
    x1: float
    bottom: float
    page_num: int
    is_table_cell: bool = False

@dataclass
class Table:
    page_num: int
    cells: list[list[str]]
    # bounding box
    x0: float = 0.0
    top: float = 0.0
    x1: float = 0.0
    bottom: float = 0.0

@dataclass
class DocumentLayout:
    layout_type: Literal["single_column", "two_column", "sidebar", "multi_column", "unknown"] = "unknown"
    column_count: int = 1
    confidence: float = 0.0
    reading_order_risk: Literal["low", "medium", "high"] = "low"
    tables_present: bool = False
    content_bearing_tables: bool = False
    table_recoverability: float = 100.0  # 0 to 100
    table_risk: Literal["low", "medium", "high"] = "low"
    images_present: bool = False
    image_only: bool = False
    headers_footers_present: bool = False
    non_standard_fonts: bool = False

@dataclass
class ExtractedDocument:
    source_type: Literal["pdf", "docx", "unknown"]
    page_count: int
    raw_text: str
    blocks: list[Block] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    images: list[dict] = field(default_factory=list)  # placeholder for image bounding boxes
    links: list[str] = field(default_factory=list)
    headers: list[str] = field(default_factory=list)
    footers: list[str] = field(default_factory=list)
    layout: DocumentLayout = field(default_factory=DocumentLayout)
