import re, sys, collections
from dalila.ontology.secteurs_data import SECTEURS


def main():
    rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1], encoding="utf-8")]
    cnt = collections.Counter(); ex = collections.defaultdict(list); unk = []
    for n, t in rows:
        n = int(n)
        for sid, fr, ar, kw in SECTEURS:
            if re.search(kw, t, re.I): cnt[sid] += n; ex[sid].append(t); break
        else: unk.append((n, t))
    tot = sum(int(n) for n, _ in rows)
    for sid, fr, ar, _ in SECTEURS: print(f"{cnt[sid]:4d}  {sid:20s} {fr} | {ar} | ex: {' ; '.join(ex[sid][:3])}")
    print(f"\nclassified {sum(cnt.values())}/{tot}; unclassified {len(unk)} distinct:")
    for n, t in unk: print(n, t)


if __name__ == "__main__":
    main()
