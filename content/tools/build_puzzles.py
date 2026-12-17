# <Cluster>/puzzles.txt -> puzzles.json.  Zeile: scen | Satz es | Satz de | Fallen (kommagetrennt)
import sys
from fileio import read_lines, write_json  # tools/ liegt beim Aufruf im Suchpfad

for cl in sys.argv[1:]:
    items = []
    for ln in read_lines(f"{cl}/puzzles.txt"):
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
    write_json(f"{cl}/puzzles.json", {"cl": cl, "items": items}, indent=1)
    print(cl, len(items), "Puzzles")
