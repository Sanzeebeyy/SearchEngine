import re

# Matches:
# 1. Common language tokens with + / # (c++, c#, f#)
# 2. Decimal / version numbers (3.14, 12.0, 1.2.3)
# 3. Unicode alphanumeric words (excluding _) with optional internal apostrophes
TOKEN_RE = re.compile(
    r"(?<!\w)(?:c\+\+|c#|f#)(?!\w)"
    r"|\d+(?:\.\d+)+"
    r"|[^\W_]+(?:['\u2019][^\W_]+)*",
    re.UNICODE,
)


def tokenize(text):
    """Split normalized text into a list of indexable tokens."""
    if not text:
        return []

    tokens = []
    for match in TOKEN_RE.finditer(text):
        token = match.group(0)
        # Strip possessive 's so "python's" and "python" produce the same token
        if token.endswith("'s") or token.endswith("\u2019s"):
            token = token[:-2]
        if token:
            tokens.append(token)

    return tokens


if __name__ == "__main__":
    tests = {
        "": [],
        "2026 nobel peace prize": ["2026", "nobel", "peace", "prize"],
        "python's str.maketrans()": ["python", "str", "maketrans"],
        "chambers's twentieth": ["chambers", "twentieth"],
        "users' permissions": ["users", "permissions"],
        "don't stop": ["don't", "stop"],
        "anti-apartheid movement": ["anti", "apartheid", "movement"],
        "3.14 and 12.0 million": ["3.14", "and", "12.0", "million"],
        "c++ and c# programming": ["c++", "and", "c#", "programming"],
        "российские ученые": ["российские", "ученые"],
        "<html> __init__.py": ["html", "init", "py"],
        "  ... --- !!!  ": [],
    }

    all_ok = True
    for raw, expected in tests.items():
        got = tokenize(raw)
        ok = got == expected
        all_ok = all_ok and ok
        print("OK  " if ok else "FAIL", repr(raw), "->", got)

    print("\nAll tests passed." if all_ok else "\nSome tests FAILED.")
