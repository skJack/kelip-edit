# 剪辑计划的格式

一份计划 = `plan.json`（你写）→ `plan_timing.py` → `plan.resolved.json` + `plan.md`（脚本写）。
另外再出一份 `assets-todo.md`（你写）：要找、要拍、要做的素材清单。

计划里不写秒数，写**挂在哪句话的哪几个字上**。粗剪一改，重跑 `plan_timing.py` 就重新对齐，不用改计划。

## 目录

1. plan.json 示例
2. 字段
3. 五层怎么分（常见情况的写法）
4. 脚本参数
5. plan.resolved.json
6. plan.md
7. assets-todo.md

## 1. plan.json 示例

```json
{
  "style": "kelip",
  "fps": 30,
  "events": [
    { "at": "大家好", "layer": "base", "host": true, "why": "开头直接进口播，主讲整屏" },
    { "at": "今天给大家分享", "layer": "host", "prim": "LAY.PIP", "state": "pip", "why": "进正题，主讲缩进右上角小窗" },
    { "at": "日元", "after": 10.0, "layer": "base", "prim": "CUT.HARD", "content": ["GFX.CHART"],
      "show": "美元兑日元汇率面积图，2021 年至今，164 处打点",
      "asset": { "make": "MK.CHART", "match": "MT.EXACT", "post": ["PP.GROW", "PP.ANNOTATE"], "producible": "PR.CODE",
                 "recipe": "Remotion 面积图，数据取自央行公开汇率，最后一个点标「164」", "search": ["USDJPY historical data"] },
      "why": "数据句：把数字画成图（小Lin说数据句 61% 出字、58% 出图形）" },
    { "at": "164", "after": 12.0, "layer": "overlay", "prim": "TXT.NUMBER", "show": "大字「164」", "until": "cut",
      "asset": { "make": "MK.MOTION", "producible": "PR.CODE" }, "why": "数字本身打在屏幕上" },
    { "with": "e003", "layer": "sound", "show": "轻 whoosh", "why": "跟着图表那一刀" },
    { "at": "但是", "after": 31.0, "layer": "base", "host": true, "why": "转折：切回主讲（小Lin说转折句 43% 切回主讲）" },
    { "at_time": 85.5, "layer": "base", "prim": "CUT.HARD", "show": "电影《邪不压正》片段",
      "asset": { "make": "MK.FILM", "producible": "PR.FIND" }, "why": "粗剪留的插播口，没有口播" }
  ]
}
```

## 2. 字段

