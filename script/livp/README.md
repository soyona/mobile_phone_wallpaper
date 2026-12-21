# Windows 实况壁纸工具

本项目用自己的两份百度网盘样本验证容器结构。工具不会上传文件。iOS 能否播放必须在下载后验证。

## 制作

安装项目 Python 后，在项目根目录运行一次 `./script/livp/setup.ps1`。需要 Windows x64、PowerShell 7 和 PyPI 网络访问。依赖单独放在 `.runtime/livp/`，不会更改静态壁纸运行时。当前电脑装好依赖后可离线使用。

**关键帧动画**。将一段只包含一次完整动作、结尾为静止构图的竖屏 SDR MP4 或 MOV 拖到 [make-key.cmd](make-key.cmd)。工具以 60 fps 采样整段，等间距选择含起点和终点的 9 个画面，放到第 77～85 帧（从零计），前后分别保持首尾画面。输出为视频旁的 `文件名-key.livp`，封面和视频均为 856 × 1852。相册中动作很快。该入口复用了《弦影》的关键时段，但《弦影》原版逐帧设计，自动采样效果需要单独验收。不要对已经编排好的 159 帧视频再次应用自动采样。

**高清封面**。可将匹配动作终点的 2140 × 4630 不透明 RGB PNG 与视频一起拖到 [make-key.cmd](make-key.cmd)。若已有通过验收的本工具 856 × 1852 LIVP，将它与 PNG 一起拖到 [make.cmd](make.cmd)，生成 `文件名-hd.livp`。仅重配 UUID 和封面，MOV 不重编码。两种输入顺序均可，遇到重名停止。工具比较缩小后的封面与标记帧，任一通道平均绝对误差达到 3 时停止。此阈值为本地检查值。

**原有高清模式**。视频加 PNG 拖到 [make.cmd](make.cmd) 仍使用 71 帧时间轴，PNG 应匹配输出第 1.42 秒的画面，对本次 60 fps 测试源约为第 67 帧。P 组已在墙纸编辑器中预览，实际唤醒未确认。

**单视频**。仅拖入视频时保持原有 3:4 模式，取开头约 2 秒，居中裁切到 1440 × 1920，以横向 HEVC 存储，按原生可变帧率时间表播放 71 帧，时长约 2.643 秒。封面取自输出第 1.42 秒。两种模式都保留静音音轨，不使用输入声音。3:4 版本在竖长屏幕设置墙纸时还会裁切两侧。

默认使用 J 组时间轴。J、K、M、O、P 组在 iPhone 12 Pro Max（iOS 26.5.2）上的成功反馈仅确认墙纸编辑器能播放。保存墙纸后熄屏再唤醒，是否还原原动画尚未确认。原生对照 control 已通过实际唤醒测试。自动化回归仅核对文件结构和数据一致性。

在默认 `make` 命令末尾添加 `--compact` 可生成已通过编辑器预览的 856 × 1852 全面屏样本。同一动画的 `--fullscreen` 版本（1284 × 2778）和 `--wide1080` 版本（1080 × 2336）均无法开启锁屏动效。三项互斥，均保留五轨时间轴，不改变拖放默认规格。

本机缓存 `.runtime/livp/timeline.bin` 仅保留时间表、轨道结构和选定的元数据。它不含原始照片、视频帧或录音。迁移时请一并复制该文件，或保留原始 `.tmp/success.livp` 用于首次自动提取。缓存与原始模板都受 SHA-256 校验。模板中的逐帧信息与评分来自原生样本，未按新画面重新计算，部分字段含义未知。不要公开分发模板或私人对照组。

使用 `make` 的 `--hybrid` 选项可复现 O 组。它从 856 × 1852 动态视频的标记帧放大生成 1284 × 2778 封面。该组合已通过编辑器预览，放大仅改变像素尺寸。此选项与其他尺寸选项互斥。

## 命令行

在项目根目录执行，输出路径必须是新路径。

```powershell
$py = '.runtime/python/python.exe'
$tool = 'script/livp/livp.py'
& $py $tool inspect .tmp/success.livp
& $py $tool unpack .tmp/success.livp .tmp/resources
& $py $tool repack .tmp/success.livp .tmp/control.livp
& $py $tool make .tmp/input.mp4 .tmp/output.livp
& $py $tool make .tmp/action.mp4 --key
& $py $tool make .tmp/action-key.livp --master .tmp/cover.png
& $py $tool make .tmp/input.mp4 .tmp/portrait.livp --master .tmp/cover.png
& $py script/livp/test_livp.py
```

`inspect` 只支持样本使用的双资源 Store ZIP、普通 32 位 MOV 块和 stco 偏移表。它检查 CRC、索引、时间表、样本数和媒体块边界。共享 UUID 数量供辅助判断。检测结果无法代替 iOS 墙纸资格判断。重封装时保留资源名、日期和原始内容，重新构建 ZIP 与 LIVP 索引。

诊断选项 `--legacy`、`--rotate` 和 `--template` 会切回早期的 60 fps 实验路径。早期公开模板来自 [live-photo-batch](https://github.com/pudding0503/live-photo-batch/blob/main/prepare_wallpaper_video.py)，见 [MIT 许可](LICENSE.live-photo-batch)。

## 交付验收

《弦影》B1220-key-hd 使用手工编排的 159 帧动画与 2140 × 4630 高清封面，在 iPhone 12 Pro Max（iOS 26.5.2）上已通过实际亮屏验收。用户确认扫光完整、弦面起伏流畅、静态细节清晰、动静切换自然。其他机型与自动采样的作品需另行验证。

若编辑器能播放但实际亮屏基本不动，先在“设置”→“电池”中关闭低电量模式，保留当前墙纸，熄屏后再次唤醒。《弦影》B1220-key 在 iPhone 12 Pro Max（iOS 26.5.2）上关闭低电量模式后，实际亮屏完整呈现扫光与弦面起伏，播放流畅。相册扫光较快，设置预览和实际亮屏较慢。该结果来自关键帧前集中编排的 159 帧实验文件，不能直接推广到默认的 71 帧输出。

1. 从 Windows 百度网盘上传新生成的单个 LIVP。私人对照组含原始照片和录音，不能作为公开领取文件。
2. 用另一个账号从 iPhone 百度网盘保存至相册，确认是新条目。分别记录相册长按、编辑器预览、保存后熄屏再唤醒三个结果。实际唤醒时观察作品特有的运动，例如银光是否沿银弦移动。仅出现整体缩放或静止封面时，不能判定为通过。
3. 正式发布前，通过小红书实际允许的领取入口，用普通账号验证下载和设置，记录是否需要登录、转存或额外操作。

依赖包括 [pillow-heif](https://pypi.org/project/pillow-heif/1.1.1/) 和 [imageio-ffmpeg](https://pypi.org/project/imageio-ffmpeg/0.6.0/)。第三方二进制文件仅装在本地运行目录。
