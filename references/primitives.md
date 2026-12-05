# 剪辑原语：怎么认、怎么做、谁常用

> 自动生成（作者标注项目的统计脚本；数据：小Lin说、何同学、影视飓风各 10 条，共 613 分钟，标注是模型标的）。别手改，重跑会覆盖。

9 族 108 个原语，源头是 `taxonomy/primitives.v0.5.yaml`。「用量」是每 10 分钟出现几次（小Lin说 / 何同学 / 影视飓风），0 表示 10 条片子里几乎没有。Remotion / HyperFrames 两列是实现提示，具体写法见 `implement.md`。

## 目录

- CUT 切：主画面在相邻两帧之间整体换成另一个镜头，没有过渡帧。
- TRN 转场：主画面换镜头，但中间有一段可见的过渡（多于 1 帧）。
- CAM 后期运镜：不换镜头，作用层在连续多帧里缩放、平移、旋转或抖动（后期做的，不是素材自带运镜）。一帧之内完成的突变归 CUT.SCALE。
- LAY 版式：画面的分区方式变了（全屏 / 小窗 / 并排 / 卡片……）。
- TXT 文字：剪辑师后期加上去的文字元素出现、变化或消失。素材画面里本来就有的字不算（新闻截图上的标题、手机屏幕里的界面文字、实拍里的招牌）；逐句字幕正常翻页不算事件，只在字幕样式变时记一次。
- GFX 图形：剪辑师后期加上去的图表、示意图、地图、标记、图标等图形元素出现或变化。素材里本来就有的界面、图表、标识不算。
- TIME 时间：素材的播放速度或方向变了。
- FX 画面效果：画面质感、调色或光效变了，但镜头和版式没变。
- AUD 声音：音乐和音效事件。Decisions API 不收音频，这一族全部由音频信号检测 + 音频分类模型给出。

## CUT 切

主画面在相邻两帧之间整体换成另一个镜头，没有过渡帧。

| ID | 名称 | 怎么认 | 用量 | Remotion | HyperFrames | 现成度 |
|---|---|---|---|---|---|---|
| `CUT.HARD` | 硬切 | 前后是两个不同镜头，内容和构图没有刻意对应。 | 206.2 / 173.2 / 143.3 | 相邻 <Series.Sequence> | 两个 clip 首尾相接（recipe：Hard cut） | 两边现成 |
| `CUT.JUMP` | 跳切 | 同机位、同主体、同背景、景别不变，时间被跳过一段，人物姿态突然变了。 | 0.1 / 0.0 / 0.1 | 同一素材两段 <Sequence>，trimBefore 不同 | 同一素材两个 clip，data-media-start 不同（recipe：Split/splice） | 两边现成 |
| `CUT.SCALE` | 景别突变 | 同一主体、同一背景，一帧之内景别变了（突然推近或拉远）；不管是两台机器、后期放大，还是跳切同时推近，都算这一种。 | 13.7 / 9.3 / 14.2 | 同一素材下一段加 scale（或换另一路机位）；要跳时间就同时改 trimBefore | recipe：Zoom/punch，配合 Split/splice | 两边现成 |
| `CUT.ANGLE` | 换角度 | 同一时刻、同一场景，拍摄角度明显变了（正面换侧面、换高度），不只是远近变化；多机位。 | 0.1 / 1.0 / 2.0 | 两路素材按时间码同步，<Series> 交替 | 两个 media clip，data-media-start 对齐同一时刻 | 靠素材 |
| `CUT.MATCH` | 匹配剪辑 | 前后内容不同，但主体的轮廓、位置、颜色或构图刻意对齐。 | 0.0 / 0.2 / 0.0 | 无现成；靠素材对位后相邻 <Sequence> | registry 有 match-cut / text-match-cut / type-match-cut（图形向） | 靠素材 |
| `CUT.ACTION` | 动作剪辑 | 一个运动（滚动、挥手、转身）跨过切点继续，方向和速度接得上。 | 0.0 / 0.1 / 0.1 | 无现成；切点放在两段素材运动中段 | 无现成；同上 | 靠素材 |
| `CUT.OTHER` | 其他切 | 是切，但不属于以上任何一种。 | 1.6 / 1.8 / 0.8 |  |  | 都没有 |

