"""Build a page on which each objection of a logic check is accepted or rejected with a tap.

Use:  python build_ruling_page.py objections.json index.html

objections.json holds "work" (a short ID without spaces), "title", "intro", "about", "readers" (how many
checkers read the text) and "objections", strongest first. Each objection has: title, kind, strength (A, B or C),
rows, found_by (how many checkers raised it), quotes (pairs of text and place), why, suggestion, and optionally
counter (what speaks against it) and rebuild (true if the blind rebuild made the same point).
page.html is the page without its content and has to stand beside this script.
"""
import collections, html, json, pathlib, re, sys

def curly(t):
    """Straight quotation marks become printed ones."""
    t = re.sub(r'(^|[\s(])"', "\\1\u201c", t)
    return t.replace('"', "\u201d").replace("'", "\u2019")

def quote(q):
    """A table row is shown with dots between its cells, everything else between quotation marks."""
    if q.startswith("|"):
        return " \u00b7 ".join(c.strip() for c in q.strip("| ").split("|"))
    return "\u201c" + q + "\u201d"

def place(p):
    p = re.sub(r"^KJ(\d+)", r"Key Judgment \1", curly(p))
    return "Section " + p if p[:1].isdigit() else p

def build(source, target):
    d = json.loads(pathlib.Path(source).read_text(encoding="utf-8")); rows = d["objections"]
    order = [o["strength"] for o in rows]
    assert order == sorted(order), "the objections have to run from A to C"
    items = [dict(id=f"o{n:02d}", n=n, t=curly(o["title"]), k=o["kind"], s=o["strength"], r=o["rows"], b=o["found_by"],
                  e=int(bool(o.get("rebuild"))), q=[[quote(q), place(p)] for q, p in o["quotes"]],
                  w=curly(o["why"]), f=curly(o["suggestion"]), c=curly(o.get("counter", ""))) for n, o in enumerate(rows, 1)]
    count = collections.Counter(order)
    page = (pathlib.Path(__file__).parent / "page.html").read_text(encoding="utf-8")
    fill = {"TITLE": html.escape(d["title"]), "ABOUT": html.escape(d["about"]), "INTRO": html.escape(d["intro"]),
            "WORK": re.sub(r"[^\w.-]", "-", d["work"]), "NCHECK": str(d["readers"]), "N": str(len(items)),
            "A": str(count["A"]), "B": str(count["B"]), "C": str(count["C"]),
            "DATA": json.dumps(items, ensure_ascii=False).replace("<", "\\u003c")}
    page = re.sub(r"__([A-Z]+)__", lambda m: fill[m.group(1)], page)
    pathlib.Path(target).write_text(page, encoding="utf-8")
    print(len(items), "objections:", dict(count), "|", len(page.encode()) // 1024, "KB ->", target)

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
