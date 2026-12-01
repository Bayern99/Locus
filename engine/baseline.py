"""Keep the original workflow available at the publication used in a study."""
from functools import lru_cache
import hashlib
from io import BytesIO
from pathlib import Path
import zipfile

from .catalog import Archive, allowed_notes, archive_dirs, digest, hash_file, read_json, safe_id
from .releases import edit_lock, folder, released, write_json


def freeze(topic, version=None):
    path = folder(topic)
    with edit_lock(path):
        release = path / "releases" / safe_id(version) if version else released(path)
        if not release:
            raise ValueError("先发布专题")
        manifest = read_json(release / "manifest.json")
        target = path / "baselines" / (release.name + ".json")
        if target.exists():
            return read_json(target)
        target.parent.mkdir(exist_ok=True)
        dirs = archive_dirs()
        books = {}
        for source in read_json(release / "topic.json")["sources"]:
            slug = source.get("archive")
            if not slug:
                continue
            a = Archive(dirs[slug])
            original = a.original()
            expected = manifest["inputs"]["sourceVerification"][source["id"]]["sha256"]
            if expected and (not original or hash_file(original) != expected):
                raise ValueError("基线原件版本不符：" + slug)
            files = allowed_notes(a)
            buf = BytesIO()
            with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for name, p in sorted(files.items()):
                    h = zipfile.ZipInfo(name)
                    h.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(h, p.read_bytes())
            data = buf.getvalue()
            sha = hashlib.sha256(data).hexdigest()
            pack = target.parent / (sha + ".zip")
            if not pack.exists():
                from tempfile import NamedTemporaryFile
                with NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
                    tmp.write(data)
                    temp = Path(tmp.name)
                temp.replace(pack)
            if hash_file(pack) != sha:
                raise ValueError("基线包校验失败")
            books[slug] = {"source":source["id"],"title":source["title"],"edition":source["edition"],
                           "format":a.meta.get("format"),"originalSHA256":expected,"notesSHA256":sha,"entries":len(files)}
        receipt = {"topic":topic,"release":release.name,"books":books}
        write_json(target,receipt)
        return receipt


@lru_cache(maxsize=12)
def unpack(path, size, mtime, expected):
    if hash_file(path) != expected:
        raise ValueError("基线笔记包指纹不符，需恢复冻结版")
    with zipfile.ZipFile(path) as z:
        return {k:z.read(k).decode("utf-8") for k in z.namelist()}


def books(topic, version):
    manifest = folder(topic) / "baselines" / (safe_id(version) + ".json")
    if not manifest.is_file():
        raise ValueError("此版本尚未冻结基线")
    rows = read_json(manifest)["books"]
    for slug, info in rows.items():
        sha = info["notesSHA256"]
        path = manifest.parent / (sha + ".zip")
        stat = path.stat()
        yield slug, info, unpack(path,stat.st_size,stat.st_mtime_ns,sha)