## TRN 转场

主画面换镜头，但中间有一段可见的过渡（多于 1 帧）。

| ID | 名称 | 怎么认 | 用量 | Remotion | HyperFrames | 现成度 |
|---|---|---|---|---|---|---|
| `TRN.DISSOLVE` | 叠化 | 两个画面半透明重叠，一个渐隐一个渐显。 | 6.3 / 5.3 / 1.2 | @remotion/transitions fade() | Crossfade / Blur Crossfade | 两边现成 |
| `TRN.DIP` | 过黑过白 | 先暗到全黑（或亮到全白）再出新画面，中间有纯色帧。 | 0.9 / 5.7 / 2.8 | 自建（纯色 AbsoluteFill + 两段 fade） | Color Dip | 两边现成 |
| `TRN.FLASH` | 闪白 | 2–6 帧过曝白闪，随后已是新画面。 | 0.5 / 0.3 / 0.2 | pushCut（缩放 + 闪白）或自建白层 | flash-through-white（shader）/ Overexposure Burn | 两边现成 |
| `TRN.SLIDE` | 推移 | 新画面从一侧推进来，旧画面被挤出去，边界清楚。 | 1.5 / 4.3 / 0.5 | slide({direction}) | Push Slide / Vertical Push / Elastic Push / Squeeze | 两边现成 |
| `TRN.WIPE` | 划像 | 一条边界（直线、时钟指针、圆、菱形、百叶）扫过，扫过处换成新画面。 | 0.2 / 1.2 / 0.4 | wipe() / clockWipe() / iris() | Clock Wipe / Circle Iris / Diamond Iris / Diagonal Split / Blinds / directional-wipe | 两边现成 |
| `TRN.ZOOM` | 缩放穿越 | 画面猛推进或拉出，带放射状模糊，模糊中换成新画面。 | 1.5 / 5.3 / 1.1 | crossZoom / zoomBlur / zoomInOut / dreamyZoom（WebGL presentation） | Zoom Through / Zoom Out / cinematic-zoom（shader）/ zoom-through-transition | 两边现成 |
| `TRN.SCREEN` | 屏中屏 | 画面推进某块屏幕或画框变成全屏，或从全屏拉出，露出它原来是设备屏幕里的内容；也包括屏幕里的物体跑出屏幕进入实拍空间（或反过来）。 | 0.6 / 4.5 / 0.8 | 自建（设备框里嵌 <OffthreadVideo>，缩放平移到全屏） | device-surface-showcase / zoom-out-workspace-reveal 可改 | 要改 |
| `TRN.OCCLUDE` | 遮挡转场 | 前景物体或人从镜头前掠过，挡满画面的瞬间换成新镜头。 | 1.0 / 1.4 / 1.4 | 无现成（需要逐帧遮罩）；可用 clip-path 近似 | 无现成（同上） | 要改 |
| `TRN.WHIP` | 甩镜 | 高速横移带强烈运动模糊，模糊中换镜头。 | 0.2 / 0.3 / 0.4 | linearBlur / blurSlide（WebGL presentation） | whip-pan（shader）/ whip-pan-cut | 两边现成 |
| `TRN.MORPH` | 形变 | 一个形状或卡片连续变形成下一个画面里的形状。 | 0.1 / 1.6 / 0.1 | 自建（@remotion/paths interpolatePath） | Morph Circle / morph-swap / card-morph-anchor / cross-warp-morph | 两边现成 |
| `TRN.GLITCH` | 故障色散 | 红绿蓝通道错开、横向错位、扫描线，持续很短。 | 0.2 / 0.3 / 0.2 | 自建（@remotion/effects 未装） | Glitch / Chromatic Aberration / VHS Tape / glitch（shader） | 两边现成 |
| `TRN.LIGHT` | 光效烧片 | 漏光、过曝光斑或胶片烧穿的效果覆盖画面后换镜头。 | 0.1 / 0.1 / 0.2 | filmBurn（WebGL presentation） | Light Leak / Film Burn / Overexposure Burn / light-leak（shader） | 两边现成 |
| `TRN.BLUR` | 失焦过渡 | 旧画面虚掉，新画面从虚到实。 | 0.4 / 1.7 / 0.1 | blurSlide / CSS blur 自建 | Blur Crossfade / Focus Pull / Blur Through / Directional Blur | 两边现成 |
| `TRN.FLIP` | 翻转翻页 | 画面像卡片或书页一样做 3D 翻转。 | 0.1 / 0.4 / 0.1 | flip() / bookFlip | 3D Card Flip / page-slide | 两边现成 |
| `TRN.SHAPE` | 色块遮盖 | 色块、格子或图形铺满画面再撤开，撤开后是新画面。 | 0.8 / 1.3 / 0.2 | 自建（@remotion/shapes） | Staggered Color Blocks / Grid Dissolve / grid-pixelate-wipe | 两边现成 |
| `TRN.BRIDGE` | 符号桥接 | 两段之间插一段很短的、和内容相关的符号或图标动画（如美元符号），下一镜在它结束前进来。 | 0.4 / 0.8 / 0.1 | 自建短动画 + 叠化 | 自建短动画 + Crossfade | 要改 |
| `TRN.OTHER` | 其他转场 | 有过渡，但不属于以上任何一种。 | 2.0 / 4.1 / 1.1 |  |  | 都没有 |

