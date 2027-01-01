try:
    from .normalizer import normalize_text
    from .stemmer import stem_tokens
    from .stop_words import remove_stop_words
    from .tokenizer import tokenize
except ImportError:
    from normalizer import normalize_text
    from stemmer import stem_tokens
    from stop_words import remove_stop_words
    from tokenizer import tokenize

DEFAULT_DOC_FIELDS = ("title", "h1", "description", "keywords", "body")


def analyze(text, *, fold_accents=True, remove_stopwords=True, stem=True):
    """Run the full text analysis pipeline and return normalized tokens."""
    if not text:
        return []

    tokens = tokenize(normalize_text(text, fold_accents=fold_accents))
    if remove_stopwords:
        tokens = remove_stop_words(tokens)
    if stem:
        tokens = stem_tokens(tokens)
    return tokens


def analyze_query(query, *, fold_accents=True, stem=True):
    """Analyze a search query, falling back to unfiltered tokens if all are stop words."""
    if not query:
        return []

    tokens = tokenize(normalize_text(query, fold_accents=fold_accents))
    filtered = remove_stop_words(tokens)
    chosen = filtered if filtered else tokens
    return stem_tokens(chosen) if stem else chosen


def analyze_document(
    doc,
    fields=DEFAULT_DOC_FIELDS,
    *,
    fold_accents=True,
    remove_stopwords=True,
    stem=True,
):
    """Analyze each configured text field of a scraped document dict."""
    if not doc:
        return {field: [] for field in fields}

    return {
        field: analyze(
            doc.get(field, ""),
            fold_accents=fold_accents,
            remove_stopwords=remove_stopwords,
            stem=stem,
        )
        for field in fields
    }


if __name__ == "__main__":
    all_ok = True

    cases = [
        (
            "Dag Øistein Endsjø won the 2026 Nobel Peace Prize!",
            ["dag", "oistein", "endsjo", "won", "2026", "nobel", "peac", "prize"],
        ),
        (
            "Python’s str.maketrans() and C++ programming",
            ["python", "str", "maketran", "c++", "program"],
        ),
        (
            "HTML elements: <html> and aria-hidden attributes",
            ["html", "element", "html", "aria", "hidden", "attribut"],
        ),
        ("", []),
    ]

    for raw, expected in cases:
        got = analyze(raw)
        ok = got == expected
        all_ok = all_ok and ok
        print("OK  " if ok else "FAIL", repr(raw), "->", got)

    # Query fallback when every token is a stop word
    q_got = analyze_query("To be, or not to be")
    q_expected = ["to", "be", "or", "not", "to", "be"]
    ok = q_got == q_expected
    all_ok = all_ok and ok
    print("OK  " if ok else "FAIL", "query fallback ->", q_got)

    # Document field analysis
    sample_doc = {
        "title": "HTML elements reference - HTML | MDN",
        "h1": "HTML elements reference",
        "description": "",
        "keywords": "",
        "body": "The <html> element represents the root.",
    }
    doc_got = analyze_document(sample_doc)
    doc_ok = (
        doc_got["title"] == ["html", "element", "refer", "html", "mdn"]
        and doc_got["h1"] == ["html", "element", "refer"]
        and doc_got["description"] == []
        and doc_got["body"] == ["html", "element", "repres", "root"]
    )
    all_ok = all_ok and doc_ok
    print("OK  " if doc_ok else "FAIL", "analyze_document ->", doc_got)

    print("\nAll tests passed." if all_ok else "\nSome tests FAILED.")
