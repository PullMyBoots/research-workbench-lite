# 结构与数据约定

## 目录即身份

CLI 从工作目录向上寻找最近的 `.research/workspace.json`。其中只记录 `kind`、`id` 和记忆长度建议。无需总注册表；创建目录就是创建工作区。工作区内任意深度调用都使用最近的身份。

| 目录 | 身份 | 记忆 | 知识 |
| --- | --- | --- | --- |
| 根目录、Main 项目 | 总 Main | 根 `.research/memory/` | 根 `.research/knowledge/` |
| Single 根目录 | 独立负责人 | 本地 `.research/memory/` | 本地 `.research/knowledge/` |
| Team 根目录 | Team 负责人 | `private/memory/` | `public/knowledge/` |
| Team 的探索目录 | Builder 或 Auditor，人指定 | `notebook.md` 和 `notebooks/` | 本 Team 的公共知识与版本 |

工作区内的 `research` 与 `pub` 都使用相对软链接，整仓库移动或克隆后仍有效。独立复制某个子目录会失去共享 CLI；迁移课题时复制完整工作台，或在新工作台创建对应目录再迁入材料。

这是基于文件和提示词的协作边界。CLI 按当前目录提供角色视图，不是身份认证服务；任何能直接访问整个磁盘的进程仍受操作系统权限约束。

## 文件是事实来源

- 摘要、任务说明、评价准则和 notebook 是 Markdown，可直接编辑。
- 日志和知识记录是 UTF-8 JSON，每条一个文件，含正文、摘要、时间和引用。用 `show` 阅读，CLI 负责常用增改查操作。大型材料放普通目录，通过来源位置引用。
- 无数据库、向量索引或索引生成任务；`list` 直接读记录，以更新时间排序，`--query` 做全文子串搜索。默认最多返回 30 条，可用 `--limit` 调整。
- 写命令使用短文件锁避免并发覆盖，单文件写入以原子替换完成。同一 ID 的并发创建只有一次成功。
- 一次提交或复盘涉及多个文件，不是数据库事务；意外中断后用 `doctor` 和对应文件核对。目录创建、成果快照先在临时目录准备完成后再公开。

## 两层记忆

`summary.md` 是新会话入口；`logs/<id>.json` 保存详细记录。负责人可以通过 `@memory` 跨课题互相引用。Team 负责人的日志位于 private，不进入探索 Agent 的公共视图。

默认建议摘要不超过 6000 字符、活跃日志不超过 40 条，可修改该工作区配置。它们是整理提示，不是研究流程门槛。语义压缩由当前 Agent 完成：合并重复认识、保留有效判断、移除过时内容，然后执行 `memory compact`。

归档保留原文件和 ID，设置 `archived: true`，默认查询不再返回；`show` 和已有引用仍然可用。摘要旧版进入 `memory/history/`。这样可以清理工作上下文，也能找回被压缩的依据。临时记录没有价值时，不必先写入记忆。

## 知识与引用

| 类型 | 用途 | 所在目录 |
| --- | --- | --- |
| Item | 外部资料、来源与提炼 | `knowledge/items/` |
| Topic | 综合认识、机制解释、跨版本经验和负结果 | `knowledge/topics/` |
| Memory | 进展、决策、偏好与交接 | `memory/logs/` |
| Version | Team 提交的成果、评分历史与复盘 | `public/knowledge/versions/` |
| Notice | 团队目标、评分口径和材料变更 | `public/notices/` |

引用形式：

```text
@item:paper-a                       当前知识空间中的条目
@topic:search-findings              当前空间的综合认识
@memory:main/decision-a             总课题日志
@memory:single/io/result-a          Single 日志
@memory:team/fast-tree/decision-a    Team 负责人日志
@version:team/fast-tree/v1          Team 公开版本
@notice:team/fast-tree/score-v2     评分标准变更公告
```

CLI 将正文和 `--ref` 中的引用校验并转成记录里的完整引用。同一条目正文中的短引用始终相对于所属空间解析。ID 使用小写字母、数字、下划线和连字符。

Main、Single、Team 负责人可以读取跨课题的这些记录。探索 Agent 的查询限定为本 Team 公共 Item、Topic、Version、Notice。Team 公共记录只引用本 Team 公共记录；跨课题来源可由负责人整理成可公开的 Item，跨课题内部判断则保存在负责人记忆中。

更新 Item/Topic 时旧记录保存在 `knowledge/.history/`。归档知识与归档日志采用相同规则。没有候选成果也可以记录 Topic，因此实践知识不依赖完成一次正式评测。

## 公告与送达

`public/notices/<id>.json` 保存公告，发布时生成共享的 `public/NOTICES.md` 公告板。公告由 Team 负责人追加，更正用新的公告引用旧记录。现行任务与评分标准仍分别维护在 BRIEF 和 CRITERIA 中。

每个探索工作区的 `.research/notices-read.json` 保存明确确认过的 ID。它与工作空间一起持久保存，Builder/Auditor 共用这份工作区已读状态；新建路线默认有全部历史公告可读。CLI 给探索 Agent 的结果附带未读提醒，不自动把提醒标成已读。

Agent 启动、交接、提交和复盘前读取并消化变更，再确认。负责人用 `notice status` 查看各路线未读情况。这个机制没有后台推送，不中断正在运行的实验。

## Version 与评分

提交复制明确选择的文件到 `public/versions/<id>/artifacts/`，记录 SHA-256、提交者、说明和引用。公共副本供其他路线直接阅读或复制复现；后续修改自己的源码不会改变已提交版本。不要直接在公共快照内运行会产生文件的实验。

大型数据、远程结果可用 `--locator` 指向固定版本位置。CLI 校验本地副本的内容哈希，不自动访问或验证远程位置；提交者需保留持久、可访问的成果位置。

负责人自由选择检验方式，记录维度到 `public/CRITERIA.md`，通过 `version review` 写入数值向量、口径名称和公开反馈。主观维度可以评分，但要说明标尺、判断依据与评分者。CLI 既不调用评分脚本，也不自动比较跨口径分数。

每次检验追加到 `reviews`，每次复盘追加到 `reflections`；保留过程。当前摘要由 Auditor 提炼。复盘同时归档本轮 notebook、写入下一轮目标。Builder/Auditor 是人的角色指令，不是 CLI 里的锁定状态，评分前后都可以继续探索。

公开区保存可分享证据，private 保存内部检验材料和负责人记忆。负责人决定开放哪些内容，CLI 不自动把私有材料发布到公共区。
