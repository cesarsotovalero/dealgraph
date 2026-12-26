"""Reads files into text, and cuts the text into numbered lines that a fact can point to."""

import hashlib
import io
import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property
from itertools import pairwise
from pathlib import Path

import docx
import pypdfium2 as pdfium
from docx.table import Table
from lxml import html

PAGE = "\f"
SECTION = 6000  # letters that a model reads at once
# The end of a sentence: not after "nr." or "3.", and only before something that can start a new one.
SENTENCE = re.compile(r"(?<=[^\W\d]{3}[.!?])\s+(?=[A-ZÅÄÖ§(\"”])|(?<=[)\d%][.])\s+(?=[A-ZÅÄÖ§])")


@dataclass(frozen=True)
class Line:
    """A sentence, a heading or a row of a table, and where it stands in the text."""

    start: int
    end: int


@dataclass(frozen=True)
class Document:
    """A file of the data room. Its text has a form feed between two pages."""

    path: str
    text: str
    sha256: str

    @property
    def id(self) -> str:
        return self.sha256[:12]

    @cached_property
    def lines(self) -> list[Line]:
        """In a PDF file a sentence goes on over several rows. A row that fills the page is joined with the next one."""
        lines = []
        for start, end in self._paragraphs():
            ends = [m.end() + start for m in SENTENCE.finditer(self.text[start:end])]
            cuts = [start, *(e for e in ends if e - start > 5), end]  # not after the number of a clause
            lines += [Line(a, a + len(self.text[a:b].rstrip())) for a, b in pairwise(cuts)]
        return lines

    def _paragraphs(self) -> Iterator[tuple[int, int]]:
        rows = [(m.start(), m.end()) for m in re.finditer(r"[^\n\f]*\S[^\n\f]*", self.text)]
        widest = max(70, *(b - a for a, b in rows)) if self.path.lower().endswith(".pdf") else 10**9
        start = None
        for a, b in rows:
            start = a if start is None else start
            goes_on = b - a > 0.75 * widest and not self.text[a:b].rstrip().endswith((".", ":", ";"))
            if not goes_on:
                yield start, b
                start = None
        if start is not None:
            yield start, rows[-1][1]

    def quote(self, line: int) -> str:
        return " ".join(self.text[self.lines[line].start : self.lines[line].end].split())

    def page(self, position: int) -> int:
        """The number of the page, from 1."""
        return self.text.count(PAGE, 0, position) + 1

    def sections(self) -> Iterator[range]:
        """Lines that a model can read at once."""
        first, size = 0, 0
        for i, line in enumerate(self.lines):
            size += line.end - line.start
            if size > SECTION and i > first:
                yield range(first, i)
                first, size = i, line.end - line.start
        if self.lines:
            yield range(first, len(self.lines))

    def numbered(self, lines: range) -> str:
        return "\n".join(f"[{i}] {self.quote(i)}" for i in lines)


def _pdf(data: bytes) -> str:
    """The text as pdfium counts its letters, so that each one can be found on the page again."""
    with pdfium.PdfDocument(data) as pdf:
        return PAGE.join(page.get_textpage().get_text_range() for page in pdf)


def _word(data: bytes) -> str:
    lines = []
    for block in docx.Document(io.BytesIO(data)).iter_inner_content():
        if isinstance(block, Table):
            lines += [" | ".join(cell.text.strip() for cell in row.cells) for row in block.rows]
        else:
            lines.append(block.text)
    return "\n".join(lines)


def _web(data: bytes) -> str:
    page = html.fromstring(data)
    for hidden in page.xpath("//script|//style|//head|//*[contains(translate(@style, ' ', ''), 'display:none')]"):
        hidden.drop_tree()
    for block in page.xpath("//p|//div|//tr|//br|//li|//h1|//h2|//h3|//h4"):
        block.tail = "\n" + (block.tail or "")
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\xa0]+", " ", page.text_content()))


def _plain(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


READERS = {".pdf": _pdf, ".docx": _word, ".html": _web, ".xhtml": _web, ".htm": _web, ".txt": _plain, ".md": _plain}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(folder: Path, path: Path) -> Document:
    data = path.read_bytes()
    return Document(
        path.relative_to(folder).as_posix(), READERS[path.suffix.lower()](data), hashlib.sha256(data).hexdigest()
    )


def files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in READERS and not p.name.startswith((".", "~")))
