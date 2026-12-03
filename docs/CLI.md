# CLI 使用说明

在工作区运行 `./research`。可用 `./research -C subprojects-team/fast-tree ...` 指定目录，或进入相应目录使用本地入口。`-C` 放在子命令之前；输入文件路径相对于指定工作目录。探索 Agent 的输入文件限于自己的工作区和本 Team 公共区。

各命令支持 `--help`。查询卡片和写入结果输出 JSON；`show` 默认输出可读文本，用 `--json` 获得原始记录。退出码：0 成功，1 完整性检查发现问题，2 输入或操作错误。

## 目录与查询

```bash
./research whoami
./research new main release --goal '整合发布'
./research new single io --goal '改进加载性能'
./research new team fast-tree --goal-file task.md
# 以下在 Team 根目录执行
./research new route route-a --goal '探索索引方法'
```

创建时只写目标和空白工作区，并给发起的负责人自动记一条创建日志。没有预置实验或子路线，目录存在时拒绝覆盖。Main 项目共享总 Main 的记忆。

```bash
./research list
./research list --all --query '索引' --limit 50
./research list --scope team/fast-tree --kind version
./research list --kind topic --archived
./research show '@item:paper-a'
./research show '@memory:main/decision-a' --json
```

默认查询当前空间的未归档记录；`--all` 供负责人跨课题查找。探索空间只查询本 Team 公共内容。Version 卡片显示最新一轮评分与口径，完整历史通过 `show` 查看。

## 外部资料与综合认识

正文用普通 Markdown 文件准备。来源可以是 URL、文献位置或稳定材料路径。

```bash
./research knowledge add item paper-a \
  --title '索引方法资料' --summary '减少重复查找的思路' \
  --file notes/paper.md --source 'https://example.org/paper'

./research knowledge add topic indexing \
  --title '索引路线经验' --summary '高密度输入值得使用索引' \
  --file notes/indexing.md --ref '@item:paper-a'

./research knowledge update '@topic:indexing' \
  --summary '加入大输入的内存分析' --file notes/indexing-v2.md

./research knowledge archive '@item:paper-a' --reason '已经由完整综述吸收'
```

`--source`、`--ref` 可以重复。正文中的 `@` 引用也会自动提取。更新时提供的 `--source` 替换来源列表，`--link` 替换显式引用；正文中的引用仍会保留。更新已归档条目会恢复其活跃状态。旧内容保留在 `.history/`。

## 自动记忆维护

以下操作通常由 Agent 随研究进展自动完成，无需 Human 逐次操作或批准。

```bash
./research memory show
./research memory add --id decision-a \
  --title '采用增量构建' --summary '小规模对照支持继续探索' \
  --file notes/decision.md --summary-file notes/current-summary.md
./research memory health
```

日志 `--id` 可省略，由 CLI 自动生成；摘要可引用同次创建的日志。`--summary-file` 可省略，之后也可单独更新：

```bash
./research memory summary --file notes/current-summary.md
```

需要整理时，Agent 先写出提炼后的完整摘要，再指定应退出活跃视图的日志：

```bash
./research memory compact --file notes/compact-summary.md \
  --archive old-log-a --archive old-log-b \
  --reason '结论已经合并到当前摘要'
```

`memory health` 提供长度建议，不调用模型。压缩和取舍由正在工作的 Agent 按 `AGENTS.md` 完成。Main、Single 和 Team 负责人使用相同命令；探索 Agent 维护 notebook 和公共知识。

## Team 公告

负责人先更新现行任务或 `public/CRITERIA.md`，在公告正文中写清变化、生效范围与对已有结果的影响，然后发布：

```bash
# Team 根目录
./research notice publish --id score-v2 \
  --title '评分标准调整' --summary '新增内存指标，从下一轮开始采用 v2 口径' \
  --file score-change.md
./research notice status
```

公告发布到 `public/NOTICES.md`，所有探索路线共享。`--id` 可省略；更正时发布新 ID，可用 `--ref '@notice:score-v2'` 引用旧公告。公告、记忆和版本都可相互引用。

探索 Agent 的常规 CLI 结果会附带未读提醒；阅读正文并据此调整计划后，明确确认：

```bash
# 探索工作区
./research notice list --unread
./research show '@notice:score-v2'
./research notice ack score-v2
./research notice list
```

已读状态按探索工作区保存，一条路线确认不影响其他路线。命令不自动将看到标题视为已读，也不阻止继续实验。负责人用 `notice status` 查看各路线剩余未读公告。

## 一轮成果提交、检验与复盘

Builder 在探索工作区准备说明和成果：

```bash
./research version submit v1 --summary '索引方案首个候选' \
  --file results/method.md --artifact src --artifact results/report.md
```

`--artifact` 可重复，CLI 只复制明确选择的文件。文件必须属于当前工作区；快照不跟随软链接。大型成果也可用 `--locator` 保存带固定版本号或提交哈希的持久位置。ID 在一个 Team 内唯一；建议用 `route-a-v1` 这类名称避免多路线撞名。

Team 负责人也可提交公共材料中的基线成果，例如 `--artifact public/materials/baseline`；基线使用普通 Version，无单独注册机制。

Human 切换到 Team 负责人。负责人将候选副本复制到自己的检验工作区，自行运行检验，准备评分文件：

```json
{"latency_ms": 12.3, "accuracy": 0.98, "maintainability": 4}
```

字段名自由，值为有限数值。含义、单位、优劣方向和评分标尺在 `public/CRITERIA.md` 说明。将可公开的检验证据和反馈写入 `feedback.md`，在 Team 根目录记录：

```bash
./research version review v1 \
  --scores-file scores.json --basis 'small-dataset-v1' --file feedback.md
```

每次调用追加一轮检验，旧评分保留。命令不运行任何实验。公共反馈中的材料必须是可分享内容；私有数据和内部检验细节留在 private。

Human 切换到所属探索工作区，指定 Auditor。Auditor 准备经验和下一轮任务：

```bash
./research version reflect v1 --summary '索引降低重复查找成本' \
  --file results/reflection.md --next-file results/next-plan.md
```

该命令追加复盘，更新共享经验摘要，把当前 notebook 保存到 `notebooks/` 并建立下一轮 notebook。完整教训放正文，摘要保持简练。尚无版本时，用 `knowledge add topic` 共享有价值的失败经验即可。

## 完整性检查

```bash
./research version verify v1       # Team 或探索工作区：检查本地成果哈希
./research doctor                  # 当前空间：引用和成果完整性
./research doctor --all            # 负责人：整个工作台
```

检查不运行研究实验，也不判断科学结论是否成立。远程 locator 只保存位置，输出中的 `unchecked_locators` 列明未自动校验的内容。
