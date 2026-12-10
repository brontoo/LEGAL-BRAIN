"""Keyword search terms for natural-language Arabic and English questions.

The Knowledge Hub matches any meaningful term and ranks by relevance, instead of
requiring every word of a long question to appear in one passage. Passage text is
reduced the same way in SQL (hamza and diacritics folded, a leading article removed).
"""
import re

STOPWORDS = frozenset("""
في من الى إلى على عن مع او أو ثم لا ما هل هذا هذه ذلك تلك التي الذي الذين هو هي كل
بعد قبل عند حتى اذا إذا او كما لم لن قد ان أن إن او ضمن بين
the of and or to in for on at by with a an is are be as it this that from
""".split())
PREFIX = re.compile(r"^(?:وال|بال|كال|فال|لل|ال)(?=\w)")
FOLD = str.maketrans("أإآٱ", "اااا")
MARKS = re.compile("[\u064b-\u065f\u0670\u0640]")
MAX_TERMS = 12


def stem(word):
    return PREFIX.sub("", MARKS.sub("", word.lower().translate(FOLD)))


def search_terms(query):
    """Distinct meaningful stems in order of appearance, capped."""
    seen, terms = set(), []
    for word in re.findall(r"[\w]+", query or ""):
        if stem(word) in STOPWORDS or word.lower().translate(FOLD) in STOPWORDS:
            continue
        term = stem(word)
        if len(term) < 2 or term in STOPWORDS or term in seen:
            continue
        seen.add(term)
        terms.append(term)
    return terms[:MAX_TERMS]


def tsquery(query):
    """OR query over the terms, or an AND query over all words when only stopwords remain."""
    terms = search_terms(query)
    if terms:
        return " | ".join(f"'{t}'" for t in terms)
    words = [stem(w) for w in re.findall(r"[\w]+", query or "") if len(stem(w)) >= 1]
    return " & ".join(f"'{w}'" for w in words[:MAX_TERMS]) or "'zzzzzz'"
