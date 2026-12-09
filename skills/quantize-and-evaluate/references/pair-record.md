# 配对记录与复算

[完整 JSON 示例](../examples/pair.json) 是可直接运行的合成样例。真实记录将 `evidence_type` 设为 `measurement`，按下述口径替换所有样本、摘要、测量值和证据引用。脚本只读取指定的本地 JSON；提交前由记录制作者回读原始证据并留存冻结清单。脚本核对清单内部的一致性，无法仅凭 JSON 判断设备实际加载了哪些文件。

| 字段 | 从哪里取得、怎样解释 |
| --- | --- |
| `schema_version`、`scope`、`model_revision` | 当前格式为整数 1。按实际样本范围选 `lite` 或 `full`，记录共同父模型的仓库和固定 revision。 |
| `holdout_ids`、`calibration_ids`、`tuning_ids` | 来自实际使用的三个样本清单。用带数据版本、split 的稳定 ID；跨 split 重复内容须先按内容摘要去重。确认未使用校准或调优样本时相应列表可为空。来源未知时先补证据。 |
| `expected_requests`、`thresholds` | 试跑前冻结测量窗口中的计划请求数。可选门槛为最大精度损失（百分点）与最低输出吞吐倍数，均含等号。未约定门槛时省略整个 thresholds，仅报告差值。 |
| 两侧的身份和溯源字段 | `weights_sha256` 来自产物权重清单，`loaded_weights_sha256` 来自部署端独立核验；`format` 与 `loaded_format` 分别为计划和实际格式。记录 `service_binding`、加载证据引用 `loading_evidence` 和同范围权重文件实际字节数 `weight_bytes`。候选另记父权重摘要、配方文件摘要和量化工具链版本。 |
| 两侧的条件摘要 | 分别从两侧实际冻结配置生成。精度协议含数据版本、有序样本、tokenizer、prompt、解码、裁判、分母和失败规则；硬件与运行时含 NPU 型号、卡数、引擎版本、并行度和共同引擎参数；负载含请求轨迹及输入摘要、长度上限、并发、预热、重复次数、测量窗口和聚合规则。把两侧允许变化的权重和量化格式单列。将每组字段按同一规范序列化为 UTF-8 后计算 SHA-256，并保留原文件。 |
| `accuracy` 与 `performance` 的引用 | 每侧每类任务各自记录平台返回的 `run_id`、`report_id` 和归档产物 `artifact`。四次独立任务须可分别查回；产物引用可以是内部对象 ID 或受控目录路径。 |
| `accuracy.cases` | 从逐条结果按冻结的 ID 对齐，取值为 correct、incorrect 或 missing。本版预定缺测计错，正确率分母为全部验收 ID。两侧都漏掉同一 ID 也会被拒绝。评分工具崩溃或归档缺失时先查任务原因，避免把整批未知结果填成 missing。 |
| `performance` 的计数与时间 | 从同一个非预热测量窗口取得 attempted、succeeded、成功请求的实际 output_tokens、墙钟 elapsed_s。吞吐为实际输出 token / 窗口秒数；报告同时显示失败数。要解释生成长度差异，保留每请求长度或原生 CSV。 |
| `ttft_p50_ms`、`tpot_p50_ms`、`peak_memory_gib` | 两侧显示首 token 延迟和每输出 token 延迟的 P50（毫秒），以及相同窗口内各设备峰值分配内存的最大值（GiB）。须使用相同定义、采样器和范围；没有测量值填 null，报告注明缺项。权重体积与运行内存分别记录。 |

运行 `python scripts/compare_pair.py <pair.json>`。标准输出为 JSON，可保存在实验目录。用 `accuracy_delta_pp` 看量化侧减原始侧的精度百分点差，用 `throughput_ratio` 看量化侧与原始侧的输出吞吐比。示例预期两侧均为 3/4，差 0 个百分点，吞吐从 20 到 25 token/s，倍数 1.25。

完整可比的记录返回进程状态 0，门槛结论以 `threshold_status` 读取。达到或未达到预设门槛分别为 pass、fail，未设门槛为 not_assessed。存在失败请求或基线吞吐为零时返回可读的部分报告，状态为 incomplete。权重绑定、血缘、样本或冻结条件不符时，进程返回 2 并解释原因。使用方应同时检查进程状态、evidence_type、scope 和 threshold_status，再决定是否发布。
