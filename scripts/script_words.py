#!/usr/bin/env python3
"""A stand-in word timeline from a script that has not been recorded yet, so a plan can be drafted, timed and checked
before recording (asset lists, density, holds). Times are estimates: re-run plan_timing.py on the real words-cut.json
once the narration exists — the plan itself (anchored on words, not seconds) carries over unchanged.

Default pace is the author's (可lip), measured on two rough cuts: 5.35 units/s while speaking, where a Chinese character is
one unit, an English word about its syllable count (letters / 3, at least 1), a run of digits 0.9 per digit (up to 4),
and punctuation nothing. Pauses: 0.25 s after 。！？ or a line that ends without punctuation, 0.1 s after ，、；：.
Markdown headings, quotes, tables, 【…】 / 段 N markers, links and list marks (- / • / 1.) are dropped; line-initial
numbers such as 「9 月 8 号」 are kept. If the script has a header block closed by a line "---" (the author's scripts do: title,
notes on how to read it), everything before the first "---" is skipped.
--adlib stretches every duration: speakers usually say more than the script (the author: about +18 %), so 1.18 gives a more
realistic length for density checks; the default 1.0 keeps the script's own length.

usage: python3 script_words.py 口播稿.md [--from 开头几个字] [--to 结尾几个字] [--cps 5.35] [--adlib 1.18] > words.json
"""
import argparse
import json
import re
import sys
from pathlib import Path

END, MID = set("。！？!?"), set("，,、；;：:")
TOKEN = re.compile(r"[A-Za-z][A-Za-z'’\-]*|\d+(?:\.\d+)?|[一-鿿]|\S|\s+")


def units(tok):
    if re.fullmatch(r"[A-Za-z][A-Za-z'’\-]*", tok):
        return max(1.0, len(tok) / 3.0)
    if re.fullmatch(r"\d+(?:\.\d+)?", tok):
        return min(len(tok.replace(".", "")), 4) * 0.9
    if re.fullmatch(r"[一-鿿]", tok):
        return 1.0
    return 0.0


MARKER = re.compile(r"^【?\s*段\s*[\dN一二三四五六七八九十]+[^】]*】?$")


def clean_lines(path):
    lines = Path(path).read_text().splitlines()
    if any(ln.strip() == "---" for ln in lines):                 # header block (title, how-to-read notes) ends at ---
        lines = lines[[ln.strip() for ln in lines].index("---") + 1:]
    out = []
    for ln in lines:
        ln = ln.strip()
        if not ln or ln.startswith(("#", ">", "---", "|", "```")) or MARKER.match(ln):
            continue
        ln = re.sub(r"【[^】]*】|\[[^\]]*\]\([^)]*\)|[*_`]", "", ln)
        ln = re.sub(r"^(?:[-•*]\s+|\d+[.、)]\s+)", "", ln).strip()
        if ln:
            out.append(ln if ln[-1] in END | MID else ln + "。")      # a line break is a sentence end
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("--from", dest="start", help="start at the first occurrence of this text")
    ap.add_argument("--to", dest="stop", help="stop after the first occurrence of this text (after --from)")
    ap.add_argument("--cps", type=float, default=5.35, help="units per second while speaking")
    ap.add_argument("--adlib", type=float, default=1.0, help="stretch all durations (he says ~18%% more than the script)")
    a = ap.parse_args()
    text = "".join(clean_lines(a.script))
    if a.start:
        k = text.find(a.start)
        if k < 0:
            sys.exit(f"找不到 --from「{a.start}」")
        text = text[k:]
    if a.stop:
        k = text.find(a.stop)
        if k < 0:
            sys.exit(f"找不到 --to「{a.stop}」")
        text = text[: k + len(a.stop)]
        if text[-1] not in END:
            text += "。"
    words, t, buf, u = [], 0.0, "", 0.0

    def flush(pause):
        nonlocal t, buf, u
        if buf.strip() and u > 0:
            d = u / a.cps * a.adlib
            words.append({"word": buf.strip(), "start": round(t, 3), "end": round(t + d, 3)})
            t += d
        elif buf.strip() and words:                       # punctuation only: glue to the previous chunk
            words[-1]["word"] += buf.strip()
        t += pause * a.adlib
        buf, u = "", 0.0

    for tok in TOKEN.findall(text):
        buf += tok
        u += units(tok)
        if tok in END:
            flush(0.25)
        elif tok in MID:
            flush(0.1)
        elif u >= 8:
            flush(0.0)
    flush(0.0)
    json.dump(words, sys.stdout, ensure_ascii=False, indent=0)
    print(f"{len(words)} chunks, {t:.1f} s (estimated at {a.cps} units/s × {a.adlib})", file=sys.stderr)


if __name__ == "__main__":
    main()
