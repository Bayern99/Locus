"""Isolated end-to-end check of one book, an intake, edition drift and a 32-book topic."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

APP = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False))


def check():
    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        library = root / "readings"
        topics = root / "topics"
        env = dict(os.environ, PALACE_READINGS=str(library), PALACE_TOPICS=str(topics))
        def cli(*args, must_pass=True):
            p = subprocess.run([sys.executable, str(APP/"palace.py"), *args], env=env, capture_output=True, text=True)
            if (p.returncode == 0) != must_pass:
                raise AssertionError((args,p.stdout,p.stderr))
            return p.stdout or p.stderr
        for i in range(32):
            book = library / f"book-{i:02}"
            (book/"sections").mkdir(parents=True)
            txt = f"第 1 节，第 2 段。观察对象 {i} 的时间和来源。"
            src = book / "source.md"
            src.write_text(txt)
            (book/"sections/s1-a.md").write_text(txt)
            stamp = hashlib.sha256(src.read_bytes()).hexdigest()
            write(book/"checkpoint.json", {"schema_version":2, "source":{"source_id":"sha256:"+stamp,
                "title":f"验证用材料 {i}", "edition":"test", "creators":["fixture"],"format":"md","path_or_url":str(src)},
                "reading_plan":{"section_order":[{"section_id":"s1","status":"targeted-read","source_span":"第一节"}]}, "progress":{}})
        t = "update-check"
        cli("init",t,"--title","验证用专题","--question","一个记录能支持何种判断？","book-00")
        d = topics / t
        current = d / "releases/current"
        def ev(i):
            return {"id":f"e{i}","source":f"book-{i:02}","pages":[],"sections":["s1"],"printed":"",
                    "locator":"第 1 节第 2 段","kind":"校验材料","observation":f"观察 {i}","check":"核对本地段落",
                    "dependsOn":["e0"] if i == 1 else []}
        def place(k,e):
            return {"id":k, "title":k, "landmark":k,"question":"根据什么？","prediction":"先作答",
                    "explanation":["由观察推至结论"],"conditions":["条件"],"alternative":"另一解","update":"增加观察",
                    "recall":"再作答","evidence":e}
        draft = read(d/"topic.json")
        draft.update(evidence=[ev(0)], places=[place("upstream",["e0"])],
                     changes=[{"date":"test","summary":"首次核对","affected":["upstream"]}])
        write(d/"topic.json",draft)
        cli("build",t,"--reviewer","自动流程校验","--reason","单书校验")
        v1 = current.read_text().strip()
        cli("add",t,"book-01")
        suggestions=json.loads(cli("match",t,"book-01","--term","观察"))
        assert suggestions[0]["section"]=="s1"
        cli("build",t,"--reviewer","校验","--reason","未处理加入的文件",must_pass=False)
        assert current.read_text().strip()==v1
        draft=read(d/"topic.json")
        draft["revision"]="2"
        draft["evidence"].append(ev(1))
        draft["places"].append(place("downstream",["e1"]))
        draft["changes"].append({"date":"test","summary":"加入转述材料","affected":["downstream"]})
        write(d/"topic.json",draft)
        cli("review",t,"book-01","--place","downstream","--note","此转述和第一份材料共用同一记录")
        cli("build",t,"--reviewer","自动流程校验","--reason","两书核对")
        v2 = current.read_text().strip()
        note0 = library / "book-00/sections/s1-a.md"
        old = note0.read_text()
        note0.write_text(old+"\n新核对结果改变报告条件。")
        affected=json.loads(cli("impact",t))
        assert set(affected["places"])=={"upstream","downstream"}
        assert read(d/"releases"/v1/"topic.json")["revision"]=="1"
        assert (d/"releases"/v2/"notes/book-00/sections/s1-a.md").read_text()==old
        assert (d/"releases"/v2/"notes/book-00/source.md").read_text()==old
        cli("build",t,"--reviewer","校验","--reason","待复核",must_pass=False)
        assert current.read_text().strip()==v2
        noteset = library / "book-01/checkpoint.json"
        saved=read(noteset)
        partial=read(noteset)
        partial["reading_plan"]["section_order"][0]["status"]="unread"
        write(noteset,partial)
        cli("check",t,must_pass=False)
        write(noteset,saved)
        source = library / "book-01/source.md"
        before=source.read_text()
        source.write_text("被其他版本替换")
        cli("check",t,must_pass=False)
        source.write_text(before)
        cli("add",t,*[f"book-{i:02}" for i in range(2,32)])
        draft=read(d/"topic.json")
        draft["revision"]="3"
        for i in range(2,32):
            draft["evidence"].append(ev(i))
        draft["places"].append(place("comparison",[f"e{i}" for i in range(2,32)]))
        draft["changes"].append({"date":"test","summary":"复核原记录，扩大比较范围",
                                "affected":["upstream","downstream","comparison"]})
        write(d/"topic.json",draft)
        for i in range(2,32):
            cli("review",t,f"book-{i:02}","--place","comparison","--note","检查新书同节")
        summary=json.loads(cli("build",t,"--reviewer","自动流程校验","--reason","32 份结构化测试档案"))
        assert json.loads(cli("check",t))["sources"]==32
        assert not json.loads(cli("build",t,"--reviewer","校验","--reason","重复发布"))["new"]
        assert len(json.loads(cli("history",t)))==3
        return {"fixture":"合成结构定位文本，均标 targeted-read。未作内容或人类效应评定。","bookCounts":[1,2,32],
                "incrementalAffected":affected["places"],"retainedSnapshots":3,
                "guards":["加入文件待处理","未读节","原件换版","已修订但版本未增加","重复发布","旧版节笔记独立恢复"],
                "result":"pass","seconds":round(time.perf_counter()-start,3)}


if __name__=="__main__":
    print(json.dumps(check(),ensure_ascii=False,indent=2))
