# 手机壁纸创作与发布

面向手机壁纸创作的 AI 辅助生产项目，覆盖创作简报、图像生成、4K 与 8K 全面屏壁纸制作、设备样机展示及发布素材整理。

## 1. 快速开始

复制下面的指令，填写壁纸数量和参考素材。

- 素材在项目中时，填写相对于项目根目录的文件路径，或只存放本组素材的目录。
- 素材通过会话上传时，附上原始文件，并将参考素材填写为「见附件」。

```text
启动壁纸制作工作流。
数量：[张数]
交付规格：[4K／8K／双规格，可加 iPhone Duo 外屏／内屏／内外屏，可省略]
参考素材：.tmp/参考图.jpg、.tmp/prompt.md
发布平台：小红书

请根据参考素材自动提取主题，按照 Workflow.md 执行。
需要人工确认的阶段暂停，其余阶段自动推进。
```

完整的六阶段流程、阶段调用指令及恢复规则见 [Workflow.md](Workflow.md)。

## 2. 核心能力

| 功能 | 说明 |
| --- | --- |
| AI 壁纸创作 | 统一中文提示词模板，支持从参考图提炼创作方向及系列化生成。 |
| 4K 与 8K 全面屏壁纸交付 | 竖屏构图、原图保留、分辨率处理及质量验收。 |
| 设备样机宣传图 | 使用原创 Studio-01 三维设备资产及程序化合成，保持壁纸色彩与比例。 |
| 平台发布准备 | 按作品组管理宣传图、上传顺序、标题、文案及素材来源。 |
| 工作流管理 | 支持分阶段确认、自动推进及从已有作品记录恢复进度。 |

## 3. 生产流程

| 阶段 | 主要产出 | 推进方式 |
| --- | --- | --- |
| 01 · 创作简报 | AI 解读参考图、推荐艺术方向并自检，交付各张壁纸方案 | 人工确认 |
| 02 · 初始化作品组 | 脚本化创建目录、保存素材、登记简报与来源 | 自动推进 |
| 03 · 生成壁纸 | AI 细化简报并预检提示词，交付原始生成图与实际提示词 | 人工确认 |
| 04 · 制作与验收壁纸成品 | 验收通过的壁纸成品 | 自动推进 |
| 05 · 设计并制作样机宣传图 | 按壁纸成品设计单机封面、锁屏效果及按需制作的组合内页 | 人工确认 |
| 06 · 整理发布素材 | 发布清单、标题、文案与记录 | 自动完成 |

流程完成后交付发布素材，外部发布由用户执行。阶段指令和恢复规则见 [Workflow.md](Workflow.md)。

ChatGPT 根据参考素材拟定简报，经确认后使用 [中文壁纸生成提示词模板](Mobile%20Wallpaper%20Prompt_cn.md)。没有参考素材时，可直接提供创作意向。

## 4. 设备样机宣传图

