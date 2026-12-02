"""Locate candidate sections when a new reading is added. Ranking is a reading aid only."""
from collections import Counter
import re
from .catalog import Archive, archive_dirs, digest, read_json, READ
from .releases import edit_lock, write_json

WORD = re.compile(r"[A-Za-z]{1,18}\d{2,6}|[A-Za-z][A-Za-z-]{4,}|[\u3400-\u9fff]{2,}")
STOP = {"these", "there", "their", "where", "would", "which", "should", "could", "chapter", "figure"}


def terms(text):
    result = set()
    for token in WORD.findall(text.casefold()):
        if token in STOP:
            continue
        if "\u3400" <= token[0] <= "\u9fff":
            result.update(token[i:i+2] for i in range(len(token)-1))
        else:
            result.add(token)
    return result


def suggest(topic, slug, explicit):
    a = Archive(archive_dirs()[slug])
    terms_by_place = {}
    if not topic["places"]:
        terms_by_place["topic"] = terms(topic["title"]+" "+topic["question"])
    for p in topic["places"]:
        material = [p["title"],p["question"],*p["explanation"]]
        material.extend(e["observation"] for e in topic["evidence"] if e["id"] in p["evidence"])
        terms_by_place[p["id"]] = terms(" ".join(material))
    notes = [(s, a.notes[s["section_id"]].read_text()) for s in a.sections
             if s["status"] in READ and s["section_id"] in a.notes]
    indexed = [(s, txt.casefold(), terms(txt)) for s, txt in notes]
    frequencies = Counter(word for s, txt, words in indexed for word in words)
    hints = []
    for p in terms_by_place:
        ranked = []
        for s, txt, words in indexed:
            matched = words & terms_by_place.get(p, set())
            rare = sorted(matched, key=lambda w:(frequencies[w],w))
            weight = sum(1 / frequencies[w] for w in rare[:25])
            anchors = [w for w in explicit if w.casefold() in txt]
            if weight or anchors:
                ranked.append((weight + 10*len(anchors), s, anchors+rare[:5]))
        for score, s, matched in sorted(ranked, key=lambda r:-r[0])[:3]:
            hints.append({"place":p, "section":s["section_id"], "span":s["source_span"], "status":s["status"],
                          "terms":matched, "note":str(a.notes[s["section_id"]].relative_to(a.root))})
    return hints


def log_intake(path, new):
    if not new:
        return
    statefile = path / "intake.json"
    state = read_json(statefile) if statefile.exists() else {}
    for row in new:
        state[row["archive"]] = {"state":"pending","source":row["id"],"note":"","places":[]}
    write_json(statefile,state)


def review(path, slug, note, places):
    with edit_lock(path):
        state = read_json(path / "intake.json")
        if slug not in state:
            raise ValueError("此来源没有待处理的加入记录")
        allowed = {p["id"] for p in read_json(path / "topic.json")["places"]}
        if set(places)-allowed or not note.strip():
            raise ValueError("请给出有效地标及核证或暂不纳入的理由")
        state[slug].update(state="reviewed", note=note, places=places)
        write_json(path / "intake.json",state)
    return state[slug]
