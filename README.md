# 手机壁纸创作与发布

less 静态与实况壁纸采用极简暗黑风格，以纯黑背景和中性灰阶呈现多样的留白与光影。生成提示词按[品牌方向](workflows/common/Brand.md#视觉与命名)写明黑白灰阶与构图要求。

从参考素材或一句创作意向开始，制作壁纸、设备样机宣传图和小红书发布文案。静态创作与实况制作各自启动、建组、验收和归档。

**[快速开始](#快速开始) · [交付内容](#交付内容) · [制作流程](#制作流程) · [样机展示](#样机展示) · [环境配置](#环境配置) · [项目结构](#项目结构) · [文档导航](#文档导航)**

| 交付类型 | 支持设备 | 成品格式 |
| --- | --- | --- |
| [实况壁纸](#实况壁纸) | iPhone | LIVP |
| [静态壁纸](#静态壁纸) | iPhone、iPad、MacBook | PNG |

<a name="2-核心能力"></a>

**核心能力**

- **原创设计**。从参考图或意向提炼主题，支持系列创作、独立构图与多设备适配。
- **[静态高清处理](#静态高清处理)**。支持目标尺寸程序化绘制、按需调用 Blender Cycles，以及单件和批量导出的 AI 超分与 Lanczos 原像素对照。
- **实况制作**。设计亮屏动作、预览母版并封装 LIVP，也支持[手动取帧、替换高清封面和检测文件](script/livp/README.md)。
- **宣传与发布准备**。使用已验收的样机合成展示图。静态和实况宣传图自动使用锁屏日期署名或按固定配置添加微型版权水印（[静态](workflows/static/cover.md#宣传图水印)／[实况](workflows/live/cover.md#宣传图水印)），小红书样机右下角自动显示作品编号（[静态](workflows/static/cover.md#作品编号)／[实况](workflows/live/cover.md#作品编号)），付费成品保持纯净。整理上传顺序、标题、文案和来源记录。

<a name="1-快速开始"></a>

## 快速开始

**[素材预处理入口](preprocessing/README.md)**（可选）。默认追求商业级、旗舰级视觉品质，可评估、增强、重构或独立创作。P01 至 P05 逐阶段确认，按实际效果验收。

**制作壁纸**。首次使用先完成[环境配置](#环境配置)。展开对应场景，复制指令并修改示例值，发送到项目会话。新作默认遵循 [less 品牌视觉规范](workflows/common/Brand.md#视觉与命名)，无需重复填写风格和配色。可选填「创作要求」，只写本组特有的想法或限制。

新组编号见 [作品组管理](AGENTS.md#作品组管理)。例如 12 月 21 日静态首组为 `S1221a`，实况首组为 `L1221a`。恢复时沿用原路径和编号。

### 实况壁纸

<a name="用参考素材新建"></a>

<details open>
<summary><strong>用参考素材新建</strong></summary>

修改编号、数量和素材路径。

```text
启动实况壁纸制作流程。
作品编号：L1221a
数量：1
参考素材：inbox/参考图.jpg

根据素材提炼主题，设计原创壁纸和亮屏动效。
按 workflows/live/Workflow.md 执行。
```

<a name="实况视频参考素材"></a>

**使用 MP4 视频作为参考**

- 优先提供原始竖屏 SDR MP4，`9:16` 即可。推荐原生 Full HD（1080 × 1920）或更高。需要较大裁切、斜侧透视或保留更多静帧细节时，优先选原生 2K 或 4K，并以文件的实际像素为准。720 × 1280 可作为参考。已经压缩或放大的版本，优先换回原档。选材时对照原像素下的细线、暗部渐变和连续帧，分别标明原生与放大后的尺寸。
- 普通水流等连续动作使用原生 30 fps 即可。快速飞溅或计划慢动作时优先选原生 60 fps。选机位固定、对焦清晰、曝光稳定的片段，保留高光和暗部纹理，主体四周留裁切空间，上方尽量干净。画面有明显抖动、失焦、频闪或压缩块时，优先换一段清晰原片。
- 优先写出想用的约 3 秒的**起止时间**，例如 `00:06–00:09`。保留完整原片即可。明确时间段能减少无关画面的读取与分析，通常比让我从全片挑选一段消耗更少的上下文。

```text
启动实况壁纸制作流程。
作品编号：L1221a
数量：1
参考素材：inbox/参考视频.mp4
使用片段：00:06–00:09（3 秒）

保留指定片段的动作，根据素材设计符合品牌风格的壁纸和亮屏动效。
按 workflows/live/Workflow.md 执行。
```

</details>

<a name="用创作意向新建"></a>

<details>
<summary><strong>用创作意向新建</strong></summary>

修改编号、数量和创作意向，无需准备参考图。

```text
启动实况壁纸制作流程。
作品编号：L1221a
数量：1
创作意向：一道白色折射光掠过黑色玻璃，最后停在玻璃边缘。

根据创作意向设计壁纸和亮屏动效，按 workflows/live/Workflow.md 执行。
```

</details>

<a name="继续实况制作"></a>

<details>
<summary><strong>继续实况制作</strong></summary>

已有实况制作记录时，只改作品组路径。

```text
恢复实况壁纸制作流程。
作品组：sets/live/2026-12-20_弦影_L1220a

读取作品记录，按 workflows/live/Workflow.md 从上次未完成的阶段继续。
```

</details>

### 静态壁纸

<details>
<summary><strong>用参考素材新建</strong></summary>

修改编号、数量和素材路径。

```text
启动静态壁纸创作流程。
作品编号：S1221a
数量：1
目标设备：默认
交付规格：默认
参考素材：inbox/参考图.jpg、inbox/prompt.md
发布平台：小红书

根据素材提炼主题，设计原创壁纸。
按 workflows/static/Workflow.md 执行。
```

</details>

<details>
<summary><strong>用创作意向新建</strong></summary>

修改编号、数量和创作意向，无需准备参考图。

```text
启动静态壁纸创作流程。
作品编号：S1221a
数量：1
目标设备：默认
交付规格：默认
创作意向：一道白色折射光掠过黑色玻璃，最后停在玻璃边缘。
发布平台：小红书

根据创作意向设计原创壁纸，按 workflows/static/Workflow.md 执行。
```

</details>

<details>
<summary><strong>自定义设备与交付规格</strong></summary>

示例仅制作全面屏 iPhone 和 MacBook。按需修改设备、规格和素材。

```text
启动静态壁纸创作流程。
作品编号：S1221a
数量：1
目标设备：iPhone 通用版、MacBook 通用横版
交付规格：iPhone 通用版 8K 全面屏版、MacBook 通用横版 3840 × 2400
参考素材：inbox/参考图.jpg、inbox/prompt.md
发布平台：小红书

根据素材提炼主题，设计原创壁纸。
按 workflows/static/Workflow.md 执行。
```

自选设备后，规格仍填「默认」时，手机和 iPad 各取 4K，MacBook 按型号取固定尺寸。手机和 iPad 也可选 8K 或双规格。详见[交付规格](#交付规格)。

</details>

<details>
<summary><strong>继续静态制作</strong></summary>

只改作品组路径。

```text
恢复静态壁纸创作流程。
作品组：sets/static/2026-12-20_弦影_S1220a

读取作品记录，按 workflows/static/Workflow.md 从上次未完成的阶段继续。
```

</details>

<a name="5-成品与归档"></a>

## 交付内容

<a name="交付规格"></a>

### 实况壁纸成品

每件作品交付 **1 份 iPhone 锁屏 LIVP**，默认另做 **3 张小红书实况宣传图**（锁屏样机、无边框样机、全屏实况），按商品整理笔记与商品介绍。设备、规格和平台自动确定。

实况支持[五种自动动作预设](script/motion/锁屏参数.md#按观感选择自动取帧)，可按作品选择舒缓、自然、流畅有力量、强烈快速或爆发感。用 `playback` 指定节奏，仍支持手选帧和预排视频。

实况固定为 iPhone 通用竖屏。高清静帧为 2140 × 4630，锁屏动画默认 856 × 1852。在 `motion.json` 增加 `"lockSize": "886x1920"` 可选 886 × 1920。默认使用 159 帧兼容时间轴，还可选择 14、50 帧动作窗口。搭配 `"playback": "rise86"` 可用《烟升》C 的 180 帧、3 秒时间轴及 86 帧动作窗口。该组合已在 886 × 1920 真机亮屏验证，实际可见时长仍须逐件确认。用 `./script/live/runtime.ps1 live settings` 查看当前参数与计算时长。配置入口、字段含义、验证范围和待研究项见[锁屏参数](script/motion/锁屏参数.md)。母版、锁屏和宣传分别控制节奏。制作、取帧、封装及真机通过后的三张宣传批处理 `live promo-batch` 见[实况工具说明](script/livp/README.md)。用户确认实际发布后可[仅登记实况发布信息](script/livp/README.md#实际发布登记)。

### 静态壁纸成品

目标设备和交付规格均为「默认」时，每件交付 **5 张 PNG**，包括 iPhone 通用版 8K、iPhone Duo 闭合外屏 4K、iPad 横版 4K 和 8K、MacBook 通用横版。单件作品默认另做 6 张宣传图。

静态尺寸按宽 × 高列出，双规格同时交付 4K 和 8K。默认成品文件名见 [Workflow.md 阶段 04](workflows/static/Workflow.md#04制作与验收壁纸成品)。

| 静态目标 | 4K | 8K |
| --- | --- | --- |
| iPhone 通用版 | 2160 × 3840（9:16） | 4320 × 9360（9:19.5） |
| iPad 横版（4:3） | 4096 × 3072 | 8192 × 6144 |

iPhone 经典屏优先选 9:16，全面屏优先选 9:19.5。两档画幅不同。iPad 两档共用构图，铺满屏幕时可能裁切边缘。

#### iPhone Duo 专用壁纸

| 静态目标 | 4K | 8K |
| --- | --- | --- |
| iPhone Duo 闭合外屏（233:339） | 2796 × 4068 | 5592 × 8136 |
| iPhone Duo 展开内屏（313:445） | 2817 × 4005 | 5634 × 8010 |

可单选外屏、内屏或同时选择两者。两块屏幕都选双规格时，每件作品交付 4 张 PNG。

#### MacBook 横版壁纸

| 静态目标 | 固定尺寸 | 比例 |
| --- | --- | --- |
| MacBook 通用横版 | 3840 × 2400 | 16:10 |
| MacBook Pro 16 英寸专用版 | 6912 × 4468 | 1728:1117 |

默认使用通用横版。需要专用版时，在目标设备中写明「MacBook Pro 16 英寸」，也可同时选择两种画幅。

### 成品目录

以下路径相对于作品组目录。多件实况作品按作品名区分，宣传图按上传顺序连续编号。

| 类型 | 壁纸成品 | 小红书宣传图 |
| --- | --- | --- |
| 静态 | `wallpapers/` 下的 PNG | `publish/xhs/` 下的 1080 × 1440 PNG（默认） |
| 实况 | `wallpapers/iPhone_Live.livp` | `publish/xhs/live/` 下的 LIVP，例如 `01-封面.livp`、`02-弦影-无边框.livp`、`03-弦影-全屏.livp` |

发布时打开对应宣传图目录里的 `发布文案.md`，从「发布笔记」复制标题和正文，粘贴后在小红书手动添加与作品相关的实时热门话题。付费作品从「个人售卖」复制商品标题和商品介绍，免费作品从「免费领取」复制领取标题和领取详情。只上传按序编号的宣传图。旧作品未单独保存文案时，查看本组 `记录.md` 的平台发布章节。

根目录 `inbox/` 只放用户素材。组内 `.tmp/static/` 和 `.tmp/live/` 按需创建，暂停时保留。临时目录中的 PNG、JPG、JPEG、WebP、HEIC、MOV、MP4、LIVP 均按可删除文件处理，需要保留的候选须先归档。阶段 06 的 `finalize` 复用只读的 `verify-number` 核验小红书编号，归档通过后仅清理当前类型的临时媒体。遇到未知文件类型、链接或核验失败会停止，修正后可重试。详见发布归档（[静态](workflows/static/Workflow.md#发布归档)／[实况](workflows/live/Workflow.md#发布归档)）。

<details>
<summary>手动导出静态候选图（按需选用单条命令）</summary>

在项目根目录执行，替换作品组目录和原图名。默认输出至组内 `.tmp/static/`。

```powershell
./script/static/runtime.ps1 export "sets/static/[作品组]/wallpapers/横版原图.png" --target macbook-landscape
./script/static/runtime.ps1 export "sets/static/[作品组]/wallpapers/横版原图.png" --target macbook-pro-16
./script/static/runtime.ps1 export "sets/static/[作品组]/wallpapers/横屏原图.png" --target ipad-landscape --delivery dual
./script/static/runtime.ps1 export "sets/static/[作品组]/wallpapers/外屏原图.png" --target iphone-duo-outer --delivery dual
./script/static/runtime.ps1 export "sets/static/[作品组]/wallpapers/内屏原图.png" --target iphone-duo-inner --delivery dual
```

导出遇到同名候选文件会停止。确认要替换时，在命令末尾加 `--overwrite`。

</details>

<a name="3-生产流程"></a>

## 制作流程

静态流程按阶段记录本机 Codex Token 用量，主会话、执行和独评分别统计。查看[计量说明与报告位置](workflows/static/token.md)。

按各自的商业级视觉质量标准执行（[静态](workflows/static/quality.md)／[实况](workflows/live/quality.md)）。创作前明确视觉取舍与风险，提交前检查实际画面。用 `review` 生成四种临时检查视图（[静态](workflows/static/quality.md#四种视图)／[实况](workflows/live/quality.md#四种视图)），实况另查帧间变化与静帧衔接。主壁纸、实况动效和宣传封面须通过独立评审关卡（[静态](workflows/static/Workflow.md#独立评审关卡)／[实况](workflows/live/Workflow.md#独立评审关卡)）。评审先看画面，再核对已确认目标。自检与独立评审均达到商业级后才提交，原有人工确认节点保持不变。

| 阶段 | 主要产出 | 确认方式 |
| --- | --- | --- |
| 01 创作简报 | 静态四项简报或实况创作方案 | 创作方案 |
| 02 准备作品组 | 目录、素材与记录 | 自动完成 |
| 03 生成壁纸 | 主图、其他画幅或动效母版 | 分批确认画面或动效预览 |
| 04 制作成品 | PNG 或锁屏 LIVP | 静态自动验收，实况需真机确认 |
| 05 制作宣传图 | 静态总览及逐图原件，或实况预览及 LIVP | 整组宣传图 |
| 06 整理发布素材 | 上传清单、发布笔记与个人售卖商品文案 | 自动完成 |

静态简报包含作品与素材、原创方向、验收重点、交付摘要。默认交付在简报中只报总数，完整规格见工作流。

实况成品需在 iPhone 上确认相册播放、墙纸编辑器预览、实际亮屏及静帧衔接。宣传图确认后自动整理发布素材，由你完成外部发布。各阶段的确认与恢复方式见[静态工作流](workflows/static/Workflow.md)和[实况工作流](workflows/live/Workflow.md)。

<a name="4-设备样机宣传图"></a>

静态制作沿用一个用户会话。主 Agent 按[执行分工](workflows/static/Workflow.md#执行分工)分配复杂候选制作，亲自查看画面、选片和归档，独立评审与人工确认照常执行。

### 统一发布记录

静态与实况归档后，在当前作品组会话发送“已发布”即可同步组内记录和[发布记录](发布记录.md)。点击作品名称可查看原始记录。每组每平台一行，按时间倒序。仅登记已确认的发布，不上传、不扫描历史作品。

首次登记默认取当前本地时间，指定时间可说“已发布，昨天 18:30”。两个入口的 `--date` 均接受 `YYYY-MM-DD` 或 `"YYYY-MM-DD HH:mm"`。只提供日期时保留日期，之后可补充同日时刻。重复执行保留已有时间和链接，明确更正时使用 `--correct-time --date "2027-01-01 19:30"`。旧记录中的发布日期兼容读取，已发布但缺少时间的历史记录须补充实际日期。异常中断后可重试同一命令补齐总表，冲突时先核实两份记录。实况命令见[实际发布登记](script/livp/README.md#实际发布登记)。

### 静态发布登记

标准静态组完成归档且实际发布后，也可在项目根目录运行以下命令。

```powershell
./script/static/runtime.ps1 record-publication "sets/static/2026-12-20_弦影_S1220a" --platform xhs --date 2026-12-21 --url "https://example.com/post"
```

平台用 `xhs`（小红书）或 `douyin`（抖音）。链接可省略，后续用 `--url` 补录。时间和查重规则见[统一发布记录](#统一发布记录)。

### 静态批量制作

阶段 03B 的 `adapt-set`、阶段 04 的 `export-set` 和阶段 05 的 [`compose-set`](workflows/static/cover.md#阶段-05-静态固定设计) 由制作端按已确认内容调用，用户无需另填清单。常规运行在本组 `.tmp/static/` 新建独立目录，只输出候选、检查图和控制台记录草稿。PowerShell 7.3+ 传 JSON。加 `--summary` 只在结束时输出 JSON 摘要，包含耗时、批次目录及必要提示，失败返回非零退出码。失败时按报错核对该项，已生成的候选仍待验收。单件补做用原有 `export` 或 `compose`。

**原像素适配**。以下仅示例，坐标按当前图实测。每件作品一个对象，`source` 相对本组 `wallpapers/`，`anchor` 是原图锚点，`keep` 是须完整保留的原图矩形（左、上、右、下，右下不含）。目标值依次为画布宽、高、锚点新坐标 x、y。画布不超过简报对应目标尺寸，须等比例。仅支持黑底平移和裁切，裁去区域默认只允许全黑，可按实测显式指定 `tolerance` 为允许裁去的最高 RGB 通道值。先确认裁去部分没有有效纹理。

```powershell
$group = 'sets/static/[作品组]'
$adapt = '[{"source":"iPhone.png","anchor":[453,1076],"keep":[140,670,790,1410],"targets":{"iphone-duo-outer":[932,1356,455,864],"ipad-landscape":[1936,1452,1090,910],"macbook-landscape":[2016,1260,1280,650]}}]'
./script/static/runtime.ps1 adapt-set $group $adapt --summary
```

核对批次 `overview.png`、各目标的 `sheet.png`、原像素一致性及占位提示。重叠区精确核验只适用于原图与该次输出。保护框和界面均是预检依据，最终须看实际画面。

新作导出示例（PowerShell 7）。按作品顺序传 JSON 数组，每件按 `目标/档位` 指定 `[已验收原图, 检查点列表, 纯黑矩形列表]`。原图相对 `wallpapers/`，坐标按**该档成品像素**填写。示例位置仅演示格式，务必按实际焦点、风险区和纯背景替换，见[检查方法](workflows/static/quality.md#静态色彩检测)。

```powershell
$plan = @'
[{
  "standard/8k": ["手机.png", [[2160,5600]], [[20,20,120,120]]],
  "iphone-duo-outer/4k": ["外屏.png", [[1398,2400]], [[20,20,120,120]]],
  "ipad-landscape/4k": ["平板.png", [[2048,1800]], [[20,20,120,120]]],
  "ipad-landscape/8k": ["平板.png", [[4096,3600]], [[40,40,240,240]]],
  "macbook-landscape/4k": ["桌面.png", [[1920,1400]], [[20,20,120,120]]]
}]
'@
./script/static/runtime.ps1 export-set "sets/static/[作品组]" $plan
```

使用 PowerShell 7.3 及以上版本传 JSON。一次调用同步等待导出、按需超分、色检和检查图生成，逐项打印摘要。超过 4 倍默认只出基准并提示 `return-to-source`。阶段 03 复核本批所有超限源图并记录专项依据后，在命令末尾加 `--source-reviewed`，只对超限项强制对比，其他项仍按自动策略。批量 `--hd required` 遇超限项也须带此确认。

导出数组可追加第四项 `{"gray":true}`，在临时目录做中性灰阶副本。需清除已确认纯黑背景内的近黑值时，可用 `{"gray":true,"black":[[0,0,80,80]],"limit":3}`，坐标为**原图**坐标，仅限指定矩形，任一通道超过所填上限即停止。不要照搬示例阈值。核查暗部统计、`prepared/目标目录/before-after.png` 左原右新及校正范围，保留有意义的弱光。第三项仍是**成品**检测框，不修改成品。

同件同原图同预处理的 iPad 双档可加 `--share-ipad`，先出 8K，AI 候选色检通过后生成 4K `shared.png` 与 `shared-review/sheet.png`，保留独立 Lanczos 基准。8K 未通过视觉验收时不得选其降采样，取消该参数重跑或选合格基准。各档 `points.png` 左基准右候选，逐行对应输入点，按需展开 `compare-*.png` 和分块风险图。

先看各候选的 `review/sheet.png`（构图、遮挡、缩略图、首个检查点原像素局部），再逐点看 `detail-*.png` 或同位置左右对照 `compare-*.png`。AI 目录中 `seam-x.png`、`seam-y.png` 对应存在分块的方向，左基准右 AI。完整候选在各自 `review/` 上一级，AI 文件为 `ai.png`。

选中超分对照中的基准时，复制到正式目录，保留临时基准供收尾核对。静态收尾仅识别符合本工具结构且基准仍在的超分报告，以及全文逐行已存入本组 `生成提示词.md` 的 `prompt.md`。其他非媒体文件仍阻止清理。

`export-set` 比对简报中的数量与规格，逐项调用原导出、色检和四视图工具，检查图在各候选旁的 `review/`。仅适用于同画幅、正向单帧不透明 RGB 新作。尺寸已符合交付条件的原图按工作流直接保存。需调整画幅、旧作忠实适配、特殊格式或记录缺少规格时走原单件流程。视觉检查、必要的超分比较、独评和人工确认仍按[静态工作流](workflows/static/Workflow.md)执行。验收后按实际归档路径和结论更新草稿，再写入 `记录.md`。

**验收后登记**。主 Agent 先按实际选片复制到正式目录，再复用原计划核对。下列模式分别调用，不重跑制作，不自动授予验收。仅写标准空表，已填且相同可重跑，冲突时保留原表。新批次来源摘要保存在临时检查图内，归档完成前保留原检查图。

- `export-set $group $plan --register $accepted`。按简报设备顺序，每件各档依次平铺为 JSON 数组，每行为 `["export-set-批次/01-standard-8k/候选文件.png","iPhone_8K.png","选片依据及必要的补充说明"]`。路径分别相对 `.tmp/static/` 和 `wallpapers/`。核对原图、参数、候选、正式文件、像素和色检后填入成品表，自动带入实际倍率和选用的处理方式。共享 4K 须与本次选定的 8K 母版一致。
- `compose-set $group $selected --register compose-set-批次`。用户确认并按原名归档至 `publish/xhs/` 后核对各输入和宣传图哈希，填写上传表。固定首稿之外的修改版按实际来源手动登记。
- `compose-set $group $selected --copy-fields $fields`。阶段 06 静态单商品付费合售使用 `{"name":"作品名","title":"作品名｜亮点·8K高清壁纸","poem":"原创第一行。\n第二行。","style":"极简暗黑系"}`。依据已登记成品与[文案模板](workflows/static/publish.md)创建四个复制区，已有文件不覆盖。免费、分售、特殊规格及非标准记录按原流程。仍须完成自检与 `finalize`。

## 样机展示

<a name="43-展示方式"></a>

[静态样机与参数](workflows/static/cover.md) · [实况宣传图](workflows/live/cover.md#实况宣传图) · [Studio-01 设备说明](library/devices/Generic/Studio-01/README.md)

正面单机与无框单张共用屏幕坐标。配对输出时请指定相同的适配方式，详见[壁纸嵌入](workflows/static/cover.md#3-壁纸嵌入)。下方样图用于展示视角，原有样图未重新生成。

| 正面单机 | 无框单张正面 |
| :---: | :---: |
| ![正面单机](library/devices/Generic/Studio-01/previews/lockscreen-front.png) | ![无框单张正面](library/devices/Generic/Studio-01/previews/xhs-front-borderless.png) |

<details>
<summary><strong>iPhone · 双机、斜视、平放与底部托持</strong></summary>

| 正面双机并排 | 无边框双机并排 |
| :---: | :---: |
| ![正面双机并排](library/devices/Generic/Studio-01/previews/xhs-front-duo.png) | ![无边框双机并排](library/devices/Generic/Studio-01/previews/xhs-front-duo-borderless.png) |

#### 三分之四斜视

左右方向以成图中露出的机身侧边为准。低机位额外展示底面与接口。

| 视角 | 露右侧 | 露左侧 |
| --- | :---: | :---: |
| 近直立 | ![近直立露右侧](library/devices/Generic/Studio-01/previews/lockscreen-three-quarter-upright-right.png) | ![近直立露左侧](library/devices/Generic/Studio-01/previews/lockscreen-three-quarter-upright-left.png) |
| 倾斜 | ![倾斜露右侧](library/devices/Generic/Studio-01/previews/lockscreen-three-quarter.png) | ![倾斜露左侧](library/devices/Generic/Studio-01/previews/lockscreen-three-quarter-mirror.png) |
| 低机位 |    | ![低机位露左侧和底面](library/devices/Generic/Studio-01/previews/lockscreen-three-quarter-low-left.png) |

#### 平放与底部托持

| 平放左倾 | 平放右倾 | 底部托持 |
| :---: | :---: | :---: |
| ![平放左倾](library/devices/Generic/Studio-01/previews/lockscreen-flat-left.png) | ![平放右倾](library/devices/Generic/Studio-01/previews/lockscreen-flat-right.png) | ![底部托持](library/devices/Generic/Studio-01/previews/lockscreen-handheld-bottom.png) |

</details>

<details>
<summary><strong>iPhone Duo · 闭合外屏</strong></summary>

[iPhone Duo 样机](workflows/static/cover.md)支持闭合外屏、展开内屏及横竖展示，机身为 Star White（星白色）。

![iPhone Duo 星白色闭合外屏竖向宣传图](library/devices/Generic/Studio-01/previews/xhs-iphone-duo-outer-closed-portrait.png)

</details>

<details>
<summary><strong>iPad 与 MacBook · 横版展示</strong></summary>

| iPad 横版无边框单机 | iPhone＋横版 iPad 无边框组合 |
| :---: | :---: |
| ![iPad 横版无边框单机](sets/2026-12-08_伸爪一瞬_A1208/publish/xhs/06-iPad横版-无边框.png) | ![iPhone 与横版 iPad 等高并排](sets/2026-12-08_伸爪一瞬_A1208/publish/xhs/07-iPhone-iPad-无边框组合.png) |

![MacBook 横版无边框预览](library/devices/Generic/Studio-01/previews/xhs-macbook-borderless.png)

</details>

<details>
<summary><strong>多设备组合 · 三机与六机</strong></summary>

| 三机组合 | 无边框三机 | 无边框六机 |
| :---: | :---: | :---: |
| ![三机组合](library/devices/Generic/Studio-01/previews/lockscreen-multi-device.png) | ![无边框三机](library/devices/Generic/Studio-01/previews/xhs-front-trio-borderless.png) | ![无边框六机](library/devices/Generic/Studio-01/previews/xhs-front-six-borderless.png) |

![MacBook、iPhone、iPad 无边框组合预览](library/devices/Generic/Studio-01/previews/xhs-macbook-iphone-ipad-borderless.png)

</details>

<a name="41-机身颜色"></a>

<a name="45-背景颜色"></a>

<details>
<summary><strong>机身颜色与背景</strong></summary>

可选机身颜色为 `Silver`（银色，默认）、`Black`（黑色）、`Glacier`（冰川蓝）、`Burgundy`（酒红色）

有框双机和有框三机支持逐台配色。下图从左到右为 `Glacier`（冰川蓝）、`Silver`（银色）、`Burgundy`（酒红色）。

![三机混色组合](library/devices/Generic/Studio-01/previews/xhs-multi-device-glacier.png)

阶段 05 的静态样机统一使用展陈浅中性灰。下列背景可用于独立合成。

![同一张锁屏壁纸的四种背景预设对照，依次为炭黑斜向柔光、近白柔光、暖灰柔光渐变、展陈浅中性灰](library/devices/Generic/Studio-01/previews/background-presets.png)

深色氛围选炭黑斜向柔光，明亮、轻盈的画面选近白柔光。有框锁屏想突出机身的明暗层次，可选暖灰柔光渐变。无框、多机想让黑屏轮廓和屏间留白更清楚，可选展陈浅中性灰。

</details>

<a name="42-屏幕显示"></a>

<details>
<summary><strong>锁屏效果与时钟样式</strong></summary>

| 纯壁纸 | 锁屏显示 |
| :---: | :---: |
| ![纯壁纸](library/devices/Generic/Studio-01/previews/screen-wallpaper.png) | ![锁屏显示](library/devices/Generic/Studio-01/previews/lockscreen-front.png) |
| 仅显示壁纸 | 默认显示本地日期与 `22:00`，并显示状态栏、快捷按钮和手势指示条 |

合成默认使用纯壁纸模式。

阶段 05 的静态锁屏样机固定使用 Solid（实色）和 Classic（经典衬线），仅按可读性微调时钟不透明度。独立合成支持 **2 种字形**，默认使用经典衬线。每种字形均可搭配两档字重及 Solid（实色，默认）或 Glass（玻璃）材质。见 [时钟字体说明](library/devices/Generic/Studio-01/README.md#时钟字体) 和 [宣传图锁屏设置](workflows/static/cover.md#锁屏显示studio-01)。

![两种锁屏时钟字体的 Solid 与 Glass 效果对照](library/devices/Generic/Studio-01/previews/lockscreen-clock-fonts.png)

预览由 Studio-01 渲染，统一使用 `22:00`、深色背景、标准字重和各材质的默认透明度。

</details>

<a name="44-渲染方式"></a>

<details>
<summary><strong>单独制作静态宣传图</strong></summary>

单独制作宣传图时，替换作品组路径并发送以下指令。

```text
按照 workflows/static/cover.md，为 sets/2026-12-20_弦影_B1220 制作小红书静态宣传图，确认后归档。
```

</details>

<a name="环境准备"></a>

## 环境配置

项目提供 `check-color` 命令，检查新作静态 PNG 的全图灰阶和指定区域黑位。用法见[静态色彩检测](workflows/static/quality.md#静态色彩检测)。

### 静态环境

首次在 Windows x64 上使用时，在项目根目录打开 PowerShell 7，安装并检查基础运行环境。

```powershell
./script/static/runtime.ps1 install
./script/static/runtime.ps1 check
```

### 实况环境

首次制作实况时，运行以下命令，并按[实况工具说明](script/livp/README.md#工作流入口)准备本机时间轴缓存。

```powershell
./script/live/runtime.ps1 install
./script/livp/setup.ps1
```

准备完成后运行 `./script/live/runtime.ps1 check` 验证实况环境。

### 静态高清处理

阶段 03 可按作品选择 AI 原图、程序化轮廓、Blender Cycles 场景或分层混合。阶段 04 的 `export` 和 `export-set` 默认保留原基准文件，另做[工作流规定的高清对照](workflows/static/Workflow.md#静态成品)。已有单独的 Upscayl 命令仍可使用。

```powershell
./script/static/runtime.ps1 render-static contour --target ipad-landscape --delivery 8k --radius 0.43 --band 0.08 --tilt -28 --output "sets/static/[作品组]/.tmp/static/轮廓.png"
./script/static/runtime.ps1 render-static cycles --scene "sets/static/[作品组]/sources/场景.blend" --samples 32 --target standard --delivery 8k --output "sets/static/[作品组]/.tmp/static/场景.png"
./script/static/runtime.ps1 export "sets/static/[作品组]/wallpapers/原图.png" --target standard --delivery 8k --point 2160 4680 --hd auto
```

`contour` 逐行分块计算椭圆轮廓，半径按短边比例、衰减宽度按半径比例、角度按度数指定。`cycles` 使用项目本地 `.runtime/blender-4.5.3-windows-x64/blender.exe`、PATH 中的 Blender 或显式 `--blender`。仅加载可信场景，沿用活动相机与当前帧，关闭自动脚本、合成器、序列编辑器和降噪，以 CPU 渲染单幅灰阶图并输出不透明 RGB PNG。省略场景只生成环体测试图。采样数依噪点复核，低采样测试图不能当成验收稿。两种输出仍须经过色检和视觉验收。

超分引擎配置见下方。原生 2× 复用[本地模型准备](script/super-resolution/README.md#原生-2-一次性准备)。2× 模型缺失且中间图在安全尺寸内时尝试原生 4× 后缩小，记录真实倍率。仅自动处理不透明中性 RGB 或灰度图，奇数边缘先补齐再精确裁回。AI 推理后统一中性灰阶。旧作忠实适配、特殊格式及已有超分母版用 `--hd off` 沿用原流程。`--hd required` 对需放大的图强制尝试对照，推理不可用时返回失败。自动模式失败保留基准并提示复核，不能据此判定通过。

单件 `--point X Y` 使用目标像素坐标，可重复，未传时取中心和两个对角三分点。批量复用计划内的检查点与黑区。每次推理在基准旁创建独立的 `*-hd-*` 目录，含 `run.json`、成功时的 `ai.png` 及 `compare-*.png`（左基准，右 AI，均为原像素）。批量另做色检及四视图。单件按[静态色彩检测](workflows/static/quality.md#静态色彩检测)和原有四视图分别检查。仅对比同一次输出，覆盖基准后旧对照失效。记录选片依据后按原流程归档。

回归使用 `.runtime/python/python.exe -B -X utf8 script/test-static-batch.py`，追加 `--real-hd` 可用本机模型实测五档，耗时较长。另用 `.runtime/python/python.exe -B -X utf8 script/test-static-efficiency.py` 检查机械适配、暗部保护、归档变更拒绝及访问时间兼容。加 `--real-hd` 验证 iPad 共享候选并测量跨画布重建差异。测试使用隔离合成素材。

<details>
<summary>可选工具 · 对比静态壁纸 AI 超分效果</summary>

需要对照 AI 超分效果时，将 [upscayl.example.json](script/upscayl.example.json) 复制到 `.runtime/upscayl.local.json`，填写本机 Upscayl 引擎及模型目录的绝对路径、版本和 4× 模型名称。模型目录应包含同名 `.param` 和 `.bin`。

```powershell
./script/upscayl.ps1 check
./script/upscayl.ps1 upscale "sets/static/[作品组]/wallpapers/原图.png" "原图-超分候选.png"
```

`upscale` 会先用 64 × 64 小图确认引擎、模型及输出可用，然后输出独立的 4× PNG。用项目的 `export` 入口将候选导出为目标规格后比较画质。配置或执行失败时，入口返回退出码 2，可以继续验收已有的 Lanczos 候选。

</details>

<details>
<summary>安装来源与离线迁移</summary>

静态运行时位于 `.runtime/python/`，版本与依赖由 [静态依赖锁](script/static/runtime.json) 锁定。首次安装使用本机 Codex Python 缓存，也可在 `install` 后传入符合配置的 Python 目录。迁移时将 `.runtime/python-win-x64.tar.gz` 和同名 `.sha256` 文件复制到新工作区的 `.runtime/`，再运行静态检查恢复环境。实况 Python、离线包和校验文件独立位于 `.runtime/live/`，由 [实况依赖锁](script/live/runtime.json) 锁定；实况媒体依赖位于 `.runtime/livp/`。

</details>

<a name="6-项目结构"></a>

## 项目结构

```text
mobile_phone_wallpaper/
├── AGENTS.md
├── README.md
├── workflows/
│   ├── common/                 # 共用品牌规范
│   ├── static/                 # 静态流程、提示词、质量、宣传图和文案
│   └── live/                   # 实况流程、提示词、质量、宣传图、动效和文案
├── preprocessing/       # 独立素材预处理
│   ├── input/
│   │   ├── static/      # 静态图片原件
│   │   └── av/          # 视频、音频原件
│   └── output/          # 已验收素材
├── script/
│   ├── static/                 # 静态建组、运行检查、编号核验与归档
│   ├── live/                   # 实况建组、运行检查、编号核验与归档
│   ├── super-resolution/
│   └── livp/
├── library/
│   └── devices/
│       ├── Apple/
│       └── Generic/
│           └── Studio-01/
└── sets/
    ├── static/
    │   ├── _template/
    │   └── YYYY-MM-DD_主题_SMMDDa/
    ├── live/
    │   ├── _template/
    │   └── YYYY-MM-DD_主题_LMMDDa/
    └── YYYY-MM-DD_主题_旧编号/
```

每组作品保留专用参考素材、实际提示词、原始壁纸、壁纸成品及平台发布素材。完整目录与命名规则见 [AGENTS.md](AGENTS.md)。

<a name="7-文档导航"></a>

## 文档导航

| 文档 | 用途 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | 项目协作、目录命名、通用验收及文档维护规则 |
| [Brand.md](workflows/common/Brand.md) | less 品牌定位、创作方向、小红书简介与关键词策略 |
| [静态工作流](workflows/static/Workflow.md)／[实况工作流](workflows/live/Workflow.md) | 各自的启动、阶段确认与恢复 |
| [素材预处理](preprocessing/README.md) | 独立入口、[处理流程](preprocessing/Workflow.md)及[质量标准](preprocessing/quality.md) |
| [静态质量](workflows/static/quality.md)／[实况质量](workflows/live/quality.md) | 商业级视觉质量标准与检查工具 |
| [静态提示词](workflows/static/wallpaper.md)／[实况提示词](workflows/live/wallpaper.md) | 中文壁纸生成提示词模板 |
| [workflows/live/motion.md](workflows/live/motion.md) | 实况动效创作与验收 |
| [静态宣传图](workflows/static/cover.md)／[实况宣传图](workflows/live/cover.md) | 宣传图参数、调用方式及平台交付规范 |
| [静态文案](workflows/static/publish.md)／[实况文案](workflows/live/publish.md) | 各自的小红书笔记、商品与免费领取模板 |
| [Studio-01 README](library/devices/Generic/Studio-01/README.md) | 原创样机资产、技术设计及验证说明 |
| [Windows 实况工具](script/livp/README.md) | 实况环境、取帧、封装及检测 |
| [作品组目录](sets/) | 已有作品及各组创作记录 |