## CAM 后期运镜

不换镜头，作用层在连续多帧里缩放、平移、旋转或抖动（后期做的，不是素材自带运镜）。一帧之内完成的突变归 CUT.SCALE。

| ID | 名称 | 怎么认 | 用量 | Remotion | HyperFrames | 现成度 |
|---|---|---|---|---|---|---|
| `CAM.PUSH` | 缓推 | 画面在数秒内持续缓慢放大（含 Ken Burns 推）。 | 0.5 / 2.3 / 0.4 | interpolate(frame, [0, d], [1, 1.08]) 驱动 scale | recipe：Pan/Ken Burns / push-in / drift-hold | 两边现成 |
| `CAM.PULL` | 退开 | 画面持续缩小，露出更大的范围（讲完局部退回全图）。 | 0.2 / 2.0 / 0.4 | interpolate 驱动 scale 变小 | pull-back-reveal / parallax-unzoom | 两边现成 |
| `CAM.PAN` | 平移 | 视点在一张大图、长截图或图表上横移或竖移。 | 2.7 / 7.5 / 0.8 | interpolate 驱动 translate | pan-stations / spatial-pan-stations（blueprint） | 两边现成 |
| `CAM.FOCUS` | 定点推近 | 快速放大并移向一个具体目标（搜索栏、曲线某段、某个节点），到位后停住。 | 1.2 / 2.2 / 0.6 | scale + translate 到目标坐标，spring 缓动 | coordinate-target-zoom（rule）/ ui-focus-zoom | 两边现成 |
| `CAM.TRACK` | 跟随 | 视点跟着光标或运动物体走。 | 0.0 / 1.2 / 0.8 | 自建（需要轨迹数据） | camera-cursor-tracking（rule） | 两边现成 |
| `CAM.SHAKE` | 震屏 | 画面短促抖动，常配重音。 | 0.1 / 0.0 / 0.1 | @remotion/noise noise2D 驱动位移 | camera-shake（9 种） | 两边现成 |
| `CAM.PULSE` | 脉冲回弹 | 画面随重音快速放大再弹回。 | 0.0 / 0.0 / 0.0 | spring() | beat-accent / beat-pulse-background / spring-pop-entrance | 两边现成 |
| `CAM.ROTATE` | 旋转倾斜 | 画面绕中心转动或倾斜。 | 0.3 / 0.9 / 0.8 | interpolate 驱动 rotate | GSAP rotation | 两边现成 |
| `CAM.PERSPECTIVE` | 透视倾斜 | 平面内容（网页、截图）做 3D 透视转动，像一张纸被转了个角度。 | 1.4 / 0.8 / 0.2 | CSS 3D transform（perspective + rotateY） | split-tilt-cards / 3d-page-scroll（rule） | 两边现成 |
| `CAM.PARALLAX` | 2.5D 视差 | 一张静态图被分成前后几层，移动时前景比背景动得多。 | 0.0 / 0.0 / 0.0 | 多层 <Img> 不同速度（需先抠图分层） | parallax-zoom / depth-parallax | 两边现成 |
| `CAM.OTHER` | 其他运镜 | 不换镜头的整体运动，但不属于以上任何一种。 | 0.1 / 2.6 / 0.4 |  |  | 都没有 |

