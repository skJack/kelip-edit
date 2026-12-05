#!/usr/bin/env python3
"""Turn an edit plan that points at spoken words into exact times and frames.

The plan (plan.json, see references/plan-format.md) says for each edit which words it hangs on ("at"), what appears,
on which layer, and why. This script finds those words in the word timings and places the picture the way the three
reference creators do, measured on this same Whisper timeline:
  - the word starts right after a pause (voice resumes after ≥ 0.12 s of silence): picture ~0.12 s before the voice
    (medians 117 / 123 / 128 ms) — so the cut lands inside the pause;
  - the word is inside running speech: picture at Whisper's onset of that word (medians +37 / −19 / −18 ms ≈ 0);
  - full-frame changes (layer base / host) whose word comes within 0.35 s after a pause are pulled into that pause
    (~0.12 s before the voice resumes): the creators put 31–53 % of full-frame cuts in pauses although pauses are only
    10–19 % of the time. Set "snap": false on an event to keep it on the word.
Then it snaps to frames, works out when overlays end, and flags edits that break the measured rules (text or graphics
gone in under 1 s, shots under 0.4 s, same-layer edits crowded) and rough-cut seams left uncovered while the presenter
is on screen.

usage:
  python3 plan_timing.py plan.json --words words.json [--voice voice.wav] [--script 口播稿.md] [--edl edl.json]
                         [--start S --end S] [--out plan.resolved.json] [--md plan.md] [--skip-missing]

words.json  [{"word": "...", "start": s, "end": s}, ...]  — faster-whisper words (the pipeline's words-cut.json);
            a list of segments with a "words" list is accepted too.
--voice     the narration audio (any format ffmpeg reads). Whisper stretches words over pauses; with the audio, word
            onsets are corrected where the voice really starts (10 ms energy gate). Strongly recommended.
--script    the script (口播稿). Rough-cut ASR has almost no punctuation; with the script, sentences are split where the
            script's sentences end (aligned character by character), otherwise by pauses and length.
--edl       the rough-cut edl.json: seams (camera jumps) and inserts (clips without narration).
--start/--end  plan only this span (seconds of the cut): words, events and per-minute rates are limited to it.

Phrases are matched like words.ts / words.py in the existing pipelines (spaces, punctuation and case ignored, ASR
typos written as heard), but onsets are per character: a multi-character ASR word is spread evenly over its duration,
so "分享" inside "今天给大家分享一下" gets its own onset instead of the whole word's.
"""
import argparse
import bisect
import difflib
import json
import re
import subprocess
import sys
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
PUNCT = re.compile(r"[\s，,。.、！!？?：:；;“”\"'‘’（）()…\-—《》<>【】\[\]]")
SENT_END = set("。？！?!")
LAYERS = ("base", "overlay", "host", "camera", "sound")
HOST_STATES = ("pip", "side", "hidden")
FRAME_CHANGE = ("CUT.", "TRN.", "LAY.")


def norm(s):
    return PUNCT.sub("", s or "").lower()


def load_words(path, start=None, end=None):
    data = json.loads(Path(path).read_text())
    if data and isinstance(data[0], dict) and isinstance(data[0].get("words"), list):   # segments → words
        data = [w for seg in data for w in seg["words"]]
    out = [{"word": w["word"], "start": float(w["start"]), "end": float(w["end"])} for w in data if w.get("word", "").strip()]
    return [w for w in out if (start is None or w["start"] >= start) and (end is None or w["start"] < end)]


