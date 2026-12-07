# 手机壁纸创作与发布

面向手机壁纸创作的 AI 辅助生产项目，覆盖创作简报、图像生成、4K 成品制作、设备样机展示及发布素材整理。

## 1. 核心能力

| 功能 | 说明 |
| --- | --- |
| AI 壁纸创作 | 统一中文提示词模板，支持从参考图提炼创作方向及系列化生成。 |
| 4K 壁纸交付 | 竖屏构图、原图保留、分辨率处理及质量验收。 |
| 设备样机宣传图 | 使用原创 Studio-01 三维设备资产及程序化合成，保持壁纸色彩与比例。 |
| 平台发布准备 | 按作品组管理宣传图、上传顺序、标题、文案及素材来源。 |
| 工作流管理 | 支持分阶段确认、自动推进及从已有作品记录恢复进度。 |

## 2. 快速开始

发送以下指令并填写壁纸数量。素材已在项目中时，直接填写相对于项目根目录的文件路径，或填写只存放本组素材的目录。也可上传原始文件作为附件，并将参考素材填为「见附件」。ChatGPT 会分析素材、提取主题并制定创作简报。

```text
启动壁纸制作工作流。
数量：[张数]
参考素材：.tmp/参考图.jpg、.tmp/prompt.md
发布平台：小红书

请根据参考素材自动提取主题，按照 Workflow.md 执行。
需要人工确认的阶段暂停，其余阶段自动推进。
```

完整的六阶段流程、阶段调用指令及恢复规则见 [Workflow.md](Workflow.md)。

### 创作参数

每组壁纸使用 [中文壁纸生成提示词模板](Mobile%20Wallpaper%20Prompt_cn.md)。ChatGPT 自动分析素材并拟定完整创作参数，覆盖创意概念、主体、场景、艺术风格、色彩、光影、氛围、构图、视角、材质、细节、屏幕适配及原创转化等专业设计维度。用户只需确认或调整简报，无需逐项填写。

