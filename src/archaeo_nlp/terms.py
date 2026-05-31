from __future__ import annotations

import re
from collections import Counter

from archaeo_nlp.lexicon import DomainLexicon


TOKEN_PATTERN = re.compile(r"\b[a-z][a-z\-]{2,}\b", re.IGNORECASE)
STOPWORDS = {
    "the", "and", "with", "from", "that", "this", "were", "was", "for", "are",
    "into", "below", "above", "during", "based", "associated", "possible",
}


def extract_key_terms(text: str, lexicon: DomainLexicon | None = None, top_k: int = 8) -> list[tuple[str, int]]:
    lexicon = lexicon or DomainLexicon()
    tokens = [match.group(0).lower() for match in TOKEN_PATTERN.finditer(text)]
    counts = Counter(token for token in tokens if token not in STOPWORDS)

    domain_terms = {term.lower() for terms in lexicon.categories.values() for term in terms}
    ranked = sorted(
        ((term, score) for term, score in counts.items() if term in domain_terms),
        key=lambda item: (-item[1], item[0]),
    )
    return ranked[:top_k]
