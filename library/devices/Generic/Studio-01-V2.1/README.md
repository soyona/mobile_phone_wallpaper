# Studio-01 V2.1 银色样机

默认生产视角为 front、three-quarter、multi-device。使用 source/compose-publication.py，参数与 Cover Prompt V2.4 一致。V2.0 位于同级 Studio-01 目录。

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
