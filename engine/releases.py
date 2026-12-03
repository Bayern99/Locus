"""Publish reviewed topic editions and work out what needs rereading after a change."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import quote, urlsplit, urlunsplit

from . import catalog, config
from .catalog import (HOME, canonical, digest, hash_file, load_archives, make_link, note_link,
                      pages_for, read_json, safe_id, upstream_file)


def topic_root():
    return Path(config.env("LOCUS_TOPICS", "PALACE_TOPICS", catalog.HOME / "topics")).resolve()


def folder(topic_id):
    return topic_root() / safe_id(topic_id)


def textfield(row, key):
    if not isinstance(row.get(key), str) or not row[key].strip():
        raise ValueError(f"{row.get('id', '专题')} 缺少 {key}")
    return row[key]


def strings(row, key):
    items = row.get(key)
    if not isinstance(items, list) or not items or not all(isinstance(i, str) and i.strip() for i in items):
        raise ValueError(f"{row.get('id', '专题')} 的 {key} 应为非空列表")
    return items


def indexed(items, label):
    if not isinstance(items, list) or not items:
        raise ValueError(f"请补齐 {label}")
    out = {}
    for item in items:
        key = safe_id(item["id"])
        if key in out:
            raise ValueError(f"{label} 标识重复 {key}")
        out[key] = item
    return out


def write_json(path, obj):
    data = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    write_atomic(path, data)


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
        temp = f.name
    os.replace(temp, path)


@contextmanager
def edit_lock(path):
    with (path / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def released(path):
    current = path / "releases" / "current"
    if not current.exists():
        return None
    return path / "releases" / safe_id(current.read_text().strip())


def verify_url(url):
    if url and (not isinstance(url, str) or urlsplit(url).scheme not in ("http", "https") or not urlsplit(url).netloc):
        raise ValueError(f"来源地址无效 {url!r}")


def assemble(path, topic=None):
    if topic is None:
        topic = read_json(path / "topic.json")
    if safe_id(topic["id"]) != path.name:
        raise ValueError("专题 id 与目录名不一致")
    for name in ("title", "question"):
        textfield(topic, name)
    if not str(topic.get("revision", "")).strip():
        raise ValueError("缺少 revision")
    src = indexed(topic["sources"], "来源")
    ev = {} if topic.get("synthesis") and not topic["evidence"] else indexed(topic["evidence"], "依据")
    places = indexed(topic["places"], "地标")
    if not isinstance(topic.get("changes"), list) or not topic["changes"]:
        raise ValueError("请写一条认识修订记录 changes")
    for c in topic["changes"]:
        textfield(c, "date")
        textfield(c, "summary")
        if not isinstance(c.get("affected"), list):
            raise ValueError("修订记录缺少 affected 地标列表")
    archives = load_archives(topic)
    src_hash, evidence_hash, observations, source_stamps = {}, {}, {}, {}
    originals = {}
    audit_files = {}
    for s in topic.get("auditFiles", []):
        file = (path / s).resolve()
        if not file.is_relative_to(path.resolve()) or not file.is_file():
            raise ValueError(f"核证记录不存在 {s}")
        audit_files[s] = hash_file(file)
    output = deepcopy(topic)
    pub_evidence = {e["id"]: e for e in output["evidence"]}
    for k, s in src.items():
        for name in ("title", "creator", "edition"):
            textfield(s, name)
        verify_url(s.get("url"))
        a = archives.get(s.get("archive"))
        original = a.original() if a else upstream_file(path, s)
        originals[k] = original
        if a:
            identity = a.meta.get("source_id", "")
            actual = hash_file(original) if original else None
            if identity.startswith("sha256:") and actual != identity[7:]:
                raise ValueError(f"{k} 原件不可用或 SHA-256 与精读版本不符，需对照新旧版本")
            if not original and not a.meta.get("path_or_url", "").startswith(("http://","https://")):
                raise ValueError(f"{k} 需恢复原件或提供可复核的来源")
            converted = hash_file(a.root / "source.md") if a.meta.get("format", "").lower() != "pdf" else None
            src_hash[k] = digest([s, a.meta, actual, converted])
            source_stamps[k] = {"archive": a.root.name, "identity": identity, "sha256": actual,
                                "readStatus": a.descriptor()["coverage"]}
        else:
            if not original and not s.get("url") and not s.get("reading"):
                raise ValueError(f"{k} 缺少可追查的来源或到手范围")
            actual = hash_file(original) if original else None
            if original and s.get("sha256") and actual != s["sha256"].removeprefix("sha256:"):
                raise ValueError(f"{k} 外部原件 SHA-256 改变")
            leaves = {}
            for page, rel in s.get("pageFiles", {}).items():
                leaf = (path / rel).resolve()
                if not str(page).isdecimal() or int(page)<1 or not leaf.is_relative_to(path.resolve()) or leaf.suffix.lower() != ".pdf" or not leaf.is_file():
                    raise ValueError(f"{k} 外部原版单页无效 {page}")
                leaves[str(page)] = hash_file(leaf)
            src_hash[k] = digest([s, actual, leaves])
            source_stamps[k] = {"sha256": actual, "leaves": leaves, "url": s.get("url"), "reading": s.get("reading")}
    for k, e in ev.items():
        for field in ("source", "locator", "observation", "kind", "check"):
            textfield(e, field)
        if e["source"] not in src:
            raise ValueError(f"{k} 的来源不存在")
        deps = e.get("dependsOn", [])
        if not isinstance(deps, list) or set(deps) - ev.keys() or k in deps:
            raise ValueError(f"{k} 来源依赖无效")
        pages = e.get("pages", [])
        if not isinstance(pages, list) or any(type(p) != int or p <= 0 for p in pages) or len(set(pages)) != len(pages):
            raise ValueError(f"{k} PDF 物理页必须是互不重复的正整数")
        if set(e.get("studyExcludePages", [])) - set(pages):
            raise ValueError(f"{k} 限制页不在依据所列页内")
        s = src[e["source"]]
        a = archives.get(s.get("archive"))
        links, locators = [], []
        original = originals[s["id"]]
        if a:
            if a.meta.get("format", "").lower() == "pdf" and not pages:
                raise ValueError(f"{k} 需填写物理 PDF 页")
            matching = a.supporting_sections(pages, e.get("sections", []))
            ptexts = pages_for(a.root / "source.md") if pages else {}
            for p in pages:
                if p not in ptexts:
                    raise ValueError(f"{k} 找不到 PDF 原文页标 {p}")
                locators.append(["page", p, digest(ptexts[p])])
            for seg in matching:
                n = a.notes[seg["section_id"]]
                locators.append([seg["section_id"], seg["status"], seg["source_span"], hash_file(n)])
                links.append(make_link(note_link(a, n), "精读 · " + seg["section_id"], "note"))
        if original:
            base = "/" + quote(topic["id"]) + "/" + quote(s["id"])
            if original.suffix.lower() == ".pdf":
                leaf = [make_link("/page" + base + "/" + str(p), f"原版页图 · PDF {p}", "page",
                                  p not in e.get("studyExcludePages", [])) for p in pages]
                links = leaf + links
                links.append(make_link("/original" + base + (f"#page={pages[0]}" if pages else ""),
                                       "打开这版原书", "original"))
            elif a:
                links.append(make_link(note_link(a, a.root / "source.md"), "原文与结构定位", "note"))
        else:
            for p in pages:
                if str(p) in s.get("pageFiles", {}):
                    links.append(make_link(f"/page/{topic['id']}/{s['id']}/{p}", f"原版页图 · PDF {p}", "page",
                                           p not in e.get("studyExcludePages", [])))
        url = e.get("url") or s.get("url")
        verify_url(url)
        if url:
            links.append(make_link(url, "查看出版来源", "external"))
        if not links and not deps:
            raise ValueError(f"{k} 没有可审计的来源路径")
        pub_evidence[k]["links"] = links
        evidence_hash[k] = digest([e, src_hash[s["id"]], locators])
        observations[k] = {"source": s["id"], "anchors": locators, "parents": deps}
    # Include parent identities recursively. Revising an upstream figure invalidates every retelling.
    expanded = {}
    def upstream(k, stack):
        if k in stack:
            raise ValueError(f"来源依赖成环 {' → '.join(stack + [k])}")
        if k not in expanded:
            expanded[k] = digest([evidence_hash[k]] + [upstream(p, stack + [k]) for p in ev[k].get("dependsOn", [])])
        return expanded[k]
    for k in ev:
        upstream(k, [])
    place_hash = {}
    for k, p in places.items():
        for field in ("title", "landmark", "question", "prediction", "alternative", "update", "recall"):
            textfield(p, field)
        for field in ("explanation", "conditions"):
            strings(p, field)
        if p["evidence"] or p.get("reasoning", {}).get("status") != "insufficient":
            strings(p, "evidence")
        if set(p["evidence"]) - ev.keys():
            raise ValueError(f"{k} 引用了不存在的依据")
        parts = [p, [expanded[x] for x in p["evidence"]]]
        if p.get("reasoning"):
            parts.append([place_hash[x["id"]] for x in p["reasoning"]["requires"]])
        place_hash[k] = digest(parts)
    intake = read_json(path / "intake.json") if (path / "intake.json").exists() else {}
    stamp = {"topic": digest(topic), "sources": src_hash, "evidence": expanded, "places": place_hash, "intake":intake,
             "sourceVerification": source_stamps, "anchors": observations, "auditFiles": audit_files}
    return output, stamp


def changed(old, new):
    return {key: sorted(k for k in (set(old.get(key, {})) | set(new.get(key, {})))
                        if old.get(key, {}).get(k) != new.get(key, {}).get(k))
            for key in ("sources", "evidence", "places", "auditFiles")}


def impact(path, stamp):
    previous = released(path)
    prior = read_json(previous / "manifest.json")["inputs"] if previous else {}
    result = changed(prior, stamp)
    result["draftChanged"] = prior.get("topic") != stamp["topic"]
    return result


def publish(path, reason, reviewer):
    if not reason.strip() or not reviewer.strip():
        raise ValueError("请记录核证者及本次修改依据")
    with edit_lock(path):
        return publish_locked(path, reason, reviewer)


def publish_locked(path, reason, reviewer, candidate=None, intake=None, branch=False):
    topic, stamp = assemble(path, candidate)
    if topic.get("synthesis"):
        from .synthesis import validate_current
        validate_current(topic)
    if intake is not None:
        stamp["intake"] = intake
    pending = [slug for slug, row in stamp["intake"].items() if row["state"] != "reviewed"]
    if pending:
        raise ValueError(f"这些新增档案尚无核证或暂不采用的记录，请先 review：{pending}")
    previous = released(path)
    if topic.get("synthesis") and candidate is None:
        if not previous or stamp != read_json(previous / "manifest.json")["inputs"]:
            raise ValueError("统合专题有变动，请经 propose 和 accept 核对受影响的判断")
    if previous:
        prior = read_json(previous / "manifest.json")
        if prior["inputs"] == stamp:
            return prior, False
        old_topic = read_json(previous / "topic.json")
        if old_topic["revision"] == topic["revision"]:
            raise ValueError("材料已变。核证受影响的地标后，请增加 revision 并写明变化")
        prev_changes = old_topic["changes"]
        if topic["changes"][:len(prev_changes)] != prev_changes or len(topic["changes"]) == len(prev_changes):
            raise ValueError("请保留旧修订记录并追加本次判断")
        diff = changed(prior["inputs"], stamp)
        mapped = {pid for c in topic["changes"][len(prev_changes):] for pid in c["affected"]}
        if set(diff["places"]) - mapped:
            raise ValueError(f"修订记录尚未说明这些地标 {sorted(set(diff['places']) - mapped)}")
    else:
        diff = changed({}, stamp)
    ident = digest(stamp)[:20]
    for e in topic["evidence"]:
        for link in e["links"]:
            if link["kind"] in ("page", "original", "note") and link["url"].startswith("/"):
                u = urlsplit(link["url"])
                link["url"] = urlunsplit(("", "", u.path, f"topic={quote(topic['id'])}&release={ident}", u.fragment))
    manifest = {"release": ident, "previous": previous.name if previous else None,
                "at": datetime.now(timezone.utc).isoformat(), "reviewer": reviewer, "reason": reason,
                "affected": diff, "inputs": stamp}
    releases = path / "releases"
    releases.mkdir(exist_ok=True)
    dest = releases / ident
    if dest.exists():
        existing = read_json(dest / "manifest.json")
        if existing["inputs"] != stamp:
            raise ValueError("发布标识冲突")
        manifest = existing
    else:
        from shutil import copyfile
        with tempfile.TemporaryDirectory(dir=releases) as temp:
            stage = Path(temp) / "release"
            stage.mkdir()
            write_json(stage / "topic.json", topic)
            write_json(stage / "manifest.json", manifest)
            for s in topic["sources"]:
                for page, rel in s.get("pageFiles", {}).items():
                    target = stage / "leaves" / s["id"] / (str(page) + ".pdf")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    copyfile(path / rel, target)
                    if hash_file(target) != stamp["sourceVerification"][s["id"]]["leaves"][str(page)]:
                        raise ValueError("单页文件在构建过程中变化")
            archives = load_archives(topic)
            sources = {s["id"]: s for s in topic["sources"]}
            for book in archives.values():
                if book.meta.get("format", "").lower() != "pdf":
                    original_text = book.root / "source.md"
                    target = stage / "notes" / book.root.name / "source.md"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    copyfile(original_text, target)
            for trace in stamp["anchors"].values():
                book = archives.get(sources[trace["source"]].get("archive"))
                if not book:
                    continue
                for row in trace["anchors"]:
                    if len(row) != 4:
                        continue
                    note = book.notes[row[0]]
                    copied = stage / "notes" / book.root.name / note.relative_to(book.root)
                    if not copied.exists():
                        copied.parent.mkdir(parents=True, exist_ok=True)
                        copyfile(note, copied)
                    if hash_file(copied) != row[3]:
                        raise ValueError(f"节笔记在构建过程中变化 {note.name}")
            for rel in stamp["auditFiles"]:
                target = stage / "audit" / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                copyfile(path / rel, target)
                if hash_file(target) != stamp["auditFiles"][rel]:
                    raise ValueError("核证记录在构建过程中变化，请重试")
            if digest(read_json(stage / "topic.json")) != digest(topic):
                raise ValueError("发布回读失败")
            os.rename(stage, dest)
    if branch:
        return manifest, True
    if candidate is not None:
        write_json(path / "topic.json", candidate)
        if intake:
            write_json(path / "intake.json", intake)
    write_atomic(releases / "current", ident + "\n")
    return manifest, True
