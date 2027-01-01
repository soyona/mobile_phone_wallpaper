# 静态壁纸 Token 统计

独立工具，仅依赖 Python 3.12 标准库和本机 Codex 会话日志。制作、验收和归档均不调用它。可在完成后对保留日志的历史会话运行。无需制作时打点。

## 自动统计

直接打开 [Token统计.md](../../metrics/static/Token统计.md)，点击作品编号查看单组报告。总表按主会话未缓存输入排序。没有识别到的轮次不计入累计。

项目配置见 [.codex/hooks.json](../../.codex/hooks.json)。首次在受信任项目中重新打开 Codex，审核并信任该 Stop 钩子（CLI 可用 /hooks）。从项目根目录运行。每轮结束时异步读取本次主线程的本地日志，等待两秒供末次用量写入。无常驻进程、无定时任务。删除或禁用该钩子不影响制作及手动统计。

按工具调用中的静态建组、运行检查、归档或带编号的静态组路径识别轮次。建组前同线程的静态检查可在识别编号后回填。混合流程、多编号冲突、仅聊天和没有明确制作信号的轮次可能被跳过。维护命令若直接引用作品路径也可能计入。不是全线程账单。子线程、阶段和返工可手动补充。日志尚未结束时标记待结算，后续同线程事件可刷新。异常仅写入 metrics/static/last-error.txt 的时间和异常类型。跨版本日志格式变化可能需要更新解析器。

## 手动补充

在项目根目录运行。以下以当前线程、当天启动为例。历史线程追加 `--thread UUID --date YYYY-MM-DD`，日期取日志所在的本地日期目录。

```powershell
# 预览轮次、UTC 起点、用量事件数和结束状态，不写统计数据
.runtime/python/python.exe tools/static-tokens/token_meter.py

# 单组专用会话，自动统计全部已结束轮次
.runtime/python/python.exe tools/static-tokens/token_meter.py S0102a

# 混合会话首次导入即限定范围。阶段和返工可按已知信息事后补充
.runtime/python/python.exe tools/static-tokens/token_meter.py S0102a --turns 1,3-5
.runtime/python/python.exe tools/static-tokens/token_meter.py S0102a --turns 3 --stage 03A --rework
```

单组报告写入 `metrics/static/reports/编号.md`，跨组明细保存在 `metrics/static/usage.json`。只读取指定线程，不扫描作品目录，不保留对话正文。再次运行按线程和轮次更新，保留已有分类，不删除先前导入的轮次。不同作品不能重复认领同一轮。直接子线程在主线程之后单独导入，指定其 UUID、日期和 `--role worker` 或 `--role review`。工具校验父线程。各角色分列，避免重叠相加。

以 task_started 划分轮次，按 token_count 累计值差分。首条累计等于单次时从零起算。缺基线、累计回退或没有有效数据标记缺失，汇总只包含可用部分。默认跳过未结束轮次，显式选取时显示待结算，结束后重新运行补齐。输入包含缓存，推理单列，均不重复加到总量。未缓存输入等于输入减缓存。缓存命中率按输入计算。

优先检查未缓存输入排名靠前的轮次，再比较相同交付范围的总消耗。阶段与返工只依据已知标签，跨阶段轮次建议保留未分类。返工列仅为已标记量，零不代表没有返工。用 `--stage 未分类` 或 `--no-rework` 更正标签。日志缺失的会话、未导入的子线程、图片服务内部消耗均不在统计内。
