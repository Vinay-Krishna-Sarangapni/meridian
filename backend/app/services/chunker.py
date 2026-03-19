import fitz  # PyMuPDF
from langchain_text_splitters import RecursiveCharacterTextSplitter


def extract_text_from_pdf(file_bytes: bytes) -> list[dict]:
    """
    Extract text from PDF by page.
    Returns list of {"text": str, "page": int}.
    Uses PyMuPDF which handles complex layouts, tables, and multi-column text
    better than pdfplumber.
    """
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text("text")
        if text.strip():
            pages.append(
                {
                    "text": text.strip(),
                    "page": page_num + 1,
                }
            )
    doc.close()
    return pages


def chunk_text(
    pages: list[dict], chunk_size: int = 512, chunk_overlap: int = 64
) -> list[dict]:
    """
    Split pages into overlapping chunks.

    Key decisions:
    - 512 chars fits most embedding model context windows
    - 64-char overlap prevents losing context at boundaries
    - Markdown-aware separators preserve document structure
    - Metadata tracks page and position for citations
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n## ", "\n### ", "\n#### ", "\n\n", "\n", ". ", " ", ""],
        length_function=len,
    )

    chunks = []
    for page_data in pages:
        splits = splitter.split_text(page_data["text"])
        for position, split in enumerate(splits):
            if split.strip():
                chunks.append(
                    {
                        "content": split.strip(),
                        "metadata": {
                            "page": page_data["page"],
                            "position": position,
                        },
                    }
                )

    return chunks
