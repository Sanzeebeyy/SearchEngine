from collections import Counter, defaultdict
import math
from pathlib import Path
import sys
import time

BACKEND_DIR = Path(__file__).resolve().parents[3]

try:
    from ..analysis.pipeline import analyze_query
    from ..indexer.inverted_index import INDEX_FIELDS, InvertedIndex
except ImportError:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    from app.engine.analysis.pipeline import analyze_query
    from app.engine.indexer.inverted_index import INDEX_FIELDS, InvertedIndex

DEFAULT_FIELD_WEIGHTS = {
    "title": 3.0,
    "h1": 2.5,
    "description": 1.5,
    "keywords": 2.0,
    "body": 1.0,
}

DEFAULT_FIELD_B = {
    "title": 0.5,
    "h1": 0.5,
    "description": 0.5,
    "keywords": 0.4,
    "body": 0.75,
}


class BM25FRanker:
    """Multi-field BM25F ranker with optional inbound-link authority boost."""

    def __init__(
        self,
        index,
        *,
        k1=1.2,
        field_weights=None,
        field_b=None,
        link_weight=0.15,
    ):
        self.index = index
        self.k1 = k1
        self.field_weights = dict(DEFAULT_FIELD_WEIGHTS)
        if field_weights:
            self.field_weights.update(field_weights)
        self.field_b = dict(DEFAULT_FIELD_B)
        if field_b:
            self.field_b.update(field_b)
        self.link_weight = link_weight

    def _idf(self, df):
        n = self.index.total_docs
        if n == 0 or df == 0:
            return 0.0
        return math.log(1.0 + (n - df + 0.5) / (df + 0.5))

    def _field_norm(self, doc, field):
        avg_len = self.index.avg_field_lengths.get(field, 0.0)
        if avg_len <= 0.0:
            return 1.0
        b = self.field_b.get(field, 0.75)
        doc_len = doc["field_lengths"].get(field, 0)
        return (1.0 - b) + b * (doc_len / avg_len)

    def search(self, query, *, top_k=10, offset=0, domain=None, require_all=False):
        """Search the index using BM25F and return paginated ranked results."""
        t0 = time.perf_counter()
        query_tokens = analyze_query(query)
        if not query_tokens or self.index.total_docs == 0:
            return {
                "query": query,
                "tokens": query_tokens,
                "total": 0,
                "took_ms": round((time.perf_counter() - t0) * 1000, 3),
                "results": [],
            }

        term_counts = Counter(query_tokens)
        unique_terms = list(term_counts.keys())

        if require_all:
            posting_sets = [set(self.index.get_postings(t).keys()) for t in unique_terms]
            allowed_docs = set.intersection(*posting_sets) if posting_sets else set()
        else:
            allowed_docs = None

        doc_scores = defaultdict(float)
        matched_terms = defaultdict(list)

        for term, qtf in term_counts.items():
            postings = self.index.get_postings(term)
            if not postings:
                continue

            idf = self._idf(len(postings))
            if idf <= 0.0:
                continue

            for doc_id, field_tfs in postings.items():
                if allowed_docs is not None and doc_id not in allowed_docs:
                    continue

                doc = self.index.get_document(doc_id)
                if doc is None:
                    continue
                if domain and doc.get("domain") != domain:
                    continue

                pseudo_tf = 0.0
                for idx, field in enumerate(INDEX_FIELDS):
                    tf = field_tfs[idx]
                    if tf > 0:
                        weight = self.field_weights.get(field, 1.0)
                        pseudo_tf += weight * (tf / self._field_norm(doc, field))

                if pseudo_tf <= 0.0:
                    continue

                tf_sat = (pseudo_tf * (self.k1 + 1.0)) / (pseudo_tf + self.k1)
                doc_scores[doc_id] += idf * tf_sat * qtf
                matched_terms[doc_id].append(term)

        num_unique_terms = len(unique_terms)
        final_scores = []
        for doc_id, bm25_score in doc_scores.items():
            doc = self.index.get_document(doc_id)
            coverage = len(matched_terms[doc_id]) / num_unique_terms
            # Mild coordination boost favors docs matching more query terms
            score = bm25_score * (0.85 + 0.15 * coverage)
            if self.link_weight > 0.0:
                score += self.link_weight * math.log1p(doc.get("in_links", 0))
            final_scores.append((score, doc_id))

        final_scores.sort(key=lambda item: (-item[0], item[1]))
        total = len(final_scores)
        page = final_scores[offset : offset + top_k] if top_k > 0 else []

        results = []
        for score, doc_id in page:
            doc = self.index.get_document(doc_id)
            results.append(
                {
                    "doc_id": doc_id,
                    "url": doc["url"],
                    "domain": doc["domain"],
                    "title": doc["title"],
                    "h1": doc["h1"],
                    "snippet": doc["snippet"],
                    "score": round(score, 4),
                    "in_links": doc.get("in_links", 0),
                    "matched_terms": matched_terms[doc_id],
                }
            )

        took_ms = round((time.perf_counter() - t0) * 1000, 3)
        return {
            "query": query,
            "tokens": query_tokens,
            "total": total,
            "took_ms": took_ms,
            "results": results,
        }


if __name__ == "__main__":
    index_path = BACKEND_DIR / "data" / "index" / "index.jsonl"
    if not index_path.exists():
        print(f"Index not found at {index_path}. Run builder.py first.")
        sys.exit(1)

    idx = InvertedIndex.load(index_path)
    ranker = BM25FRanker(idx)

    sample_queries = [
        "Nobel Peace Prize 2026",
        "HTML elements reference",
        "Python tutorial",
        "Chambers dictionary",
        "Dag Øistein Endsjø",
    ]

    for q in sample_queries:
        res = ranker.search(q, top_k=3)
        print(f"\nQuery: {q!r} | tokens={res['tokens']} | total={res['total']} | {res['took_ms']} ms")
        for rank, item in enumerate(res["results"], start=1):
            print(f"  {rank}. [{item['score']}] {item['title']} ({item['url']})")
