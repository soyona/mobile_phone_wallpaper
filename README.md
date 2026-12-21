# 手机壁纸创作与发布

面向手机、iPad 和 MacBook 壁纸创作的 AI 辅助生产项目，覆盖创作简报、图像生成、壁纸成品制作、设备样机展示及发布素材整理。

每次选择一种交付类型。静态支持 iPhone、iPad、MacBook。实况仅支持 iPhone，沿用编号，可在同一组分别制作和发布。实况流程使用 [Windows 实况壁纸工具](script/livp/README.md)，将单次动作视频拖到 [make-key.cmd](script/livp/make-key.cmd) 自动编排关键帧。将本工具的 856 × 1852 LIVP 与配套的 2140 × 4630 PNG 一起拖到 [make.cmd](script/livp/make.cmd)，可保留动画并替换高清封面。工具也支持检测和重封装。《弦影》手工编排的高清实况版已通过 iPhone 12 Pro Max 实际亮屏验收，自动采样效果仍需单独验证。

## 1. 快速开始

Windows x64 项目首次使用时，在根目录用 PowerShell 7 执行：

```powershell
./script/wallpaper-runtime.ps1 install
```

运行时固定在项目 `.runtime/python/`，版本和依赖校验值由 [wallpaper-runtime.json](script/wallpaper-runtime.json) 管理。首次安装使用本机 Codex Python 缓存；也可在 `install` 后传入符合锁定配置的 Python 目录。安装会生成 `.runtime/python-win-x64.tar.gz` 和同名 `.sha256` 文件，供后续自动离线恢复。迁移电脑时将两份备份文件放到新工作区的 `.runtime/`，再执行 `check`。日常导出使用 `export`，宣传图合成使用 `compose`。

### 实况壁纸

首次按[实况工具说明](script/livp/README.md)准备独立依赖与本机时间轴。新作示例（将编号改为实际创作日期对应的编号）：

```text
启动壁纸制作工作流
交付类型：实况
作品编号：A1221
创作意向：暗色玻璃中一道折射光短暂亮起
```

已有作品可直接发送「为已有作品制作实况壁纸，作品组：2026-12-20_弦影_B1220」。已完成的作品从记录恢复，不重复生成。每件交付一份 iPhone 锁屏 LIVP，另有两张小红书实况宣传图。创作阶段考虑运动空间、遮挡和动态细节，按[动效规范](prompts/motion.md)确认正常速度预览，再验收真机亮屏和宣传图。

### 静态壁纸

复制下面的指令，填写壁纸数量和参考素材。

- 素材在项目中时，填写相对于项目根目录的文件路径，或只存放本组素材的目录。
- 素材通过会话上传时，附上原始文件，并将参考素材填写为「见附件」。

```text
启动壁纸制作工作流。
交付类型：静态
数量：1
目标设备：默认
交付规格：默认
参考素材：.tmp/参考图.jpg、.tmp/prompt.md
发布平台：小红书

请根据参考素材自动提取主题，
要求：极简暗黑系、使用黑白两色，背景#000000.
按照 Workflow.md 执行。
需要人工确认的阶段暂停，其余阶段自动推进。
```

**两项均为「默认」或省略时**，每件作品交付以下 5 张 PNG。单件作品默认另出 6 张宣传图。

| 目标设备 | 默认交付规格（宽 × 高） |
| --- | --- |
| iPhone 通用版 | 8K 全面屏，4320 × 9360（9:19.5） |
| iPhone Duo 闭合外屏 | 4K，2796 × 4068 |
| iPad 横版 | 4K，4096 × 3072 和 8K，8192 × 6144（均为 4:3） |
| MacBook 通用横版 | 3840 × 2400（16:10） |

