# 静态 Token 计量

主 Agent 在项目根目录串行执行。按实际进入的阶段标记，不增加用户确认，不改变验收标准。尽量与已有工具调用合并。每个制作轮次只处理一个作品组，发布登记、普通问答不标记。

| 时机 | 命令示例 |
| --- | --- |
| 01 尚无编号，每个制作轮次首次工作时 | `.runtime/python/python.exe script/static/token_meter.py draft 01` |
| 进入 02，首次绑定草稿 | `.runtime/python/python.exe script/static/token_meter.py S0102a 02 --bind $env:CODEX_THREAD_ID` |
| 已知编号时直接开始，或继续、换阶段 | `.runtime/python/python.exe script/static/token_meter.py S0102a 03A` |
| 开始返工 | `.runtime/python/python.exe script/static/token_meter.py S0102a 03A --rework` |
| 子 Agent 完成 | `.runtime/python/python.exe script/static/token_meter.py S0102a 03A --child review <线程UUID>` |
| 线程无法计量，记录缺口 | `.runtime/python/python.exe script/static/token_meter.py S0102a 03A --missing review` |
| 06 收尾或以后查看，刷新已登记轮次 | `.runtime/python/python.exe script/static/token_meter.py S0102a` |

- 阶段取 01、02、03A、03B、04、05、06。同轮换阶段时在上一步完成后、下一步开始前标记。新轮首次标记覆盖整轮起点，返工延续时仍加 `--rework`。恢复已绑定组直接用原编号。跨线程绑定用原草稿 UUID。未绑定草稿以线程为单位，同线程跨日首次定位可加 `--date YYYY-MM-DD` 指定日志目录日期。
- 分派时请执行者或独评者在结果末尾附上 PowerShell `$env:CODEX_THREAD_ID`。主 Agent 用 `worker` 或 `review` 登记本组专用的直接子线程，每批结束登记一次。复用时仅新增轮次，跨阶段单轮归入发起阶段。线程无法验证时先核对日期，确实缺失才用 `--missing` 标记对应角色（主线程为 `main`），该标记长期保留。失败时继续制作并说明缺口。
- 本机 `.runtime/static-tokens/usage.json` 按编号保存各组明细，`.runtime/static-tokens/编号.md` 为单组报告。目录由现有忽略规则排除，清理运行环境前保留该目录。不要将报告放入交付包。

## 如何读数

定位指定线程的本机 JSONL。按 task_started 划分轮次，取 token_count 累计差值，首条累计与单次完全相同时才从零起算。阶段切换以最近已上报事件为界，下一条计入新阶段。工具调用、边界延迟会造成阶段估算偏差。待结算轮次只刷新至 task_complete 或下一轮开始前，不自动纳入其他轮次。最终回复需在轮次结束后再次刷新才能计入。异常中断可能保留待结算状态。

总量为输入加输出。缓存包含在输入中，未缓存为输入减缓存，推理按日志单列，不额外相加。返工为已标记部分。主线程和子线程是否有重叠尚未确认，分角色比较，不相加。缺失行仅展示可用部分，完全无数据用横线。未标记的轮次无法自动发现。优先比较相同交付范围下各阶段的未缓存输入、总量和返工量。这里不计图片服务内部用量、费用或本地计算资源。
