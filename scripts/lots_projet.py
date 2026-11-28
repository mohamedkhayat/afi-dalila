import re, sys, collections, csv, io
sql = open(sys.argv[1], encoding="utf-8").read()
cols = None; rows = []
for m in re.finditer(r"INSERT INTO `lots` \((.*?)\) VALUES\n(.*?);\n", sql, re.S):
    cols = [c.strip(" `") for c in m.group(1).split(",")]
    for line in m.group(2).split("),\n("):
        line = line.strip().lstrip("(").rstrip(")")
        r = next(csv.reader(io.StringIO(line), quotechar="'", escapechar="\\", skipinitialspace=True))
        assert len(r) == len(cols), (len(r), line[:120])
        rows.append(dict(zip(cols, r)))
print(len(rows), "lots")
c = collections.Counter(r["LOT_PROJET"].strip() for r in rows)
print("empty:", c[""], "distinct:", len(c))
for k, v in c.most_common(int(sys.argv[2])):
    if k: print(v, k)
print("LOT_NATURE", collections.Counter(r["LOT_NATURE"] for r in rows).most_common())
if len(sys.argv) > 3:
    noise = re.compile(r"لجنة السماع|إسقاط حق|^NULL$|^توسعة$|^\W*$")
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        for k, v in sorted(c.items(), key=lambda kv: -kv[1]):
            if k and not noise.search(k): f.write(f"{v}\t{k}\n")
