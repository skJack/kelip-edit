# kelip-edit · Teaching AI *when* to cut and *what* to cut to

A Claude Code skill (also works with Codex) for editing talking-head / explainer videos.

Frameworks like Remotion and HyperFrames let an AI write code that renders animations, charts and title cards, so producing visuals is no longer the hard part. The hard part is knowing **when to cut** and **what to cut to**. Without rules, an AI tends to cut on every sentence (30–40 cuts a minute) and the result feels like flipping through slides.

This skill turns the editing habits of three leading Chinese creators into rules. The AI first writes an **edit plan anchored on the spoken words** — which word each cut hangs on, what happens, which asset is used, and why — a human reviews it, and only then is it built in Remotion or HyperFrames.

## Where the rules come from

- 30 videos (613 minutes), 10 each from 小Lin说 (finance explainers), 何同学 (tech documentaries) and 影视飓风 (gadget reviews).
- Shot detection, vocal separation and word-level transcription first; then OpenAI's Decisions API answers multiple-choice questions per cut: which of 108 fixed editing primitives it is, which spoken word it hangs on, and what the sentence is doing (data, definition, example, turn… 27 types).
- 14,663 cuts, 7,698 sentences and 11,591 asset shots were labelled for about USD 40. In a manual spot check, 16 of 17 labels agreed with the model.

A few findings:
- Visuals lock onto **words**, not sentences: 91% of 小Lin说's cuts can be tied to one specific word, mostly nouns, place names, model names and numbers.
- The picture arrives **~0.12 s before** that word; full-screen changes like to land in speech pauses.
- **Not every sentence gets a cut**: only 26–43% of subtitle lines start with a visual change; only 5–13% of cuts use transitions.
- Text and graphics stay **at least 1 s** (median 3+ s).
- Pacing differs a lot (27.5 / 24.2 / 17.7 cuts per minute); all three presets live in `data/presets.json`.

## Install

```bash
git clone https://github.com/skJack/kelip-edit.git ~/.claude/skills/kelip-edit
```

Scripts use only the Python 3 standard library. You need word-level timestamps (e.g. faster-whisper with `word_timestamps=True`). The documentation is in Chinese.

## Notes

- All labels are model-generated; the three creators are all Chinese knowledge / tech channels, so other genres may differ.
- **No video, frames or full transcripts of the creators are included**, only aggregate statistics and rules. The raw labelling data is not published.
- The creators are named only as subjects of the analysis; this project is not affiliated with or endorsed by them.

## License

[MIT](LICENSE)
