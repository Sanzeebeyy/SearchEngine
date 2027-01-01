from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path

INDEX_FIELDS = ("title", "h1", "description", "keywords", "body")
FIELD_TO_POS = {field: idx for idx, field in enumerate(INDEX_FIELDS)}
NUM_FIELDS = len(INDEX_FIELDS)


def _open_text(path, mode):
    path = Path(path)
    if path.suffix == ".gz":
        return gzip.open(path, mode, encoding="utf-8")
    return open(path, mode, encoding="utf-8")


class InvertedIndex:
    """In-memory multi-field inverted index with JSONL/JSONL.GZ persistence."""

    def __init__(self):
        # term -> {doc_id: [title_tf, h1_tf, description_tf, keywords_tf, body_tf]}
        self.postings = defaultdict(dict)
        # doc_id -> metadata dict
        self.documents = {}
        self.total_field_lengths = [0] * NUM_FIELDS
        self.avg_field_lengths = {field: 0.0 for field in INDEX_FIELDS}

    @property
    def total_docs(self):
        return len(self.documents)

    def add_document(self, doc_id, field_tokens, metadata=None):
        """Index one analyzed document's field tokens and store its metadata."""
        metadata = metadata or {}
        field_lengths = [0] * NUM_FIELDS
        doc_term_counts = {}

        for field_idx, field in enumerate(INDEX_FIELDS):
            tokens = field_tokens.get(field) or ()
            field_lengths[field_idx] = len(tokens)
            self.total_field_lengths[field_idx] += len(tokens)

            if not tokens:
                continue

            for term, count in Counter(tokens).items():
                counts = doc_term_counts.get(term)
                if counts is None:
                    counts = [0] * NUM_FIELDS
                    doc_term_counts[term] = counts
                counts[field_idx] = count

        for term, counts in doc_term_counts.items():
            self.postings[term][doc_id] = counts

        self.documents[doc_id] = {
            "doc_id": doc_id,
            "url": metadata.get("url", ""),
            "domain": metadata.get("domain", ""),
            "title": metadata.get("title", ""),
            "h1": metadata.get("h1", ""),
            "description": metadata.get("description", ""),
            "snippet": metadata.get("snippet", ""),
            "in_links": metadata.get("in_links", 0),
            "field_lengths": {
                field: field_lengths[idx] for idx, field in enumerate(INDEX_FIELDS)
            },
        }

    def set_in_links(self, url_in_links):
        """Populate inbound link counts for indexed documents by URL."""
        for doc in self.documents.values():
            doc["in_links"] = url_in_links.get(doc["url"], 0)

    def finalize(self):
        """Recompute corpus-wide average field lengths."""
        n = self.total_docs
        if n == 0:
            self.avg_field_lengths = {field: 0.0 for field in INDEX_FIELDS}
            return
        self.avg_field_lengths = {
            field: self.total_field_lengths[idx] / n
            for idx, field in enumerate(INDEX_FIELDS)
        }

    def get_postings(self, term):
        """Return {doc_id: [title_tf, h1_tf, desc_tf, kw_tf, body_tf]} for a term."""
        return self.postings.get(term, {})

    def get_document(self, doc_id):
        """Return stored metadata for doc_id, or None if missing."""
        return self.documents.get(doc_id)

    def document_frequency(self, term):
        """Return number of documents containing term."""
        return len(self.postings.get(term, ()))

    def stats(self):
        """Return summary statistics for the current index."""
        total_postings = sum(len(doc_map) for doc_map in self.postings.values())
        return {
            "total_docs": self.total_docs,
            "vocab_size": len(self.postings),
            "total_postings": total_postings,
            "avg_field_lengths": dict(self.avg_field_lengths),
        }

    def save(self, path):
        """Persist the index to a .jsonl or .jsonl.gz file."""
        self.finalize()
        out_path = Path(path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with _open_text(out_path, "wt") as out:
            meta_record = {
                "type": "meta",
                "fields": list(INDEX_FIELDS),
                "total_docs": self.total_docs,
                "vocab_size": len(self.postings),
                "total_field_lengths": self.total_field_lengths,
                "avg_field_lengths": self.avg_field_lengths,
            }
            out.write(json.dumps(meta_record, ensure_ascii=False) + "\n")

            for doc_id in sorted(self.documents):
                doc_record = {"type": "doc", **self.documents[doc_id]}
                out.write(json.dumps(doc_record, ensure_ascii=False) + "\n")

            for term in sorted(self.postings):
                doc_map = self.postings[term]
                serialized_postings = [
                    [doc_id, *doc_map[doc_id]] for doc_id in sorted(doc_map)
                ]
                term_record = {
                    "type": "term",
                    "term": term,
                    "df": len(doc_map),
                    "postings": serialized_postings,
                }
                out.write(json.dumps(term_record, ensure_ascii=False) + "\n")

    @classmethod
    def load(cls, path):
        """Load an InvertedIndex from a .jsonl or .jsonl.gz file."""
        index = cls()
        with _open_text(path, "rt") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                record = json.loads(line)
                rtype = record.get("type")

                if rtype == "meta":
                    if "total_field_lengths" in record:
                        index.total_field_lengths = list(record["total_field_lengths"])
                    if "avg_field_lengths" in record:
                        index.avg_field_lengths = dict(record["avg_field_lengths"])
                elif rtype == "doc":
                    record.pop("type", None)
                    index.documents[record["doc_id"]] = record
                elif rtype == "term":
                    term = record["term"]
                    index.postings[term] = {
                        entry[0]: entry[1:] for entry in record["postings"]
                    }

        if index.total_docs > 0 and not any(index.avg_field_lengths.values()):
            index.finalize()
        return index


if __name__ == "__main__":
    import tempfile

    idx = InvertedIndex()
    idx.add_document(
        1,
        {
            "title": ["python", "tutori"],
            "h1": ["python", "tutori"],
            "description": [],
            "keywords": [],
            "body": ["python", "program", "languag", "python"],
        },
        metadata={
            "url": "https://docs.python.org/3/tutorial/index.html",
            "domain": "docs.python.org",
            "title": "The Python Tutorial",
            "h1": "The Python Tutorial",
            "description": "",
            "snippet": "Python is an easy to learn, powerful programming language.",
        },
    )
    idx.add_document(
        2,
        {
            "title": ["html", "element"],
            "h1": ["html", "element"],
            "description": [],
            "keywords": [],
            "body": ["html", "element", "repres", "document", "root"],
        },
        metadata={
            "url": "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements",
            "domain": "developer.mozilla.org",
            "title": "HTML elements reference",
            "h1": "HTML elements reference",
            "description": "",
            "snippet": "This page lists all the HTML elements.",
        },
    )
    idx.finalize()

    with tempfile.TemporaryDirectory() as tmpdir:
        out_file = Path(tmpdir) / "test_index.jsonl"
        idx.save(out_file)
        loaded = InvertedIndex.load(out_file)

        assert loaded.total_docs == 2
        assert loaded.document_frequency("python") == 1
        assert loaded.get_postings("python")[1] == [1, 1, 0, 0, 2]
        assert loaded.get_document(2)["domain"] == "developer.mozilla.org"
        assert loaded.stats()["vocab_size"] == 9

    print("All InvertedIndex tests passed.")