| 字段 | 必填 | 含义 |
|---|---|---|
| `style` | 是 | `kelip`（默认，小Lin说的节奏 + 头像小圆窗为主）/ `xiaolin` / `hetongxue` / `mediastorm`，见 `styles.md` |
| `fps` | 否 | 默认 30 |
| `no_edit` | 否 | 故意不剪的句子：`[{"at": "这个概念非常火哦", "why": "陪衬句，重复上一句"}]`。plan.md 会单独列出来，让「不剪」也是看得见的决定 |
| `lead_pause_ms` / `lead_speech_ms` | 否 | 覆盖整份计划的提前量（停顿后的词 / 句中的词），一般别动 |
| `overlay_hold_s` | 否 | 叠加元素默认停留，缺省用参照作者的中位数（3.1–3.4 s） |
| `id` | 否 | 不写就按顺序编 `e001`、`e002`…；要被 `with` 引用的事件最好自己写 |
| **`at`** | 三选一 | 挂靠的字，**照 words.json 里 ASR 的写法抄**（错字照抄），不是照稿子。匹配时不管空格、标点和大小写。越短越准，但要唯一 |
| `at_time` | 三选一 | 直接给秒数，用在没有口播的地方：插播片段、片尾、纯音乐段；也用来对齐粗剪接缝或插播结束（取 `edl.json` 里的 `out_a` / `out_a + dur`）。不要用 `lead_ms` 去凑这类时间 |
| `with` | 三选一 | 跟另一个事件同时（写它的 `id`），可加 `offset_ms`。音效、同一刀里同时变的东西用它，被跟的那一刀吸进停顿时会一起挪 |
| `after` / `before` | 否 | 只在这个时间段里找（秒），用来区分重复出现的词。词在短时间里重复好几次时，先把 `at` 写成唯一的短语（多带一两个字），比卡时间段可靠 |
| **`layer`** | 是 | 见第 3 节 |
| `host` | base 层 | `true` = 这一刀切回主讲人整屏。base 层要么 `host: true`，要么给 `asset` |
| `state` | host 层 | `pip` 角落小窗 / `side` 半屏或放大 / `hidden` 不出现。主讲整屏不在这一层写，用 base 的 `host: true` |
| `prim` | 建议 | 原语 ID（`primitives.md`）。base 层写画面**怎么换**：`CUT.HARD`（默认）、`CUT.SCALE`、`TRN.*`；写成内容原语时，脚本会自动挪进 `content`、换成硬切 |
| `content` | 否 | base 层画面里**放了什么**，原语列表，比如 `["GFX.CHART", "TXT.LABEL"]` |
| `show` | 建议 | 画面上具体是什么，一句话 |
| `asset` | base / overlay | 素材：`make` 来源、`match` 对得多准、`post` 后期、`producible` 复刻条件（ID 见 `assets.md`），`recipe` 怎么做，`search` 检索词 |
| `until` | 否 | overlay 什么时候消失：`"cut"` 留到下一刀；或挂在另一个词上，`"until": "下一个词"` / `{"at": "…", "after": 40}` |
| `hold` | 否 | overlay 停多少秒（和 `until` 二选一） |
| `keep_over_cut` | 否 | overlay 跨过下一刀不消失 |
| `dur` | camera 层 | 运镜时长，默认 0.8 s |
| `snap` | 否 | `false` = 不把这一刀吸进前面的停顿 |
| `lead_ms` | 否 | 只改这一个事件的提前量（正数 = 画面先到）。改了它，这一刀就不会被吸进停顿 |
| `montage` | 否 | `true` = 快切蒙太奇里的一刀，允许短镜头 |
| `has_text` | base 层 | `true` = 这一整屏画面本身有要读的字（截图、表格、带字的官方图），停不到 1 秒会提示 |
| `energy` | 建议 | `low` / `mid` / `high`；参照作者 80–90% 是 low |
| **`why`** | 是 | 为什么在这里这样剪：写句子类型和数据依据，比如「数据句：把数字画成图（小Lin说数据句 61% 出字）」。这是给人审的，也防止为剪而剪 |

## 3. 五层怎么分（常见情况的写法）

| 层 | 放什么 |
|---|---|
| `base` | 整屏画面：主讲人整屏（`host: true`）、整屏素材、整屏图表或动画。一个 base 事件管到下一个 base 事件为止 |
| `overlay` | 叠在上面、不换整屏的东西：字、数字、标注、图标、截图卡片、高亮框、同一张图上后加的元素 |
| `host` | 主讲人小窗的状态：`pip` / `side` / `hidden` |
| `camera` | 对当前画面推、拉、摇、震：`CAM.PUSH`、`CAM.PAN`、`CAM.SHAKE`… |
| `sound` | 音效，通常 `with` 某一刀 |

- **开头第一镜要写**：第一个 base 事件挂在第一个词上（通常是主讲整屏 `host: true`），后面的统计才有起点。
- **哪些字算画面本身、哪些单独写**：自制整屏图自带的字（图表标题、坐标轴、时间轴刻度、截图里本来就有的字）和出处小字（`TXT.SOURCE`）算画面本身，写进 base 事件的 `show` / `content`；跟着某个词才出现的字（大字关键词、数字、标注、人名条、日期标签……）单独写成 overlay。检查脚本数「叠字叠图」时只数不换整屏时新出现的那些，和参照作者的口径一致。
- **后期加的字一律单独写成 overlay**：哪怕它和整屏画面同时出现，比如镜头上的名字、日期标签、说明字，也写成同一个词上的 overlay 事件。这样每段字都有自己的结束时间，脚本才能检查它停够没停够 1 秒；画面里"说到 X 时浮出"这类效果也要拆成事件，不能只写在 `show` 的描述里。整屏画面本身带要读的字（截图、表格）时，在 base 事件上写 `"has_text": true`，不到 1 秒脚本会提示。
- **同一张图上一步步加东西**（分步揭示、要点逐条、柱状图一根根长出来）：图本身是一个 base 事件（`content: ["GFX.BUILD"]`），后加的每一样是一个 overlay 事件，`until: "cut"`。参照作者也是这么数的：同一张卡里依次出现的元素各算一次叠字叠图。
- **切走 + 缩小窗同时发生**（主讲整屏切到素材、主讲人进角落）：一个 base（素材）加一个 host（`pip`），挂同一个词，或者 host 写 `with`。同一时刻的几个变化，检查时只算一个剪辑。
- **小窗状态会一直保持**：host 层设成 `pip` 以后，中间切回主讲整屏（base `host: true`）时小窗自然让位；再切到素材，小窗按原来的状态回来，不用每次重写 host 事件。只有要改小窗状态（放大、隐藏、恢复）时才写。
- **插播片段**（电影、音乐段）：base 用 `at_time`，host 写 `hidden`；片段结束切回主讲用下一个词的 base `host: true`。
- **粗剪接缝**：主讲人在画面上（整屏或小窗）时，接缝处摄像头会跳一下。给 `--edl` 时脚本会列出没盖住的接缝。盖接缝的那一刀（换素材、`CUT.SCALE`、小窗隐藏 / 放大）要用 `at_time` 对齐到接缝那一帧，挂在字上会差几帧，跳动还是会露出来。