## LAY 版式

画面的分区方式变了（全屏 / 小窗 / 并排 / 卡片……）。

| ID | 名称 | 怎么认 | 用量 | Remotion | HyperFrames | 现成度 |
|---|---|---|---|---|---|---|
| `LAY.FULL` | 回到全屏 | 从多块画面回到一个画面占满全屏。 | 0.0 / 0.0 / 0.0 | 去掉布局容器 | 去掉布局容器 | 两边现成 |
| `LAY.PIP` | 画中画 | 一个小窗（圆形头像窗或矩形人像框）叠在主画面上。 | 0.0 / 0.0 / 0.0 | kelip <Pip> | 自建（定位 + border-radius） | 两边现成 |
| `LAY.SPLIT` | 并排对比 | 两个画面左右或上下并排。 | 0.0 / 0.0 / 0.0 | flex 布局 | comparison-split（blueprint）/ before-after-wipe | 两边现成 |
| `LAY.GRID` | 宫格 | 三格及以上的网格同时显示。 | 0.0 / 0.0 / 0.0 | grid 布局 | mk-placeholder-grid / grid-card-assemble | 两边现成 |
| `LAY.CARD` | 卡片浮层 | 新内容以带阴影的卡片浮在旧画面前方，旧画面还看得见。 | 0.0 / 0.0 / 0.0 | 自建 | grid-card-assemble / device-surface-showcase 可改 | 两边现成 |
| `LAY.RECEDE` | 退位让位 | 旧内容缩小、侧移（常带透视）给新内容腾出位置，但不消失。 | 0.0 / 0.0 / 0.0 | 自建 transform | zoom-out-workspace-reveal / anchored-layout-expand | 两边现成 |
| `LAY.DEVICE` | 设备框 | 内容被放进手机、电脑或窗口外框里展示。 | 0.0 / 0.0 / 0.0 | 自建 | device-surface-showcase（blueprint） | 两边现成 |
| `LAY.CUTOUT` | 抠像合成 | 人物或产品被抠出来，叠在图形或新背景上（含字在人后）。 | 0.0 / 0.0 / 0.0 | 需预先抠好的透明视频 | hyperframes remove-background（text-behind-subject） | 仅 HyperFrames |
| `LAY.OTHER` | 其他版式 | 分区方式变了，但不属于以上任何一种。 | 0.0 / 0.0 / 0.0 |  |  | 都没有 |

## TXT 文字

剪辑师后期加上去的文字元素出现、变化或消失。素材画面里本来就有的字不算（新闻截图上的标题、手机屏幕里的界面文字、实拍里的招牌）；逐句字幕正常翻页不算事件，只在字幕样式变时记一次。

