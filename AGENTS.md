# 项目协作指南

## 目录说明

以一组壁纸为单位保存创作与发布文件。以下路径相对于项目根目录；`[作品组]` 对应 `YYYY-MM-DD_主题`，当前作品组为 `2026-11-30_慵懒趴猫`。

| 路径 | 用途 |
| --- | --- |
| `AGENTS.md` | 项目协作规则、目录约定和验收要求。 |
| `README.md` | 项目使用说明、生产流程和调用方式。 |
| `Workflow.md` | 壁纸制作六阶段工作流、启动指令、阶段指令与人工确认规则。 |
| `Mobile Wallpaper Prompt_cn.md` | 壁纸生成的中文提示词模板。 |
| `Cover Prompt.md` | 宣传图生成的唯一提示词模板。 |
| `library/devices/Apple/` | Apple 设备参考资产，当前包含 `iPhone-18-Pro/` 和 `iPhone-18-Pro-Max/`。各型号目录保存来源说明及许可文件。 |
| `library/devices/Apple/[型号]/official/` | 官方 PNG、PSD 设备边框素材。 |
| `library/devices/Apple/[型号]/references/` | 对应型号的补充参考素材目录。 |
| `library/devices/Generic/Studio-01/` | 当前通用样机资产，包含 `device.json`、`scenes.json`、`materials.json`、`lighting.json`、使用说明和来源说明。 |
| `library/devices/Generic/Studio-01/model/` | 三维网格 OBJ 和材质 MTL。 |
| `library/devices/Generic/Studio-01/bezels/` | 正面透明设备边框。 |
| `library/devices/Generic/Studio-01/masks/` | 正面屏幕蒙版。 |
| `library/devices/Generic/Studio-01/scenes/` | 展示场景边框、投影蒙版及独立手部素材，包含 `three-quarter/`、`three-quarter-mirror/`、`fan-left/`、`fan-right/`、`flat/`（左倾）、`flat-right/`（右倾）、`handheld/`（独立手部前后景资产）。 |
| `library/devices/Generic/Studio-01/source/` | 建模、渲染、壁纸合成和场景校验脚本；平台交付入口为 `compose-publication.py`。 |
| `library/devices/Generic/Studio-01/previews/` | 当前样机的几何检查图和场景预览。 |
| `sets/_template/` | 新作品组模板，含 `记录.md`、`sources/`、`wallpapers/` 和 `publish/`。 |
| `sets/[作品组]/记录.md` | 当前创作简报、实际提示词、素材来源、验收及发布信息。 |
| `sets/[作品组]/生成提示词.md` | 本组使用的独立创作提示词；当前慵懒趴猫作品组已有此文件。 |
| `sets/[作品组]/sources/` | 本组专用的原始参考图片。 |
| `sets/[作品组]/wallpapers/` | 壁纸原始生成图和验收通过的 4K 成品，以 `_4K` 区分交付规格。 |
| `sets/[作品组]/publish/xhs/` | 当前小红书上传图片，包括单机宣传图和多手机组合封面。其他平台按实际需要在 `publish/` 下建目录。 |

## 使用规则

制作一组壁纸时，以 [Workflow.md](Workflow.md) 为统一执行入口，依次完成创作简报、初始化作品组、生成壁纸、制作 4K 成品、制作样机宣传图和整理发布素材。创作简报、壁纸生成结果和宣传图须经用户确认后推进，其余阶段在验收通过后自动执行。支持从已有作品组记录恢复进度。以下规则作为各阶段的文件管理约定。

1. **建组**。复制 `sets/_template/`，用创作日期和主题命名，例如 `sets/2026-11-30_雾山/`。同日同名的另一组可追加 `-02`。
2. **收素材**。专用参考图保留原文件，放入 `sources/`。公共素材保存在 `library/`，各组在 `记录.md` 中引用相对路径。每份素材登记文件、来源网页或出处，以及用于哪张壁纸。仅有链接时可只登记网址和用途，自有素材可注明“自拍”或“原创”。
3. **存成品**。在 `记录.md` 写下本次简报和实际使用的提示词，将最终壁纸放入 `wallpapers/`。平台用的封面、样机图、裁切或压缩版本另存到对应的发布目录，保留壁纸原图。
4. **备稿与发布**。每个平台按上传顺序命名，如 `01-封面.jpg`、`02-青山.jpg`。在同一份 `记录.md` 登记平台、标题、文案，以及每张上传图对应的壁纸原图。发布成功后补上实际发布日期和作品链接。

## 提示词模板

| 用途 | 文件 |
| --- | --- |
| 生成壁纸 | `Mobile Wallpaper Prompt_cn.md` |
| 宣传图通用模板（当前） | `Cover Prompt.md` |

修改 `Mobile Wallpaper Prompt_cn.md` 后，同步更新 README。

单次创作的主体、风格、配色、氛围与构图填入本次提示词。制作样机宣传图时，按 Cover Prompt.md 优先调用已验收的指定设备样机资产及程序化合成工具，将原始壁纸等比例嵌入屏幕；不得重新生成设备外观或壁纸内容。

## 成品验收

- **壁纸**：检查导出文件的实际像素，达到 2160 × 3840 才标记为 4K。优先交付 PNG，并确认主体清晰、关键细节避开锁屏时间与图标。
- **样机图**：检查对应发布平台画布中的机身是否完整（小红书 3:4、1080 × 1440；壁纸原图仍为 9:16），屏幕圆角与开孔是否匹配机型，嵌入的壁纸是否保持原有色彩与比例。

宣传图生成提示词仅维护根目录 Cover Prompt.md 一份。后续升级直接修改此文件，文件名保持稳定；更新参数、调用示例与相关说明，不新增历史版或机型专用提示词副本。

所有项目文件和目录采用稳定名称，名称不附加版本号。直接更新现有文件，版本变化统一由 Git 管理；不维护版本变更记录、历史副本或版本归档目录。作品记录保留当前创作、来源、参数、验收和发布信息。

## Studio-01 锁屏显示

`library/devices/Generic/Studio-01/lockscreen.json` 管理独立锁屏配置；`source/lockscreen.py` 绘制屏幕内信息，`source/verify-lockscreen.py` 验证合成。默认纯壁纸，锁屏模式默认账号 Zac、日期 Mon Apr 22、时间 10:00，含状态栏及快捷按钮。锁屏仅作用于宣传图，随设备屏幕投影和遮挡；验收文字可读性、开孔安全区及各视角一致性，并在作品记录登记参数。

## Studio-01 底部结构

`device.json#bottomAssembly` 维护统一底部三维开孔参数，包含 USB-C 腔体、舌片、两组各五个圆孔和两颗内嵌螺丝。四种机身色及全部视角从统一模型渲染。用 `source/verify-bottom.py` 验收底部结构及 `previews/bottom-detail.png`，平放左右倾斜重点检查开孔纵深、倒角及遮挡；保持屏幕蒙版、锁屏和原始壁纸不变。
