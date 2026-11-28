"""A person checks zone rules against the scans: list a zone's passages, then mark the ones that match their page.

  python -I scripts/cahiers/review.py data/afi/zone_rules.json 931301            # list, with row numbers and the PDF page to open
  python -I scripts/cahiers/review.py data/afi/zone_rules.json 931301 --mark 4,7  # set verifie: true on rows 4 and 7
  python -I scripts/cahiers/review.py data/afi/zone_rules.json 931301 --unmark 4

Only a person runs --mark, after reading the passage on the scan. Never script it.
"""
import json
import sys


def main(argv):
    path, zone = argv[0], argv[1]
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)
    flags = dict(zip(argv[2::2], argv[3::2]))
    for flag, value in flags.items():
        for i in (int(x) for x in value.split(",")):
            rows[i]["verifie"] = flag == "--mark"
    if flags:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
    for i, r in enumerate(rows):
        if str(r["zone_id"]) == zone:
            print(f"[{i}] {'✓' if r['verifie'] else ' '} {r['pdf']} p.{r['page']} (imprimé {r['page_imprimee']}) · {r['sous_zone'] or '—'} · {r['article'] or '?'} · {r['statut']}\n      {r['texte']}")


if __name__ == "__main__":
    main(sys.argv[1:])