| ID | 名称 | 怎么认 | 用量 | Remotion | HyperFrames | 现成度 |
|---|---|---|---|---|---|---|
| `TXT.SUBTITLE` | 字幕样式 | 底部逐句字幕的样式变了（位置、字号、颜色、描边）。 | 0.1 / 0.0 / 0.0 | kelip <Captions> / @remotion/captions | caption-* 15 种 | 两边现成 |
| `TXT.KEYWORD` | 关键词强调 | 正说到的那个词以大字、变色或放大出现，和口播同步。 | 5.6 / 1.9 / 0.2 | kelip at("关键词") + <Pop> | kinetic-center-build / kinetic-beat-slam / asr-keyword-glow / caption-editorial-emphasis | 两边现成 |
| `TXT.BIGTYPE` | 背景巨字 | 占半屏以上的超大字放在人物或图表后面，常半透明，像背景水印。 | 3.6 / 1.3 / 0.3 | 自建（大号文字层放在内容层下） | 3d-text-depth-layers（rule）/ remove-background 做字在人后 | 两边现成 |
| `TXT.NUMBER` | 数字强调 | 数字单独弹出，或从一个值滚动到另一个值。 | 6.4 / 7.7 / 1.5 | interpolate 数值 + 格式化 | count-up / number-wheel / slot-machine-roll / counting-dynamic-scale / dataviz-countup | 两边现成 |
| `TXT.LABEL` | 标注文字 | 贴着某个对象的名称或数值标签，可能带引线。 | 8.5 / 7.0 / 2.1 | 自建 + @remotion/shapes Callout | vox-annotate / lt-*（lower third 11 种） | 两边现成 |
| `TXT.DEFINE` | 名词解释卡 | 说到一个术语、工具或概念时，画面上出现一张带这个词（常配英文或小字释义）的卡片，主讲人或主画面还在，讲完换下一张或撤走。 | 12.4 / 0.4 / 0.2 | 自建卡片组件（词条 + 小字 + 入场） | 自建；talkcraft 有 info-term-card 可参考（非商业许可） | 要改 |
| `TXT.TITLE` | 标题章节卡 | 段落标题或章节名单独成卡出现。 | 7.0 / 0.8 / 1.2 | 自建 | titlecard-reveal（blueprint） | 两边现成 |
| `TXT.LIST` | 要点逐条 | 几条要点按口播顺序一条条出现。 | 6.3 / 0.8 / 0.0 | 自建（按 at() 时间错开） | line-by-line-slide / discrete-text-sequence | 两边现成 |
| `TXT.QUOTE` | 引语卡 | 某人原话、推文或声明以引用格式出现。 | 0.5 / 1.3 / 0.2 | 自建 | 社媒卡片类 registry 组件 | 两边现成 |
| `TXT.ASIDE` | 吐槽小字 | 画面角落出现补充说明、吐槽或画外音式的小字。 | 0.2 / 0.3 / 0.1 | kelip <Pop> | 任一文字入场效果 | 两边现成 |
| `TXT.SOURCE` | 来源注释 | 角落的小号来源、出处或免责声明。 | 0.0 / 2.1 / 1.8 | 静态文字层 | 静态文字层 | 两边现成 |
| `TXT.LOWER_THIRD` | 人名条 | 画面下方三分之一处的人名或身份条。 | 1.2 / 0.4 / 1.6 | 自建 | lt-*（11 种） | 两边现成 |
| `TXT.OTHER` | 其他文字 | 文字事件，但不属于以上任何一种。 | 53.0 / 32.2 / 14.0 |  |  | 都没有 |

## GFX 图形

剪辑师后期加上去的图表、示意图、地图、标记、图标等图形元素出现或变化。素材里本来就有的界面、图表、标识不算。

