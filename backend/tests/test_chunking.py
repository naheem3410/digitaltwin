from types import SimpleNamespace

import pytest

import chat_service
from utilities import tools


@pytest.fixture
def pdfs(monkeypatch, tmp_path):
    # Maps each file name to the text of its pages.
    files = {}

    def add(name, *pages):
        (tmp_path / name).write_bytes(b"")
        files[name] = pages

    def reader(file):
        name = tools.Path(file.name).name
        return SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda text=text: text) for text in files[name]])

    monkeypatch.setattr(tools.PyPDF2, "PdfReader", reader)
    return SimpleNamespace(add=add, folder=str(tmp_path))


def test_each_file_is_one_chunk(pdfs):
    pdfs.add("a.pdf", "first page ", "second page")
    pdfs.add("b.pdf", "other file")

    chunks = chat_service.tool.read_pdf(pdfs.folder)

    assert sorted(chunks) == ["first page\nsecond page", "other file"]


def test_empty_pages_and_files_are_skipped(pdfs):
    pdfs.add("a.pdf", "", None, "text")
    pdfs.add("scanned.pdf", "  ", None)

    assert chat_service.tool.read_pdf(pdfs.folder) == ["text"]
