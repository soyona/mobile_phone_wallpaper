# Studio-01 银色样机

默认生产视角为 front、three-quarter、multi-device、flat（flat-left）、flat-right、handheld。使用 source/compose-publication.py，参数与 Cover Prompt 一致。

## 几何基准

- 标称机身宽、高、厚取 78.0、163.4、8.75 mm。网格以宽 1524 个内部单位建立，OBJ 导出时再除以 100。按键突出部分单独计算。[Apple 技术规格](https://support.apple.com/en-asia/148591)
- 参考项目内 Apple/iPhone-18-Pro-Max/official/front-silver.png 的不透明边界，分别拟合机身与屏幕的超椭圆肩部。模型半轴分别为 299、246 个内部单位，指数分别为 2.425、2.5。这些是图像拟合参数。
- 左侧三键、右侧一键的位置及长度取自正视轮廓。键帽在侧面平面内建模，分为暗色底座、斜边与按压面。键帽厚度、玻璃截面及银色表面受光为原创近似。前摄使用 Studio-01 的单圆孔设计。
- 模型范围为当前正面及前侧视角的展示面。屏幕、镜头遮挡、银框均通过同一网格的深度测试生成。Apple 样机仅作测量参考，运行合成不需要该文件。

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

Silver（银色，默认）、Black（黑色）、Glacier（冰川蓝）、Burgundy（酒红色），共用同一 OBJ 网格、屏幕蒙版、各场景映射及手持素材。材质配置位于 `materials.json`，颜色参考项目内 Apple 四色正面素材的金属边缘色调；独立三维渲染，不复制官方像素或纹理。各色分别配置前缘、抛光倒角及侧面金属的线性 RGB 和粗糙度；石墨密封圈、玻璃与镜头保持不变。

- 正面：`bezels/front-{color}.png`；其他独立视角：原 Silver `bezel.png` 保持不变，新色为 `bezel-{color}.png`。
- OBJ 默认引用 Silver MTL，其他三套 MTL 用于外部查看器替换材质库；程序渲染直接读取统一配置。
- 批量重建新增颜色：`python source/compose-scenes.py --build-colors`；单色正面：`python source/render-3d.py --front-only --color black`；单色斜视等：`python source/compose-scenes.py --build-assets --color black`。
- 单色调用：`python source/compose-publication.py wallpaper_4K.png --view flat-right --color glacier --output flat-glacier.png`。
- 混色调用：`python source/compose-publication.py hero.png left.png right.png --view multi-device --colors silver black burgundy --output mixed.png`。颜色顺序固定为主图、左侧、右侧。
- 四色验收：`python source/verify-scenes.py hero.png left.png right.png --colors-only`，生成四色场景预览及混色组合，检查屏幕、边框轮廓和平台输出。
- 对照预览：`previews/color-scenes.png`（四色 × 六场景），`previews/xhs-mixed-colors.png`（中银、左黑、右酒红）。


## 独立三维灯光

- `lighting.json` 按正面、斜视、三机侧视和平放分别配置有限距离柔光、边缘条形光和补光；镜像视角自动镜像光位。每色采用受控曝光和氧化层反射，不改基色。
- 透视渲染从实际相机位置计算各表面点观察方向；只改变材质着色，不修改网格、投影蒙版、手部和原壁纸。
- 金属表面反射分为原有矩形灯反射、有限面积柔光反射及法线相关的填充照明，保持喷砂微粒和暗色层次。
- 四色逐视角验收：`python source/verify-lighting.py`。检查纯黑背景的设备轮廓、实际 4K 金属样本、平放反射差异、小红书缩放后的可读性；输出 `previews/lighting-audit.png` 与 `previews/flat-right-material-audit.png`。