| ID | 名称 | 怎么认 | 用量 | Remotion | HyperFrames | 现成度 |
|---|---|---|---|---|---|---|
| `GFX.CHART` | 图表 | 曲线被画出、柱子长高、坐标范围切换。 | 11.5 / 7.6 / 1.1 | SVG + @remotion/paths evolvePath | data-chart / chart-story / mk-line-graph / bar-chart-race / stat-bars-and-fills | 两边现成 |
| `GFX.MAP` | 地图 | 地图出现、推近某地、高亮区域或画出路线。 | 4.6 / 0.8 / 0.0 | remotion-maps skill（库未装） | world-map / us-map* / nyc-paris-flight | 两边现成 |
| `GFX.DIAGRAM` | 示意图 | 方框、箭头、层级条带或关系网组成的解释图。 | 7.3 / 1.3 / 0.2 | @remotion/shapes + @remotion/paths | constellation-hub / svg-path-draw（rule） | 两边现成 |
| `GFX.BUILD` | 分步揭示 | 同一张图上的对象、关系、标签按口播顺序一步步出现，前面的保留。 | 12.0 / 3.2 / 0.4 | 各元素按 at() 时间错开入场 | 各元素独立 data-start | 两边现成 |
| `GFX.DIM` | 压暗旁支 | 已讲完或无关的部分降亮度或降饱和，当前部分保持亮。 | 3.1 / 0.4 / 0.1 | opacity / filter 插值 | GSAP opacity / filter | 两边现成 |
| `GFX.HIGHLIGHT` | 标记强调 | 圈、框、下划线、箭头或荧光笔扫过某处。 | 5.8 / 11.1 / 2.0 | 自建（@remotion/shapes + evolvePath；rough-notation 未装） | hw-callout-circle / hw-arrow / hw-underline / marker-highlight / yt-circle-pointer | 两边现成 |
| `GFX.MOVE` | 元素转移 | 一个标签或图标从一个对象移动到另一个对象，表示传递。 | 0.1 / 0.1 / 0.0 | interpolate 位置 | GSAP 位移 | 两边现成 |
| `GFX.TIMELINE` | 时间轴 | 横向或纵向时间轴，节点按时间出现。 | 2.6 / 0.3 / 0.1 | 自建 | beat-timeline / 自建 | 两边现成 |
| `GFX.ICON` | 图标贴纸 | 小图标、emoji、贴纸弹出。 | 1.9 / 2.7 / 1.2 | 自建 + spring | svg-icon-enrichment / caption-emoji-pop | 两边现成 |
| `GFX.UI` | 界面演示 | 模拟软件界面、光标点击、输入框打字。 | 1.4 / 3.5 / 1.6 | 自建 | cursor-ui-demo / prompt-type-submit-generate / cursor-click-ripple | 两边现成 |
| `GFX.MAGNIFY` | 局部放大窗 | 主画面基本不动，某一局部的放大副本出现在旁边的圆形或方形小窗里，常带框、连线或箭头指回原处。 | 0.1 / 0.8 / 0.3 | 自建（同一素材两层：原画面 + 裁切放大的圆形遮罩层） | 自建；talkcraft 的 magnifier-detail / pip-zoom-box 可参考 | 要改 |
| `GFX.SPEC` | 参数信息卡 | 一张有多个字段的结构化卡片或表格（产品图、名称、参数、价格、销量等）出现，字段逐项填入或逐行高亮。 | 4.1 / 2.6 / 1.7 | 自建表格 / 卡片组件 | 自建；shotcraft 的 product-card-progressive-assemble 可参考 | 要改 |
| `GFX.TRACKED` | 实拍跟踪图形 | 图形或文字贴在实拍的三维空间里，跟着镜头运动产生透视变化。 | 0.0 / 1.3 / 0.2 | 无（需要摄像机跟踪数据） | 无（同上） | 都没有 |
| `GFX.3D` | 3D 模型 | 三维模型旋转、拆解或飞入。 | 0.4 / 4.4 / 0.3 | @remotion/three（未装） | 3d-camera-flight（rule）/ Three.js adapter | 两边现成 |
| `GFX.PROGRESS` | 进度导航 | 章节进度条或目录导航在边上更新。 | 0.5 / 0.0 / 0.1 | 自建 | 自建 | 两边现成 |
| `GFX.SILHOUETTE` | 悬念剪影 | 还没点名的人或物先用剪影、黑影或无脸占位形象出现，制造悬念，之后才揭晓。 | 0.2 / 0.2 / 0.0 | 自建（SVG 剪影 + 发光五官，opacity 闪烁） | 自建 | 要改 |
| `GFX.OTHER` | 其他图形 | 图形事件，但不属于以上任何一种。 | 43.9 / 25.1 / 9.5 |  |  | 都没有 |

## TIME 时间

素材的播放速度或方向变了。

