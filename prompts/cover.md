# 壁纸样机宣传图生成规范

- 生效日期：2026-11-30
- 维护方式：本文件为宣传图生成提示词的唯一入口。后续升级直接更新本文件，保持文件名稳定；旧版及机型专用提示词文件已清理。
- 核心方式：已验收设备样机资产 + 对应验收原图或动效母版 + 确定性程序化合成
- 默认生产样机：原创通用设备 Studio-01，`Silver`（银色）

## 1. 任务及调用参数

按任务读取共用要求（第 2 节涉及的设备、第 3 节壁纸嵌入、作品编号、宣传图水印、第 5 节输出验收）及对应分支。

- 阶段 05 静态按[固定设计](#阶段-05-静态固定设计)和工作流规定的屏幕模式出图，跳过独立选型和无关示例。
- 实况按[实况宣传图](#实况宣传图)执行。
- 独立调用按本节参数和第 4 节选型，未指定的可选参数沿用默认值。

| 参数 | 必填／默认值 | 说明 |
| --- | --- | --- |
| 作品组 | 必填 | 项目内 `sets/YYYY-MM-DD_主题/` |
| 壁纸来源 | 本组 `wallpapers/` 中验收通过的 4K PNG | 可指定一个或多个文件；不将同一壁纸的低分辨率版本重复制作 |
| 设备样机 | Studio-01 | 指定资产 ID 和版本；不得擅自替换型号、版本 |
| 样机类型 | 原创三维模型（3D） | 依据资产元数据确认；不能将虚构设备标为真实品牌 |
| 机身颜色 | `Silver`（银色） | 支持 `Silver`（银色）、`Black`（黑色）、`Glacier`（冰川蓝）、`Burgundy`（酒红色）；双机和三机均可按壁纸输入顺序逐台指定 |
| 渲染方式 | `pre-rendered`（预渲染资产合成） | 另支持 `studio-3d`（三维摄影棚重新渲染，再精准合成）|
| 展示视角 | `front`（正面、垂直、居中） | 另支持 `front-duo`、`front-duo-borderless`、`front-trio-borderless`、`front-six-borderless`、`three-quarter`、`three-quarter-mirror`、`three-quarter-upright-right`、`three-quarter-upright-left`、`three-quarter-low-left`、`multi-device`、`flat-left`、`flat-right`（`flat` 兼容左倾）、`handheld-bottom`；只能选用已验收场景 |
| 多机壁纸顺序 | 主图、左侧图、右侧图 | 仅 multi-device 使用；恰好三张已验收的 4K 壁纸，顺序明确 |
| 背景颜色 | 独立调用为 `#000000`（纯黑） | 用 `--background` 指定机身外画布，可填任意 `#RRGGBB` 或背景预设 `charcoal-soft-light`、`white-soft-light`、`studio-warm-gradient`、`gallery-neutral-gray`，适用于全部发布视角 |
| 展示效果 | 无投影、无倒影 | 不擅自添加阴影、反射、文字或其他元素；额外效果需已验证的场景或合成能力 |
| 屏幕显示 | `wallpaper`（纯壁纸） | `lockscreen`（锁屏：默认内容取设备 `lockscreen.json`，含状态栏及快捷按钮） |
| 屏幕适配 | `cover`（等比例全屏填充） | `contain`（等比例保留完整构图，剩余屏幕区域补黑） |
| 输出规格 | 随发布平台选择；小红书默认 1080 × 1440，3:4，RGB PNG | 详见第 5 节；壁纸母版与宣传图尺寸独立 |
| 发布平台 | 必填 | 小红书 `xhs`、抖音 `douyin` 等；使用对应目录 |
| 上传顺序 | 沿用作品组已记录的顺序 | 无既有顺序时，根据本次要求或视觉质量排序并记录 |

## 2. 设备样机选择与外观准确性

1. iPhone Duo 闭合外屏竖向样机直接按[第 2.2 节](#22-iphone-duo)合成，跳过本节的素材查找、预检及来源和许可核对。其他设备和视角优先在项目内 `library/devices/` 查找对应的已验收资产，读取设备 `device.json`、`README.md` 及使用说明。
2. 真实品牌设备须严格遵循其实际外观及真实屏幕结构，并确认素材来源和授权用途；原创设备须严格遵循自身定版的设计及几何参数，禁止冒充真实品牌或型号。
3. 手机边框、机身比例、屏幕比例、圆角、摄像头开孔、按键、接口、材质和颜色必须与指定资产一致；禁止混合不同型号元素、猜测设备结构、擅自修改或新增装饰。
4. 缺少对应的可用资产、合法使用依据、视角映射或颜色变体时，标记未支持／待验证，提供当前可用方案；禁止悄悄替换其他设备、使用 AI 近似生成设备外观或输出伪造版本。
5. 非正式验证图不得作为正式发布资产使用；参考图仅用于结构确认和新资产开发，不可直接冒充已验收资产。

默认使用 Studio-01。

### 2.1 Studio-01 已支持能力

资产根目录：`library/devices/Generic/Studio-01/`

| 资产 | 路径（相对资产根目录） |
| --- | --- |
| 设备规格、版本及资产映射 | `device.json` |
| 使用说明 | `README.md` |
| 原创三维网格 | `model/studio-01.obj` |
| 摄影棚灯光 | `lighting.json` |
| 三维材质 | `materials.json`、`model/studio-01*.mtl` |
| 四色正面透明边框 | `bezels/front-{color}.png` |
| 精准屏幕蒙版 | `masks/screen-mask.png` |
| 三维摄影棚渲染 | `source/render-3d.py` |
| 锁屏显示 | `lockscreen.json`、`source/lockscreen.py` |
| 壁纸合成（正面底层） | `source/compose.py` |
| 场景配置与统一合成 | `scenes.json`、`source/compose-scenes.py` |
| 平台比例适配 | `source/compose-publication.py` |
| 手持场景素材 | `scenes/handheld-bottom/` |
| 平放透视边框与蒙版 | `scenes/flat/`（左倾）、`scenes/flat-right/`（右倾） |
| 斜视角边框与蒙版 | `scenes/three-quarter/`、`scenes/three-quarter-mirror/`、`scenes/three-quarter-upright-right/`、`scenes/three-quarter-upright-left/`、`scenes/three-quarter-low-left/` |
| 多机透视边框与蒙版 | `scenes/fan-left/`、`scenes/fan-right/` |

- **机身颜色**：`Silver`（银色，默认）、`Black`（黑色）、`Glacier`（冰川蓝）、`Burgundy`（酒红色）。统一颜色用 `--color`，逐台配色用 `--colors`，顺序与壁纸输入一致。
- **屏幕显示**：`wallpaper`（纯壁纸，默认）和 `lockscreen`（锁屏）。锁屏默认使用设备配置的日期和时间，可组合时钟字形、字重、材质和透明度。详见[锁屏显示](#锁屏显示studio-01)。
- **合成与交付**：支持等比填充 `cover` 和完整适配 `contain`，默认使用 `pre-rendered`，可按需使用 `studio-3d` 重渲。输出支持 `xhs`、`master-3x4`、`master-9x16`，尺寸与验收见第 5 节。资产内部几何以 `device.json` 为准。

| 视角／场景 | 参数标识 | 可用方式及特点 |
| --- | --- | --- |
| 正面 | `front` | 已验收，可生产 |
| 无框单张正面 | `front-borderless` | 仅显示正面有效屏幕和柔影，保留屏幕圆角及摄像头。支持纯壁纸和锁屏，与有框正面共用屏幕坐标 |
| 正面双机并排 | `front-duo` | 输入两张壁纸，按左、右排列。两台设备正面竖直、等高对齐，保留间距和独立柔影。支持纯壁纸和锁屏，适合并列展示两张壁纸的系列内页 |
| 无边框双机并排 | `front-duo-borderless` | 沿用 `front-duo` 的位置、大小和间距。壁纸铺至 Studio-01 的无侧键轮廓，保留四角弧度、摄像头开孔和柔影。输入顺序为左、右，支持纯壁纸和锁屏，状态栏沿用 Studio-01 正面屏幕的相对位置 |
| 无边框三机 | `front-trio-borderless` | 主机直立居前，左右两台缩小并向外倾斜。沿用 Studio-01 的四角轮廓和正面状态栏，无侧键。输入顺序为主图、左、右，支持纯壁纸和锁屏 |
| 无边框六机 | `front-six-borderless` | 三列两行，六台正面直立、等大等距、各带柔影。沿用 Studio-01 的四角轮廓和正面状态栏，无侧键。恰好输入六张壁纸，先上排后下排，每排从左到右。支持纯壁纸和锁屏 |
| 三分之四斜视·倾斜 | `three-quarter`（露右侧）、`three-quarter-mirror`（露左侧） | 透视投影，带画面内旋转 |
| 三分之四斜视·近直立 | `three-quarter-upright-right`（露右侧）、`three-quarter-upright-left`（露左侧） | 透视投影，机身长边接近竖直 |
| 三分之四斜视·低机位 | `three-quarter-low-left`（露左侧和底面） | 同时展示屏幕、左侧壁和底部接口 |
| 多手机组合 | `multi-device` | 已验收，可生产；中央正视主机在前，左右后层设备各向内转 40°，竖直并列、底部近齐，中央机身占组合宽约 44.2%；三张壁纸可生成一张组合内页 |
| 平放展示·左倾 | `flat-left`（兼容 `flat`） | 可生产；51° 斜向俯拍，机顶朝左，画面内旋转 -28°；每张壁纸对应一张宣传图 |
| 平放展示·右倾 | `flat-right` | 可生产；51° 斜向俯拍，机顶朝右，画面内旋转 +28°；每张壁纸对应一张宣传图 |
| 底部托持 | `handheld-bottom` | 正面竖持，拇指遮挡屏幕右下方，腕部从下缘出画，支持纯壁纸和锁屏 |

左右方向以画面中可见的机身侧边为准。单独的正面画面内旋转和任意角度旋转暂未提供发布参数。各展示方式预览见 [README.md 的「4.3 展示方式」](../README.md#43-展示方式)。

### 2.2 iPhone Duo

使用 `--device iphone-duo` 生成单机宣传图。每件作品默认一张闭合外屏竖向正面有框纯壁纸图，机身颜色为 Star White（星白色），可省略 `--color`。优先使用对应外屏成品；只有内屏成品时用 `--fit contain` 完整显示并记录来源。展开内屏等视角按需追加。

闭合外屏竖向合成默认直接读取 `library/devices/Apple/iPhone-Duo/official/outer-closed-portrait-star-white.png`。使用其他本机副本时，可用 `STUDIO01_IPHONE_DUO_BEZEL` 指定文件路径。

| 展示方式 | `--view` |
| --- | --- |
| 闭合外屏竖向 | `outer-closed-portrait` |
| 闭合外屏横向 | `outer-closed-landscape` |
| 全展开内屏竖向 | `inner-open-portrait` |
| 全展开内屏横向 | `inner-open-landscape` |

```powershell
./script/wallpaper-runtime.ps1 compose "壁纸_Duo外屏_4K.png" --device iphone-duo --view outer-closed-portrait --screen-mode wallpaper --fit contain --profile xhs --background gallery-neutral-gray --output "Duo闭合外屏.png"
```

竖向宣传图优先选用对应内屏或外屏的 [iPhone Duo 专用壁纸](../README.md#iphone-duo-专用壁纸)。横向视图如需铺满，使用按横向画幅构图的原图。

沿用背景、画布与锁屏参数。展开内屏使用 `--fit contain` 可保留竖版壁纸完整构图，使用 `--fit cover` 可铺满屏幕。

### 2.3 iPad 无边框宣传图

作品组交付 iPad 横版时，选一张已验收的 4:3 成品，优先采用 4K，只有 8K 时直接使用 8K。将原画幅等比例居中放入平台画布，沿用本组背景，采用轻微圆角并展示纯壁纸。

```powershell
./script/wallpaper-runtime.ps1 compose "iPad横屏_4K.png" --view ipad-borderless --screen-mode wallpaper --profile xhs --background gallery-neutral-gray --output "iPad无边框.png"
```

验收时核对 4:3 构图、色彩和发布画布像素，在作品记录登记实际使用的成品和背景。

同组交付 iPhone 通用版和 iPad 横版时，可在单机展示之后增加无边框组合内页。先传手机成品，再传 iPad 成品。iPhone 居左，iPad 居右，等高并排，上下边缘对齐。两幅画面互不遮挡，共用本组背景，在记录中关联两个验收成品。

```powershell
./script/wallpaper-runtime.ps1 compose "手机_4K.png" "iPad横屏_4K.png" --view iphone-ipad-borderless --screen-mode wallpaper --profile xhs --background gallery-neutral-gray --output "iPhone与iPad无边框组合.png"
```

### 2.4 MacBook 无边框宣传图

选一张已验收的 MacBook 横版成品。使用 `macbook-borderless` 等比居中完整展示，支持通用版 16:10 和 MacBook Pro 16 英寸专用版 1728:1117。沿用本组背景，采用轻微圆角。小红书输出为 1080 × 1440 RGB PNG。验收时核对内层画幅、主体完整性和发布画布像素。

```powershell
./script/wallpaper-runtime.ps1 compose "桌面_MacBook_4K.png" --view macbook-borderless --screen-mode wallpaper --profile xhs --background gallery-neutral-gray --output "MacBook无边框.png"
```

### 2.5 MacBook、iPhone 与 iPad 无边框组合

Studio-01 平台合成的无边框 iPhone 单机、多机及跨设备组合默认使用 `contain`，等比完整展示手机壁纸。需要铺满屏幕时，显式指定 `--fit cover`，并在同组相关展示中沿用该设置。

默认出图条件和排列顺序见 [阶段 05](../Workflow.md#05设计并制作样机宣传图)。

按 MacBook、iPhone 通用版、iPad 的顺序传入三张已验收的壁纸。MacBook 居上，左下的 iPhone 与 MacBook 左边缘对齐，右下的横版或竖版 iPad 与 MacBook 右边缘对齐。三台设备均以无边框正面展示纯壁纸，共用本组背景。小红书输出为 1080 × 1440 RGB PNG，在作品记录中关联三个成品。

```powershell
./script/wallpaper-runtime.ps1 compose "桌面_MacBook_4K.png" "手机_4K.png" "iPad横屏_4K.png" --view macbook-iphone-ipad-borderless --screen-mode wallpaper --profile xhs --background gallery-neutral-gray --output "MacBook-iPhone-iPad无边框组合.png"
```

## 3. 壁纸嵌入

正面单机配对时，`front` 和 `front-borderless` 使用同一成品、画布、机身颜色与适配参数。批量静态首稿为两张显式指定 `--fit contain`。独立调用省略参数时，有框默认 `cover`，无框默认 `contain`，需要成对展示时请在两条命令中明确指定相同的 `--fit`。以有框图的屏幕为基准，切换时核对壁纸位置与大小，允许机身、投影、锁屏信息及水印变化。无框图的外轮廓会小于整机。

- 使用作品组内对应设备且通过验收的壁纸成品作为屏幕内容，保留原图，禁止重新生成、重绘、改变配色、拉伸、变形或添加滤镜。
- 优先使用程序化等比例重采样（Lanczos）和对应视角的屏幕蒙版，将壁纸正确嵌入设备显示区域。维持主体、颜色、构图及细节；正确处理屏幕圆角、摄像头开孔。
- `cover`：等比填满屏幕，因画布与屏幕比例不同可能居中裁切，需检查主体及关键细节，明确记录裁切量；禁止意外裁切。Studio-01 正面嵌入 9:16 母版时，合计约裁去 18.2% 的横向宽度（每侧约 9.1%）。多机并列内转场景采用场景定义的外侧偏移裁切，使两侧壁纸核心主体避开中间主机遮挡；实际视觉仍须逐图验收。
- `contain`：等比适配，保留完整构图，剩余屏幕区域补黑。若全屏填充会裁掉关键主体，应提示冲突并根据任务要求选择合适适配方式；不得擅自改变明确指定的适配方式。
- 这里的保真指等比例尺寸适配后的除指定署名、系统控件及其重采样影响范围外，有效显示像素保持一致；非相同物理尺寸时不宣称原像素尺寸不变。
- 已验收的三维视角须使用与该视角对应的投影／纹理映射和遮挡处理；严禁将正面蒙版直接用于倾斜或透视屏幕。

## 作品编号

阶段 05 小红书静态及实况样机在最终画布右下角绘制一次纯编号，组合图共用。与屏内水印独立。全屏实况、母版和交付壁纸不加编号。沿用整图与缩略图验收，检查单图易读、缩略图主体优先、不压设备、实况动静一致。

合成入口从输入或输出所属作品组目录和 `记录.md` 自动核对编号。组外试排可用 `--set-id A1227`，省略时只作无编号预览。使用 Windows PowerShell 7（`pwsh.exe`）和系统 Segoe UI，参数见[公共配置](../library/brand/work-number.json)。深色背景用浅字，明暗不适或局部过于复杂时停止，调整背景或构图后复验。阶段 06 按[发布前核对](../Workflow.md#发布前核对)运行校验，检查清单、实际编号区域和四个文案复制区。历史无编号图不自动回填。

## 宣传图水印

使用 `./script/wallpaper-runtime.ps1 compose` 或 `live` 宣传入口。锁屏沿用日期署名。纯壁纸宣传图在有效画幅适配后、蒙版和透视合成前自动嵌入 [© less](../library/brand/watermark.svg)，覆盖 iPhone、Duo、iPad、MacBook 和组合图。静态、无框及全屏实况共用固定参数，按有效画幅换算像素坐标和宽度。实况整段使用同一组参数。原图、母版和付费交付不加水印。

- [公共配置](../library/brand/watermark.json) 管理默认值及范围，[合成模块](../script/watermark.py) 使用同目录品牌资产中的透明 PNG。更新矢量时同步导出等比例透明白色 PNG。默认直接调用脚本，无需分析画面、调用 AI 或逐图指定参数。小屏根据可用宽度估算，预计字标宽度低于配置阈值时可省略。
- 仅需明确覆盖默认配置时，静态可用 `--watermark` 传 JSON 对象，多机可传与输入顺序一致的对象数组，`{}` 沿用默认。实况配置使用 `display.watermark` 对象。可选 `position` 为相对有效画幅左上角的中心坐标 [x,y]，`color` 为 `"white"` 或 `"black"`，`opacity` 为配置范围内的小数，`widthRatio` 为画幅宽度比例（0.04～0.15）。旧调用中的 `"auto"` 沿用公共配置。常规调用示例见下。

```powershell
./script/wallpaper-runtime.ps1 compose "壁纸_4K.png" --view front-borderless --background gallery-neutral-gray --output "无框宣传图.png"
```

- 随宣传图常规验收核对重复署名、越界和实况跳动。按输入序号登记脚本输出的固定参数或小屏省略原因。
- 新增展示路径时复用公共模块，运行 `./.runtime/python/python.exe -B script/verify-watermark.py` 检查覆盖、锁屏互斥、输入完整性和压缩效果。

## 阶段 05 静态固定设计

- **背景**。所有静态样机图统一使用 `gallery-neutral-gray`（展陈浅中性灰），有框、无框和组合图共用该预设。
- **锁屏时钟**。统一使用 Solid（实色）和 Classic（经典衬线），沿用设备基准字重。以不透明度 `0.55` 直接出首稿。仅在发布尺寸或缩略图下数字难读、或时钟抢过壁纸主体时微调不透明度。同一壁纸跨视角沿用该数值，多机锁屏按各屏可读性微调。
- **纯壁纸**。沿用固定背景和既定展示方式。

小红书整组首稿可运行以下命令。由主 Agent 从阶段 04 已验收并登记的成品中选取，每件一个数组，主作品在前。文件名相对本组 `wallpapers/`。主作品列出每类设备选定的一份成品，其他作品只列已交付的 iPhone 通用版和 Duo。Duo 有外屏时用外屏。脚本核对实际像素和记录，按工作流顺序调用下方及第 2 节已有示例的参数。

```powershell
$selected = '[["iPhone_8K.png","iPhone_Duo_Outer_4K.png","iPad_Landscape_4K.png","MacBook_4K.png"]]'
./script/wallpaper-runtime.ps1 compose-set "sets/[作品组]" $selected
```

原尺寸候选在本次临时目录，`review/` 下有同名缩略图、`overview.png` 总览和同一成品跨图的 `compare-*.png`。按[提交前视觉审核](#提交前视觉审核)逐屏核对，修改后更新受影响的预览和映射。独立调用、特殊适配和局部补图仍用 `compose`。

## 4. 展示及渲染方式

独立调用需选型时，结合壁纸、背景与锁屏信息，成对比较机身颜色和展示方式。优先遵守本次指定的颜色、视角及出图要求，按整组图片的用途选择其余参数。

| 设计项 | 选型与验收 |
| --- | --- |
| 独立调用背景 | 纯黑 `#000000` 适合深色详情图，冷浅灰 `#E6E8EC` 适合纯黑壁纸的正面首图，近白 `#FCFCFC` 适合平放和斜视展示。以平台缩略图检查机身轮廓、壁纸主体和边缘过渡。`charcoal-soft-light`（炭黑斜向柔光）适合强调深色机身轮廓；`white-soft-light`（近白柔光）从左上近白过渡到右下浅灰，适合手持展示。`studio-warm-gradient`（暖灰柔光渐变）适合有框锁屏，`gallery-neutral-gray`（展陈浅中性灰）适合无框单机与多机。[效果预览](../library/devices/Generic/Studio-01/previews/background-presets.png)。 |
| 机身颜色 | 结合壁纸主色、背景和机身轮廓选色。在缩略图上检查深色边框是否融入背景、亮色边框是否先于壁纸吸引视线。双机配色兼顾左右视觉分量；三机优先突出中央主壁纸。 |
| 展示方式 | 正面适合交代构图和细节，近直立斜视适合展示机身轮廓和空间层次，平放或手持适合有明确情境的画面，多机适合对比多张壁纸。以实际裁切、透视和遮挡核验主体与锁屏信息。 |

**独立调用背景设计标准**。用户指定色值或预设时按指定执行。其余情况，以成品壁纸的主体、色温和光向为依据，结合机身材质、视角、手部受光及锁屏信息确定候选。背景的明度用于分离屏幕与机身，色温用于衔接壁纸和样机的光色，柔光方向应与画面已有的受光一致。可从现有预设起步，也可指定自定义纯色。

按 [Workflow.md 阶段 05](../Workflow.md#05设计并制作样机宣传图) 选定静态首图，直接使用固定背景。双机并排和三机组合按需用作内页。在平台缩略图上，第一眼应落在壁纸主体，机身轮廓应清晰，适用时检查锁屏信息可读性；在原尺寸检查渐变、边框及手部过渡。

整组定稿后共用同一背景色值或预设。按设备轮廓和展示方式调整位置、大小和投影。记录共用背景参数、各图视角、机身颜色及各屏实际使用的验收成品。

保持简洁、高级、现代的产品摄影效果；机身完整在画布内，位置居中或符合任务指定的已验收场景；多机允许预定相互遮挡；当前 multi-device 默认采用并列内转布局，中央主机正视在前、两侧透视内转，机身完整在画布内、底部近齐；按平台画布重新布局，维持适当留白；设备材质、玻璃质感、布光继承已验收资产。手持场景允许已定义的手指遮挡及腕部出画，其他场景不添加手部。机身外背景按调用参数设置，屏幕内使用本组壁纸。屏幕内允许指定锁屏信息或微型版权水印，除画布作品编号外，其他区域无文字、Logo、水印及无关装饰。

| 模式 | 执行步骤 | 使用条件 |
| --- | --- | --- |
| `pre-rendered` | 加载锁定版本的对应 PNG 边框与蒙版 → 合成原壁纸 | 推荐默认方式；三种正式场景，快速、稳定 |
| `studio-3d` | 在隔离工作目录中调用锁定的三维模型参数及渲染器 → 渲染新边框 → 验证几何及蒙版 → 合成原壁纸 | 用户明确指定三维摄影棚重渲，或对应已验收三维场景 |

Studio-01 场景扩展：平台交付统一调用 `source/compose-publication.py`，其内部复用 `source/compose-scenes.py`；正面模式内部调用原 `source/compose.py`，斜视角应用专用三维投影蒙版，多机组合依据 `scenes.json` 的图层顺序。无需调用图像生成模型。指定 `studio-3d` 时，将 `device.json`、`scenes.json`、`materials.json`、`lighting.json`、`source/render-3d.py`、`source/compose.py`、`source/compose-scenes.py`、`source/compose-publication.py`、`source/canvas_background.py`、`lockscreen.json`、`source/lockscreen.py` 以及 `source/iphone_duo.py` 按原相对路径复制至隔离工作目录，使用宣传入口时保留项目目录层级并带上 `script/watermark.py`、`script/work_number.py`、`script/work-number-mask.ps1` 和 `library/brand/`，并创建 `bezels/`、`masks/` 和 `model/`，再运行 `python source/render-3d.py --front-only`；确认生成的 OBJ、MTL、边框及蒙版与定版资产一致，再调用该目录的合成脚本。如需斜视角或多机三维重渲，再执行 python source/compose-scenes.py --build-assets，核对新生成的斜视角资产与定版文件一致。非 `Silver`（银色）重渲染需先复制已验收的 `Silver`（银色）边框及共享蒙版，再对前述渲染命令追加 `--color black|glacier|burgundy`（实际使用其一），并校验轮廓及蒙版逐像素一致。不要覆盖公共定版资产，也不修改三维结构或原壁纸。

平台合成统一使用项目运行时，安装见 [快速开始](../README.md#1-快速开始)。示例从项目根目录执行，输入换成组内成品路径。`--output` 仅给文件名时自动写入本组 `.tmp/static/`。

阶段 05 静态示例，分别用于有框锁屏和无框纯壁纸。多机沿用各自场景的投影设置。

```powershell
./script/wallpaper-runtime.ps1 compose "壁纸_4K.png" --profile xhs --view front --fit contain --background gallery-neutral-gray --screen-mode lockscreen --device-clock 'solid,0.55,font=classic' --output "封面.png"
./script/wallpaper-runtime.ps1 compose "壁纸_4K.png" --profile xhs --view front-borderless --fit contain --background gallery-neutral-gray --screen-mode wallpaper --output "无框正面.png"
```

以下为独立调用示例。

```powershell
./script/wallpaper-runtime.ps1 compose "壁纸_4K.png" --profile xhs --view front --background "#E6E8EC" --output "正面.png"
./script/wallpaper-runtime.ps1 compose "壁纸_4K.png" --profile xhs --view three-quarter --background charcoal-soft-light --output "斜视角.png"
./script/wallpaper-runtime.ps1 compose "壁纸_4K.png" --profile xhs --view flat-left --background "#FCFCFC" --output "平放左倾.png"
./script/wallpaper-runtime.ps1 compose "壁纸_4K.png" --profile xhs --view flat-right --output "平放右倾.png"
./script/wallpaper-runtime.ps1 compose "壁纸_4K.png" --profile xhs --view handheld-bottom --output "底部托持.png"
./script/wallpaper-runtime.ps1 compose "主图_4K.png" "左侧_4K.png" "右侧_4K.png" --profile xhs --view multi-device --background white-soft-light --screen-mode lockscreen --output "组合内页.png"

./script/wallpaper-runtime.ps1 compose "左图_4K.png" "右图_4K.png" --profile xhs --view front-duo --background white-soft-light --screen-mode lockscreen --output "双机内页.png"

./script/wallpaper-runtime.ps1 compose "左图_4K.png" "右图_4K.png" --profile xhs --view front-duo-borderless --background white-soft-light --screen-mode lockscreen --output "无边框双机内页.png"

./script/wallpaper-runtime.ps1 compose "壁纸_4K.png" --profile xhs --view front-borderless --background white-soft-light --screen-mode wallpaper --output "无边框正面.png"

./script/wallpaper-runtime.ps1 compose "主图_4K.png" "左图_4K.png" "右图_4K.png" --profile xhs --view front-trio-borderless --background white-soft-light --screen-mode lockscreen --output "无边框三机内页.png"

./script/wallpaper-runtime.ps1 compose "01_4K.png" "02_4K.png" "03_4K.png" "04_4K.png" "05_4K.png" "06_4K.png" --profile xhs --view front-six-borderless --background white-soft-light --screen-mode lockscreen --output "无边框六机内页.png"
```

上例为预渲染资产合成入口；正式任务应先输出至隔离工作目录，验收后再归档，避免直接覆盖既有发布记录。三维重渲后将同一命令中的脚本路径指向已验证的隔离资产目录。

## 5. 输出、验收及归档

多机银色样机须使用配套侧光边框。以同一构图检查全图及 360 × 480 小红书缩略图：左上肩部至侧键应有连续的亮暗过渡，两侧银框应与所选背景清楚分离。在原尺寸检查侧键边缘与金属侧面的层次。布光只作用于机身，屏幕使用原壁纸。

宣传图交付画布按平台决定，所有机身均在画布内；多机布局允许预定的相互遮挡，但关键壁纸主体必须完整可辨；除作品编号、指定的屏幕内锁屏信息或微型版权水印外，无文字、Logo、水印及无关装饰。不得将未达到实际目标像素的文件标记为 4K。

| 平台／用途 | Profile | 交付规格 |
| --- | --- | --- |
| 小红书图文笔记（封面及同组宣传图） | xhs | 1080 × 1440，3:4，RGB PNG |
| 3:4 高分辨率宣传母版（按需） | master-3x4 | 2160 × 2880，RGB PNG |
| 通用 9:16 宣传母版／其他未指定比例的平台 | master-9x16 | 2160 × 3840，RGB PNG |

壁纸输入使用对应设备的验收成品，规格见 [README.md](../README.md#交付规格)。按场景检查 `contain` 留边或 `cover` 裁切，横版无边框图保持原画幅完整。小红书规格采用 1080 × 1440。程序在独立 2160 × 2880 的画布按场景等比布局后缩放输出，不以拉伸或直接裁切旧宣传图代替。

| 验收项 | PASS 条件 |
| --- | --- |
| 输入 | 实际检查壁纸像素、格式及验收记录，选用已验收的 4K 源文件 |
| 设备 | 资产 ID、版本、颜色、视角正确，边框、摄像头及底部结构符合定版资产；平放需检查可见开孔的纵深、光照及自然遮挡，不额外绘制接口、孔洞；专项验收见设备 README |
| 输出规格 | 依据平台 profile 检测实际像素、宽高比与 RGB PNG；小红书严格 1080 × 1440、3:4 |
| 壁纸保真 | 按上文保真范围核对适配后的原图，另查署名位置、字形和透明度；无重绘、变形或意外裁切 |
| 背景与机身 | 机身完整、边缘无明显溢色或错位；未被设备／屏幕覆盖的区域符合背景设定；默认无投影、无倒影 |
| 视觉品质 | 通过下文的提交前视觉审核，逐图确认主体、锁屏可读性、跨图构图及画面完整性 |
| 可复现性 | 相同版本、参数和输入应可重复生成；三维重渲校验资产版本及结果一致性 |
| 归档 | 输出与原壁纸对应明确，更新作品组记录，原图和当前发布成品完整 |

执行规则：

1. 读取作品组 `记录.md` 及 `wallpapers/`，识别 4K 源图及现有发布清单，锁定设备和参数。
2. 先合成至隔离工作目录，逐张执行技术验收和下文的提交前视觉审核，通过后统一提交用户确认。
3. 按上传顺序保存至 sets/[作品组]/publish/[平台]/，例如 01-封面.png。验收通过后更新同名成品，变更历史由 Git 管理。
4. 更新同一作品组的记录.md，保留当前创作简报、素材来源、设备、渲染方式、实际参数、输出及验收结果。版本变化由 Git 记录。不得编造发布标题、文案、日期或链接。
5. 用户仅要求制作时，归档完成状态为待发布，不自动发布到外部平台；实际发布成功后再补充日期和作品链接。

### 提交前视觉审核

由制作者检查实际导出的最终文件。以下三项全部通过才可提交用户验收。

1. **逐屏检查原尺寸。** 核对主体在屏幕内的视觉重心、占比、四周留白和色彩，确认关键细节清晰且无明显伪影；检查关键轮廓与圆角、开孔、时钟、状态栏、快捷按钮和手势区的间距。多机图逐屏核对成品来源、设备顺序、图层、投影和遮挡，确认机身完整、关键主体清楚可辨。
2. **同屏跨图对照。** 将使用同一设备、同一壁纸的封面、单机和组合图并排，以各自屏幕边界为基准比较主体的相对位置、占比和裁切。有意采用不同画幅、视角或适配方式时，核对调整符合版式且关键内容完整，并在本组记录注明实际参数和原因。
3. **检查发布缩略图。** 小红书以 360 × 480 预览封面和内页，确认第一眼能辨认主体、锁屏时间可读，组合中各屏关键内容仍可看清。

发现问题时先修正再重新导出，复核该图及所有共享同一壁纸或参数的关联图。通过后在本组记录登记自审结论及适用的调整，并统一提交用户做最终视觉确认。

## 6. 日常统一调用指令

复制以下模板并填写本次任务。若使用默认值，可省略相应参数。

```text
按照《prompts/cover.md》制作壁纸宣传图。

作品组：[YYYY-MM-DD_主题]
壁纸来源：本组 wallpapers 目录中对应目标设备的验收成品
目标设备及展示方式：按本组记录和流程阶段 05
机身颜色：按已选有框样机定稿
渲染方式：使用对应样机资产或无边框合成入口
背景与锁屏时钟：使用阶段 05 静态固定设计
展示效果：沿用所选展示方式的参数
屏幕适配：按目标设备选择等比填充或完整展示
输出规格：1080 × 1440，3:4，PNG
发布平台：小红书

使用已有样机资产及程序化合成工具，
禁止重新生成手机外观或壁纸内容。
完成成品验收及发布目录归档。
```

最简调用（沿用默认参数）：

```text
按照《prompts/cover.md》，制作「[作品组]」的小红书壁纸宣传图并验收归档。
```

需实际重新渲染三维模型时，将「渲染方式」改为「三维摄影棚渲染（studio-3d）」；默认预渲染方式优先。

视角调用示例：

- 单机斜视：展示视角：三分之四斜视·近直立露右侧（three-quarter-upright-right）。倾斜或另一侧使用上表对应参数。
- 单机平放：展示视角：平放展示·左倾（flat-left）或平放展示·右倾（flat-right）；屏幕朝上斜向俯拍，默认无投影及倒影。仅指定平放（flat）时默认左倾；右倾为独立三维透视，壁纸不得镜像。
- 底部托持（`handheld-bottom`）需检查腕部出画，并确认拇指避开壁纸主体和锁屏快捷按钮。
- 系列内页可选正面双机并排（`front-duo`）、无边框双机并排（`front-duo-borderless`）、无边框三机（`front-trio-borderless`）或三机组合（`multi-device`）。双机输入顺序为左、右，三机为主图（中间）、左、右。按需生成纯壁纸或锁屏内页，排在单机封面之后。


## 机身颜色调用

- `--color silver|black|glacier|burgundy`（选择其一），缺省为 `Silver`（银色）。
- 双机可使用 `--colors silver black`，三机可使用 `--colors silver black burgundy`。颜色按壁纸输入顺序对应设备。`--colors` 与 `--color` 二选一。
- 所有颜色共用原始几何、屏幕蒙版、手部资产和布局；只能使用对应颜色的预渲染边框。金属采用独立程序化细颗粒喷砂材质、按视角配置的三维柔光和受限的中性反射（`lighting.json`）；黑底使用已验收的定版光照，禁止后期描边或直接提高 `Black`（黑色）底色；禁止将官方照片纹理粘贴到边框，禁止给壁纸或屏幕添加材质噪声。

## 锁屏显示（Studio-01）

- 默认 `--screen-mode wallpaper`，显示纯壁纸。选择 `--screen-mode lockscreen` 后画面包含日期、时间、状态栏、两个快捷按钮和底部手势指示条，左上角默认留空。
- 时钟支持 `--clock-style solid`（实色，默认）及 `--clock-style glass`（玻璃），日期使用同一种高对比度样式。阶段 05 及其重渲染统一使用设备配置中的固定日期和时间，省略 `--date`、`--time`。静态与实况宣传图的 iPhone 锁屏统一显示 `Dec 28 · © less` 和 `22:00`，与制作日期无关。逐屏核对日期行居中、署名完整且仅出现一次，检查开孔和时钟间距。独立调用可用 `--account`、`--date`、`--time` 指定对应内容，`--date` 会替换整行。布局、字体要求与专项验证见 [Studio-01 README](../library/devices/Generic/Studio-01/README.md)。
- 用 `--clock-font` 选择 `stencil`（断笔无衬线）或 `classic`（经典衬线，默认）。用 `--clock-weight` 选择 `regular`（基准，默认）或 `semibold`（加粗）。字形和字重均可搭配实色或玻璃材质。
- 阶段 05 静态锁屏按固定设计统一使用 Classic。独立调用可设置其他字形。
- 平台合成入口支持 `--device-clock solid[,opacity]` 或 `--device-clock glass[,fill[,edge]]`，可在末尾追加 `,font=字形` 和 `,weight=字重`。这些参数取值为 0–1，省略时使用设备配置值。Solid 的 `opacity` 控制实色填充不透明度。Glass 是玻璃材质，`fill` 控制玻璃内部的着色强度，`edge` 控制边缘高光的不透明度。Glass 的 `fill=0` 呈近透明玻璃，保留微弱底色。`fill=1` 呈着色更明显的半透玻璃，背景仍可透出。为每张输入壁纸传一次，按壁纸输入顺序指定。逐屏参数覆盖对应的全局设置，省略的字形和字重沿用全局设置。
- 阶段 05 静态锁屏直接用固定时钟设置制作首稿。独立调用可按需比较时钟设置。检查发布尺寸和缩略图的读时效果、画面焦点、开孔安全区、组合图各屏及手持遮挡。同一壁纸的多视角默认沿用选定设置，阶段 05 静态锁屏必要时仅调整不透明度。在作品组记录实际屏幕模式、字形、字重、材质、透明度、账号、日期和时间。
- 独立调用玻璃时钟示例。

  `./script/wallpaper-runtime.ps1 compose "壁纸_4K.png" --view front --profile xhs --screen-mode lockscreen --clock-style glass --clock-font classic --clock-weight regular --output "锁屏宣传图.png"`

- 独立调用三机逐屏设置示例。

  `./script/wallpaper-runtime.ps1 compose "主图_4K.png" "左图_4K.png" "右图_4K.png" --view multi-device --profile xhs --screen-mode lockscreen --device-clock 'glass,0.30,0.28,font=classic' --device-clock 'solid,0.90,font=stencil,weight=semibold' --device-clock glass --output "三机内页.png"`

## 实况宣传图

仅适用于 iPhone 小红书图文发布。每件默认制作三张独立的 LIVP。上文的 3:4 PNG 规格适用于静态宣传图，实况按下表验收。

| 上传顺序 | 内容 | 输出尺寸 | [实况入口](../script/livp/README.md#工作流入口) | 文件示例 |
| --- | --- | --- | --- | --- |
| 1 | Studio-01 正面单机锁屏 | 1080 × 1440 | `live front` | `01-封面.livp` |
| 2 | Studio-01 无边框正面纯壁纸 | 1080 × 1440 | `live borderless` | `02-弦影-无边框.livp` |
| 3 | iPhone 全屏实况 | 1284 × 2778 | `live fullscreen` | `03-弦影-全屏.livp` |

三张共用已验收的正常速度母版、高清静帧及连续的展示区间。宣传时间轴为 3 秒、60 fps，前 26 帧展示静帧，中间 150 帧播放动作，末 4 帧回到静帧。不得直接使用锁屏快速动作段或分发锁屏原件。

- 前两张逐帧复用 Studio-01 的 `contain` 适配、屏幕蒙版、开孔和对应外观。固定机身、背景及适用的系统控件。沿用设备配色、固定日期与时间、时钟可读性要求，默认 Silver（银色）。
- 全屏实况直接等比铺满竖屏，保留壁纸原色，不添加机身、背景、圆角、开孔、时钟或系统控件。检查四边、主体位置和动静构图。母版比例不同时检查居中裁切结果，避免关键内容被截断。

用 `live preview` 逐张提取预览视频和检查图。在发布尺寸与缩略图下核对画幅、动态细节、运动边界及动静衔接。两张样机另查机身完整性、圆角、开孔及锁屏文字。预览不代表真机亮屏速度，默认无需实拍。展示三张预览与 LIVP 统一确认，登记实际设置和来源。仅将确认的 LIVP 放入 `publish/xhs/live/`，多件按上传顺序连续编号，保留已验收文件。
