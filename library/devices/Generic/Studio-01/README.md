# Studio-01 银色样机

默认生产视角为 front、three-quarter、multi-device。使用 source/compose-publication.py，参数与 Cover Prompt 一致。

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

## 银色材质

- 保持 22 px 正面银色带、机身和屏幕几何及所有视角布局。材质参考项目内 Apple/iPhone-18-Pro-Max/official/front-silver.png 和 front-silver.psd 的合成图细节；没有复制官方纹理或图层。
- 使用物体坐标下的确定性三维微颗粒，替代周期性正弦纹路；侧面、正面和倒角分别控制纹理强度。颗粒同时轻微影响表面法线、粗糙度和反射亮度，不改变网格、轮廓或屏幕蒙版。
- 侧面／正面银带／亮倒角粗糙度为 0.43／0.35／0.20。柔光箱反射采用四次幂平滑混合，避免取最大值时的高光接缝；多机左右侧面保留各自条形灯，保持按键和倒角层次。
- 官方正面素材用于参考微颗粒和亮暗过渡；侧面材质仍为原创近似。OBJ/MTL 包含基础材质参数，程序化微纹理由 source/render-3d.py 实现，通用 OBJ 查看器不会自动复现。