| ID | 名称 | 怎么认 | 用量 | Remotion | HyperFrames | 现成度 |
|---|---|---|---|---|---|---|
| `TIME.FREEZE` | 定格 | 画面突然静止不动，声音继续。 | 0.0 / 0.0 / 0.0 | <Freeze frame={n}> | beat-freeze-cut / freeze-frame-dressing（需先导出静帧） | 两边现成 |
| `TIME.SLOW` | 慢放 | 运动明显比真实速度慢（升格）。 | 0.0 / 0.0 / 0.3 | playbackRate < 1 | data-playback-rate < 1 | 两边现成 |
| `TIME.FAST` | 快放 | 运动明显加速或延时摄影。 | 0.0 / 0.0 / 0.0 | playbackRate > 1 | data-playback-rate > 1 | 两边现成 |
| `TIME.RAMP` | 变速 | 同一镜头里速度从快到慢或从慢到快连续变化。 | 0.0 / 0.0 / 0.0 | 无（只支持恒定速率） | data-automation 的 rate 轨 | 仅 HyperFrames |
| `TIME.REVERSE` | 倒放 | 动作倒着走（倒带效果）。 | 0.0 / 0.0 / 0.0 | 无（ffmpeg 预先倒放） | 无（同上） | 都没有 |
| `TIME.REPEAT` | 重复回放 | 同一个瞬间连续出现两三次。 | 0.0 / 0.0 / 0.0 | 同一 trim 的两个 <Sequence> | 复制 clip（recipe：Duplicate） | 两边现成 |
| `TIME.STOP_MOTION` | 抽帧定格动画 | 动作一卡一卡的，帧率明显降低。 | 0.0 / 0.0 / 0.0 | interpolate 的 posterize | stop-motion-cadence | 两边现成 |
| `TIME.OTHER` | 其他时间 | 速度或方向变了，但不属于以上任何一种。 | 0.0 / 0.0 / 0.0 |  |  | 都没有 |

## FX 画面效果

画面质感、调色或光效变了，但镜头和版式没变。

| ID | 名称 | 怎么认 | 用量 | Remotion | HyperFrames | 现成度 |
|---|---|---|---|---|---|---|
| `FX.GRADE` | 调色变化 | 突然变黑白、去色或整体偏色。 | 7.1 / 4.0 / 0.9 | CSS filter | data-color-grading | 两边现成 |
| `FX.BLUR` | 虚化 | 整个或背景部分被虚化，用来衬托前景。 | 2.3 / 4.1 / 0.9 | CSS blur | depth-of-field-blur（rule）/ CSS blur | 两边现成 |
| `FX.VIGNETTE` | 暗角聚光 | 四周变暗，只留中间一块亮。 | 2.2 / 0.4 / 0.5 | radial-gradient 遮罩 | vignette | 两边现成 |
| `FX.GLITCH` | 故障质感 | 持续的色散、错位、雪花（不是转场）。 | 0.4 / 0.3 / 0.4 | 自建 | chromatic-glitch（rule）/ Glitch | 两边现成 |
| `FX.RETRO` | 复古质感 | VHS、胶片颗粒、老电视、半调网点。 | 5.9 / 1.6 / 0.6 | 自建 | media-use 处理配方（VHS Playback / 8mm / CRT）/ grain-overlay | 仅 HyperFrames |
| `FX.LIGHT` | 光效 | 镜头光晕、漏光、辉光叠在画面上。 | 1.5 / 4.9 / 1.6 | @remotion/effects light-leak（未装） | organic-light-leak-overlay / ambient-glow-bloom | 两边现成 |
| `FX.GHOST` | 残影重影 | 运动物体后面拖着几个半透明副本。 | 0.0 / 0.0 / 0.1 | 自建（多副本错帧叠加） | echo-trail / motion-blur-streak | 两边现成 |
| `FX.LETTERBOX` | 遮幅变化 | 上下黑边出现或消失（宽银幕感切换），或画面四周出现一圈粗色边框、边框颜色突然改变。 | 1.9 / 1.7 / 1.2 | 黑条 AbsoluteFill 插值 | 黑条元素插值 | 两边现成 |
| `FX.FLICKER` | 持续闪烁 | 画面或某个元素在一段时间里反复快速闪烁、抖动或明暗跳变（不是一次性的闪白转场）。 | 0.0 / 0.0 / 0.0 | 自建（按帧 random() 驱动 opacity / 位移，或 @remotion/noise） | chromatic-glitch / Glitch 可改 | 要改 |
| `FX.BACKDROP` | 动态底纹 | 背景层是持续运动的装饰纹理（流动粒子、光波、点阵、渐变流动），前景的字或卡片不动。 | 1.8 / 0.8 / 0.0 | 自建（canvas / SVG 噪声动画层） | ambient-glow-bloom / sine-wave-loop 可改 | 要改 |
| `FX.SPEEDLINES` | 漫画冲击线 | 主体四周叠一圈放射状的漫画速度线或集中线，持续一两秒，用来强调这一刻。 | 0.4 / 0.6 / 0.0 | 自建（SVG 放射线 + 随机抖动） | particle-burst / motion-blur-streak 可改 | 要改 |
| `FX.OTHER` | 其他效果 | 画面效果变化，但不属于以上任何一种。 | 21.4 / 22.9 / 6.3 |  |  | 都没有 |

