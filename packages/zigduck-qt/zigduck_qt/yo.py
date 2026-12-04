import json
import re


def clean_cli_output(text):
    if not text:
        return "(no reply)"
    s = str(text)
    try:
        j = json.loads(s)
        if isinstance(j, dict) and isinstance(j.get("output"), str):
            s = j["output"]
    except Exception:
        m = re.search(r'"output"\s*:\s*"([\s\S]*?)"(?=\s*[,}])', s)
        if m:
            s = m[1]

    s = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", s)
    s = (s.replace("\\n", "\n").replace("\\t", "\t")
           .replace("\\r", "").replace('\\"', '"'))

    noise = [
        re.compile(r"^\s*\[🦆📜\]"),
        re.compile(r"Loading fuzzy index from:", re.I),
        re.compile(r"^Compiling\s+", re.I),
        re.compile(r"^Finished\s+.*profile", re.I),
    ]
    s = "\n".join(l for l in s.split("\n") if not any(r.match(l) for r in noise))
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip() or "(no reply)"


def parse_yo_block(text):
    if not text:
        return {"cleaned": text or "", "command": None, "ms": None}

    command = None
    args = []
    ms = None
    out = []
    in_block = False

    for line in str(text).split("\n"):
        if re.match(r"^\s*\[🦆📜\]", line):
            continue
        if re.match(r"^\s*┌─\(yo-[^)]+\)", line):
            in_block = True
            continue
        if in_block:
            if re.match(r"^\s*[│└]", line):
                m = re.match(r"^\s*│\s*🦆\s*quack!\s*(.+?)\s*$", line)
                if m:
                    command = m[1]
                    continue
                m = re.match(r"^\s*└─⮞\s*(.+?)\s*$", line)
                if m:
                    args.append(m[1])
                    continue
                if re.match(r"^\s*└─\s*🦆\s*says\s*⮞", line):
                    continue
                m = re.search(r"do took\s+([\d.]+)\s*ms", line, re.I)
                if m:
                    ms = float(m[1])
                    continue
                continue
            in_block = False
        out.append(line)

    full = None
    if command is not None or args:
        parts = ([command] if command else []) + args
        full = " ".join(parts)

    return {
        "cleaned": re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip(),
        "command": full,
        "ms": ms,
    }
