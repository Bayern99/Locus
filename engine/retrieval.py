"""Use locally cited passages as a bilingual index into the physical pages."""

from collections import Counter, defaultdict
import math
import re
import unicodedata

from .catalog import READ, pages_for, ranges
from .intake import terms

PAGE_LIST = re.compile(
    r"PDF\s*(?:pp?\.?|第)?\s*(\d+(?:\s*[-–—]\s*\d+)?(?:\s*[,、]\s*\d+(?:\s*[-–—]\s*\d+)?)*)",
    re.I,
)
HAN = re.compile(r"[\u3400-\u9fff]{3,}")


def tokens(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    result = terms(text)
    for word in HAN.findall(text):
        result.update(word[i : i + 3] for i in range(len(word) - 2))
    return result


def cited_pages(text):
    result = set()
    for m in PAGE_LIST.finditer(text):
        for spec in re.split(r"[,、]", m[1]):
            pair = re.split(r"[-–—]", spec)
            lo, hi = int(pair[0]), int(pair[-1])
            if 0 < lo <= hi < lo + 60:
                result.update(range(lo, hi + 1))
    return result


def annotated_passages(a, usable):
    for seg in a.sections:
        key = seg["section_id"]
        if seg["status"] not in READ or key not in a.notes:
            continue
        here = {
            p for lo, hi in ranges(seg["source_span"]) for p in range(lo, hi + 1)
        } & usable
        if not here:
            continue
        note = a.notes[key].read_text().splitlines()
        found = False
        for i, s in enumerate(note):
            pages = cited_pages(s) & here
            if not pages:
                continue
            # In the original-passage part of the template a heading carries the folio for a quotation.
            if s.startswith(("**", "#")):
                following = next((z for z in note[i + 1 : i + 4] if z.strip()), "")
                if following.lstrip().startswith(">"):
                    s += " " + following
            found = True
            yield pages, s, key, i + 1
        if not found:
            yield here, " ".join(note), key, None


def aligned_words(witnesses, pages, title):
    """Estimate page-level bilingual associations. Scores are only retrieval signals."""
    words_by_page = {}
    counts = Counter()
    linked = defaultdict(set)
    for n, items in witnesses.items():
        for _, _, _, matches in items:
            for term in title & matches:
                linked[term].add(n)
    for n, text in pages.items():
        words_by_page[n] = Counter(
            w.rstrip("s") for w in re.findall(r"[a-z]{3,}", text.casefold())
        )
        counts.update(words_by_page[n].keys())
    aligned = {}
    for term, used in sorted(linked.items()):
        if len(used) < 2 or len(used) > len(pages) * 0.6:
            continue
        overlap = Counter(word for n in used for word in words_by_page[n])
        best = []
        for word, joint in overlap.items():
            if joint < 2 or len(word) < 4 or counts[word] > len(pages) * 0.35:
                continue
            # Dice coefficient discounts ubiquitous words and chance one-page overlaps.
            similarity = 2 * joint / (len(used) + counts[word])
            if similarity >= 0.42:
                best.append((similarity, word))
        if best:
            similarity, word = max(best)
            aligned[word] = max(similarity, aligned.get(word, 0))
    return aligned, words_by_page


def rank_pages(topic, archive):
    title = tokens(topic["title"])
    # Procedural language ("what counts as evidence?") is widespread in reading
    # notes and can easily swamp the object the learner is asking about.
    procedural = r"关键证据|关键|证据|我们|作者|哪些|可以|怎样|如何|判断|理解|检验|成立|推断|材料"
    query = title | tokens(re.sub(procedural, " ", topic["question"]))
    # Shared particles inflate matches such as '址的' or '物与'. A rare noun written
    # with one Han character can still carry the subject across translated terms.
    particles = set("的了和与是为从到把在上中下哪么吗能否各怎这那")
    query = {w for w in query if not any(c in particles for c in w)}
    objects = {
        ch
        for ch in topic["title"]
        if "\u3400" <= ch <= "\u9fff" and ch not in particles
    }
    query |= objects
    structured = {x for x in query if re.fullmatch(r"[a-z]+\d+", x)}
    pages = pages_for(archive.root / "source.md")
    allowed = {
        n
        for s in archive.sections
        if s["section_id"] in archive.notes and s["status"] in READ
        for lo, hi in ranges(s["source_span"])
        for n in range(lo, hi + 1)
        if n in pages and n not in archive.unreadable and pages[n].strip()
    }
    passage_hits = []
    df = Counter()
    for window, text, section, line in annotated_passages(archive, allowed):
        matched = (tokens(text) & query) | (objects & set(text))
        df.update(matched)
        passage_hits.append((window, matched, section, line))
    weight = {
        w: (2.5 if w in title else 1) * math.log(1 + len(passage_hits) / (1 + df[w]))
        for w in query
    }
    for ch in objects:
        weight[ch] *= 1.6
    witnesses = defaultdict(list)
    for window, matched, section, line in passage_hits:
        if not matched:
            continue
        # Downweight broad chapter spans. Multiple citations to one claim are not independent observations.
        score = sum(weight[k] for k in sorted(matched)) / math.sqrt(len(window))
        for n in window:
            witnesses[n].append((score, section, line, matched))
    aligned, words_by_page = aligned_words(
        witnesses, {p: pages[p] for p in allowed}, title | objects
    )
    if structured:
        aligned = {}  # Exact object codes are stronger than inferred translations.
    results = []
    for n in sorted(allowed):
        items = sorted(witnesses[n], key=lambda row: -row[0])
        body = pages[n].casefold()
        direct = {
            key
            for key in structured
            if re.search(
                r"(?<![a-z0-9])" + re.sub(r"(\D)(\d)", r"\1\\s*\2", key) + r"(?!\d)",
                body,
            )
        }
        direct.update(w for w in query if len(w) >= 4 and w in body)
        if not items and not direct:
            continue
        lead, section, line, words = items[0] if items else (0, None, None, set())
        # Score the best located paragraph and a saturating contribution from nearby corroborating passages.
        direct_score = sum(
            weight[w] * (9 if w in structured else 3) for w in sorted(direct)
        )
        score = lead + sum(value / 4 for value, *_ in items[1:3]) + direct_score
        # A caption and the discussion it belongs to often land on different pages.
        around = [
            item
            for j in range(n - 2, n + 3)
            for item in witnesses[j]
            if item[1] == section
        ]
        related = set().union(*(item[-1] for item in around))
        score += sum(weight[k] for k in sorted(related))
        score += sum(
            max([0] + [v[0] for v in witnesses[j] if v[1] == section]) * 0.3
            for j in [n - 1, n + 1]
        )
        cross = {w: v for w, v in aligned.items() if w in words_by_page[n]}
        score += sum(
            32 * sim * (1 + math.log1p(words_by_page[n][w])) for w, sim in cross.items()
        )
        trail = {
            "sourceTerms": sorted(cross),
            "section": section,
            "noteLine": line,
            "matches": sorted(words | direct, key=lambda k: (-weight[k], k))[:7],
        }
        results.append((score, n, trail))
    return sorted(results, key=lambda row: (-row[0], row[1]))
