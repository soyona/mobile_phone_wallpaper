# Windows 实况壁纸工具

本项目用自己的两份百度网盘样本验证容器结构。工具不会上传文件。iOS 能否播放必须在下载后验证。

## 工作流入口

根目录 PowerShell 7 先运行 `./script/live/runtime.ps1 install`，首次执行 `./script/livp/setup.ps1`。按下方说明准备本机时间轴缓存。运行 `./script/live/runtime.ps1 check` 校验时间轴哈希、宣传元数据、HEIC/HEVC 编码与样机依赖。实况依赖缺失不影响普通静态工作流。

用相对于配置文件的路径编写 `motion/motion.json`。示例假定 2 秒母版，有效动作从 0.25 秒至 1.65 秒。

```json
{
  "master": "master.mp4",
  "still": "still.png",
  "action": {"start": 0.25, "end": 1.65},
  "display": {
    "range": [15, 99],
    "background": "#C4C6CB",
    "color": "silver",
    "clock": "solid,0.70,font=classic,weight=regular"
  }
}
```

- `master` 用本地 SDR MP4/MOV，建议按目标画幅制作。宣传入口接受 60 fps 网格上 9 至 600 帧。两张样机先适配到 856 × 1852，全屏实况直接适配到 1284 × 2778，比例不同时均等比缩放后居中裁切。静帧 `still` 是动作终点的 2140 × 4630 不透明 RGB PNG。两者必须对齐。
- `action` 只控制锁屏。秒数按 60 fps 就近取帧，首尾均包含，终点不能超出最后一帧。省略时使用所选预设的源区间，普通窗口取整段。可换成 `"action":{"frames":[15,24,33,45,60,72,82,91,99]}`，从 0 开始，严格递增。手选帧数量须匹配播放配置。总帧数、时长与标记时刻见 `live settings`。实机表现需逐件确认。
- 已手工编排的作品用 `"prearranged":"key.mp4"` **替换** `action`，直接编码与配置帧数相符的预排视频，不二次抽样。宣传仍从 `master` 取材。
- `display` 只控制宣传。可选 `range` 使用同一 60 fps 网格的闭区间，省略时使用整段。可在 `display.watermark` 传入[宣传图水印](../../workflows/live/cover.md#宣传图水印)参数对象。无框与全屏直接使用固定配置，静帧和动作帧共用同一组参数。三个宣传命令共用该区间，`fullscreen` 忽略机身、背景和时钟设置，无需修改已有配置。样机外观与验收见[宣传图规范](../../workflows/live/cover.md#实况宣传图)。

### 锁屏参数入口

公共设置见 [lock.json](../motion/lock.json)，动作窗口及设备证据见 [playback.json](../motion/playback.json)。[参数字典](../motion/锁屏参数.md)区分已验证组合、模板约束和可继续探索的参数。运行 `./script/live/runtime.ps1 live settings` 核对配置、模板和各窗口时长。编码时长和实际亮屏时长分开报告。

### 锁屏尺寸与兼容性

`motion.json` 的可选字段 `lockSize` 只控制锁屏动态视频。省略或填 `"856x1852"` 沿用原规格。已有配置只需增加一行 `"lockSize": "886x1920",`（放在 `"master"` 前）。使用下方相同的预检和封装命令。两档均配 2140 × 4630 高清静帧，宣传、拖放工具和播放窗口不随此项改变。未知规格会报错。

`live plan` 与 `live preflight` 会报告所选尺寸。计划和保护框仍用原坐标系，工具按目标尺寸换算保护框。预检按所选分辨率解码，封装后另核对实际显示方向、像素、配对、帧数、动作和标记帧。取帧图只检查动作，清晰度须看成包解码和真机。

| 动态尺寸 | 本项目墙纸编辑器实测 | 使用建议 |
| --- | --- | --- |
| 856 × 1852 | 可开启并预览 | 保留默认，兼容原配置 |
| 886 × 1920 | 《烟升》A、B、C 均可实际亮屏，完整真机验收待补 | 当前已开启的最高全面屏规格，显式选用 |
| 1080 × 2336、1284 × 2778 | 已有无法开启的样本 | 不作常规输出 |
| 1656 × 2208（3:4） | 中央取景、两侧补黑的样本无法开启 | 不靠加宽画布推断可用性 |

1920 像素是当前项目选型参考。样本不足以证明系统的绝对上限。提高画布宽度时应按全屏实际保留的区域计算有效像素。更换色深、改用同尺寸封面、把整条逐帧记录固定为一份，均未恢复对应失败样本的动效资格。

**回归检查**。复用同一母版、静帧、播放配置和选帧。比较实际 MOV 的视频与信息轨时间表、标记时刻和 `live-photo-info` 内容。仅修改尺寸时，保留 HEVC Main 8 bit 和[既有防缩放处理](#锁屏唤醒缩放兼容性)。基础时间轴有 159 条记录，`rise86` 有 180 条，两者均有 71 种不同内容。复现同一规格时，新配对 UUID 和打包时间可不同，分别比较视频流和封面画面。真机各项按[阶段 04](../../workflows/live/Workflow.md#04制作与验收壁纸成品)登记。

### 播放配置与预检

自动节奏可选 `calm`、`natural`、`power`、`fast`、`burst`，见[按观感选择自动取帧](../motion/锁屏参数.md#按观感选择自动取帧)。例如在已有作品配置中设置 `"playback": "power"` 并省略手选帧和预排视频。先用 `live preflight` 查实际源帧，再用 `live keys` 和 `live lock` 检查取帧与成包效果。

`live profiles` 列出[配置及实测依据](../motion/playback.json)。省略 `playback` 沿用 `compat9`（77–85）。`wake14`（72–85）依据 iPhone 12 Pro Max、iOS 26.5.2 的亮屏观察，仅代表候选窗口，不能推断实际时长或中间每帧均可见。自动编排在窗口前后保持首尾画面。《烟升》手选帧的 `flow50` 和 `rise86` 均已验证亮屏。选用 `"playback": "rise86", "lockSize": "886x1920"` 可复用 C 版 3 秒时间轴，输出 0–85 为动作，86–179 保持终点。不能推断真机播放了全部画面。预排文件仅按配置选择预览和检查窗口，切换配置不会重排画面。

阶段 01 可用以下独立 JSON 运行 `./script/live/runtime.ps1 live plan $cfg`。制作时把字段并入完整配置。两档的输入坐标统一按 856 × 1852 像素计。

```json
{"playback":"wake14","plan":{"size":162,"distance":170}}
```

`size` 为主体特征尺寸，`distance` 为路径总长。也可将 `distance` 换成 `positions`，按窗口顺序给出 9 或 14 个 `[x,y]`，得到最大步长、末三步和方向反转提示。只有总长时按平均步长估算。风险建议见[动效规范](../../workflows/live/motion.md#亮屏可行性)。

可选 `"protection":{"subject":[461,698,623,860],"fixed":[0,1700,300,1800]}`，两框可单独提供，按左、上、右、下填写，右下不含。`live preflight` 比对母版末帧和锁屏终点与高清静帧，报告锁屏相邻画面变化峰值和末三步变化、宣传取样范围。固定框逐个锁屏样本核对。整图取 RGB 各通道平均绝对差的最大值，局部保留原始终点误差并用半径 1 像素高斯模糊后的误差判定，均须小于 3。配置保护框后 `live lock` 自动复查并检查成包终点。宣传仍须单独预览衔接。

按阶段选择命令。以下为路径示例，执行时替换为当前作品组，输出为独立临时路径，工具拒绝覆盖。模型或操作者从项目根目录运行，领取用户无需安装工具。

```powershell
$cfg = 'sets/live/2026-12-20_弦影_L1220a/motion/motion.json'
$out = 'sets/live/2026-12-20_弦影_L1220a/.tmp/live/check-live'
# 03C 同时查看正常速度母版和所选配置的锁屏序列
./script/live/runtime.ps1 live preflight $cfg --summary
./script/live/runtime.ps1 live keys $cfg "$out/keys.png" --summary
# 动效确认后进入 04
./script/live/runtime.ps1 live lock $cfg "$out/iPhone_Live.livp" --summary
# 四项真机确认后进入 05
./script/live/runtime.ps1 live promo-batch $cfg "$out/promo"
```

`promo-batch` 要求新目录，每件按 `front`、`borderless`、`fullscreen` 顺序生成同名 LIVP 和预览子目录。每份独立封装、验证并提取预览。摘要返回目录、顺序、编号、各视图尺寸、标记误差、展示区间和水印信息。逐张验收后按上传顺序命名并归档，临时视图名不能直接用作发布文件名。组外测试可用 `--set-id` 指定编号。

出错返回非零并指出失败步骤，保留已有产物，不自动重试。配置、编号、母版或静帧发生变化时停止，换新目录重做，不混用两批。仅单份失败且核实输入未变时可单补，例如使用 `live borderless $cfg "$out/retry.livp" --summary`。若仅预览失败，复用已核实的该份包运行 `live preview "$out/promo/borderless.livp" "$out/retry-preview" --summary`。其余单件入口 `front`、`fullscreen` 同样保留。

### 紧凑输出与检查图

常规制作加 `--summary`，`promo-batch` 自动采用。成功时标准输出为一行 JSON，含任务、程序内耗时秒数和结果，不写报告文件。耗时不含运行环境启动，不能换算为 Token。失败看退出码和标准错误。单项命令去掉该选项可查看完整数据，诊断时按需使用，无须仅为读取日志重复封装。启动和恢复仍按工作流运行 `runtime.ps1 check`。

- `live profiles --profile rise86 --summary` 查看指定窗口帧数及证据状态。`live settings --profile rise86 --summary` 查询时间信息。省略 `--profile` 查看各窗口。
- `live plan $cfg --summary` 保留位移风险和可用轨迹依据。`live preflight $cfg --summary` 列取样方式、源帧首尾、终点、适用的固定区域误差、相邻差异和亮度变化的绝对值最大位置（亮度保留符号）及最后三步。相同峰值只列首处。首尾不表示等距，实际取样、其他尖峰和符号变化查完整预检。预排源帧号属于预排文件。
- `live keys` 保留 9、14 帧布局，长窗口自动调整列数。过密时用新输出路径加 `--page-size 24 --summary`。首张为指定路径，其余追加 `-02.png` 等。按摘要的锁屏帧号闭区间和列数逐行阅读，末行可能有黑色空格。完整逐格检查，不能据此推断实际亮屏帧数。

### 实际发布登记

用户确认“已发布”后运行 `./script/live/runtime.ps1 register-publish $group`。指定组须有唯一的小红书实况记录且发布准备已完成。可选 `--date "2027-01-01 19:30"` 和 `--link $url`。同步组内发布信息和根目录总表，时间、补录及修正规则见[统一发布记录](../../README.md#统一发布记录)。核对当前进度并保留领取闭环信息。登记不上传、不检查媒体、不清理。

### 预览与封装验证

`live preview` 在新目录生成宣传视频 `preview.mp4` 和检查图 `review.png`，仅供审阅。锁屏效果以真机为准。

`live fullscreen` 生成独立的全屏宣传 LIVP，与下方锁屏封装实验中的 `make --fullscreen` 用途不同。

输出前验证容器、媒体轨、配对标识、尺寸、全片解码、帧数、运动及标记帧误差。运动检查仅用于拦截明显静止，不能判断创意或真机播放。若要检查已有文件，用下方 `inspect` 或 `unpack`。每次封装生成独立 UUID，比较复现结果时核对解码内容。

### 锁屏唤醒缩放兼容性

《尘月》月临、月隐在相册和墙纸编辑器中播放正常，但熄屏再唤醒时，固定山体曾随整幅画面轻微缩放。真机对照实验表明，缩放与原生模板中逐帧变化的 `live-photo-info` 数据有关。A 版在关闭低电量模式的 iPhone 12 Pro Max（iOS 26.5.2）和 iPhone XS Max（iOS 18.7.12）上均消除了两款作品的非预期缩放。

`live lock` 和 `make-key.cmd` 共用的 `compact + dense` 路径默认在封装时应用 A 版处理。将 71 条记录重采样为 159 条、每条 144 字节后，根据视频时间表和静帧标记时间定位参考帧（当前为第 85 帧，从零计）。每条记录只将字节区间 `[76:112]` 替换为参考帧的对应 36 字节。其他组合沿用原有处理。该字段的官方语义尚未确认，更换模板或元数据布局后需重新做真机对照验证。

## 独立拖放制作

安装项目 Python 后，在项目根目录运行一次 `./script/livp/setup.ps1`。需要 Windows x64、PowerShell 7 和 PyPI 网络访问。依赖单独放在 `.runtime/livp/`，不会更改静态壁纸运行时。当前电脑装好依赖后可离线使用。

**关键帧动画**。将一段只包含一次完整动作、结尾为静止构图的竖屏 SDR MP4 或 MOV 拖到 [make-key.cmd](make-key.cmd)。工具以 60 fps 采样整段，等间距选择含起点和终点的 9 个画面，放到第 77～85 帧（从零计），前后分别保持首尾画面。输出为 `文件名-key.livp`，组内输入写入本组 `.tmp/live/`，普通外部输入写在视频旁。封面和视频均为 856 × 1852。根目录 `inbox/` 内的素材请用命令行显式指定输出目录和文件名。相册中动作很快。该入口复用了《弦影》的关键时段，但《弦影》原版逐帧设计，自动采样效果需要单独验收。不要对已经编排好的 159 帧视频再次应用自动采样。

**高清封面**。可将匹配动作终点的 2140 × 4630 不透明 RGB PNG 与视频一起拖到 [make-key.cmd](make-key.cmd)。若已有通过验收的本工具 856 × 1852 LIVP，将它与 PNG 一起拖到 [make.cmd](make.cmd)，生成 `文件名-hd.livp`。仅重配 UUID 和封面，MOV 不重编码。两种输入顺序均可，遇到重名停止。工具比较缩小后的封面与标记帧，任一通道平均绝对误差达到 3 时停止。此阈值为本地检查值。

**原有高清模式**。视频加 PNG 拖到 [make.cmd](make.cmd) 仍使用 71 帧时间轴，PNG 应匹配输出第 1.42 秒的画面，对本次 60 fps 测试源约为第 67 帧。P 组已在墙纸编辑器中预览，实际唤醒未确认。

**单视频**。仅拖入视频时保持原有 3:4 模式，取开头约 2 秒，居中裁切到 1440 × 1920，以横向 HEVC 存储，按原生可变帧率时间表播放 71 帧，时长约 2.643 秒。封面取自输出第 1.42 秒。两种模式都保留静音音轨，不使用输入声音。3:4 版本在竖长屏幕设置墙纸时还会裁切两侧。

默认使用 J 组时间轴。J、K、M、O、P 组在 iPhone 12 Pro Max（iOS 26.5.2）上的成功反馈仅确认墙纸编辑器能播放。保存墙纸后熄屏再唤醒，是否还原原动画尚未确认。原生对照 control 已通过实际唤醒测试。自动化回归仅核对文件结构和数据一致性。

在默认 `make` 命令末尾添加 `--compact`、`--fullscreen` 或 `--wide1080` 可分别生成 856 × 1852、1284 × 2778 或 1080 × 2336 的样本。三项互斥，均保留五轨时间轴，不改变拖放默认规格。实测结果见[锁屏尺寸与兼容性](#锁屏尺寸与兼容性)。

本机缓存 `.runtime/livp/timeline.bin` 仅保留时间表、轨道结构和选定的元数据。它不含原始照片、视频帧或录音。迁移时请一并复制该文件，或保留原始 `inbox/success.livp` 用于首次自动提取。缓存与原始模板都受 SHA-256 校验。模板中的逐帧信息与评分来自原生样本，未按新画面重新计算，部分字段含义未知。不要公开分发模板或私人对照组。

使用 `make` 的 `--hybrid` 选项可复现 O 组。它从 856 × 1852 动态视频的标记帧放大生成 1284 × 2778 封面。该组合已通过编辑器预览，放大仅改变像素尺寸。此选项与其他尺寸选项互斥。

独立实验脚本 `*_probe.py`（除 `motion_probe.py`）接受实验目录参数，`motion_probe.py`、`demo.py` 接受输出文件路径。非作品实验使用独立的系统临时目录。可用环境变量 `WALLPAPER_LAB` 指定可选回归样本目录。

## 命令行

在项目根目录执行，替换作品组路径，输出路径必须是新路径。

```powershell
$py = '.runtime/python/python.exe'
$tool = 'script/livp/livp.py'
$out = 'sets/live/[作品组]/.tmp/live'
& $py $tool inspect inbox/success.livp
& $py $tool unpack inbox/success.livp "$out/resources"
& $py $tool repack inbox/success.livp "$out/control.livp"
& $py $tool make inbox/input.mp4 "$out/output.livp"
& $py $tool make inbox/action.mp4 "$out/action-key.livp" --key
& $py $tool make "$out/action-key.livp" "$out/action-hd.livp" --master inbox/cover.png
& $py $tool make inbox/input.mp4 "$out/portrait.livp" --master inbox/cover.png
& $py script/livp/test_livp.py
```

`inspect` 只支持样本使用的双资源 Store ZIP、普通 32 位 MOV 块和 stco 偏移表。它检查 CRC、索引、时间表、样本数和媒体块边界。共享 UUID 数量供辅助判断。检测结果无法代替 iOS 墙纸资格判断。重封装时保留资源名、日期和原始内容，重新构建 ZIP 与 LIVP 索引。

诊断选项 `--legacy`、`--rotate` 和 `--template` 会切回早期的 60 fps 实验路径。早期公开模板来自 [live-photo-batch](https://github.com/pudding0503/live-photo-batch/blob/main/prepare_wallpaper_video.py)，见 [MIT 许可](LICENSE.live-photo-batch)。

## 回归检查

在项目根目录执行 `./script/test-delivery.ps1` 检查默认静态、自定义静态、实况建组和无效清单。建组与收尾测试使用系统临时目录，结束后释放。用 `.runtime/python/python.exe -B script/test-finalize.py` 检查收尾边界。用 `./.runtime/live/python/python.exe -B script/livp/test_livp.py` 检查容器、动作区间、手选帧与配对等功能。容器测试需要本机原有的两份私有对照样本，制作成品无需分发这些样本。用 `./.runtime/live/python/python.exe -B script/motion/test_live.py` 检查长窗口逐帧内容、紧凑预检、宣传批处理及失败保护、全屏封装、预览和发布登记。测试使用合成输入及临时目录，不需要私有样本。

## 交付验收

《弦影》B1220-key-hd 使用手工编排的 159 帧动画与 2140 × 4630 高清封面，在 iPhone 12 Pro Max（iOS 26.5.2）上已通过实际亮屏验收。用户确认扫光完整、弦面起伏流畅、静态细节清晰、动静切换自然。其他机型与自动采样的作品需另行验证。

若编辑器能播放但实际亮屏基本不动，先在“设置”→“电池”中关闭低电量模式，保留当前墙纸，熄屏后再次唤醒。《弦影》B1220-key 在 iPhone 12 Pro Max（iOS 26.5.2）上关闭低电量模式后，实际亮屏完整呈现扫光与弦面起伏，播放流畅。相册扫光较快，设置预览和实际亮屏较慢。该结果来自关键帧前集中编排的 159 帧实验文件，不能直接推广到默认的 71 帧输出。

1. 从 Windows 百度网盘上传新生成的单个 LIVP。私人对照组含原始照片和录音，不能作为公开领取文件。
2. 用另一个账号从 iPhone 百度网盘保存至相册，确认是新条目。分别记录相册长按、编辑器预览、保存后熄屏再唤醒三个结果。实际唤醒时观察作品特有的运动，例如银光是否沿银弦移动。重点对照固定背景与屏幕边缘的距离，确认动作期间及切回静帧时没有非预期缩放。仅出现整体缩放或静止封面时，不能判定为通过。
3. 正式发布前，通过小红书实际允许的领取入口，用普通账号验证下载和设置，记录是否需要登录、转存或额外操作。

依赖包括 [pillow-heif](https://pypi.org/project/pillow-heif/1.1.1/) 和 [imageio-ffmpeg](https://pypi.org/project/imageio-ffmpeg/0.6.0/)。第三方二进制文件仅装在本地运行目录。
