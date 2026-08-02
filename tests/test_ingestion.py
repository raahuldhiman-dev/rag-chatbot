from app.core.ingestion import extract_pages, ingest_file


def _make_pdf(path, text="Hello RAG world."):
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET"
    stream = f"<< /Length {len(content)} >>\nstream\n{content}\nendstream"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        stream,
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = ["%PDF-1.4\n"]
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len("".join(out)))
        out.append(f"{i} 0 obj\n{obj}\nendobj\n")
    xref_pos = len("".join(out))
    out.append(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n")
    for off in offsets:
        out.append(f"{off:010d} 00000 n \n")
    out.append(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n")
    path.write_bytes("".join(out).encode("latin-1"))


def test_extract_txt(tmp_path):
    path = tmp_path / "note.txt"
    path.write_text("Hello RAG world.", encoding="utf-8")
    pages = extract_pages(str(path))
    assert len(pages) == 1
    assert pages[0][0] is None
    assert "RAG" in pages[0][1]


def test_extract_pdf(tmp_path):
    path = tmp_path / "doc.pdf"
    _make_pdf(path, text="Hello RAG world.")
    pages = extract_pages(str(path))
    assert len(pages) == 1
    assert pages[0][0] == 1
    assert "RAG" in pages[0][1]


def test_ingest_txt_stores_chunks(store, tmp_path):
    path = tmp_path / "doc.txt"
    path.write_text("word " * 5000, encoding="utf-8")
    result = ingest_file(store, str(path), doc_id="abc", chunk_size=100, chunk_overlap=20)
    assert result["doc_id"] == "abc"
    assert result["chunk_count"] > 0
    listed = store.list_documents()
    assert any(d["doc_id"] == "abc" for d in listed)
