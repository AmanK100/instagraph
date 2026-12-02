"""Suggest short, evidence-backed topic labels for a single clustering run."""
import math
import re
from collections import Counter, defaultdict

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from embeddings import AI, HUMAN, IDENTITIES

WORDS = re.compile(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*", re.UNICODE)
STOP = ENGLISH_STOP_WORDS | set("""
    reel reels video videos clip clips this shows showing features featuring highlights
    captures depicts uses viewers viewer meme memes viral instagram social media caption
    on-screen onscreen text scene footage moment moments edit edits editing reaction reactions
    comedic humor humorous funny joke jokes man woman people person guy someone pairs
    contrasts juxtaposes unexpected twist pokes fun creating turning highlighting using struggling
    asking explains showcases featuring depicts defends relatable universal place extreme
    guest performer instantly prompting filmed post depicts
""".split())


def phrases(row, fields):
    terms = {}
    summaries = [field for field in (AI, HUMAN) if field in fields and row.get(field, "").strip()]
    for field in summaries or fields:
        if field in IDENTITIES:
            continue
        text = re.sub(r"https?://\S+", " ", row.get(field, ""), flags=re.I)
        words = []
        end = 0
        for token in WORDS.finditer(text):
            word = token.group().casefold().replace("’", "'").removesuffix("'s")
            if text[end:token.start()].strip() or word in STOP or len(word) < 3:
                words.clear()
            end = token.end()
            if word in STOP or len(word) < 3:
                continue
            words.append((word, token.group()[0].isupper()))
            words = words[-3:]
            for i in range(len(words)):
                phrase = words[i:]
                term = " ".join(w for w, _ in phrase)
                # Favor intact names such as "Skibidi Toilet" over arbitrary fragments.
                named_phrase = len(phrase) > 1 and all(capital for _, capital in phrase)
                position, named = terms.get(term, (len(terms), False))
                terms[term] = (position, named or named_phrase)
    return terms


def name_groups(rows, elements, neighbors, fields):
    groups = defaultdict(list)
    for item in elements:
        node = item["data"]
        if node.get("scored"):
            groups[node["cluster"]].append(node["id"])
    terms = {rid: phrases(rows[rid], fields[rid]) for rid in neighbors}
    # Reposts with the same description are one piece of evidence, even across sessions.
    descriptions = {rid: tuple(" ".join(rows[rid][f].casefold().split())
                              for f in (AI, HUMAN) if f in fields[rid]) or frozenset(terms[rid])
                    for rid in neighbors}
    unique = {}
    for rid, key in descriptions.items():
        unique.setdefault(key, set()).update(terms[rid])
    totals = Counter(term for doc in unique.values() for term in doc)
    names = {}
    for group, members in groups.items():
        member_set = set(members)
        # Lowest total within-group cosine distance is the most central observed reel.
        central = sorted(members, key=lambda rid: sum(d for other, d in neighbors[rid] if other in member_set))
        representatives = central[:max(1, math.ceil(len(members) / 3))]
        matches = defaultdict(list)
        for rid in central:
            for term in terms[rid]:
                matches[term].append(rid)
        central_docs = {descriptions[rid] for rid in representatives}
        group_docs = {descriptions[rid] for rid in members}
        outside = len(unique) - len(group_docs)
        candidates = []
        for term, ids in matches.items():
            docs = {descriptions[rid] for rid in ids}
            frequency = len(docs) / len(group_docs)
            contrast = frequency * (outside + 1) / (totals[term] - len(docs) + 1) if outside else 1
            shared = len(docs) >= 2 and (not outside or contrast >= 1.5)
            central_hits = len(docs & central_docs)
            if not shared and not central_hits:
                continue
            score = (frequency + central_hits / len(central_docs)) * math.log1p(contrast)
            # Prefer concise phrases and early mentions when coverage is similar.
            length_bonus = (1, 1.4, 1.15)[term.count(" ")]
            named = any(terms[rid][term][1] for rid in ids)
            score *= length_bonus * (1.7 if named else 1) / (1 + .015 * min(terms[rid][term][0] for rid in ids))
            candidates.append((shared, score, term, docs))
        keywords, used_words, covered = [], set(), set()
        while candidates and len(keywords) < 3:
            shared, _, term, docs = max(candidates, key=lambda c: (
                c[0], c[1] * (1 + len(c[3] - covered) / len(c[3])), c[2]))
            ids = matches[term]
            examples = {}
            for rid in ids:
                examples.setdefault(descriptions[rid], rid)
            keywords.append({"term": term, "hits": len(ids), "examples": list(examples.values())[:3],
                             "kind": "Shared keyword" if shared else "Representative detail"})
            used_words.update(term.split())
            covered.update(docs)
            candidates = [c for c in candidates if used_words.isdisjoint(c[2].split())]
        names[group] = {"label": " / ".join(k["term"] for k in keywords) or "No descriptive text",
                        "keywords": keywords}
    return names
