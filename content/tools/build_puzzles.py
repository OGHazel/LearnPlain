# <Cluster>/puzzles.txt -> puzzles.json.  Zeile: scen | Satz es | Satz de | Fallen (kommagetrennt)
import json, sys

for cl in sys.argv[1:]:
    items = []
    for ln in open(f"{cl}/puzzles.txt", encoding="utf-8"):
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        p = [x.strip() for x in ln.split("|")]
        items.append(
            {
                "id": f"{cl}-P{len(items) + 1:02d}",
                "scen": int(p[0]),
                "es": p[1],
                "de": p[2],
                "traps": [t.strip() for t in p[3].split(",")] if len(p) > 3 and p[3] else [],
            }
        )
    json.dump(
        {"cl": cl, "items": items}, open(f"{cl}/puzzles.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1
    )
    print(cl, len(items), "Puzzles")
