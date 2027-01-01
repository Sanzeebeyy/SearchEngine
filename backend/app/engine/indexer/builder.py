import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import time

BACKEND_DIR = Path(__file__).resolve().parents[3]
DEFAULT_INPUT_PATH = BACKEND_DIR / "data" / "raw" / "pages.jsonl"
DEFAULT_OUTPUT_PATH = BACKEND_DIR / "data" / "index" / "index.jsonl"

try:
    from ..analysis.pipeline import analyze_document
    from .inverted_index import INDEX_FIELDS, InvertedIndex
except ImportError:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    from app.engine.analysis.pipeline import analyze_document
    from app.engine.indexer.inverted_index import INDEX_FIELDS, InvertedIndex


def make_snippet(text, max_length=300):
    """Build a clean, word-bounded preview snippet from body text."""
    if not text:
        return ""
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_length:
        return cleaned
    cutoff = cleaned.rfind(" ", 0, max_length)
    if cutoff <= 0:
        cutoff = max_length
    return cleaned[:cutoff].rstrip(" ,;:-") + "..."


def build_index(
    input_path=DEFAULT_INPUT_PATH,
    output_path=DEFAULT_OUTPUT_PATH,
    max_docs=None,
    progress_every=500,
):
    """Stream raw crawled pages from JSONL, analyze fields, and save the inverted index."""
    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"Raw pages file not found: {input_path}")

    index = InvertedIndex()
    in_link_counts = Counter()
    t0 = time.perf_counter()
    processed = 0

    with open(input_path, encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue

            doc = json.loads(line)
            doc_id = doc.get("doc_id", line_num)
            url = doc.get("url", "")

            for target in doc.get("links") or ():
                if target and target != url:
                    in_link_counts[target] += 1

            field_tokens = analyze_document(doc, fields=INDEX_FIELDS)
            snippet_source = doc.get("body") or doc.get("description") or doc.get("h1", "")
            metadata = {
                "url": url,
                "domain": doc.get("domain", ""),
                "title": doc.get("title", ""),
                "h1": doc.get("h1", ""),
                "description": doc.get("description", ""),
                "snippet": make_snippet(snippet_source),
            }
            index.add_document(doc_id, field_tokens, metadata=metadata)
            processed += 1

            if progress_every and processed % progress_every == 0:
                elapsed = time.perf_counter() - t0
                print(f"Indexed {processed} documents ({elapsed:.2f}s)...")

            if max_docs is not None and processed >= max_docs:
                break

    index.set_in_links(in_link_counts)
    index.finalize()

    if output_path is not None:
        index.save(output_path)

    elapsed = time.perf_counter() - t0
    stats = index.stats()
    print(
        f"Built index in {elapsed:.2f}s | "
        f"docs={stats['total_docs']} | "
        f"vocab={stats['vocab_size']} | "
        f"postings={stats['total_postings']}"
    )
    if output_path is not None:
        print(f"Saved index to {output_path}")

    return index


def main():
    parser = argparse.ArgumentParser(description="Build inverted index from crawled JSONL.")
    parser.add_argument("--input", default=str(DEFAULT_INPUT_PATH), help="Path to raw pages JSONL")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT_PATH), help="Path to output index JSONL(.gz)")
    parser.add_argument("--max-docs", type=int, default=None, help="Optional limit on documents to index")
    args = parser.parse_args()

    build_index(
        input_path=args.input,
        output_path=args.output,
        max_docs=args.max_docs,
    )


if __name__ == "__main__":
    main()
