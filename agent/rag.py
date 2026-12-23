"""Простой RAG по rules.md и courses.md: нарезка по разделам + поиск по словам."""
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _split_by_headings(text: str, source: str) -> list[dict]:
    """Режет markdown на чанки по заголовкам ## и ###."""
    chunks = []
    current_title = source
    current_lines = []
    for line in text.splitlines():
        if re.match(r"^#{2,3}\s+", line):
            if current_lines:
                chunks.append({
                    "source": source,
                    "title": current_title,
                    "text": "\n".join(current_lines).strip(),
                })
            current_title = line.lstrip("#").strip()
            current_lines = []
        else:
            current_lines.append(line)
    if current_lines:
        chunks.append({
            "source": source,
            "title": current_title,
            "text": "\n".join(current_lines).strip(),
        })
    return [c for c in chunks if c["text"]]


def load_chunks() -> list[dict]:
    chunks = []
    for fname in ("rules.md", "courses.md"):
        path = DATA_DIR / fname
        if path.exists():
            chunks.extend(_split_by_headings(path.read_text(encoding="utf-8"), fname))
    return chunks


_CHUNKS = None


def get_chunks() -> list[dict]:
    global _CHUNKS
    if _CHUNKS is None:
        _CHUNKS = load_chunks()
    return _CHUNKS


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[а-яёa-z0-9]+", text.lower()))


def search_docs(query: str, top_k: int = 3) -> list[dict]:
    """Ищет чанки по пересечению слов. Вес заголовка выше, чем текста."""
    q_tokens = _tokenize(query)
    if not q_tokens:
        return []
    scored = []
    for chunk in get_chunks():
        # Пропускаем вводные чанки, где заголовок — это имя файла
        if chunk["title"] in ("rules.md", "courses.md"):
            continue
        title_tokens = _tokenize(chunk["title"])
        body_tokens = _tokenize(chunk["text"])
        title_overlap = len(q_tokens & title_tokens)
        body_overlap = len(q_tokens & body_tokens)
        score = title_overlap * 3 + body_overlap
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {"source": c["source"], "title": c["title"], "text": c["text"][:600], "score": s}
        for s, c in scored[:top_k]
    ]
