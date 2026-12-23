"""Reads a PDF into blocks: headings, paragraphs and table rows, each with the place of its words.

Headings are recognised by their font size. The sizes belong to the layout of our own PDFs, so
documents from another source would need other values.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, NamedTuple

import pdfplumber
from pdfplumber.page import Page
from pdfplumber.table import Table

Box = tuple[float, float, float, float]
Kind = Literal["title", "section", "heading", "text", "row"]

EDGES = ("x0", "top", "x1", "bottom")
FOOTER_HEIGHT = 62  # points, the bottom page margin with the page number
HEADING_SIZES: dict[float, Kind] = {22.0: "title", 13.5: "section", 11.0: "heading"}
# Lines of one paragraph are at most this many font sizes apart. Paragraphs are further apart.
LINE_DISTANCE = 1.7


class Word(NamedTuple):
    page: int
    x0: float
    top: float
    x1: float
    bottom: float
    text: str


@dataclass
class Block:
    kind: Kind
    text: str
    words: list[Word] = field(repr=False)


def is_bold(chars: list[dict]) -> bool:
    return all("Bold" in char["fontname"] for char in chars if char["text"].strip())


def clean(cell: str | None) -> str:
    return " ".join((cell or "").split())


def inside(word: dict, box: Box) -> bool:
    x, y = (word["x0"] + word["x1"]) / 2, (word["top"] + word["bottom"]) / 2
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def read_table(page: Page, table: Table) -> list[tuple[str, Box]]:
    """Returns the text and the place of every row.

    The column names are written into every row, so that no value loses its meaning: "Lisbon 25"
    becomes "Office: Lisbon | Vacation days per calendar year: 25".
    """
    cells = [[clean(cell) for cell in row] for row in table.extract()]
    boxes = [row.bbox for row in table.rows]
    if is_bold(page.crop(boxes[0]).chars):
        header = cells[0]
        texts = [
            " | ".join(f"{name}: {cell}" for name, cell in zip(header, row, strict=True) if cell)
            for row in cells[1:]
        ]
        # The words of the header belong to the first row.
        boxes = [(*boxes[0][:3], boxes[1][3]), *boxes[2:]]
    else:
        # The names are in the first column, as in the record at the start of every document.
        texts = [f"{row[0]}: {' | '.join(row[1:])}" for row in cells]
    return list(zip(texts, boxes, strict=True))


def read_page(page: Page) -> list[Block]:
    page_number = page.page_number
    body = page.crop((0, 0, page.width, page.height - FOOTER_HEIGHT))
    tables = body.find_tables()
    words = body.extract_words()

    def words_in(box: Box) -> list[Word]:
        return [
            Word(page_number, *(round(word[key], 1) for key in EDGES), word["text"])
            for word in words
            if inside(word, box)
        ]

    found: list[tuple[float, Block]] = []
    for table in tables:
        for text, box in read_table(body, table):
            found.append((box[1], Block("row", text, words_in(box))))

    outside = body.filter(
        lambda item: item["object_type"] != "char" or not any(inside(item, t.bbox) for t in tables)
    )
    previous = None
    for line in outside.extract_text_lines(return_chars=True):
        size = round(line["chars"][0]["size"], 1)
        kind = HEADING_SIZES.get(size, "text") if is_bold(line["chars"]) else "text"
        line_words = words_in((0, line["top"], page.width, line["bottom"]))
        continues = (
            previous is not None
            and previous[0].kind == kind
            and line["top"] - previous[1] <= LINE_DISTANCE * max(size, 10.5)
        )
        if continues:
            previous[0].text += " " + line["text"]
            previous[0].words += line_words
            previous = (previous[0], line["top"])
        else:
            block = Block(kind, line["text"], line_words)
            found.append((line["top"], block))
            previous = (block, line["top"])
    return [block for _, block in sorted(found, key=lambda item: item[0])]


def read_pdf(path: Path) -> list[Block]:
    blocks: list[Block] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for number, block in enumerate(read_page(page)):
                # A paragraph that a page break cuts in the middle of a sentence is one paragraph.
                if (
                    number == 0
                    and blocks
                    and blocks[-1].kind == block.kind == "text"
                    and not blocks[-1].text.endswith((".", ":", "!", "?"))
                ):
                    blocks[-1].text += " " + block.text
                    blocks[-1].words += block.words
                else:
                    blocks.append(block)
    return blocks
