# Studio-01 通用样机

默认生产视角为 front、three-quarter、multi-device、flat（flat-left）、flat-right、handheld。使用 source/compose-publication.py，参数与 Cover Prompt 一致。

## 几何基准

- 标称机身宽、高、厚取 78.0、163.4、8.75 mm。网格以宽 1524 个内部单位建立，OBJ 导出时再除以 100。按键突出部分单独计算。[Apple 技术规格](https://support.apple.com/en-asia/148591)
- 参考项目内 Apple/iPhone-18-Pro-Max/official/front-silver.png 的不透明边界，分别拟合机身与屏幕的超椭圆肩部。模型半轴分别为 299、246 个内部单位，指数分别为 2.425、2.5。这些是图像拟合参数。
- 左侧三键、右侧一键的位置及长度取自正视轮廓。键帽在侧面平面内建模，分为暗色底座、斜边与按压面。键帽厚度、玻璃截面及银色表面受光为原创近似。前摄使用独立胶囊形光学模块，详见「前置摄像头光学结构」。
- 模型范围为当前正面及前侧视角的展示面。屏幕、镜头遮挡、银框均通过同一网格的深度测试生成。Apple 样机仅作测量参考，运行合成不需要该文件。

- 三分之四斜视及内部镜像视角使用有限距离透视投影，旋转角度及相机距离统一读取 `scenes.json`；边框、屏幕蒙版、壁纸和锁屏共用同一透视映射。专项验收：`python source/verify-scenes.py hero.png left.png right.png --quarter-only`，检查四种颜色、近远边长度比例、屏幕反投影、摄像头遮挡及平台输出。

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

## 手持展示（handheld）

- 单手右手正面竖持，手指仅遮挡屏幕边缘，腕部自然延伸至画布下沿。手机与壁纸均使用原有正面边框及屏幕蒙版。
- 独立手部资产：`scenes/handheld/source.png`（AI 生成的绿幕握持参考，仅提取手部）、`hand-underlay.png`（掌部底层）、`hand-overlay.png`（前景握持）。绿幕设备不作为成品设备使用。
- 手部抠图使用边缘收缩、浮点颜色去溢色、亚像素透明蒙版抗锯齿及前后景分层；前景只保留手机实际握持区域，掌部在机身后方连续补全，避免旧占位机边缘残影。
- 重建手部：`python source/build-handheld.py`；场景参数记录在 `scenes.json`，手部资产与设备正面尺寸已标定。
- 小红书调用：`python source/compose-publication.py "壁纸_4K.png" --view handheld --profile xhs --output "手持.png"`。支持全部发布 profile，默认黑底，不含外部环境。
- 预览：`previews/scene-handheld.png`、`previews/xhs-handheld.png`。

## 四色金属表面

- 保留 22 px 正面金属带、机身和屏幕几何及全部视角。参考用户提供的五张 Apple 官方机身特写，以及项目内 Apple/iPhone-18-Pro-Max/official 四色正面 PNG/PSD。仅参考喷砂、阳极氧化色泽和亮暗变化，不复制官方纹理、摄影像素、背面摄像头或结构。
- 细致均匀的各向同性喷砂颗粒：两尺度确定性三维值噪声，分别影响金属反射强度、微法线和粗糙度；细颗粒不随视角漂移，不添加到屏幕、相机或胶条上。
- 柔和宽幅高光及弱中性氧化层反射：保留四色底色，避免暗色边框变成无层次黑塑料；按键与机身采用一致砂面，机加工倒角较细腻。统一参数见 `materials.json` 的 `surface` 和 `presets`。
- OBJ/MTL 不依赖官方图片；程序化微纹理由 `source/render-3d.py` 实现，普通 OBJ 查看器仅显示简化材质。
- 四色全视角重建：`python source/compose-scenes.py --rebuild-all-colors`。单色全部独立视角：`python source/compose-scenes.py --build-color --color black`。重建逐像素检查原有轮廓与屏幕蒙版。
- 实际 4K 边框局部检查图：`previews/material-details.png`。六场景图：`previews/color-scenes.png`。


## 四色材质

`Silver`（银色，默认）、`Black`（黑色）、`Glacier`（冰川蓝）、`Burgundy`（酒红色），共用同一 OBJ 网格、屏幕蒙版、各场景映射及手持素材。材质配置位于 `materials.json`，颜色参考项目内 Apple 四色正面素材的金属边缘色调；独立三维渲染，不复制官方像素或纹理。各色分别配置前缘、抛光倒角及侧面金属的线性 RGB 和粗糙度；石墨密封圈、玻璃与镜头保持不变。

- 正面：`bezels/front-{color}.png`；其他独立视角：原 `Silver`（银色）`bezel.png` 保持不变，新色为 `bezel-{color}.png`。
- OBJ 默认引用 `Silver`（银色）MTL，其他三套 MTL 用于外部查看器替换材质库；程序渲染直接读取统一配置。
- 批量重建新增颜色：`python source/compose-scenes.py --build-colors`；单色正面：`python source/render-3d.py --front-only --color black`；单色斜视等：`python source/compose-scenes.py --build-assets --color black`。
- 单色调用：`python source/compose-publication.py wallpaper_4K.png --view flat-right --color glacier --output flat-glacier.png`。
- 混色调用：`python source/compose-publication.py hero.png left.png right.png --view multi-device --colors silver black burgundy --output mixed.png`。颜色顺序固定为中间（主图）、左侧、右侧。
- 四色验收：`python source/verify-scenes.py hero.png left.png right.png --colors-only`，生成四色场景预览及混色组合，检查屏幕、边框轮廓和平台输出。
- 对照预览：`previews/color-scenes.png`（四色 × 六场景），`previews/xhs-mixed-colors.png`（中银、左黑、右酒红）。


## 独立三维灯光

- `lighting.json` 按正面、斜视、三机侧视和平放分别配置有限距离柔光、边缘条形光和补光；镜像视角自动镜像光位。每色采用受控曝光和氧化层反射，不改基色。
- 透视渲染从实际相机位置计算各表面点观察方向；只改变材质着色，不修改网格、投影蒙版、手部和原壁纸。
- 金属表面反射分为原有矩形灯反射、有限面积柔光反射及法线相关的填充照明，保持喷砂微粒和暗色层次。
- 四色逐视角验收：`python source/verify-lighting.py`。检查纯黑背景的设备轮廓、实际 4K 金属样本、平放反射差异、小红书缩放后的可读性；输出 `previews/lighting-audit.png` 与 `previews/flat-right-material-audit.png`。

## 独立锁屏显示

`lockscreen.json` 管理布局与默认内容，`source/lockscreen.py` 在屏幕本地坐标中绘制，与模型、材质、光线、边框及场景配置解耦。默认纯壁纸；选择 `--screen-mode lockscreen` 后显示 `lockscreen.json` 中的默认账号、信号、Wi-Fi、满电、Mon Apr 22、10:00、手电筒、相机。可使用 `--account`、`--date`、`--time` 覆盖合成内容。前景颜色依据壁纸局部亮度自动选择，快捷按钮使用半透明深色底及白色图标。使用 Pillow 内置可缩放字体（Pillow >= 10.1），无需复制系统字体。顶部状态栏与账号对齐胶囊开孔中心，文字按可见字形居中，账号、日期、时间分别配置字号和字重，日期与时间可分别配置不透明度，让壁纸纹理透过字形；屏幕圆角与摄像头安全区须通过蒙版检查。默认内容及实际布局参数以 `lockscreen.json` 为准。

适用于全部颜色和已支持场景，包括 `master-9x16`、`master-3x4`、`xhs`。预览位于 `previews/lockscreen-*.png`；运行 `python source/verify-lockscreen.py` 验证锁屏及场景兼容性。原始壁纸、屏幕蒙版和预渲染资产不变。

### 状态栏布局参考

参考 Apple 官方 [iOS 27 UI Kit — iPhone 18 Pro Max / Dark Background](https://www.sketch.com/s/04c24d8b-38fb-4afb-8836-36617e022f02/f/E56598F0-1F13-4C76-B3D6-2B4BDFCA0046#Inspect)，Inspect 实测画板 440 × 62、右组中心 Y=32.495、图标间距 8；Cellular 20.32 × 16.33（含顶部内边距）、Wi-Fi 20.67 × 15.33、Battery 32 × 15，图标组右缘距画板右边 43.76。以上为设计稿单位，仅作比例参考，不作为设备物理像素或官方锁屏规范。

Studio-01 使用原创图标，独立校准屏幕局部坐标：中心 Y=3.44%（约 107 px），右缘 X=90%（约 1282 px），信号 64 × 48、Wi-Fi 65 × 46、电量 100 × 46、间距 25 px；账号中心 X=18%，与状态栏均对齐胶囊开孔中心；状态组位于开孔右侧，横向间隔至少 30 px。日期中心 Y=11.5%，时间中心 Y=20.5%，底部快捷按钮保持 Y=91%。图标实际可见包围框居中对齐，原字体及屏幕投影不变。测试校验各图标尺寸、中心、间距及蒙版安全区。

## 底部三维结构

`device.json#bottomAssembly` 统一管理原创通用底部的 USB-C 开口、舌片、两组各五个圆孔及两颗内嵌螺丝。参数采用模型内部像素单位，以用户提供的底部参考图为外观比例参考，不作为官方精密尺寸。底部直边采用真实开孔网格，含倒角、孔壁与封闭腔底；四种机身色共用几何，孔内材质独立，沿用平放灯组。正面、屏幕及锁屏参数保持不变。

- 重建：`python source/render-3d.py` 后执行 `python source/compose-scenes.py --rebuild-all-colors`。
- 专项验收：`python source/verify-bottom.py` 生成 `previews/bottom-detail.png`，检查四种颜色底部正视及左右斜视、孔洞深度、遮挡、暗色及浅色背景。
- 平放左右场景重点验收，其他角度按实际视线隐藏底部孔洞；不得将孔洞画在壁纸或屏幕蒙版中。

## 前置摄像头光学结构

- 参考项目内 Apple iPhone-18-Pro-Max 官方正面 PNG 的胶囊形黑色光学区域、镜头位置、遮光环、镜片层次及冷色镀膜反射；采用独立三维网格和材质，不使用官方像素素材。
- `device.json#cameraAssembly.aperture` 管理横向胶囊开孔，矩形包围框 (931, 421, 300, 115)，圆角半径 57.5 px；内部镜头中心 (1172, 479)，直径 74 px。参数按参考 PNG 机身归一化比例测量换算。
- `device.json#cameraAssembly.profile` 管理内部镜头七级三维剖面，`materials.json#cameraOptics` 管理黑色光学区域、遮光环、内凹暗面及镜片材质。冷青、蓝紫反射随三维法线和视角变化。
- 四种机身色、七个原生视角使用同一光学模块；开孔蒙版由三维深度测试生成，保留屏幕外轮廓与锁屏安全区。
- 快速重建：`python source/verify-camera.py --rebuild`；验收：`python source/verify-camera.py`。检查图：`previews/camera-detail.png`、`previews/camera-lockscreen.png`。