AI 根据已确认的简报填写提示词，明确视觉焦点、题材细节、参考图的保留与重构要求，以及设计冲突时的优先级。参数定义见 [提示词模板第 2 节](Mobile%20Wallpaper%20Prompt_cn.md#2-创作参数)，简报输出与确认规则见 [Workflow.md](Workflow.md)。

默认以参考素材启动创作，记录来源并提炼可借鉴的抽象视觉特征，避免直接复刻具体画面。无参考素材时可提供创作意向。无特别构图要求时，遵循提示词模板中的构图规范。

## 3. 生产流程

| 阶段 | 主要产出 | 推进方式 |
| --- | --- | --- |
| 01 · 创作简报 | AI 解读参考图、推荐艺术方向并自检，交付各张壁纸方案 | 人工确认 |
| 02 · 初始化作品组 | 脚本化创建目录、保存素材、登记简报与来源 | 自动推进 |
| 03 · 生成壁纸 | AI 细化简报并预检提示词，交付原始生成图与实际提示词 | 人工确认 |
| 04 · 制作与验收 4K 壁纸成品 | 验收通过的壁纸成品 | 自动推进 |
| 05 · 设计并制作样机宣传图 | 按壁纸成品设计单机封面、锁屏效果及按需制作的组合内页 | 人工确认 |
| 06 · 整理发布素材 | 发布清单、标题、文案与记录 | 自动完成 |

详细操作以 [Workflow.md](Workflow.md) 为准。流程完成后交付发布素材，不自动向外部平台发布。

## 4. 设备样机宣传图

默认使用原创通用设备 **Studio-01**，通过已验收的设备边框、屏幕蒙版及三维场景进行确定性合成，无需重新生成设备或壁纸。

| 能力 | 当前支持 |
| --- | --- |
| 4.1 机身颜色 | `Silver`（银色，默认）、`Black`（黑色）、`Glacier`（冰川蓝）、`Burgundy`（酒红色） |
| 4.2 屏幕显示 | 纯壁纸、锁屏显示 |
| 4.3 展示方式 | 正面单机、双机并排（有边框／无边框）、三分之四斜视（倾斜／近直立，均支持左右侧；低机位露左侧）、三机组合、平放（左倾／右倾）、底部托持 |
| 4.4 渲染方式 | 预渲染资产合成、三维摄影棚渲染 |

### 4.1 机身颜色

双机并排和三机组合均支持逐台配色，颜色可相同或不同。以下为三机组合示例：

```text
多手机组合
机身颜色：
  中间：Silver
  左侧：Glacier
  右侧：Burgundy
```

**多手机混色预览**（左侧 `Glacier`（冰川蓝）、中间 `Silver`（银色）、右侧 `Burgundy`（酒红色））

![多手机混色组合](library/devices/Generic/Studio-01/previews/xhs-multi-device-glacier.png)

### 4.2 屏幕显示

| 纯壁纸 | 锁屏显示 |
| :---: | :---: |
| ![纯壁纸](library/devices/Generic/Studio-01/previews/screen-wallpaper.png) | ![锁屏显示](library/devices/Generic/Studio-01/previews/lockscreen-front.png) |
| 仅显示壁纸 | 显示生成时的本地日期和 24 小时时间，以及状态栏、快捷按钮和手势指示条 |

两种预览使用同一张壁纸、同一台 `Silver`（银色）样机及相同构图，仅切换屏幕显示模式；默认使用纯壁纸。

锁屏时钟支持 **3 种字形**，默认使用经典衬线。每种字形均可搭配两档字重及 Solid（实色，默认）或 Glass（玻璃）材质。见 [时钟字体说明](library/devices/Generic/Studio-01/README.md#时钟字体) 和 [宣传图锁屏设置](Cover%20Prompt.md#锁屏显示studio-01)。

![三种锁屏时钟字体的 Solid 与 Glass 效果对照](library/devices/Generic/Studio-01/previews/lockscreen-clock-fonts.png)

预览由 Studio-01 渲染，统一使用 `19:23`、深色背景、标准字重和各材质的默认透明度。

### 4.3 展示方式

无框单张正面（`front-borderless`）适合以居中悬浮的方式展示一张壁纸。

![无框单张正面](library/devices/Generic/Studio-01/previews/xhs-front-borderless.png)

正面双机并排（`front-duo`）适合在同一张内页并列展示两张壁纸。调用方式见 [Cover Prompt.md](Cover%20Prompt.md)。

![正面双机并排](library/devices/Generic/Studio-01/previews/xhs-front-duo.png)

无边框双机并排（`front-duo-borderless`）沿用同一排布，壁纸铺至 Studio-01 的机身外轮廓。

![无边框双机并排](library/devices/Generic/Studio-01/previews/xhs-front-duo-borderless.png)

无边框三机（`front-trio-borderless`）以中央直立主机搭配两侧外倾机身。

![无边框三机](library/devices/Generic/Studio-01/previews/xhs-front-trio-borderless.png)

无边框六机（`front-six-borderless`）以三列两行展示六张壁纸。

![无边框六机](library/devices/Generic/Studio-01/previews/xhs-front-six-borderless.png)

三分之四斜视同时展示正面屏幕与一侧机身。侧边方向按成图中可见的机身侧边命名。近直立视角保留左右透视，机身长边更接近竖直。低机位露左侧（`three-quarter-low-left`）额外展示底面与接口。

| 三分之四斜视 | 露右侧 | 露左侧 |
| --- | :---: | :---: |
| 近直立 | `three-quarter-upright-right` | `three-quarter-upright-left` |
| | ![近直立露右侧](library/devices/Generic/Studio-01/previews/lockscreen-three-quarter-upright-right.png) | ![近直立露左侧](library/devices/Generic/Studio-01/previews/lockscreen-three-quarter-upright-left.png) |
| 低机位 | | `three-quarter-low-left` |
| | | ![低机位露左侧和底面](library/devices/Generic/Studio-01/previews/lockscreen-three-quarter-low-left.png) |
| 倾斜 | `three-quarter` | `three-quarter-mirror` |
| | ![倾斜露右侧](library/devices/Generic/Studio-01/previews/lockscreen-three-quarter.png) | ![倾斜露左侧](library/devices/Generic/Studio-01/previews/lockscreen-three-quarter-mirror.png) |

| 正面 | 多手机组合 |
| :---: | :---: |
| ![正面](library/devices/Generic/Studio-01/previews/lockscreen-front.png) | ![多手机组合](library/devices/Generic/Studio-01/previews/lockscreen-multi-device.png) |

![底部托持](library/devices/Generic/Studio-01/previews/lockscreen-handheld-bottom.png)

| 平放左倾 | 平放右倾 |
| :---: | :---: |
| ![平放左倾](library/devices/Generic/Studio-01/previews/lockscreen-flat-left.png) | ![平放右倾](library/devices/Generic/Studio-01/previews/lockscreen-flat-right.png) |

单独制作宣传图时，可发送：

```text
按照 Cover Prompt.md，制作「[作品组]」的小红书壁纸宣传图并验收归档。
```

- 宣传图参数、调用示例及平台验收：[Cover Prompt.md](Cover%20Prompt.md)
- 设备技术设计、资产结构及重建说明：[Studio-01 README](library/devices/Generic/Studio-01/README.md)

## 5. 交付规格

| 项目 | 壁纸成品 | 小红书宣传图 |
| --- | --- | --- |
| 画面比例 | 9:16 | 3:4 |
| 分辨率 | 2160 × 3840 | 1080 × 1440 |
| 图片格式 | 优先 PNG（RGB） | PNG（RGB，默认） |
| 保存位置 | `wallpapers/` | `publish/xhs/` |

仅实际像素达到 2160 × 3840 且画质通过验收的壁纸可标记为 4K；检查主体完整性、锁屏安全区域、色彩、清晰度及伪影。宣传图还须检查设备几何、屏幕适配及壁纸保真。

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

每组作品保留专用参考素材、实际提示词、原始壁纸、4K 成品及平台发布素材。完整目录与命名规则见 [AGENTS.md](AGENTS.md)。

## 7. 文档导航

| 文档 | 用途 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | 项目协作、目录命名、通用验收及文档维护规则 |
| [Workflow.md](Workflow.md) | 六阶段工作流、启动指令及人工确认规则 |
| [Mobile Wallpaper Prompt_cn.md](Mobile%20Wallpaper%20Prompt_cn.md) | 中文壁纸生成提示词模板 |
| [Cover Prompt.md](Cover%20Prompt.md) | 宣传图参数、调用方式及平台交付规范 |
| [Studio-01 README](library/devices/Generic/Studio-01/README.md) | 原创样机资产、技术设计及验证说明 |
| [作品组目录](sets/) | 已有作品及各组创作记录 |
