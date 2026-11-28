"""Read every page of the zone cahiers des charges with the vision model and keep the passages about activities.

Usage: AFI_LLM_API_KEY=… python -I scripts/cahiers/extract.py "Chatbot Dalila/Dalila use case 1/cahier_charges" data/afi/cahiers_extraits.jsonl
Resumes: pages already in the output are skipped.
Add --continuations to read AGAIN only the pages that follow a page with rule passages (see consolidate.continuation_targets), with the prompt that asks for
a list continued from the page before; the new records are appended and, in consolidate, later records win. Slow pages are not redone twice: the pages already redone are remembered by the "cont" mark. Check GET /running first (GPU rules); one page is one short call.
"""
import glob, json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from vlm import ask

from consolidate import continuation_targets
src, out_path = sys.argv[1], sys.argv[2]
CONT = "--continuations" in sys.argv
prompt = open(os.path.join(os.path.dirname(__file__), "prompt.txt"), encoding="utf-8").read()
done, targets = set(), None
if os.path.exists(out_path):
    first = {}
    for l in open(out_path, encoding="utf-8"):
        d = json.loads(l)
        if CONT:
            if d.get("cont"): done.add((d["pdf"], d["page"]))
            else: first[(d["pdf"], d["page"])] = d
        else: done.add((d["pdf"], d["page"]))
    if CONT: targets = set(continuation_targets(first))
with open(out_path, "a", encoding="utf-8") as out, tempfile.TemporaryDirectory() as tmp:
    for pdf in sorted(glob.glob(src + "/*.pdf")):
        name = os.path.basename(pdf)
        n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
        for p in range(1, n + 1):
            if (name, p) in done or (CONT and (name, p) not in targets): continue
            subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", "110", "-gray", "-jpeg", "-singlefile", pdf, tmp + "/pg"], check=True)
            rec = {"pdf": name, "page": p, **({"cont": True} if CONT else {})}
            try:
                txt, dt = ask([tmp + "/pg.jpg"], prompt)
                m = re.search(r"\{.*\}", txt, re.S)
                try: rec["data"] = json.loads(m.group(0))
                except Exception: rec["raw"] = txt
                rec["s"] = round(dt, 1)
            except Exception as e:
                rec["error"] = repr(e)
            out.write(json.dumps(rec, ensure_ascii=False) + "\n"); out.flush()
        print("done", name, flush=True)