[阶段 03](Workflow.md#03生成壁纸) 默认先只生成 iPhone 通用版壁纸供你验收。通过后再制作其余设备的壁纸，统一提交验收。

**自定义时**，把「目标设备」改成你需要的设备，把「交付规格」按设备填写。比如只做全面屏 iPhone 和 MacBook，替换启动指令中的这两行：

```text
目标设备：iPhone 通用版、MacBook 通用横版
交付规格：iPhone 通用版 8K 全面屏版；MacBook 通用横版 3840 × 2400
```

手机和 iPad 可选 4K、8K 或双规格（两档各出一张）。只指定设备、交付规格填「默认」时，手机和 iPad 各取 4K，MacBook 按所选型号取固定规格。更多尺寸见[交付规格](#交付规格)，默认值与宣传图安排见 [Workflow.md](Workflow.md#启动规则)。

## 2. 核心能力

| 功能 | 说明 |
| --- | --- |
| AI 壁纸创作 | 从参考图或创作意向提炼原创方案，逐张编写提示词，支持系列创作与多设备适配。 |
| 4K 与 8K 全面屏壁纸交付 | 竖屏构图、原图保留、分辨率处理及质量验收。 |
| 设备样机宣传图 | 使用原创 Studio-01 三维设备资产及程序化合成，保持壁纸色彩与比例。 |
| 平台发布准备 | 按作品组管理宣传图、上传顺序、标题、文案及素材来源。 |
| 工作流管理 | 支持分阶段确认、自动推进及从已有作品记录恢复进度。 |

## 3. 生产流程

| 阶段 | 主要产出 | 推进方式 |
| --- | --- | --- |
| 01 · 创作简报 | AI 解读参考图、推荐艺术方向并自检，交付各张壁纸方案 | 人工确认 |
| 02 · 初始化作品组 | 脚本化创建目录、保存素材、登记简报与来源 | 自动推进 |
| 03 · 生成壁纸 | 验收主图后，静态按需适配其余画幅，实况确认动效母版 | 分批人工确认 |
| 04 · 制作与验收壁纸成品 | 静态 PNG 或 iPhone 实况 LIVP | 静态自动，实况真机确认 |
| 05 · 设计并制作样机宣传图 | 按壁纸成品设计单机封面、锁屏效果及按需制作的组合内页 | 人工确认 |
| 06 · 整理发布素材 | 发布清单、标题、文案与记录 | 自动完成 |

流程完成后交付发布素材，外部发布由用户执行。阶段指令和恢复规则见 [Workflow.md](Workflow.md)。

提供参考素材或直接描述创作意向即可。ChatGPT 按[模板第 2 节](prompts/wallpaper.md#2-创作参数)完整拟定简报，说明作品的视觉特征、原创设计和设备适配方案。你确认后，ChatGPT 按[提示词编制规则](prompts/wallpaper.md#提示词编制)逐张提炼画面要求，保留必要限制。主壁纸验收通过后，以原图为准适配其他画幅。

### 阶段 04 的可选 AI 超分

需要对照 AI 超分效果时，将 [upscayl.example.json](script/upscayl.example.json) 复制到 `.runtime/upscayl.local.json`，填写本机 Upscayl 引擎及模型目录的绝对路径、版本和 4× 模型名称。模型目录应包含同名 `.param` 和 `.bin`。

```powershell
./script/upscayl.ps1 check
./script/upscayl.ps1 upscale "原图.png" ".tmp/作品组编号/原图-超分候选.png"
```

`upscale` 会先用 64 × 64 小图确认引擎、模型及输出可用，然后输出独立的 4× PNG。用项目的 `export` 入口将候选导出为目标规格后比较画质。配置或执行失败时，入口返回退出码 2，可以继续验收已有的 Lanczos 候选。

## 4. 设备样机宣传图

合成入口可通过 `--device iphone-duo` 选择 iPhone Duo 样机，提供 Star White（星白色），支持闭合外屏、展开内屏及横竖展示。默认闭合外屏竖向宣传图直接使用资产库中的边框。查看 [iPhone Duo 调用方式](prompts/cover.md#22-iphone-duo)。

![iPhone Duo 星白色闭合外屏竖向宣传图](library/devices/Generic/Studio-01/previews/xhs-iphone-duo-outer-closed-portrait.png)

默认使用原创通用设备 **Studio-01**，通过已验收的设备边框、屏幕蒙版及三维场景进行确定性合成，无需重新生成设备或壁纸。

| 能力 | 当前支持 |
| --- | --- |
| 4.1 机身颜色 | `Silver`（银色，默认）、`Black`（黑色）、`Glacier`（冰川蓝）、`Burgundy`（酒红色） |
| 4.2 屏幕显示 | 纯壁纸、锁屏显示 |
| 4.3 展示方式 | 正面单机和双机并排（均支持有框／无框）、三机组合（有框／无框）、无框六机、三分之四斜视、平放、底部托持、iPad 和 MacBook 无边框单机、iPhone＋iPad 无边框组合 |
| 4.4 渲染方式 | 预渲染资产合成、三维摄影棚渲染 |
| [4.5 背景颜色](#45-背景颜色) | 任意 `#RRGGBB` 纯色或 4 种背景预设 |

### 4.1 机身颜色

有框双机和有框三机支持逐台配色。下图从左到右为 `Glacier`（冰川蓝）、`Silver`（银色）、`Burgundy`（酒红色）。

![三机混色组合](library/devices/Generic/Studio-01/previews/xhs-multi-device-glacier.png)

### 4.2 屏幕显示

| 纯壁纸 | 锁屏显示 |
| :---: | :---: |
| ![纯壁纸](library/devices/Generic/Studio-01/previews/screen-wallpaper.png) | ![锁屏显示](library/devices/Generic/Studio-01/previews/lockscreen-front.png) |
| 仅显示壁纸 | 默认显示本地日期与 `22:00`，并显示状态栏、快捷按钮和手势指示条 |

合成默认使用纯壁纸模式。

锁屏时钟支持 **2 种字形**，默认使用经典衬线。每种字形均可搭配两档字重及 Solid（实色，默认）或 Glass（玻璃）材质。见 [时钟字体说明](library/devices/Generic/Studio-01/README.md#时钟字体) 和 [宣传图锁屏设置](prompts/cover.md#锁屏显示studio-01)。

![两种锁屏时钟字体的 Solid 与 Glass 效果对照](library/devices/Generic/Studio-01/previews/lockscreen-clock-fonts.png)

预览由 Studio-01 渲染，统一使用 `22:00`、深色背景、标准字重和各材质的默认透明度。

### 4.3 展示方式

| 横版壁纸展示方式 | 适用场景 | 调用参数 |
| --- | --- | --- |
| iPad 无边框单机 | 完整展示 4:3 横版壁纸 | `--view ipad-borderless` |
| iPhone＋iPad 无边框组合 | iPhone 居左，横版 iPad 居右，等高并排 | `--view iphone-ipad-borderless` |
| MacBook 无边框单机 | 完整展示 16:10 通用版或 1728:1117 的 MacBook Pro 16 英寸专用版 | `--view macbook-borderless` |
| MacBook＋iPhone＋iPad 无边框组合 | MacBook 居上，iPhone 左下，iPad 右下 | `--view macbook-iphone-ipad-borderless` |

| iPad 横版无边框单机 | iPhone＋横版 iPad 无边框组合 |
| :---: | :---: |
| ![iPad 横版无边框单机](sets/2026-12-08_伸爪一瞬_A1208/publish/xhs/06-iPad横版-无边框.png) | ![iPhone 与横版 iPad 等高并排](sets/2026-12-08_伸爪一瞬_A1208/publish/xhs/07-iPhone-iPad-无边框组合.png) |

完整调用示例见 [iPad 无边框宣传图](prompts/cover.md#23-ipad-无边框宣传图)。

![MacBook 横版无边框预览](library/devices/Generic/Studio-01/previews/xhs-macbook-borderless.png)

调用示例见 [MacBook 无边框宣传图](prompts/cover.md#24-macbook-无边框宣传图)。

![MacBook、iPhone、iPad 无边框组合预览](library/devices/Generic/Studio-01/previews/xhs-macbook-iphone-ipad-borderless.png)

调用示例见 [MacBook、iPhone 与 iPad 无边框组合](prompts/cover.md#25-macbookiphone-与-ipad-无边框组合)。

#### 正面单机与双机

| 正面单机 | 无框单张正面 |
| :---: | :---: |
| ![正面单机](library/devices/Generic/Studio-01/previews/lockscreen-front.png) | ![无框单张正面](library/devices/Generic/Studio-01/previews/xhs-front-borderless.png) |

| 正面双机并排 | 无边框双机并排 |
| :---: | :---: |
| ![正面双机并排](library/devices/Generic/Studio-01/previews/xhs-front-duo.png) | ![无边框双机并排](library/devices/Generic/Studio-01/previews/xhs-front-duo-borderless.png) |

#### 三机与六机

| 三机组合 | 无边框三机 | 无边框六机 |
| :---: | :---: | :---: |
| ![三机组合](library/devices/Generic/Studio-01/previews/lockscreen-multi-device.png) | ![无边框三机](library/devices/Generic/Studio-01/previews/xhs-front-trio-borderless.png) | ![无边框六机](library/devices/Generic/Studio-01/previews/xhs-front-six-borderless.png) |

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

单独制作宣传图时，可发送：

```text
按照 prompts/cover.md，制作「[作品组]」的小红书壁纸宣传图并验收归档。
```

- 宣传图参数、调用示例及平台验收：[prompts/cover.md](prompts/cover.md)
- 设备技术设计、资产结构及重建说明：[Studio-01 README](library/devices/Generic/Studio-01/README.md)

### 4.5 背景颜色

制作宣传图时，可以直接说「整组背景用蓝灰色 `#343D49`」或「整组背景用展陈浅中性灰」。命令行中，同组各图使用相同的 `--background` 值。

| 选择 | 命令行参数 |
| --- | --- |
| 自定义纯色（以蓝灰为例） | `--background "#343D49"` |
| 炭黑斜向柔光 | `--background charcoal-soft-light` |
| 近白柔光 | `--background white-soft-light` |
| 暖灰柔光渐变（B1208 有框锁屏） | `--background studio-warm-gradient` |
| 展陈浅中性灰（B1208 无框展示） | `--background gallery-neutral-gray` |

![同一张锁屏壁纸的四种背景预设对照，依次为炭黑斜向柔光、近白柔光、暖灰柔光渐变、展陈浅中性灰](library/devices/Generic/Studio-01/previews/background-presets.png)

深色氛围选炭黑斜向柔光，明亮、轻盈的画面选近白柔光。有框锁屏想突出机身的明暗层次，可选暖灰柔光渐变。无框、多机想让黑屏轮廓和屏间留白更清楚，可选展陈浅中性灰。

[背景选用与完整命令](prompts/cover.md#4-展示及渲染方式)

## 5. 交付规格

| 项目 | 壁纸成品 | 小红书宣传图 |
| --- | --- | --- |
| 画面比例 | 见下方交付规格 | 3:4 |
| 分辨率 | 见下方交付规格 | 1080 × 1440 |
| 图片格式 | 优先 PNG（RGB） | PNG（RGB，默认） |
| 保存位置 | `wallpapers/` | `publish/xhs/` |

### 交付规格

| 版本 | 像素（宽 × 高）及比例 | 适合的手机 |
| --- | --- | --- |
| 4K 竖屏版（`iPhone_4K.png`） | 2160 × 3840 · 9:16 | 优先选给 **iPhone SE（第 2、3 代）、iPhone 6／6s／7／8 系列（含 Plus）**。全面屏 iPhone 使用这一版时，铺满可能裁掉部分左右画面。 |
| 8K 全面屏版（`iPhone_8K.png`） | 4320 × 9360 · 9:19.5 | 优先选给 **iPhone X／XR／XS（含 XS Max）、iPhone 11–17 系列、iPhone Air、iPhone 18 Pro／Pro Max**。iPhone 11–17 系列包含各代实际推出的 mini、Plus、Pro、Pro Max、16e 和 17e。iPhone 铺满时可能轻微裁切。也适合 [Galaxy S25 Ultra](https://www.samsung.com/tw/support/mobile-devices/product-specifications-of-galaxy-s25-ultra/)。 |

按手机型号选择。忘记型号时，可在 iPhone 的「设置 → 通用 → 关于本机」查看「机型名称」。机型依据见 [Apple 官方机型比较](https://www.apple.com/tw/iphone/compare/)；8K 全面屏版是项目对 4320 × 9360 规格的名称。

### MacBook 横版壁纸

统一交付 **3840 × 2400 PNG · 16:10**，适合 MacBook Neo 13 英寸、MacBook Air 13／15 英寸及 MacBook Pro 14／16 英寸。Air 和 Pro 等比居中铺满时，左右合计约裁掉 3%–4% 的图像宽度。按 16:10 独立构图，将关键主体置于中央 90% 宽度内，顶部为菜单栏与刘海留空。

默认交付 MacBook 通用横版。显式指定时，目标设备填「MacBook 横版」，交付规格填「3840 × 2400（16:10）」。建组目标为 `macbook-landscape`，内部档位固定为 `4k`。

```powershell
./script/wallpaper-runtime.ps1 export 横版原图.png --target macbook-landscape --output-dir .tmp/作品组编号
```

验收后以 `MacBook_4K.png` 归档。小红书适配设备区按 [Workflow.md 阶段 06](Workflow.md#06整理发布素材) 填写。

**MacBook Pro 16 英寸专用版**为 **6912 × 4468 PNG（1728:1117，约 1.547:1）**，采用 3456 × 2234 原生分辨率的宽高各两倍。启动时将目标设备写为「MacBook Pro 16 英寸」，交付规格写「6912 × 4468」。建组目标为 `macbook-pro-16`，档位为 `2x`，可与其他设备同时交付。

```powershell
./script/wallpaper-runtime.ps1 export 横版原图.png --target macbook-pro-16 --output-dir .tmp/作品组编号
```

验收后以 `_MacBookPro16_6912x4468.png` 归档。同时交付两种 MacBook 画幅时，默认共用一张 MacBook 宣传图，选用其中一份验收成品并登记。

### iPad 横版壁纸

| 方向 | 比例（宽:高） | 4K PNG | 8K PNG |
| --- | --- | --- | --- |
| 横屏 | 4:3 | 4096 × 3072 | 8192 × 6144 |

启动时注明「iPad 横版 4K」「iPad 横版 8K」或「iPad 横版双规格」。建组目标为 `ipad-landscape`。两档分辨率共用构图，成品以 `iPad_Landscape_4K.png` 或 `iPad_Landscape_8K.png` 归档。

```powershell
./script/wallpaper-runtime.ps1 export 横屏原图.png --target ipad-landscape --delivery dual --output-dir .tmp/作品组编号
```

iPad Pro／Air 13 英寸接近原屏比例，iPad Pro／Air 11 英寸、iPad（A16）和 iPad mini 铺满时可能裁切画面边缘。以对应方向的锁屏预览检查主体和时间遮挡。参见 [Apple 机型比较](https://www.apple.com/ipad/compare/)。

### 三端同组交付

启动时在「目标设备」列出设备，在「交付规格」逐设备填写档位或像素。小红书正文按设备分两行展示设备与档位、实际像素。文件名和比例保留在交付记录中。排版见 [Workflow.md 的阶段 06](Workflow.md#06整理发布素材)。标题与话题按实际交付选用 4K／8K 关键词，完整标题最多 20 个字符。

下表列出各设备比例与使用场景，比例按「宽:高」标注。

| 比例 | 面向用户的写法 |
| --- | --- |
| 9:16 | iPhone 经典竖屏，适合 iPhone SE 第 2／3 代、iPhone 6／6s／7／8 系列 |
| 9:19.5 | iPhone 全面屏竖版，适合 iPhone X 及后续全面屏系列，具体型号见上方规格表 |
| 233:339 | iPhone Duo 闭合外屏，手机合上时使用 |
| 313:445 | iPhone Duo 展开内屏，手机展开时使用 |
| 4:3 | iPad 横屏，适合横拿或用支架摆放时使用 |
| 16:10 | MacBook 横版桌面，适合 MacBook 内置屏幕 |
| 1728:1117 | MacBook Pro 16 英寸原生屏幕比例 |

话题可选 `#4K壁纸` 或 `#8K壁纸`，搭配实际交付的设备话题，例如 `#iPad壁纸`、`#MacBook壁纸`。双规格可同时使用 4K 和 8K 话题。

建组清单的 `wallpaperTargets` 按设备分别填写 `target` 和 `delivery`。例如手机 4K、iPad 8K、MacBook 固定尺寸可写成：

```json
{
  "wallpaperTargets": [
    {"target": "standard", "delivery": "4k"},
    {"target": "ipad-landscape", "delivery": "8k"},
    {"target": "macbook-landscape", "delivery": "4k"}
  ]
}
```

下表的档位在各设备上独立选择，尺寸为宽 × 高。若使用 MacBook Pro 16 英寸专用版，将示例中的 MacBook 目标替换为 `macbook-pro-16`，档位填 `2x`。

| `delivery` | iPhone 通用版 | iPad 横版 | MacBook 横版 |
| --- | --- | --- | --- |
| `4k` | 2160 × 3840（9:16） | 4096 × 3072（4:3） | 3840 × 2400（16:10） |
| `8k` | 4320 × 9360（9:19.5） | 8192 × 6144（4:3） | 3840 × 2400（16:10） |
| `dual` | 上述两种手机尺寸 | 上述两种 iPad 尺寸 | 3840 × 2400（16:10） |

为同一主题分别准备各画幅的原图，再按各设备命令导出。宣传图按 [阶段 05](Workflow.md#05设计并制作样机宣传图) 生成。

iPhone Duo 按下节的对应画幅导出和登记。发布文案只列实际交付的外屏或内屏规格。

### iPhone Duo 专用壁纸

| 使用场景 | 竖向比例（宽:高） | 4K PNG | 8K PNG |
| --- | --- | --- | --- |
| iPhone Duo 闭合外屏 | 233:339 | 2796 × 4068（`_Duo外屏_4K.png`） | 5592 × 8136（`_Duo外屏_8K.png`） |
| iPhone Duo 展开内屏 | 313:445 | 2817 × 4005（`_Duo内屏_4K.png`） | 5634 × 8010（`_Duo内屏_8K.png`） |

按 [Apple 屏幕原生比例](https://www.apple.com/tw/iphone-duo/specs/) 等比交付。专用版以长边至少 3840 像素作为 4K 基准，8K 将宽高各翻倍。

启动时填写目标设备「iPhone Duo 闭合外屏」「iPhone Duo 展开内屏」或两者。建组清单分别使用 `iphone-duo-outer` 和 `iphone-duo-inner`，每个目标可选 `4k`、`8k` 或 `dual`。内外屏均选双规格时，每件作品交付四份 PNG。宣传图每件作品默认一张闭合外屏正面有框图。

用已确认对应构图的原图分别导出，`--delivery dual` 生成该屏幕的两种尺寸候选。

```powershell
./script/wallpaper-runtime.ps1 export 外屏原图.png --target iphone-duo-outer --delivery dual --output-dir .tmp/作品组编号
./script/wallpaper-runtime.ps1 export 内屏原图.png --target iphone-duo-inner --delivery dual --output-dir .tmp/作品组编号
```

分别预检两个屏幕的主体构图与锁屏安全区。小红书文案按 [Workflow.md 阶段 06](Workflow.md#06整理发布素材) 填写。

通用版仍可填写「交付规格：8K」或「交付规格：双规格」。成品对照已确认构图检查关键元素是否被意外裁切或遮挡，并核验系统界面安全区、色彩、清晰度和伪影。宣传图还须检查设备几何、屏幕适配及壁纸保真。

详细验收要求参见 [AGENTS.md](AGENTS.md)、[壁纸提示词模板](prompts/wallpaper.md)及 [宣传图生成规范](prompts/cover.md)。

## 6. 项目结构

```text
mobile_phone_wallpaper/
├── AGENTS.md
├── README.md
├── Workflow.md
├── prompts/
│   ├── wallpaper.md
│   └── cover.md
├── script/
│   └── initialize-set.ps1
├── library/
│   └── devices/
│       ├── Apple/
│       └── Generic/
│           └── Studio-01/
└── sets/
    ├── _template/
    └── YYYY-MM-DD_主题_编号/
        ├── 记录.md
        ├── 生成提示词.md
        ├── sources/
        ├── wallpapers/
        └── publish/
            └── xhs/
```

每组作品保留专用参考素材、实际提示词、原始壁纸、壁纸成品及平台发布素材。完整目录与命名规则见 [AGENTS.md](AGENTS.md)。

## 7. 文档导航

| 文档 | 用途 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | 项目协作、目录命名、通用验收及文档维护规则 |
| [Workflow.md](Workflow.md) | 六阶段工作流、启动规则及人工确认规则 |
| [prompts/wallpaper.md](prompts/wallpaper.md) | 中文壁纸生成提示词模板 |
| [prompts/motion.md](prompts/motion.md) | 实况动效创作与验收 |
| [prompts/cover.md](prompts/cover.md) | 宣传图参数、调用方式及平台交付规范 |
| [Studio-01 README](library/devices/Generic/Studio-01/README.md) | 原创样机资产、技术设计及验证说明 |
| [作品组目录](sets/) | 已有作品及各组创作记录 |
