# Curated English stop words matching normalized/tokenized output
# (lowercase, apostrophes preserved for contractions, possessive 's already stripped).
STOP_WORDS = frozenset({
    # Articles & determiners
    "a", "an", "the", "this", "that", "these", "those",
    "some", "any", "each", "every", "no", "neither", "either",
    "all", "both", "few", "more", "most", "other", "such",

    # Pronouns & possessives
    "i", "me", "my", "myself",
    "we", "us", "our", "ours", "ourselves",
    "you", "your", "yours", "yourself", "yourselves",
    "he", "him", "his", "himself",
    "she", "her", "hers", "herself",
    "it", "its", "itself",
    "they", "them", "their", "theirs", "themselves",
    "what", "which", "who", "whom", "whose",

    # Prepositions & conjunctions
    "about", "above", "across", "after", "against", "along", "among",
    "around", "as", "at", "before", "behind", "below", "beneath",
    "beside", "between", "beyond", "but", "by", "down", "during",
    "except", "for", "from", "in", "into", "near", "of", "off",
    "on", "onto", "out", "over", "past", "since", "through",
    "throughout", "to", "toward", "towards", "under", "underneath",
    "until", "up", "upon", "with", "within", "without",
    "and", "or", "nor", "so", "yet", "because", "although", "though",
    "while", "if", "unless", "when", "where", "whether", "than",

    # Auxiliary / modal / linking verbs
    "am", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "having",
    "do", "does", "did", "doing",
    "will", "would", "shall", "should", "can", "could",
    "may", "might", "must",

    # Common adverbs & fillers
    "again", "also", "already", "always", "even", "ever", "here",
    "how", "just", "more", "most", "never", "not", "now", "often",
    "once", "only", "otherwise", "quite", "rather", "really",
    "so", "still", "then", "there", "therefore", "too", "very",
    "well", "why",

    # Contractions (matching tokenizer output)
    "aren't", "can't", "couldn't", "didn't", "doesn't", "don't",
    "hadn't", "hasn't", "haven't", "isn't", "mustn't", "needn't",
    "shan't", "shouldn't", "wasn't", "weren't", "won't", "wouldn't",
    "i'm", "i've", "i'll", "i'd",
    "you're", "you've", "you'll", "you'd",
    "we're", "we've", "we'll", "we'd",
    "they're", "they've", "they'll", "they'd",
    "it'll", "it'd", "that'll", "that'd", "who'll", "who'd",
})


def is_stop_word(token, stop_words=STOP_WORDS):
    """Return True if the token is a stop word."""
    return token in stop_words


def remove_stop_words(tokens, stop_words=STOP_WORDS):
    """Filter stop words out of a token sequence while preserving order."""
    if not tokens:
        return []
    return [token for token in tokens if token not in stop_words]


if __name__ == "__main__":
    tests = [
        (["the", "2026", "nobel", "peace", "prize"], ["2026", "nobel", "peace", "prize"]),
        (["this", "is", "a", "test", "of", "the", "search", "engine"], ["test", "search", "engine"]),
        (["don't", "stop", "searching", "for", "python"], ["stop", "searching", "python"]),
        (["what", "are", "html", "elements"], ["html", "elements"]),
        (["c++", "and", "c#", "are", "languages"], ["c++", "c#", "languages"]),
        ([], []),
    ]

    all_ok = True
    for raw, expected in tests:
        got = remove_stop_words(raw)
        ok = got == expected
        all_ok = all_ok and ok
        print("OK  " if ok else "FAIL", raw, "->", got)

    print("\nAll tests passed." if all_ok else "\nSome tests FAILED.")