def gate(audio, t0=None, t1=None):
    """Silent runs [(start, end)] of the narration. Voiced = louder than (99th percentile − 38 dB), the gate the
    reference numbers were measured with, but never below the room noise (5th percentile + 6 dB): on a home recording
    the first rule alone can sit under the noise floor and find no pauses at all. Holes and blips < 40 ms are flipped."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x = array("h")
    x.frombytes(raw[: len(raw) // 2 * 2])
    hop, win = 160, 480                                  # 10 ms hop, 30 ms window
    try:
        import numpy as np
        a = np.frombuffer(x, dtype=np.int16).astype(np.float32)
        n = max(0, (len(a) - win) // hop + 1)
        idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
        db = (10 * np.log10((a[idx] ** 2).mean(axis=1) + 1.0)).tolist()
    except ImportError:
        import math
        db = [10 * math.log10(sum(v * v for v in x[i:i + win]) / win + 1.0) for i in range(0, len(x) - win + 1, hop)]
    srt = sorted(db)
    p99, p5 = srt[int(len(srt) * 0.99)], srt[int(len(srt) * 0.05)]
    thr = max(p99 - 38.0, p5 + 6.0)
    v = [d > thr for d in db]
    i = 0
    while i < len(v):
        j = i
        while j < len(v) and v[j] == v[i]:
            j += 1
        if (j - i) < 4 and 0 < i and j < len(v):
            for k in range(i, j):
                v[k] = not v[i]
        i = j
    runs, start = [], None
    for i, voiced in enumerate(v + [True]):
        if not voiced and start is None:
            start = i
        elif voiced and start is not None:
            if (i - start) * 0.01 >= 0.06:
                runs.append((round(start * 0.01, 2), round(i * 0.01, 2)))
            start = None
    lo, hi = (t0 or 0.0), (t1 if t1 is not None else len(v) * 0.01)
    span = max(1e-6, hi - lo)
    sil = sum(max(0.0, min(e, hi) - max(s, lo)) for s, e in runs) / span
    return runs, {"threshold_db": round(thr, 1), "p99_db": round(p99, 1), "p5_db": round(p5, 1), "silence_share": round(sil, 3)}


def fix_onsets(words, runs):
    """Whisper starts words too early around pauses. A word whose start falls inside a silent run, or whose first
    ≤ 80 ms are followed by a silent run (too short to be a syllable), really starts where that run ends."""
    starts = [s for s, _ in runs]
    fixed = 0
    for w in words:
        j = bisect.bisect_right(starts, w["start"] + 0.08) - 1
        if j < 0:
            continue
        s, e = runs[j]
        inside = s <= w["start"] < e
        wrapped = w["start"] < s <= w["start"] + 0.08 and e < w["end"] - 0.03
        if (inside or wrapped) and e - w["start"] > 0.03:
            w["start"] = min(e, w["end"] - 0.02)
            fixed += 1
    return fixed


def script_sentences(path):
    """Sentences of the script, cut like the reference sentences (creator subtitle lines, median 22–26 characters):
    at 。！？ and line ends; a sentence longer than 36 characters is also cut at the first ，；： after 22 characters."""
    from script_words import clean_lines
    out = []
    for s in re.split(r"(?<=[。！？!?])", "".join(clean_lines(path))):
        if not norm(s):
            continue
        if len(norm(s)) <= 36:
            out.append(s.strip())
            continue
        buf = ""
        for part in re.split(r"(?<=[，,；;：:])", s):
            buf += part
            if (len(norm(buf)) >= 22 and part[-1:] in "，,；;：:") or len(norm(buf)) >= 48:
                out.append(buf.strip())
                buf = ""
        if norm(buf):
            out.append(buf.strip())
    return out


class Timeline:
    def __init__(self, words, script=None):
        self.words = words
        self.chars, self.onset, self.owner, self.first = [], [], [], []
        for i, w in enumerate(words):
            cs = norm(w["word"])
            for k, c in enumerate(cs):
                self.chars.append(c)
                self.onset.append(w["start"] + (w["end"] - w["start"]) * k / max(1, len(cs)))
                self.owner.append(i)
                self.first.append(k == 0)
        self.text = "".join(self.chars)
        self.sentences = self._from_script(script) if script else self._heuristic()

    def _heuristic(self):
        out, start, n = [], 0, 0
        for i, w in enumerate(self.words):
            n += len(norm(w["word"]))
            nxt = self.words[i + 1] if i + 1 < len(self.words) else None
            gap = (nxt["start"] - w["end"]) if nxt else 9.0
            if nxt is None or w["word"].strip()[-1:] in SENT_END or gap >= 0.6 or (gap >= 0.25 and n >= 10) or (gap >= 0.08 and n >= 48) or n >= 60:
                out.append((self.words[start]["start"], w["end"], "".join(x["word"] for x in self.words[start:i + 1]).strip()))
                start, n = i + 1, 0
        return out

    def _from_script(self, path):
        sents = script_sentences(path)
        S, owner = "", []
        for k, s in enumerate(sents):
            ns = norm(s)
            S += ns
            owner += [k] * len(ns)
        m, span, run = {}, {}, {}
        for blk in difflib.SequenceMatcher(None, S, self.text, autojunk=False).get_matching_blocks():
            cur, n = None, 0
            for q in range(blk.size):
                m[blk.a + q] = blk.b + q
                k = owner[blk.a + q]
                cur, n = (k, n + 1) if k == cur else (k, 1)
                run[k] = max(run.get(k, 0), n)            # longest run of this sentence matched in one piece
        for i, j in m.items():
            k = owner[i]
            lo, hi = span.get(k, (j, j))
            span[k] = (min(lo, j), max(hi, j))
        out = []
        for k in sorted(span, key=lambda k: span[k][0]):
            lo, hi = span[k]
            if run.get(k, 0) < min(4, len(norm(sents[k]))):
                continue                                  # only stray characters matched: not spoken here
            out.append((self.onset[lo], self.words[self.owner[hi]]["end"], sents[k]))
        cleaned = []
        for a, b, t in out:                               # keep them ordered and non-overlapping
            if cleaned and a < cleaned[-1][1]:
                a = cleaned[-1][1]
            if b > a:
                cleaned.append((a, b, t))
        return cleaned

    def spoken(self, a, b):
        return "".join(w["word"] for w in self.words if a - 0.01 <= w["start"] < b).strip()

    def find(self, phrase, after=0.0, before=None):
        p = norm(phrase)
        if not p:
            raise KeyError("空短语")
        k = self.text.find(p)
        while k >= 0:
            t0 = self.onset[k]
            if t0 >= after - 1e-6 and (before is None or t0 < before):
                return self.onset[k], self.words[self.owner[k + len(p) - 1]]["end"], k
            k = self.text.find(p, k + 1)
        raise KeyError(f"找不到「{phrase}」(after={after}, before={before})")

    def sentence_of(self, t):
        for i, (a, b, _) in enumerate(self.sentences):
            if a - 0.05 <= t <= b:
                return i
        nxt = next((i for i, (a, b, _) in enumerate(self.sentences) if a > t), None)
        if nxt is not None and self.sentences[nxt][0] - t <= 0.3:
            return nxt
        prv = next((i for i in range(len(self.sentences) - 1, -1, -1) if self.sentences[i][1] < t), None)
        if prv is not None and t - self.sentences[prv][1] <= 0.3:
            return prv
        return None


def mmss(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


def bold(sentence, anchor):
    """put ** around the anchor inside the sentence, ignoring spaces / punctuation / case like the matcher does"""
    keep = [(i, c.lower()) for i, c in enumerate(sentence) if not PUNCT.match(c)]
    flat = "".join(c for _, c in keep)
    k = flat.find(norm(anchor))
    if not anchor or k < 0:
        return f"{sentence}（**{anchor}**）" if anchor else sentence
    a, b = keep[k][0], keep[k + len(norm(anchor)) - 1][0] + 1
    return f"{sentence[:a]}**{sentence[a:b]}**{sentence[b:]}"


def presenter_visible(events):
    """[(t, visible)] after each change: base `host: true` shows the presenter full frame; a host-layer window
    (pip / side) shows them in a corner or half screen. Events at the same time are applied together."""
    out, base_host, window = [], True, False
    for t in sorted({e["t"] for e in events if e["layer"] in ("base", "host")}):
        for e in [x for x in events if x["t"] == t and x["layer"] in ("base", "host")]:
            if e["layer"] == "base":
                base_host = bool(e.get("host"))
            elif e.get("state") in HOST_STATES:
                window = e["state"] in ("pip", "side")
        out.append((t, base_host or window))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--words", required=True)
    ap.add_argument("--voice")
    ap.add_argument("--script")
    ap.add_argument("--edl")
    ap.add_argument("--start", type=float)
    ap.add_argument("--end", type=float)
    ap.add_argument("--out")
    ap.add_argument("--md")
    ap.add_argument("--skip-missing", action="store_true", help="drop events whose words are not found instead of stopping")
    ap.add_argument("--estimated", action="store_true", help="words.json is script_words.py's estimate, not a recording")
    a = ap.parse_args()
    plan = json.loads(Path(a.plan).read_text())
    presets = json.loads((HERE / "data" / "presets.json").read_text())
    names = json.loads((HERE / "data" / "names.json").read_text())
    style = plan.get("style", "kelip")
    ref = presets.get(style) or presets["kelip"]
    fps = plan.get("fps", 30)
    lead_pause_ms = plan.get("lead_pause_ms", ref["timing"]["lead_pause_ms"]["median"])
    lead_speech_ms = plan.get("lead_speech_ms", max(0, ref["timing"]["lead_speech_ms"]["median"]))
    hold_default = plan.get("overlay_hold_s") or ref["holds"]["overlay_hold_median_s"]
    warnings = []

    words = load_words(a.words, a.start, a.end)
    if not words:
        sys.exit("这个时间段里没有词")
    w0 = a.start if a.start is not None else 0.0
    w1 = a.end if a.end is not None else words[-1]["end"] + 0.5
    duration = w1 - w0
    runs, gstat = gate(a.voice, w0, w1) if a.voice else ([], {})
    if runs is not None and a.voice and gstat["silence_share"] < 0.03:
        warnings.append(f"停顿检测可能失效：这一段只检出 {gstat['silence_share']:.1%} 的静音（门限 {gstat['threshold_db']} dB）。"
                        "录音底噪太高或做过降噪 / 压缩，「停顿后的词」「吸进停顿」都会不准，先听一下录音")
    fixed = fix_onsets(words, runs) if runs else 0
    tl = Timeline(words, a.script)
    in_run = lambda t: any(s <= t < e for s, e in runs)
    pause_ends = sorted(e for s, e in runs if e - s >= 0.12)
    any_ends = sorted(e for s, e in runs)

    def pause_initial(onset, k):
        if runs:
            j = bisect.bisect_right(pause_ends, onset + 0.03) - 1
            return j >= 0 and onset - pause_ends[j] <= 0.12
        if not tl.first[k]:
            return False                                  # inside an ASR word: no pause in front of it
        i = tl.owner[k]
        return i == 0 or words[i]["start"] - words[i - 1]["end"] >= 0.2

    events, errors, later = [], [], []
    for i, ev in enumerate(plan["events"]):
        e = dict(ev)
        e.setdefault("id", f"e{i + 1:03d}")
        e.setdefault("layer", "base")
        if e["layer"] not in LAYERS:
            errors.append(f"{e['id']}: layer 只能是 {LAYERS}")
            continue
        if e["layer"] == "base":
            p = e.get("prim") or "CUT.HARD"
            if not p.startswith(FRAME_CHANGE):            # a content primitive on a base event: it belongs in "content"
                e["content"] = [p] + [x for x in e.get("content", []) if x != p]
                p = "CUT.HARD"
            e["prim"] = p
        if e["layer"] == "host" and e.get("state") not in HOST_STATES:
            warnings.append(f"{e['id']}: host 层的 state 只能是 {HOST_STATES}（主讲整屏用 base 的 host: true），这一条没算进小窗状态")
        if e.get("with"):
            later.append(e)
            continue
        if "at_time" in e:
            onset, word_end, k = float(e["at_time"]), float(e["at_time"]), None
            e["pause_initial"], e["snapped"] = False, False
            e.setdefault("lead_ms", 0)
            t = onset - e["lead_ms"] / 1000
        else:
            try:
                onset, word_end, k = tl.find(e["at"], e.get("after", 0.0), e.get("before"))
            except KeyError as err:
                errors.append(f"{e['id']}: {err}")
                continue
            e["pause_initial"] = pause_initial(onset, k)
            e["snapped"] = False
            cut_at = onset
            if e["layer"] in ("base", "host") and e.get("snap", True) and not e["pause_initial"] and any_ends and "lead_ms" not in e:
                j = bisect.bisect_right(any_ends, onset) - 1
                if j >= 0 and onset - any_ends[j] <= 0.35:
                    e["snapped"], cut_at = True, any_ends[j]
            e.setdefault("lead_ms", lead_pause_ms if (e["pause_initial"] or e["snapped"]) else lead_speech_ms)
            t = cut_at - e["lead_ms"] / 1000
        t = max(w0, t)
        e["frame"] = round(t * fps)
        e["t"] = round(e["frame"] / fps, 3)
        e["word_onset"] = round(onset, 3)
        e["word_end"] = round(word_end, 3)
        e["in_pause"] = in_run(e["t"]) if runs else None
        s = tl.sentence_of(onset) if k is not None else None
        e["sentence"] = s
        if s is not None:                                 # show what was actually said, not the script's wording
            sa, sb, stext = tl.sentences[s]
            e["sentence_text"] = tl.spoken(sa, sb) or stext
            if a.script:
                e["script_text"] = stext
        else:
            e["sentence_text"] = tl.spoken(onset - 1.5, onset + 1.5) if k is not None else None
        events.append(e)
    by_id = {e["id"]: e for e in events}
    for e in later:
        r = by_id.get(e["with"])
        if r is None:
            errors.append(f"{e['id']}: with 指向的 {e['with']} 不存在或没对上")
            continue
        t = r["t"] + e.get("offset_ms", 0) / 1000
        e.update({"frame": round(t * fps), "t": round(round(t * fps) / fps, 3), "word_onset": r["word_onset"], "word_end": r["word_end"],
                  "pause_initial": r["pause_initial"], "snapped": r["snapped"], "in_pause": r["in_pause"], "lead_ms": None,
                  "sentence": r["sentence"], "sentence_text": r["sentence_text"]})
        events.append(e)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        msg = f"{len(errors)} 个事件没对上口播（at 要照 words.json 里的字写，ASR 错字照抄；或调 after / before）"
        if not a.skip_missing:
            sys.exit(msg)
        warnings.append(msg + "，已跳过：" + "；".join(errors))
    outside = [e["id"] for e in events if not (w0 - 1e-6 <= e["t"] < w1)]
    if outside:
        warnings.append(f"{len(outside)} 个事件在 {mmss(w0)}–{mmss(w1)} 之外，已去掉：{'、'.join(outside[:10])}")
        events = [e for e in events if e["id"] not in set(outside)]

    events.sort(key=lambda e: (e["t"], LAYERS.index(e["layer"])))
    base = [e for e in events if e["layer"] == "base"]
    if base and 0 < base[0]["t"] - w0 <= 0.3:           # the first shot starts with the video, not 0.1 s in
        base[0]["t"], base[0]["frame"] = round(w0, 3), round(w0 * fps)
    for x, y in zip(base, base[1:] + [None]):
        x["end"] = y["t"] if y else round(w1, 3)
    for e in events:
        if e["layer"] == "overlay":
            nxt = next((b["t"] for b in base if b["t"] > e["t"] + 1e-6), w1)
            u = e.get("until")
            if u == "cut":
                end = nxt
            elif u:
                u = u if isinstance(u, dict) else {"at": u}
                end = tl.find(u["at"], u.get("after", e["word_onset"]), u.get("before"))[0] - lead_speech_ms / 1000
            elif e.get("hold"):
                end = e["t"] + e["hold"]
            else:
                end = min(nxt, e["t"] + hold_default)
            e["end"] = round(min(end, nxt) if not e.get("keep_over_cut") else min(end, w1), 3)
        elif e["layer"] == "camera":
            e["end"] = round(e["t"] + e.get("dur", 0.8), 3)
        elif e["layer"] in ("host", "sound"):
            e["end"] = None
        if e.get("end") is not None:
            e["end_frame"] = round(e["end"] * fps)

    for x in base:
        d = x["end"] - x["t"]
        if d < 0.4 and not x.get("montage"):
            warnings.append(f"{x['id']} {mmss(x['t'])}「{x.get('at', '')}」：这个镜头只有 {d:.2f} 秒（快切蒙太奇请标 montage: true）")
        elif d < 1.0 and (x.get("has_text") or any(c.startswith("TXT.") for c in x.get("content", []))):
            warnings.append(f"{x['id']} {mmss(x['t'])}「{x.get('at', '')}」：这一镜里有要读的字，但只停 {d:.2f} 秒。延长到 ≥1 秒，或把字拆成单独的 overlay 跨过这一刀")
    for e in events:
        if e["layer"] == "overlay" and e["end"] - e["t"] < 1.0:
            warnings.append(f"{e['id']} {mmss(e['t'])}「{e.get('at', '')}」：字/图只停 {e['end'] - e['t']:.2f} 秒就被切走（头部作者 91–93% 至少停 1 秒）")
    for layer in ("base", "overlay"):
        L = [e for e in events if e["layer"] == layer]
        for x, y in zip(L, L[1:]):
            if 0 < y["t"] - x["t"] < 0.5 and not (x.get("montage") or y.get("montage")):
                warnings.append(f"{x['id']}→{y['id']} {mmss(x['t'])}：同一层两次变化只隔 {y['t'] - x['t']:.2f} 秒")
    for c in [e for e in events if e["layer"] in ("camera", "overlay")]:
        nb = next((b for b in base if b["t"] > c["t"]), None)
        if nb and 0 < nb["t"] - c["t"] < 0.5:
            warnings.append(f"{c['id']} {mmss(c['t'])}：动作开始后 {nb['t'] - c['t']:.2f} 秒就切镜头（{nb['id']}），镜头里的最后一个动作最好离下一刀 ≥0.5 秒")

    names_all = json.loads((HERE / "data" / "names.json").read_text())
    kinds = {v for k, v in names_all.items() if k.startswith(("M.", "NEED.", "WT."))} | {
        "数据句", "开场", "开头", "收尾", "铺垫", "过渡", "回主讲", "切回", "插播", "接缝", "音效", "点题", "提问", "反问", "数字", "人名", "地名", "产品"}
    thin = [e["id"] for e in events if e["layer"] != "sound" and not e.get("with") and not any(w in (e.get("why") or "") for w in kinds)]
    if thin:
        warnings.append(f"{len(thin)} 个事件的 why 没写这句话在做什么（数据、定义、列举、转折、设问、例证……）："
                        f"{'、'.join(thin[:12])}{' 等' if len(thin) > 12 else ''}。只写画面内容的剪辑，多半是为剪而剪")

    seams, inserts = [], []
    if a.edl:
        E = json.loads(Path(a.edl).read_text())
        seams = [round(s["out_a"], 3) for s in E.get("edl", [])[1:] if w0 <= s["out_a"] < w1]
        inserts = [{"name": x.get("name"), "t": x["out_a"], "end": round(x["out_a"] + x["dur"], 3), "label": x.get("label")}
                   for x in E.get("inserts", []) if w0 <= x["out_a"] < w1]
        vis = presenter_visible(events)
        for s in seams:
            k = bisect.bisect_right([t for t, _ in vis], s) - 1
            visible = vis[k][1] if k >= 0 else True
            # the camera jumps on the seam frame itself: a cover a few frames off still shows the jump
            covered = any(round(e["t"] * fps) == round(s * fps) for e in events if e["layer"] in ("base", "host", "camera"))
            near = [e["id"] for e in events if e["layer"] in ("base", "host", "camera") and round(e["t"] * fps) != round(s * fps) and abs(e["t"] - s) <= 0.3]
            if visible and not covered:
                warnings.append(f"粗剪接缝 {mmss(s)}（第 {round(s * fps)} 帧）：这时主讲人在画面上（整屏或小窗），摄像头会跳一下。"
                                + (f"{'、'.join(near)} 离它差几帧，改用 \"at_time\": {s} 对齐到这一帧" if near else
                                   f"在这一帧放一刀（换素材、景别突变、小窗隐藏 / 放大），用 \"at_time\": {s} 对齐；或让这段先不出主讲人"))

    no_edit = []
    for x in plan.get("no_edit", []):                     # sentences deliberately left alone: shown so the choice is reviewable
        try:
            no_edit.append({**x, "t": round(tl.find(x["at"], x.get("after", 0.0), x.get("before"))[0], 3)})
        except KeyError as err:
            warnings.append(f"no_edit：{err}")
    out = {"style": style, "fps": fps, "estimated": bool(a.estimated), "no_edit": no_edit,
           "lead_pause_ms": lead_pause_ms, "lead_speech_ms": lead_speech_ms,
           "window": [round(w0, 3), round(w1, 3)], "duration": round(duration, 3), "onsets_fixed": fixed,
           "silent_runs": len([r for r in runs if r[1] > w0 and r[0] < w1]), "gate": gstat,
           "sentences": len(tl.sentences), "sentence_split": "script" if a.script else "pauses",
           "seams": seams, "inserts": inserts, "events": events, "warnings": warnings}
    dst = Path(a.out or Path(a.plan).with_suffix(".resolved.json"))
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1))

    zh = lambda k: names.get(k, k or "")
    n_edit = sum(e["layer"] != "sound" for e in events)
    n_sound = len(events) - n_edit
    if a.estimated:
        src = ("**这些时间是按稿子和语速估的（还没录）。** 录完换成粗剪的 words-cut.json，加 --voice 和 --edl 重跑这一步，"
               "时间会自动对上，计划本身不用改；对不上的字（ASR 写法不同、临场改词）照 words-cut.json 改 at。")
    elif a.voice:
        src = "人声检测纠正了 %d 个词的开口时间（门限 %s dB，静音占 %.0f%%）。" % (fixed, gstat["threshold_db"], gstat["silence_share"] * 100)
    else:
        src = "没给人声音频：时间直接用 words.json 的，停顿后的词可能偏早，加 --voice 重跑更准。"
    md = [f"# 剪辑计划（{ref['name']}，{fps} fps；停顿后的词画面早 {lead_pause_ms} ms，句中的词早 {lead_speech_ms} ms）", "",
          f"{mmss(w0)}–{mmss(w1)}：{n_edit} 个剪辑" + (f" + {n_sound} 个音效" if n_sound else "") +
          f"，{len(tl.sentences)} 句（{'按稿子分句' if a.script else '按停顿分句'}）。" + src, ""]
    if inserts:
        md += ["插播（没有口播）：" + "；".join(f"{mmss(x['t'])}–{mmss(x['end'])} {x.get('label') or x.get('name')}" for x in inserts), ""]
    if no_edit:
        md += ["**故意不剪的句子**（画面保持不动）：", ""] + [f"- {mmss(x['t'])}「{x['at']}」：{x.get('why', '')}" for x in no_edit] + [""]
    if warnings:
        md += ["**要看一眼的地方**", ""] + [f"- {w}" for w in warnings] + [""]
    md += ["| ID | 时间 | 到 | 帧 | 层 | 口播（挂在加粗的字上） | 画面 | 手法 | 素材 | 为什么 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for e in events:
        st = e.get("sentence_text") or ""
        if e.get("with"):
            shown = f"（跟 {e['with']}）"
        elif "at_time" in e:
            shown = f"（{mmss(e['t'])} 插播 / 无口播）"
        else:
            shown = bold(st, e.get("at", ""))
        asset = e.get("asset") or {}
        a_txt = "、".join(x for x in (zh(asset.get("make")), zh(asset.get("producible"))) if x)
        how = zh(e.get("prim")) + ("：" + "、".join(zh(c) for c in e["content"]) if e.get("content") else "")
        if e["layer"] == "host":
            how += f"（{e.get('state', '')}）"
        till = mmss(e["end"]) if e.get("end") is not None else ("下一次变化" if e["layer"] == "host" else "")
        md.append(f"| {e['id']} | {mmss(e['t'])} | {till} | {e['frame']} | {e['layer']} | {shown} | {e.get('show', '')} | {how} | {a_txt} | {e.get('why', '')} |")
    md_path = Path(a.md or dst.with_name(dst.name.replace(".resolved.json", "") + ".md"))
    md_path.write_text("\n".join(md))
    print(f"{n_edit} edits + {n_sound} sounds → {dst} / {md_path}; {len(warnings)} warnings; onsets fixed {fixed}; "
          f"sentences {len(tl.sentences)}; gate {gstat}")
    for w in warnings[:20]:
        print("  !", w)


if __name__ == "__main__":
    main()
