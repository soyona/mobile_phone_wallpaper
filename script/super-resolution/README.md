# 本地短视频增强

在项目根目录使用 PowerShell 7。复用项目 Python、实况环境的 FFmpeg 和已有 Upscayl Vulkan 命令行引擎。引擎及模型目录读取本机 `.runtime/upscayl.local.json` 中的 `engine`、`models`、`model`。无需另建 Python 环境。引擎仅处理本地帧。

## 原生 2× 一次性准备

从 [第三方 NCNN 转换仓库](https://huggingface.co/bpawnzZ/Real-ESRGAN-x2plus-NCNN/tree/main) 下载 x2plus 的 .param 和 .bin，分别保存为 .runtime/sr2x/raw.param 和 .runtime/sr2x/raw.bin。执行 `.runtime/python/python.exe -B script/super-resolution/prepare_x2.py`。脚本核对两个文件的 SHA-256，将动态像素重排替换为固定步长卷积，在 .runtime/sr2x/models 生成 Upscayl 可读的模型。仅用于偶数尺寸输入。

## 候选与对照

先试 0.2 秒，再决定是否处理完整选段。以下示例要求原件位于 `preprocessing/input/av/smoke.mp4`。任务名必须未使用。

```powershell
$py = '.runtime/python/python.exe'
& $py -B script/super-resolution/test_sr.py
& $py -B script/super-resolution/video.py smoke.mp4 smoke-test --start 4.9 --end 5.1 --model real-esrgan-2x --scale 2 --compare
& $py -B script/super-resolution/compare.py smoke-test --crop 740 1040 360 360
```

- 输入为单视频、最多一条音轨、恒帧率、逐行、偶数宽高、方形像素的 8 位限幅 BT.709 YUV420 短片。时间以秒计，起止对齐帧边界，结束位置不含。仅确认源信号符合要求而缺少色彩标签时使用 `--assume-709`。
- `--native` 从模型名末尾的 -2x、-3x 或 -4x 推断，其他命名需显式指定。`--scale` 对应输出倍率，默认 2。两者不同会发生尺寸调整，4× 权重输出 2× 不等于原生 2× 推理。模型名和倍率需匹配本机文件。
- FFmpeg 拆出无损 PNG，Upscayl 按帧增强。合成 H.264 CRF 0 MP4，编码阶段无损，RGB 转 YUV420 仍有色度采样损失。单音轨重编码为 AAC。程序只核对音轨存在性，另需检查同步。临时帧随处理结束释放。
- 在 `preprocessing/.tmp/[任务名]/` 查看 candidate.mp4、run.json、engine.log。加 `--compare` 同时输出 lanczos.mp4。对照工具按输出像素指定偶数坐标及宽高，生成左侧 Lanczos、右侧 AI 的局部视频与首中末帧。
- 按[素材质量标准](../../preprocessing/quality.md)检查纹理、暗部、运动和闪烁。无明确收益时直接采用原件或传统缩放。确认后按[预处理工作流](../../preprocessing/Workflow.md)归档。
