#!/bin/sh
# Baut alle erzeugten Inhaltsdateien neu (words.json, Puzzles, Szenarien, Lektionen, Formen, Spiel-Pools).
# Die CI prüft danach mit `git diff --exit-code`, dass nichts Erzeugtes vergessen wurde.
set -e
cd "$(dirname "$0")/.."
CLUSTERS=$(python3 -c "import json, pathlib; print(' '.join(c['id'] for c in json.loads(pathlib.Path('clusters.json').read_text(encoding='utf-8'))['clusters']))")
[ -f func_words_de.yaml ] && python3 tools/build_glossary.py >/dev/null  # vor den Szenarien: Funktionswörter zählen nicht
for cl in $CLUSTERS; do
  [ -f "$cl/words.txt" ] && python3 tools/build_words.py "$cl" >/dev/null
  [ -f "$cl/puzzles.txt" ] && python3 tools/build_puzzles.py "$cl" >/dev/null
  [ -f "$cl/scenarios.yaml" ] && python3 tools/build_scenarios.py "$cl" >/dev/null
done
[ -f tools/build_lessons.py ] && python3 tools/build_lessons.py >/dev/null
[ -f tools/build_forms.py ] && python3 tools/build_forms.py >/dev/null
[ -f speech.yaml ] && python3 tools/build_speech.py >/dev/null
python3 tools/build_games.py >/dev/null
echo "Inhalte neu gebaut"
