#!/bin/bash
# Counts what the house rules forbid in an essay text: prohibited sources, soft words, version scars, unfilled marks,
# source lines away from their table, and tables without a caption, separator or source line. Prints, changes nothing.
#     bash audit_text_chinatrade_v2.sh FILE.md [FILE.md ...]
for f in "$@"; do
 echo "== $f: $(LC_ALL=C.UTF-8 wc -w < "$f") words"
 echo -n " prohibited sources: "; grep -inE "wikipedia|wikiwand|wikimili|grokipedia|everybodywiki|infogalactic|fandom\.com" "$f" | grep -vc "A7"
 echo " soft words (quotations left out):"; sed -E 's/"[^"]*"|“[^”]*”//g' "$f" | grep -noiE "\b(should|might|consider|try|where possible|generally|typically|usually|often|tend to|it is recommended|ideally|as appropriate|where relevant|if applicable|perhaps|arguably)\b"
 echo " version scars:"; grep -noiE "(previous|prior|earlier|last) (version|draft|iteration)|this revision|the (revised|corrected) (anchor|estimate|window|figure)|originally (argued|claimed|estimated|assumed)|we (have )?(now )?(corrected|revised|withdrawn)|in v[0-9]|version [0-9] of (this|the) essay|stand-in|patch (run|point)" "$f"
 echo -n " unfilled marks: "; grep -c "‹" "$f"
 echo -n " source lines away from a table: "; awk '/^Sources?: / && p !~ /^\|/ {print NR} {p = $0}' "$f" | wc -l
 echo " tables, captions / separators / source lines: $(grep -c '^Table: ' "$f") / $(grep -cE '^\|[ :]*-{3,}' "$f") / $(grep -cE '^Sources?: ' "$f")"
done
