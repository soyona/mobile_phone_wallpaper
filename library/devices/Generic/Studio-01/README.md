# Studio-01 通用样机

生产视角包括 front、四种三分之四斜视、multi-device、flat（flat-left）、flat-right和 handheld-bottom。使用 source/compose-publication.py，参数与 workflows/static/cover.md 一致。

发布合成器也支持 iPad 和 MacBook 无边框横版。MacBook 入口校验输入为 16:10 或 1728:1117，执行等比缩放、轻圆角蒙版和居中合成。预览见 [xhs-macbook-borderless.png](previews/xhs-macbook-borderless.png)。

## 几何基准

- 标称机身宽、高、厚取 78.0、163.4、8.75 mm。网格以宽 1524 个内部单位建立，OBJ 导出时再除以 100。按键突出部分单独计算。[Apple 技术规格](https://support.apple.com/en-asia/148591)
- 参考项目内 Apple/iPhone-18-Pro-Max/official/front-silver.png 的不透明边界，分别拟合机身与屏幕的超椭圆肩部。模型半轴分别为 299、246 个内部单位，指数分别为 2.425、2.5。这些是图像拟合参数。 以机身宽、高归一并比较左上角的 50% 透明度轮廓，外轮廓与显示开口的横向偏差第 95 百分位分别为 2.23 和 1.13 个画布像素。直边单侧总内缩分别约占机身宽度的 3.26%（参考）和 3.28%（Studio-01）。这些数据对应正面投影，无法由此拆出各层边框的厚度或三维倒角截面。[正面轮廓叠图](previews/front-geometry-reference.png) · [Apple 尺寸图](https://developer.apple.com/download/files/accessories/dimensional-drawings/iphone-18-pro-max.pdf)
- 左侧三键、右侧一键的位置及长度取自正视轮廓。键帽在侧面平面内建模，分为暗色底座、斜边与按压面。键帽厚度、玻璃截面及银色表面受光为原创近似。前摄使用独立胶囊形光学模块，详见「前置摄像头光学结构」。
- 模型范围为当前正面及前侧视角的展示面。屏幕、镜头遮挡、银框均通过同一网格的深度测试生成。Apple 样机仅作测量参考，运行合成不需要该文件。
- 正面双机并排（`front-duo`）复用正面边框和屏幕蒙版。两台设备按同一比例缩放，组宽、高度上限及间距读取 `scenes.json`，柔影由机身透明度轮廓生成。[小红书预览](previews/xhs-front-duo.png)
- 无框单张正面（`front-borderless`）沿用 `front` 的屏幕蒙版、圆角、摄像头和壁纸坐标。隐藏机身后保留整机占位，仅按屏幕投影。状态栏、日期和时间在缩放前使用正面屏幕坐标。
- 无边框双机并排（`front-duo-borderless`）共用正面双机排布，以正面边框与屏幕合成后的 Alpha 作为裁切蒙版，并以 `device.json` 的机身左右边界去除侧键凸起。四角沿用原有抗锯齿轮廓，摄像头沿用原有渲染，锁屏状态栏按正面屏幕坐标定位。[小红书预览](previews/xhs-front-duo-borderless.png)
- 无边框三机（`front-trio-borderless`）复用无边框正面图层与柔影配置。位置、缩放、画面内旋转及遮挡顺序读取 `scenes.json`。锁屏先按正面坐标绘制，再随整机缩放和旋转。[小红书预览](previews/xhs-front-trio-borderless.png)
- 无边框六机（`front-six-borderless`）也复用无边框正面图层。各机身按同一比例缩放至画布允许的尺寸，网格间距、留白和较短的柔影读取 `scenes.json`。[小红书预览](previews/xhs-front-six-borderless.png)
- 正面单机在 3:4 母版上共用整机边界、缩放取整和布局，最后按需以 Lanczos 输出小红书尺寸。9:16 母版共用 `compose.py` 的原生屏幕图层，直接按设备坐标合成。无框多机、iPad、MacBook 及跨设备组合仍在目标尺寸合成，纹理使用 Lanczos，轮廓覆盖率使用面积采样，旋转蒙版使用双线性插值。
- 正面单机配对校验可从设备目录运行 `python -B source/verify-front-pair.py --full`，使用项目运行时。省略 `--full` 快测小红书。合成测试图在系统临时目录生成并自动释放。两边用同一适配策略和同一屏幕模式比对基础纹理、布局和屏内像素，边缘另查蒙版与开孔。完整检查也验证独立调用的默认适配行为。实机系统裁切需单独验证。
- 平台构图按 `scenes.json` 的 `publicationFraming` 统一正面单机、斜视、平放和有框三机的比例与垂直重心。三机先按原图层顺序叠放，再统一缩放；双机及无框多机的组宽和间距读取各自布局配置。

- 三分之四斜视使用有限距离透视投影。近直立左右视角的相机参数按 iPhone 18 Pro Max 左右产品图的可见透视拟合，两侧采用相同相机距离与相反偏航角。正面边框、底面露出量与近远侧比例可在[四色近直立对照图](previews/upright-color-reference.png)中比较。低机位露左侧（`three-quarter-low-left`）同时显示正面、左侧和底面，沿用原设备几何与底部开孔。该视角在 `lighting.json` 使用独立柔光布置，分别控制侧壁和底边的反射。 Silver（银色）通过该视角的 `colorRigs` 使用条形柔光强化倒角反射，并降低侧壁填光。四种机身颜色分别使用 `materials.json` 的表面配置控制微纹理和粗糙度；正面、斜视、多机和平放分别使用对应布光。旋转角度及相机距离统一读取 `scenes.json`；边框、屏幕蒙版、壁纸和锁屏共用同一透视映射。专项验收：`python source/verify-scenes.py hero.png left.png right.png --quarter-only`，检查四种颜色、近远边长度比例、屏幕反投影、摄像头遮挡、低机位的底面朝向及平台输出。

## 重建

在设备目录中依次执行以下命令，得到 OBJ、MTL、正面边框、屏幕蒙版及所有投影视角。

```powershell
python source/render-3d.py
python source/compose-scenes.py --build-assets
```

## 平放展示（flat-left / flat-right）

- 屏幕朝上，摄影机相对屏幕法线倾斜 51°，画面内旋转 -28°（左倾，机顶朝左）或 +28°（右倾，机顶朝右）；采用三维透视投影，底部厚度可见。
- 默认保持纯黑背景、无投影或倒影；可指定背景色。仅接收一张壁纸，支持全部发布 profile。
- `flat` 为 `flat-left` 的兼容入口，两者共享参数及预渲染资产；右倾使用独立三维投影，不镜像壁纸。
- 单独重建：`python source/compose-scenes.py --build-flat`。
- 小红书调用：`python source/compose-publication.py "壁纸_4K.png" --view flat-right --profile xhs --output "平放右倾.png"`。
- 预览：左倾 `previews/scene-flat.png`、`previews/xhs-flat.png`；右倾 `previews/scene-flat-right.png`、`previews/xhs-flat-right.png`（分别为 9:16、3:4）。

## 手持展示

### 底部托持（handheld-bottom）

- 正面设备复用 Studio-01 的机身和屏幕资产。掌部在机身后方，拇指在机身前方，腕部从画布下缘出画。
- 重建手部运行 `python source/build-handheld-bottom.py hand2.jpg`。

| 纯壁纸 | 锁屏 |
| :---: | :---: |
| ![底部托持纯壁纸](previews/xhs-handheld-bottom.png) | ![底部托持锁屏](previews/lockscreen-handheld-bottom.png) |

## 四色金属表面

- 正面金属带宽 21.5 个画布单位，后接 3 个单位石墨密封圈。该宽度参考 Silver（银色）正面 PNG 的直边亮暗转折。三维截面使用 Studio-01 的建模参数，倒角法线沿侧壁向正面渐变。参考用户提供的五张 Apple 官方机身特写，以及项目内 Apple/iPhone-18-Pro-Max/official 四色正面 PNG/PSD。仅参考喷砂、阳极氧化色泽和亮暗变化，不复制官方纹理、摄影像素、背面摄像头或结构。
- 侧壁控件与天线分隔线由 `device.json#sideAssembly` 统一配置。机身两侧各有两条分隔线，从后侧肩部贯穿侧壁与正面金属倒角，止于石墨密封圈，正面和斜视均可见。右侧下方有低凸出的控制键。见[天线分隔线正面及斜视对照](previews/antenna-wrap-comparison.png)。按键和分隔线的位置、比例参考 iPhone 18 Pro Max 的侧面可见细节；倒角截面由项目模型定义。四色与所有展示方式共用这套几何。
- 细致均匀的各向同性喷砂颗粒：两尺度确定性三维值噪声，分别影响金属反射强度、微法线和粗糙度；细颗粒不随视角漂移，不添加到屏幕、相机或胶条上。
- 柔和宽幅高光及弱中性氧化层反射：保留四色底色，避免暗色边框变成无层次黑塑料；按键与机身采用一致砂面，机加工倒角较细腻。统一参数见 `materials.json` 的 `surface`、`surfaceProfiles` 和 `presets`。
- OBJ/MTL 不依赖官方图片；程序化微纹理由 `source/render-3d.py` 实现，普通 OBJ 查看器仅显示简化材质。
- 四色全视角重建：`python source/compose-scenes.py --rebuild-all-colors`。单色全部独立视角：`python source/compose-scenes.py --build-color --color black`。重建逐像素检查原有轮廓与屏幕蒙版。
- 实际 4K 边框局部检查图：`previews/material-details.png`。全展示方式对照图：`previews/color-scenes.png`。


## 四色材质

`Silver`（银色，默认）、`Black`（黑色）、`Glacier`（冰川蓝）、`Burgundy`（酒红色），在三维视角中共用 OBJ 网格及各场景的屏幕蒙版和投影映射。材质配置位于 `materials.json`，颜色参考项目内 Apple 四色正面素材的金属边缘色调；独立三维渲染，不复制官方像素或纹理。各色分别配置前缘、抛光倒角及侧面金属的线性 RGB 和粗糙度；石墨密封圈、玻璃与镜头保持不变。

- 正面：`bezels/front-{color}.png`；其他独立视角：原 `Silver`（银色）`bezel.png` 保持不变，新色为 `bezel-{color}.png`。
- OBJ 默认引用 `Silver`（银色）MTL，其他三套 MTL 用于外部查看器替换材质库；程序渲染直接读取统一配置。
- 批量重建新增颜色：`python source/compose-scenes.py --build-colors`；单色正面：`python source/render-3d.py --front-only --color black`；单色斜视等：`python source/compose-scenes.py --build-assets --color black`。
- 单色调用：`python source/compose-publication.py wallpaper_4K.png --view flat-right --color glacier --output flat-glacier.png`。
- 混色调用：`python source/compose-publication.py hero.png left.png right.png --view multi-device --colors silver black burgundy --output mixed.png`。颜色顺序固定为中间（主图）、左侧、右侧。
- 四色验收：`python source/verify-scenes.py hero.png left.png right.png --colors-only`，生成四色场景预览及混色组合，检查屏幕、边框轮廓和平台输出。
- 对照预览：`previews/color-scenes.png`（四色 × 十种展示方式），`previews/xhs-mixed-colors.png`（中银、左黑、右酒红）。


## 独立三维灯光

- `lighting.json` 按正面、斜视、三机侧视和平放分别配置有限距离柔光、边缘条形光和补光；镜像视角自动镜像光位。每色采用受控曝光和氧化层反射，不改基色。 近直立左右视角共用镜像布光，并针对各色校准补光强度。
- 透视渲染从实际相机位置计算各表面点观察方向；只改变材质着色，不修改网格、投影蒙版、手部和原壁纸。
- 金属表面反射分为原有矩形灯反射、有限面积柔光反射及法线相关的填充照明，保持喷砂微粒和暗色层次。
- 四色逐视角验收：`python source/verify-lighting.py`。检查纯黑背景的设备轮廓、实际 4K 金属样本、平放反射差异、小红书缩放后的可读性；输出 `previews/lighting-audit.png` 与 `previews/flat-right-material-audit.png`。

## 宣传图背景预设

`source/canvas_background.py` 使用归一化画布坐标渲染 B1208 的暖灰渐变及浅中性灰。预设固定 sRGB 通道插值、柔光函数、PCG64 抖动种子及 8 位取整。同一输出尺寸与渲染环境下可复现像素，跨尺寸保持渐变和光区的相对位置。设备投影由场景布局独立控制。

四种背景的同构图对照见[项目 README](../../../../README.md#45-背景颜色)。调用方式见 [workflows/static/cover.md](../../../../workflows/static/cover.md)。

## 独立锁屏显示

`lockscreen.json` 管理布局、时钟材质、字形、字重和默认内容，`source/lockscreen.py` 在屏幕局部坐标内绘制，再由场景合成脚本投影。时钟按实际可见字形校准，以 `19:14` 为宽高基准，其他数字按字形比例排版。Solid 使用高对比度填充，Glass 在字形内混合局部模糊的壁纸与前景色，再叠加细轮廓（轮廓以四倍分辨率和圆形内缩生成，使斜边与直边的线宽更一致，再柔化并用 Lanczos 缩回屏幕尺寸）。日期、运营商、状态栏、快捷按钮和手势指示条在两种样式中共用。平台合成可逐屏覆盖时钟材质、透明度、字形和字重，覆盖值在屏幕投影前生效，调用见 [workflows/static/cover.md](../../../../workflows/static/cover.md)。

### 时钟字体

锁屏时间支持 **2 种字形**，默认使用 `classic`（经典衬线）。每种字形均可搭配 Solid（实色）或 Glass（玻璃），以及 `regular`（标准，默认）或 `semibold`（加粗）。

| 参数 | 字形 | 渲染特征 |
| --- | --- | --- |
| `stencil` | 断笔无衬线 | 2、3、9 使用独立曲线轮廓，其余数字使用字形蒙版开槽。 |
| `classic` | 经典衬线 | 优先使用 Times New Roman Bold。 |

[查看两种时钟字体的 Solid 与 Glass 对照预览](../../../../README.md#42-屏幕显示)。

两种字形的实色数字与冒号参考真机截图校准，并共用黑底玻璃填充曲线和高光参数。数字和冒号的专项校准适用于 ASCII 时间，其他文本使用字体本身的字形。首选字库缺失时按配置查找本机替代字体，外形会随字库变化。加粗通过扩张字形蒙版实现，两档共享相同的排版尺寸。

日期及运营商优先使用 Segoe UI Bold，含中文时使用 Microsoft YaHei Bold、PingFang 或 Noto Sans CJK Bold。Linux 需安装可用的衬线与无衬线字库，使用中文参数时还需安装 Noto Sans CJK Bold。三机组合会收窄两侧设备的日期与时钟，为机身重叠留出余量。

适用于全部颜色和已支持场景，包括 `master-9x16`、`master-3x4`、`xhs`。预览位于 `previews/lockscreen-*.png`；运行 `python source/verify-lockscreen.py` 验证锁屏及场景兼容性。原始壁纸、屏幕蒙版和预渲染资产不变。

合成入口会在每张锁屏输出开始时从 `lockscreen.json` 读取 `defaultDate`、`signature` 和 `defaultTime`，将同一组值传给各屏幕图层。`signature.enabled` 控制默认日期后的署名，依次排入 `separator`、`symbol` 和 `brand`。符号按 `symbolScale` 相对日期字号缩放，各部分按可见字形垂直居中，整行居中适配屏幕。传入 `--date` 时，日期整行按传入值显示。传入 `--time` 时，时钟显示指定时间。

### 状态栏布局参考

布局以用户提供的 Solid、Glass 真机截图为视觉参考，在 Studio-01 屏幕局部坐标内校准。运营商按左侧边距定位，信号、Wi-Fi 和电池图标作为一组靠右定位。电池图标用填充比例表示电量。专项校验检查图标边界、两种时钟的像素差异、圆角及开孔安全区。实际坐标与材质取值见 `lockscreen.json`。

## 底部三维结构

`device.json#bottomAssembly` 统一管理原创通用底部的 USB-C 开口、舌片、两组各五个圆孔及两颗内嵌螺丝。参数采用模型内部像素单位，以用户提供的底部参考图为外观比例参考，不作为官方精密尺寸。底部直边采用真实开孔网格，含倒角、孔壁与封闭腔底；四种机身色共用几何，孔内材质独立，沿用平放灯组。正面、屏幕及锁屏参数保持不变。

- 重建：`python source/render-3d.py` 后执行 `python source/compose-scenes.py --rebuild-all-colors`。
- 专项验收：`python source/verify-bottom.py` 生成 `previews/bottom-detail.png`，检查四种颜色底部正视及左右斜视、孔洞深度、遮挡、暗色及浅色背景。
- 平放左右场景重点验收，其他角度按实际视线隐藏底部孔洞；不得将孔洞画在壁纸或屏幕蒙版中。

## 前置摄像头光学结构

- 参考项目内 Apple iPhone-18-Pro-Max 官方正面 PNG 的胶囊形黑色光学区域、镜头位置、遮光环、镜片层次及冷色镀膜反射；采用独立三维网格和材质，不使用官方像素素材。
- `device.json#cameraAssembly.aperture` 管理横向胶囊开孔，矩形包围框 (931, 421, 300, 115)，圆角半径 57.5 px；内部镜头中心 (1172, 479)，直径 74 px。参数按参考 PNG 机身归一化比例测量换算。
- `device.json#cameraAssembly.profile` 管理内部镜头七级三维剖面，`materials.json#cameraOptics` 管理黑色光学区域、遮光环、内凹暗面及镜片材质。冷青、蓝紫反射随三维法线和视角变化。
- 四种机身色、九个原生视角使用同一光学模块；开孔蒙版由三维深度测试生成，保留屏幕外轮廓与锁屏安全区。
- 快速重建：`python source/verify-camera.py --rebuild`；验收：`python source/verify-camera.py`。检查图：`previews/camera-detail.png`、`previews/camera-lockscreen.png`。
## iPhone Duo 样机

![星白色闭合外屏竖向宣传图，使用官方边框合成](previews/xhs-iphone-duo-outer-closed-portrait.png)

平台合成入口支持 `--device iphone-duo`。几何与机身配置见 [iphone-duo.json](iphone-duo.json)，渲染实现见 [iphone_duo.py](source/iphone_duo.py)。

闭合外屏竖向直接读取[资产库中的 Apple 星白色正视 PNG](../../Apple/iPhone-Duo/official/outer-closed-portrait-star-white.png)，按透明开口嵌入壁纸，并在原尺寸画布保留开口外的 RGBA 像素。闭合外屏横向和全展开内屏由程序独立绘制。

校验时在参考图原始坐标中比较机身、屏幕及开孔轮廓，再检查 3:4 成品中的设备完整性与壁纸裁切。展开内屏可用 `--fit contain` 保留竖版壁纸的完整构图。

外屏画面按官方 1398 × 2034 像素的矩形规格等比合成。独立绘制的外屏横向几何参考 [Apple 工程尺寸图](https://developer.apple.com/download/files/accessories/dimensional-drawings/iphone-duo.pdf) 和官方正视 PNG。

闭合外屏竖向的时间和日期沿用 Studio-01 正面锁屏的默认内容和字体。日期位置、时钟位置与宽度按 Duo 闭合外屏参考图校准，日期按文字的自然比例排版。可通过锁屏参数指定字体、日期和时间。手电筒、相机快捷键沿右侧纵向排列，右上角状态区隐藏。
