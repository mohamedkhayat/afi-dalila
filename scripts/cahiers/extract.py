"""Read every page of the zone cahiers des charges with the vision model and keep the passages about activities.

Usage: AFI_LLM_API_KEY=… python -I scripts/cahiers/extract.py "Chatbot Dalila/Dalila use case 1/cahier_charges" data/afi/cahiers_extraits.jsonl
Resumes: pages already in the output are skipped. Check GET /running first (GPU rules); one page is one short call.
"""
import glob, json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from vlm import ask

src, out_path = sys.argv[1], sys.argv[2]
prompt = open(os.path.join(os.path.dirname(__file__), "prompt.txt")).read()
done = set()
if os.path.exists(out_path):
    for l in open(out_path):
        d = json.loads(l); done.add((d["pdf"], d["page"]))
with open(out_path, "a") as out, tempfile.TemporaryDirectory() as tmp:
    for pdf in sorted(glob.glob(src + "/*.pdf")):
        name = os.path.basename(pdf)
        n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
        for p in range(1, n + 1):
            if (name, p) in done: continue
            subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", "110", "-gray", "-jpeg", "-singlefile", pdf, tmp + "/pg"], check=True)
            rec = {"pdf": name, "page": p}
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
