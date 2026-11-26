import re

from opsgate.db_center import OpsGateDataCenter


def _tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - {
        "a", "an", "and", "are", "at", "can", "do", "for", "how", "i", "in", "is",
        "it", "my", "of", "on", "or", "the", "to", "what", "with",
    }


class HybridSelfRAG:
    def __init__(self, db: OpsGateDataCenter):
        self.db = db

    def search(self, query, top_k=8):
        """Shortlist bounded, overlapping passages before model relevance review."""
        terms = _tokens(query)
        scored = []
        for doc in self.db.get_kb_documents():
            title = _tokens(doc["title"])
            category = _tokens(doc["category"])
            content = doc["content"]
            start = 0
            while start < len(content):
                stop = min(start + 1200, len(content))
                if stop < len(content):
                    boundary = content.rfind(" ", start + 900, stop)
                    if boundary != -1:
                        stop = boundary
                passage = content[start:stop].strip()
                overlap = (2 * len(terms & title) + len(terms & category)
                           + 3 * len(terms & _tokens(passage)))
                if passage:
                    scored.append((overlap, dict(doc, content=passage)))
                if stop == len(content):
                    break
                start = stop - 160
        scored.sort(key=lambda pair: pair[0], reverse=True)
        candidates = [doc for _, doc in scored[:top_k]]
        score = min(0.98, scored[0][0] / max(1, 3 * len(terms))) if scored else 0
        return candidates, round(score, 2)