## 4. 脚本参数

```bash
python3 plan_timing.py plan.json --words words-cut.json --voice voice-cut.wav --script 口播稿.md --edl edl.json \
        [--start 0 --end 120] [--skip-missing]
```

| 参数 | 作用 |
|---|---|
| `--voice` | 找说话停顿，纠正 Whisper 的开口时间。没有就只能用 ASR 词之间的空隙判断停顿 |
| `--script` | 按稿子分句（粗剪后的 ASR 几乎没标点）。分句只影响 plan.md 的显示和「有剪辑的句子」，不影响时间 |
| `--edl` | 粗剪的接缝和插播 |
| `--start` / `--end` | 只做这一段：词、事件和每分钟密度都按这一段算 |
| `--skip-missing` | 对不上的事件跳过并提示，而不是直接退出（改计划时用） |
| `--estimated` | words.json 是 `script_words.py` 估的（还没录）：plan.md 顶部会写明时间是估算的、录完怎么换 |

## 5. plan.resolved.json（脚本写）

每个事件多出这些字段：

| 字段 | 含义 |
|---|---|
| `t`、`frame` | 剪辑时刻（秒、帧），已经按提前量、停顿和帧取整处理好 |
| `end`、`end_frame` | base 层到下一刀；overlay 按 `until` / `hold` / 默认停留；camera 按 `dur`；host 和 sound 没有 |
| `word_onset`、`word_end` | 挂靠词的开口和结束 |
| `pause_initial` | 这个词是不是停顿后开口 |
| `snapped` | 有没有被吸进前面的停顿 |
| `in_pause` | 剪辑点是否落在停顿里 |
| `lead_ms` | 实际用的提前量 |
| `sentence`、`sentence_text` | 挂在哪句 |

文件顶层还有这些：

- `window`：计划覆盖的时间段；
- `gate`：停顿检测的门限和静音占比；
- `seams`、`inserts`：接缝和插播；
- `warnings`：需要处理的提示。

实现时**直接读这个文件拿时间**，别在代码里重新用 `at()` 查：模板的 `at()` 只查到整个 ASR 词的开头，不分字、不纠正停顿，也没有提前量。

## 6. plan.md（脚本写）

给人审的表，列是：时间、到（结束时间）、帧、层、口播（挂靠的字加粗）、画面、手法（`prim` + `content`）、素材来源、为什么。

顶部会列出：
- 剪辑数和音效数；
- 分句方式；
- 停顿检测的情况；
- 插播；
- 要看一眼的地方。

先把这份给人审（你自己或合作者），再动手做。

## 7. assets-todo.md（你写）

按来源分组列要准备的素材，一段一行，带上计划里的事件 ID：

```markdown
## 代码直接做（12）
- e003 美元兑日元面积图（Remotion，数据：…）
## 要找（9）
- e007 白宫航拍 — 检索：White House aerial / 白宫 航拍；素材库（Pexels）先找，找不到再上 YouTube
## 要截图（4）
- e015 日本首相官邸记者会网页 — 打开 … 截标题和正文，倾斜放、慢推
## 要拍（2）
- e021 手拿折叠屏横屏放视频 — 窗边柔光，近景，轻转
## 要 AI 生成（1）
- e030 …（gpt-image-2，提示词：…）
```

做法见 `assets-howto.md`。
