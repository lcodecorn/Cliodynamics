import json
import sys
import pathlib
src, out = sys.argv[1], sys.argv[2]
for p in sorted(pathlib.Path(src).glob("*.ipynb")):
    nb = json.loads(p.read_text(encoding="utf-8"))
    lines = []
    for i, c in enumerate(nb["cells"]):
        lines.append(f"\n##### CELL {i} [{c['cell_type']}]")
        lines.append("".join(c.get("source", "")))
        for o in c.get("outputs", []):
            if o.get("output_type") == "stream":
                lines.append("--- out:\n" + "".join(o.get("text", ""))[:6000])
            elif o.get("output_type") in ("execute_result", "display_data"):
                d = o.get("data", {})
                if "text/plain" in d:
                    lines.append("--- out:\n" + "".join(d["text/plain"])[:6000])
                elif "image/png" in d:
                    lines.append("--- out: [image]")
            elif o.get("output_type") == "error":
                lines.append("--- ERROR: " + o.get("ename","") + ": " + o.get("evalue",""))
    (pathlib.Path(out) / (p.stem + ".txt")).write_text("\n".join(lines), encoding="utf-8")
    print(p.name, len(nb["cells"]), "cells", sum(len(line) for line in lines), "chars")