## AUD 声音

音乐和音效事件。Decisions API 不收音频，这一族全部由音频信号检测 + 音频分类模型给出。

| ID | 名称 | 怎么认 | 用量 | Remotion | HyperFrames | 现成度 |
|---|---|---|---|---|---|---|
| `AUD.MUSIC_IN` | 音乐进 | 伴奏从无到有 | 0.0 / 0.0 / 0.0 | <Audio> + volume 插值 | volume 自动化轨 | 两边现成 |
| `AUD.MUSIC_OUT` | 音乐渐出 | 伴奏逐渐消失 | 0.0 / 0.0 / 0.0 | <Audio> volume 回调 | volume 自动化轨 | 两边现成 |
| `AUD.MUSIC_STOP` | 音乐骤停 | 伴奏在 0.25 s 内掉 20 dB 以上并保持 | 0.0 / 0.0 / 0.0 | 截断 <Audio> | 截断 clip | 两边现成 |
| `AUD.MUSIC_SWITCH` | 换曲 | 伴奏的调性或节奏突然换成另一首 | 0.0 / 0.0 / 0.0 | 两段 <Audio> | 两个音频 clip | 两边现成 |
| `AUD.MUSIC_HIT` | 音乐重拍 | 伴奏重拍或 drop 正好落在画面变化上 | 0.0 / 0.0 / 0.0 | 按节拍表对齐 | hyperframes beats 生成节拍表 | 两边现成 |
| `AUD.DUCK` | 人声闪避 | 有人声时伴奏被压低（持续状态） | 0.0 / 0.0 / 0.0 | volume 回调自写 | audio-duck.mjs / data-fx-carve | 仅 HyperFrames |
| `AUD.SFX_WHOOSH` | 嗖声 | 伴随运动或转场的风声 | 0.0 / 0.0 / 0.0 | sfx.md 远程音效 whoosh/whip | media-use sfx whoosh / whoosh-cinematic | 两边现成 |
| `AUD.SFX_IMPACT` | 重击 | 低频撞击或爆点 | 0.0 / 0.0 / 0.0 | sfx.md vine-boom 等 | impact-bass-1/2 | 两边现成 |
| `AUD.SFX_POP` | 弹出提示音 | 文字或图标出现时的 pop、click、叮 | 0.0 / 0.0 / 0.0 | sfx.md | pop / click / ping / chime | 两边现成 |
| `AUD.SFX_RISER` | 上升铺垫 | 越来越高越来越响的铺垫音 | 0.0 / 0.0 / 0.0 | sfx.md | riser | 两边现成 |
| `AUD.SFX_COMIC` | 梗音效 | 罐头笑声、搓碟、卡通音 | 0.0 / 0.0 / 0.0 | sfx.md record-scratch 等 | Openverse 检索 | 两边现成 |
| `AUD.SFX_FOLEY` | 拟音 | 快门、键盘、翻页等被刻意放大的实物声 | 0.0 / 0.0 / 0.0 | 自备素材 | typing / key-press | 要改 |
| `AUD.SILENCE` | 全静音 | 人声和伴奏同时消失 | 0.0 / 0.0 / 0.0 | 空白段 | 空白段 | 两边现成 |
| `AUD.VOICE_FX` | 人声处理 | 回声、电话音、喇叭音 | 0.0 / 0.0 / 0.0 | 无（需预处理） | telephone / radio-am / megaphone 预设 | 仅 HyperFrames |
