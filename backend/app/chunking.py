"""Splits a document into chunks, the units that the search returns."""

from dataclasses import dataclass, field

from app.pdf import Block, Word


@dataclass
class Chunk:
    position: int
    section: str
    content: str
    words: list[Word] = field(repr=False)

    @property
    def start_page(self) -> int:
        return self.words[0].page

    @property
    def end_page(self) -> int:
        return self.words[-1].page


def make_chunks(blocks: list[Block]) -> list[Chunk]:
    """One chunk per numbered section.

    The title and the record at the start of a document are left out. The database has the same
    information in the table "documents", and as chunks they took the places of real answers.
    A section without any text gives no chunk. Its number stays unused.
    """
    sections: list[tuple[str, list[Block], list[Word]]] = []
    for block in blocks:
        if block.kind == "section":
            sections.append((block.text, [], list(block.words)))
        elif sections:
            sections[-1][1].append(block)
            sections[-1][2].extend(block.words)
    return [
        Chunk(position, section, "\n".join(block.text for block in content), words)
        for position, (section, content, words) in enumerate(sections, 1)
        if content
    ]


def text_to_embed(title: str, chunk: Chunk) -> str:
    """The title and the section name tell the model what a short passage is about."""
    return f"{title}\n{chunk.section}\n\n{chunk.content}"
