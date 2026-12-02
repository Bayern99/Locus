"""Run the measurable GUI task in Ego Lite; save all samples, including incomplete runs."""
import argparse
import json
from pathlib import Path
import subprocess

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--base",default="http://127.0.0.1:8427/")
    parser.add_argument("--space",type=int)
    parser.add_argument("--frame-diagnostic",action="store_true",help="真实指针与简单画面对照")
    parser.add_argument("--focus-feedback",action="store_true",help="在独立诊断页试验把焦点移到新展开的标题")
    args=parser.parse_args()
    settings={"output":str(args.output.resolve()),"space":args.space,"base":args.base.rstrip("/")+"/","focusFeedback":args.focus_feedback}
    script=Path(__file__).with_name("measure-view.js").read_text()+"\nconst cfg="+json.dumps(settings)+";\n"+Path(__file__).with_name("frame_probe.js" if args.frame_diagnostic else "browser_probe.js").read_text()
    subprocess.run(["ego-browser","nodejs"],input=script,text=True,check=True)
