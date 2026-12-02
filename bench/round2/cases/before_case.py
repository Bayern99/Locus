"""Replay the held-out prompt in the archived implementation. No original files are modified."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
task = json.loads((HERE / 'held.json').read_text())
archive = HERE.parent / 'before.zip'
timing = []
snapshots = {}


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


with tempfile.TemporaryDirectory() as td:
    work = Path(td)
    with zipfile.ZipFile(archive) as z:
        z.extractall(work)
    for name, expected in json.loads((HERE.parent/'before.json').read_text())['files'].items():
        if name.startswith('deep-reading/'):
            path = ROOT / name
        else:
            path = work / name
        assert sha(path) == expected, name
    sys.path.insert(0, str(work))
    from engine.catalog import pages_for
    dst = work/'notes'
    slug = task['id']
    env = dict(os.environ, PALACE_READINGS=str(ROOT/'deep-reading'), PALACE_TOPICS=str(dst))
    draft = dst/slug/'topic.json'

    def run(*args):
        start = time.perf_counter()
        c = subprocess.run([sys.executable, 'palace.py', *args], cwd=work,
                           env=env, text=True, capture_output=True)
        end = time.perf_counter()
        timing.append({'args':list(args), 'elapsed_ms':round((end-start)*1000,2),
                       'exit':c.returncode, 'stdout':c.stdout.replace(td,'$TEMP'),
                       'stderr':c.stderr.replace(td,'$TEMP')})

    def with_selected_pages(books):
        # Added only as a second control, to give pre-change check the very same source text.
        native = draft.read_text()
        obj = json.loads(native)
        for name, pages in books.items():
            extracts = pages_for(ROOT/'deep-reading'/name/'source.md')
            for page in pages:
                obj['evidence'].append({'id':f'{name}-{page}', 'source':name,'pages':[page],
                    'locator':f'PDF {page}', 'observation':extracts[page], 'kind':'原页文字',
                    'check':'仅供输入等同对照，逐页核对见 audit.md','dependsOn':[]})
        draft.write_text(json.dumps(obj,ensure_ascii=False))
        run('check', slug)
        timing[-1]['injectedPages'] = books
        draft.write_text(native)

    def simulate_after_first_publication():
        # A stronger baseline: give the old tool a manually composed learning unit.
        source = next(iter(task["initial"]))
        added = next(iter(task["addition"]))
        run('init',slug,'--title',task['title'],'--question',task['question'],source)
        seed = json.loads(draft.read_text())
        seed["evidence"] = [
            {"id":"first","source":source,"pages":[208,209,210],"printed":"195–197",
             "locator":"图 5.7、图 5.8 及第 197 页第二段","kind":"作者解释",
             "observation":"李旻举出晚期陶寺及二里头腰铃位置相似、不同墓中腰铃和绿松石牌饰常相伴等现象，推测群体穿戴这些器饰参与有组织的礼仪。",
             "check":"核图 5.7、图 5.8、正文及引文。","dependsOn":[]}]
        seed["places"] = [
            {"id":"stage","landmark":"仪式现场","title":"人如何参与礼仪",
             "question":task['question'],"prediction":"腰间佩铃，能从一人推及一群人吗？",
             "explanation":["腰铃可能随身体动作发声。李旻以饰物和随身器具解释精英群体的礼仪陈设和表演。身体、装束和声音可以作用于同一个场面。"],
             "conditions":["葬仪的装束反映生前实践，同一场合有多位穿戴者。"],
             "alternative":"身份陈设也可能借用了这些器物。",
             "update":"若发现同期图像明确画出多人佩铃，可以增加对群体参与的信心。",
             "recall":"要把这种群体表演理解为合奏还需要什么？","evidence":["first"]}]
        seed["changes"]=[{"summary":"首次整理李旻的礼仪解释","affected":["stage"],"date":"2026-12-01"}]
        snapshots['handWrittenSeed'] = seed
        draft.write_text(json.dumps(seed,ensure_ascii=False))
        run('build',slug,'--reviewer','留出材料保管 agent','--reason','验证既有地标能否触发更新')
        assert timing[-1]['exit']==0, timing[-1]
        run('add',slug,added)
        run('match',slug,added)
        run('impact',slug)
        appended=json.loads(draft.read_text())
        source_text=pages_for(ROOT/'deep-reading'/added/'source.md')
        for n in task['addition'][added]:
            appended["evidence"].append({"id":f"added-{n}","source":added,"pages":[n],
                 "locator":f"PDF {n}", "kind":"原页文字","observation":source_text[n],
                 "check":"已阅读本文及脚注，见审读判据","dependsOn":[]})
        draft.write_text(json.dumps(appended,ensure_ascii=False))
        run('impact',slug)
        timing[-1]['injectedPages']=task['addition']

    if "--seeded" in sys.argv:
        simulate_after_first_publication()
        print(json.dumps({"oldArchiveSha256":sha(archive),"taskSha256":sha(HERE/"held.json"),
                          "records":timing,"inputs":snapshots,
                          "timing":"另一个临时目录。计时仅含 CLI。第一次发布的解释由持题 agent 手写，加入两页后原文由脚本送入；程序退出时未修改地标。"},
                         ensure_ascii=False,indent=2))
        sys.exit(0)

    books = {}
    for stage in ('initial','addition'):
        block = task[stage]
        books.update(block)
        if stage == 'initial':
            run('init',slug,'--title',task['title'],'--question',task['question'],*block)
        else:
            run('add',slug,*block)
        for name in block:
            run('match', slug, name)
            run('match', slug, name, '--term', '二里头', '--term', '腰铃', '--term', 'Erlitou')
        run('check',slug)
        snapshots[stage] = json.loads(draft.read_text())
        with_selected_pages(books.copy())
    result = {'oldArchiveSha256':sha(archive),'taskSha256':sha(HERE/'held.json'),
              'records':timing,'nativeDraft':snapshots,
              'timing':'从调用 Python 到程序退出。没有真实参与者计时。手工对照为研究脚本写入五页原文，无预填地标、解释或依赖。'}
    print(json.dumps(result,ensure_ascii=False,indent=2))
