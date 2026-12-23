"""Prüft die Sprachdateien gegen den Code (ohne laufende Anwendung, nur Standardbibliothek):
jeder deutsche Text aus t("…"), tr("…") und den HTML-Seiten braucht eine Übersetzung mit
denselben Platzhaltern, und keine Übersetzung darf ungenutzt sein.

    python3 tests/i18n_check.py [Fragment.json …]   # Fragmente zusätzlich zu lang/en.json
"""
import json
import re
import sys
from html import escape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC, APP = ROOT / "frontend/public", ROOT / "backend/app"
LITERAL = r'"((?:[^"\\\n]|\\.)*)"'
WORD = re.compile(r"[^\W\d_]{2}|[^\W\d_]\. [^\W\d_]\.")
ATTRIBUTES = ("placeholder", "title", "aria-label", "alt")
VOID = {"input", "br", "img", "meta", "link", "hr", "col"}
SKIP = {"script", "style"}


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class Page(HTMLParser):
    """Baut den Baum so nach, wie ihn translateTree() in i18n.js sieht."""

    def __init__(self, source: str):
        super().__init__()
        self.root = {"tag": "", "attrs": [], "children": []}
        self.stack = [self.root]
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        node = {"tag": tag, "attrs": attrs, "children": []}
        self.stack[-1]["children"].append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1]["children"].append({"tag": tag, "attrs": attrs, "children": []})

    def handle_endtag(self, tag):
        while len(self.stack) > 1 and self.stack.pop()["tag"] != tag:
            pass

    def handle_data(self, data):
        self.stack[-1]["children"].append(data)


def inner_html(node) -> str:
    out = []
    for child in node["children"]:
        if isinstance(child, str):
            out.append(escape(child, quote=False).replace("\xa0", "&nbsp;"))
            continue
        attrs = "".join(f' {k}="{escape(v or "", quote=False).replace(chr(34), "&quot;")}"' for k, v in child["attrs"])
        out.append(f"<{child['tag']}{attrs}>")
        if child["tag"] not in VOID:
            out.append(f"{inner_html(child)}</{child['tag']}>")
    return "".join(out)


def page_keys(node, known) -> set[str]:
    attrs = dict(node["attrs"])
    if node["tag"] in SKIP or node["tag"] == "footer" or "data-no-i18n" in attrs:
        return set()
    keys = {collapse(attrs[a]) for a in ATTRIBUTES if WORD.search(attrs.get(a) or "")}
    if node["tag"] == "svg":
        return keys
    if any(isinstance(c, dict) for c in node["children"]):
        whole = collapse(inner_html(node))
        if whole in known:
            return keys | {whole}
    for child in node["children"]:
        if isinstance(child, dict):
            keys |= page_keys(child, known)
        elif WORD.search(child):
            keys.add(collapse(child))
    return keys


def find_body(node):
    for child in node["children"]:
        if isinstance(child, dict):
            found = child if child["tag"] == "body" else find_body(child)
            if found:
                return found
    return None


def frontend_keys(known) -> dict[str, str]:
    keys = {}
    for path in sorted(PUBLIC.rglob("*.js")):
        if path.name == "i18n.js":
            continue
        for match in re.finditer(r"(?<![\w.$])t\(\s*(?:" + LITERAL + r"|(?=[^\s)]))", path.read_text("utf-8")):
            if match[1] is None:
                raise SystemExit(f"{path.relative_to(ROOT)}: t() ohne Text in doppelten Anführungszeichen")
            keys[json.loads(f'"{match[1]}"')] = path.name
    for path in sorted(PUBLIC.rglob("*.html")):
        for key in page_keys(find_body(Page(path.read_text("utf-8")).root), known):
            keys.setdefault(key, path.name)
    return keys


GERMAN = re.compile(r"[äöüßÄÖÜ]|\b(der|die|das|und|oder|nicht|für|mit|ist|wird|werden|bitte|keine?|alle|Uhr|Raum|Zimmer"
                    r"|Buchung\w*|Bereich\w*|Schreibtisch\w*|Feiertag\w*|Fehler\w*|Datei)\b")


def untranslated(names: set[str]) -> list[str]:
    """Deutsche Texte im JavaScript, die nicht durch t() gehen (Kommentare zählen nicht)."""
    found = []
    for path in sorted(PUBLIC.rglob("*.js")):
        text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m[0].count("\n"), path.read_text("utf-8"), flags=re.S)
        for number, line in enumerate(text.split("\n"), 1):
            line = re.sub(r"(^|\s)//.*", "", line)
            line = re.sub(r"(?<![\w.$])t\(\s*" + LITERAL, "", line)
            for part in re.findall(r'"(?:[^"\\]|\\.)*"|`[^`]*`?|>[^<${]+<', line):
                if GERMAN.search(part) and part.strip('"') not in names:
                    found.append(f"Oberfläche: ohne t(): {path.name}:{number}: {part[:100]}")
    return found


def backend_keys() -> dict[str, str]:
    keys = {}
    for path in sorted(APP.rglob("*.py")):
        if path.name == "i18n.py":
            continue
        text = path.read_text("utf-8")
        for match in re.finditer(r"\btr\(\s*" + LITERAL, text):
            keys[json.loads(f'"{match[1]}"')] = path.name
        for line in text.splitlines():
            if line.rstrip().endswith("# tr"):
                # erster Text nach einem etwaigen "schlüssel":
                literal = re.search(LITERAL, re.sub(r'^\s*"[^"]*":', "", line))[1]
                keys.setdefault(json.loads(f'"{literal}"'), path.name + " (# tr)")
    return keys


def compare(name: str, keys: dict[str, str], known: dict[str, str], optional: set[str]) -> int:
    problems = [f"{name}: ohne Übersetzung ({where}): {key}" for key, where in keys.items() if key not in known]
    problems += [f"{name}: ungenutzt: {key}" for key in known if key not in keys and key not in optional]
    for key, value in known.items():
        if set(re.findall(r"\{\w+\}", key)) != set(re.findall(r"\{\w+\}", value)):
            problems.append(f"{name}: Platzhalter verschieden: {key}")
    print("\n".join(problems) or f"{name}: {len(known)} Übersetzungen vollständig")
    return len(problems)


def main() -> int:
    extra = {}
    for path in sys.argv[1:]:
        extra |= json.loads(Path(path).read_text("utf-8"))
    front = json.loads((PUBLIC / "lang/en.json").read_text("utf-8")) | extra
    back = json.loads((APP / "lang/en.json").read_text("utf-8")) | extra
    # Vorgegebene Namen aus der Datenbank (tName in i18n.js) stehen in seed.py
    seed = (APP / "seed.py").read_text("utf-8")
    names = {key for key in front if key.startswith("name:") and f'"{key[5:]}"' in seed}
    problems = compare("Oberfläche", frontend_keys(front), front, names)
    rest = untranslated({key[5:] for key in names})
    print("\n".join(rest), end="\n" if rest else "")
    problems += len(rest) + compare("Server", backend_keys(), back, set())
    return int(problems > 0)


if __name__ == "__main__":
    sys.exit(main())