合成入口可通过 `--device iphone-duo` 选择 iPhone Duo 样机，提供 Star White（星白色），支持闭合外屏、展开内屏及横竖展示。查看 [iPhone Duo 调用方式](Cover%20Prompt.md#22-iphone-duo)。

![iPhone Duo 独立绘制样机参考，含闭合外屏与展开内屏](library/devices/Generic/Studio-01/previews/iphone-duo.png)

默认使用原创通用设备 **Studio-01**，通过已验收的设备边框、屏幕蒙版及三维场景进行确定性合成，无需重新生成设备或壁纸。

| 能力 | 当前支持 |
| --- | --- |
| 4.1 机身颜色 | `Silver`（银色，默认）、`Black`（黑色）、`Glacier`（冰川蓝）、`Burgundy`（酒红色） |
| 4.2 屏幕显示 | 纯壁纸、锁屏显示 |
| 4.3 展示方式 | 正面单机和双机并排（均支持有框／无框）、三机组合（有框／无框）、无框六机、三分之四斜视、平放、底部托持、iPad 无边框单机、iPhone＋iPad 无边框组合 |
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

锁屏时钟支持 **3 种字形**，默认使用经典衬线。每种字形均可搭配两档字重及 Solid（实色，默认）或 Glass（玻璃）材质。见 [时钟字体说明](library/devices/Generic/Studio-01/README.md#时钟字体) 和 [宣传图锁屏设置](Cover%20Prompt.md#锁屏显示studio-01)。

![三种锁屏时钟字体的 Solid 与 Glass 效果对照](library/devices/Generic/Studio-01/previews/lockscreen-clock-fonts.png)

预览由 Studio-01 渲染，统一使用 `22:00`、深色背景、标准字重和各材质的默认透明度。

### 4.3 展示方式

| iPad 展示方式 | 适用场景 | 调用参数 |
| --- | --- | --- |
| iPad 无边框单机 | 单独展示 4:3 横版或 3:4 竖版壁纸 | `--view ipad-borderless` |
| iPhone＋iPad 无边框组合 | 同页展示手机和平板壁纸。iPhone 居左，横版或竖版 iPad 均居右 | `--view iphone-ipad-borderless` |

完整调用示例见 [iPad 无边框宣传图](Cover%20Prompt.md#23-ipad-无边框宣传图)。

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
按照 Cover Prompt.md，制作「[作品组]」的小红书壁纸宣传图并验收归档。
```

- 宣传图参数、调用示例及平台验收：[Cover Prompt.md](Cover%20Prompt.md)
- 设备技术设计、资产结构及重建说明：[Studio-01 README](library/devices/Generic/Studio-01/README.md)

### 4.5 背景颜色

制作宣传图时，可以直接说「背景用蓝灰色 `#343D49`」或「无框图用展陈浅中性灰」。在命令行中，用 `--background` 指定手机外侧画布的颜色。

| 选择 | 命令行参数 |
| --- | --- |
| 自定义纯色（以蓝灰为例） | `--background "#343D49"` |
| 炭黑斜向柔光 | `--background charcoal-soft-light` |
| 近白柔光 | `--background white-soft-light` |
| 暖灰柔光渐变（B1208 有框锁屏） | `--background studio-warm-gradient` |
| 展陈浅中性灰（B1208 无框展示） | `--background gallery-neutral-gray` |

![同一张锁屏壁纸的四种背景预设对照，依次为炭黑斜向柔光、近白柔光、暖灰柔光渐变、展陈浅中性灰](library/devices/Generic/Studio-01/previews/background-presets.png)

深色氛围选炭黑斜向柔光，明亮、轻盈的画面选近白柔光。有框锁屏想突出机身的明暗层次，可选暖灰柔光渐变。无框、多机想让黑屏轮廓和屏间留白更清楚，可选展陈浅中性灰。

[背景选用与完整命令](Cover%20Prompt.md#4-展示及渲染方式)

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
| 4K 竖屏版（默认，`_4K.png`） | 2160 × 3840 · 9:16 | 优先选给 **iPhone SE（第 2、3 代）、iPhone 6／6s／7／8 系列（含 Plus）**。全面屏 iPhone 使用这一版时，铺满可能裁掉部分左右画面。 |
| 8K 全面屏版（`_8K.png`） | 4320 × 9360 · 9:19.5 | 优先选给 **iPhone X／XR／XS（含 XS Max）、iPhone 11–17 系列、iPhone Air、iPhone 18 Pro／Pro Max**。iPhone 11–17 系列包含各代实际推出的 mini、Plus、Pro、Pro Max、16e 和 17e。iPhone 铺满时可能轻微裁切。也适合 [Galaxy S25 Ultra](https://www.samsung.com/tw/support/mobile-devices/product-specifications-of-galaxy-s25-ultra/)。 |

按手机型号选择。忘记型号时，可在 iPhone 的「设置 → 通用 → 关于本机」查看「机型名称」。机型依据见 [Apple 官方机型比较](https://www.apple.com/tw/iphone/compare/)；8K 全面屏版是项目对 4320 × 9360 规格的名称。

### iPad 横屏与竖屏壁纸

| 方向 | 比例（宽:高） | 4K PNG | 8K PNG |
| --- | --- | --- | --- |
| 横屏 | 4:3 | 4096 × 3072 | 8192 × 6144 |
| 竖屏 | 3:4 | 3072 × 4096 | 6144 × 8192 |

启动时注明「iPad 横屏 4K」或「iPad 竖屏双规格」。建组清单的 `wallpaperTarget` 填 `ipad-landscape` 或 `ipad-portrait`，`delivery` 填 `4k`、`8k` 或 `dual`。横版和竖版按各自画幅制作原图，同一方向的两档分辨率共用构图。

```powershell
python script/export-wallpaper.py 横屏原图.png --target ipad-landscape --delivery dual --output-dir .tmp/作品组编号
python script/export-wallpaper.py 竖屏原图.png --target ipad-portrait --delivery dual --output-dir .tmp/作品组编号
```

小红书文案按实际交付列出方向、4K／8K、像素及比例。注明 iPad Pro／Air 13 英寸接近原屏比例，iPad Pro／Air 11 英寸、iPad（A16）和 iPad mini 铺满时可能裁切画面边缘。以对应方向的锁屏预览检查主体和时间遮挡。参见 [Apple 机型比较](https://www.apple.com/ipad/compare/)。

### iPhone Duo 专用壁纸

| 使用场景 | 竖向比例（宽:高） | 4K PNG | 8K PNG |
| --- | --- | --- | --- |
| iPhone Duo 闭合外屏 | 233:339 | 2796 × 4068（`_Duo外屏_4K.png`） | 5592 × 8136（`_Duo外屏_8K.png`） |
| iPhone Duo 展开内屏 | 313:445 | 2817 × 4005（`_Duo内屏_4K.png`） | 5634 × 8010（`_Duo内屏_8K.png`） |

按 [Apple 屏幕原生比例](https://www.apple.com/tw/iphone-duo/specs/) 等比交付。专用版以长边至少 3840 像素作为 4K 基准，8K 将宽高各翻倍。

启动时可填写「交付规格：iPhone Duo 内外屏双规格」，每张作品交付四份 PNG。也可单选外屏或内屏、4K 或 8K。建组清单沿用 `delivery` 的 `4k`、`8k`、`dual`，另填 `wallpaperTarget` 为 `iphone-duo`（内外屏）、`iphone-duo-outer` 或 `iphone-duo-inner`；省略时按通用规格处理。

用已确认对应构图的原图分别导出，`--delivery dual` 生成该屏幕的两种尺寸候选。

```powershell
python script/export-wallpaper.py 外屏原图.png --target iphone-duo-outer --delivery dual --output-dir .tmp/作品组编号
python script/export-wallpaper.py 内屏原图.png --target iphone-duo-inner --delivery dual --output-dir .tmp/作品组编号
```

分别预检两个屏幕的主体构图与锁屏安全区。小红书文案按实际交付列出「iPhone Duo 闭合外屏」或「iPhone Duo 展开内屏」，逐项写明 4K／8K、像素和比例。

通用版仍可填写「交付规格：8K」或「交付规格：双规格」。成品均检查主体完整性、锁屏安全区、色彩、清晰度和伪影。宣传图还须检查设备几何、屏幕适配及壁纸保真。

详细验收要求参见 [AGENTS.md](AGENTS.md)、[壁纸提示词模板](Mobile%20Wallpaper%20Prompt_cn.md)及 [宣传图生成规范](Cover%20Prompt.md)。

## 6. 项目结构

```text
mobile_phone_wallpaper/
├── AGENTS.md
├── README.md
├── Workflow.md
├── Mobile Wallpaper Prompt_cn.md
├── Cover Prompt.md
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
| [Workflow.md](Workflow.md) | 六阶段工作流、启动指令及人工确认规则 |
| [Mobile Wallpaper Prompt_cn.md](Mobile%20Wallpaper%20Prompt_cn.md) | 中文壁纸生成提示词模板 |
| [Cover Prompt.md](Cover%20Prompt.md) | 宣传图参数、调用方式及平台交付规范 |
| [Studio-01 README](library/devices/Generic/Studio-01/README.md) | 原创样机资产、技术设计及验证说明 |
| [作品组目录](sets/) | 已有作品及各组创作记录 |
