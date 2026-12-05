#!/usr/bin/env python3
"""Compare a resolved edit plan (plan_timing.py output) with the measured style it claims to follow.

Prints one row per measure — the plan's value, the reference value, and whether the plan is in range — so you can
see at a glance whether the cut is too busy, too static, too fancy or leaves the narrator too long. Ranges are loose
on purpose (most measures ±35 %): the reference numbers describe 10 videos, not a law. Rates use the planned span
(plan_timing --start/--end), so planning one segment of a long cut is compared fairly.

usage:
  python3 check_plan.py plan.resolved.json [--style mediastorm] [--json]
"""
import argparse
import json
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
HOST_STATES = ("pip", "side", "hidden")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("resolved")
    ap.add_argument("--style")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    R = json.loads(Path(a.resolved).read_text())
    P = json.loads((HERE / "data" / "presets.json").read_text())
    ref = P[a.style or R["style"]]
    own = ref.get("own_rules", {})
    ev = R["events"]
    mins = R["duration"] / 60
    base = [e for e in ev if e["layer"] == "base"]
    ovl = [e for e in ev if e["layer"] == "overlay"]
    edits = [e for e in ev if e["layer"] in ("base", "overlay", "host", "camera")]
    # the reference counted change moments: a cut that also shrinks the presenter and pops a label is one edit
    moment = lambda t: round(t * 20) / 20
    times = sorted({moment(e["t"]) for e in edits})
    frame_moments = {moment(e["t"]) for e in ev if e["layer"] in ("base", "host")}
    gaps = [b - a for a, b in zip(times, times[1:])]
    # 叠字叠图 in the reference = text / graphics appearing WITHOUT a frame change at that moment
    ovl_alone = [e for e in ovl if moment(e["t"]) not in frame_moments]
    band = lambda key, lo, hi: tuple(ref.get("bands", {}).get(key, (lo, hi)))
    asset_shots = [e for e in base if not e.get("host")]

    # presenter on screen: base `host: true`, or a host-layer window (pip / side); same-time events applied together
    away, start, base_host, window, win_at_assets = [], None, True, False, []
    for t in sorted({e["t"] for e in ev if e["layer"] in ("base", "host")}):
        now = [e for e in ev if e["t"] == t and e["layer"] in ("base", "host")]
        for e in now:
            if e["layer"] == "base":
                base_host = bool(e.get("host"))
            elif e.get("state") in HOST_STATES:
                window = e["state"] in ("pip", "side")
        if any(e["layer"] == "base" and not e.get("host") for e in now):
            win_at_assets.append(window)
        visible = base_host or window
        if not visible and start is None:
            start = t
        elif visible and start is not None:
            away.append(t - start)
            start = None
    if start is not None:
        away.append((R["window"][1] if "window" in R else R["duration"]) - start)

    sents = {e["sentence"] for e in edits if e.get("sentence") is not None}
    trans = [e for e in base if e.get("prim", "").startswith("TRN.")]
    energy = [e.get("energy", "low") for e in edits]
    holds = [e["end"] - e["t"] for e in ovl if e.get("end") is not None]
    in_pause = [e["in_pause"] for e in base if e.get("in_pause") is not None]
    makes = {}
    for e in asset_shots:
        m = (e.get("asset") or {}).get("make")
        if m:
            makes[m] = makes.get(m, 0) + 1

    rows = []

    def row(label, plan, target, lo=0.65, hi=1.35, fmt="{:.1f}", note=""):
        if plan is None or target in (None, 0):
            status = "—"
        else:
            r = plan / target
            status = "偏少" if r < lo else ("偏多" if r > hi else "正常")
        rows.append({"measure": label, "plan": None if plan is None else round(plan, 3), "ref": target, "status": status, "note": note,
                     "plan_txt": "—" if plan is None else fmt.format(plan), "ref_txt": "—" if target is None else fmt.format(target)})

    pct = "{:.0%}"
    row("每分钟剪辑（同一时刻的算一个）", len(times) / mins, ref["rhythm"]["events_per_min"])
    row("每分钟换镜头 / 换版式", len(frame_moments) / mins, ref["rhythm"]["cuts_per_min"])
    row("每分钟叠字叠图", len(ovl_alone) / mins, ref["rhythm"]["overlays_per_min"], 0.5, 1.8,
        note="只算不换整屏时新出现的字或图（跟着切镜头一起出现的不算），同一张卡里依次出现的各算一次")
    row("相邻剪辑间隔中位（秒）", st.median(gaps) if gaps else None, ref["rhythm"]["interval_median_s"], *band("interval_median_s", 0.65, 1.35),
        note=own.get("interval_median_s", ""))
    row("有剪辑的句子", len(sents) / max(1, R["sentences"]), ref["sentences"]["all_edited"], 0.8, 1.2, pct,
        "按停顿分句时句子偏碎，这项会偏低；给 --script 按稿子分句更准" if R.get("sentence_split") == "pauses" else "")
    sil = (R.get("gate") or {}).get("silence_share")
    if in_pause and sil:
        # recordings differ in how much silence they have, so compare how much more often than chance cuts land in
        # pauses: the three creators 3.4× / 2.8× / 1.8×; under 1.5× means pauses were ignored, over 4.5× forced
        x, xr = st.mean(in_pause) / sil, ref["timing"]["cuts_in_pause"] / ref["timing"]["speech_silence_share"]
        rows.append({"measure": "换镜头落在停顿里（相对随机的倍数）", "plan": round(x, 2), "ref": round(xr, 2),
                     "status": "偏少" if x < 1.5 else ("偏多" if x > 4.5 else "正常"),
                     "note": f"落在停顿里 {st.mean(in_pause):.0%}，这条录音静音占 {sil:.0%}；三位作者 1.8–3.4 倍，1.5–4.5 倍都算正常",
                     "plan_txt": f"{x:.1f}×", "ref_txt": f"{xr:.1f}×"})
    else:
        row("换镜头落在停顿里", st.mean(in_pause) if in_pause else None, ref["timing"]["cuts_in_pause"], 0.6, 1.6, pct,
            "没给 --voice 时算不了" if not in_pause else "")
    row("字和图停留中位（秒）", st.median(holds) if holds else None, ref["holds"]["overlay_hold_median_s"], 0.5, 2.0)
    row("字和图停留 ≥1 秒", (sum(h >= 1 for h in holds) / len(holds)) if holds else None, ref["holds"]["overlay_hold_ge_1s"], 0.95, 1.2, pct)
    row("换镜头带转场", len(trans) / max(1, len(base)), max(ref["style"]["transition_share"], 0.02), 0.0, 2.0, pct)
    row("高能量动作", energy.count("high") / max(1, len(energy)), max(ref["style"]["energy"]["high"], 0.01), 0.0, 2.0, pct)
    if base:
        shot_time = sum(e["end"] - e["t"] for e in asset_shots)
        row("素材镜头占片长", shot_time / R["duration"], ref["assets"]["runtime_share"], 0.7, 1.3, pct, own.get("runtime_share", ""))
        row("素材镜头中位时长（秒）", st.median(e["end"] - e["t"] for e in asset_shots) if asset_shots else None, ref["assets"]["shot_median_s"],
            *band("shot_median_s", 0.6, 1.6), note=own.get("shot_median_s", ""))
        row("主讲人离开画面中位（秒）", st.median(away) if away else None, ref["host"]["absence_median_s"], 0.5, 2.0, note=own.get("absence_median_s", ""))
        row("放素材时留主讲人小窗", (sum(win_at_assets) / len(win_at_assets)) if win_at_assets else None, ref["host"]["pip_during_footage"] or None,
            0.5, 1.6, pct, own.get("pip_during_footage", "参照作者基本不留小窗" if not ref["host"]["pip_during_footage"] else ""))
    if makes:
        n = sum(makes.values())
        top = sorted(makes.items(), key=lambda kv: -kv[1])[:4]
        rows.append({"measure": "素材镜头来源（前四）", "plan_txt": "、".join(f"{k} {v / n:.0%}" for k, v in top),
                     "ref_txt": "、".join(f"{k} {v:.0%}" for k, v in list(ref["assets"]["make"].items())[:4]), "status": "看一眼", "note": ""})

    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    span = R.get("window")
    print(f"对照：{ref['name']}（{ref['videos']} 条 {ref['minutes']} 分钟）  计划：{len(edits)} 个剪辑 / {mins:.1f} 分钟"
          + (f"（{span[0]:.1f}–{span[1]:.1f} 秒）" if span else ""))
    w = max(len(r["measure"]) for r in rows) + 2
    for r in rows:
        print(f"  {r['measure']:<{w}} 计划 {r['plan_txt']:>8}   参照 {r['ref_txt']:>8}   {r['status']}  {r.get('note', '')}")
    if R.get("warnings"):
        print(f"\nplan_timing.py 还提示了 {len(R['warnings'])} 处，见 plan.md 顶部。")


if __name__ == "__main__":
    main()
