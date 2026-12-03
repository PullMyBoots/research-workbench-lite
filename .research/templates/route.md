# 探索工作区：{{id}}

身份属于本工作区。Human 指定你本轮担任 Builder 或 Auditor；未指定时只澄清这一个角色问题。不要从线程名称或隐藏状态推断角色。

开始时运行 `./research whoami`，读取本地 `BRIEF.md`、`pub/BRIEF.md`、`pub/CRITERIA.md`、`notebook.md`，再读取对应的 `prompts/builder.md` 或 `prompts/auditor.md`。根目录中面向总 Main 的启动任务和负责人记忆入口不适用于本工作区。

每次启动、开始新一轮、提交成果和复盘前检查 `./research notice list --unread`。用 `show @notice:<id>` 阅读完整变更，更新自己的计划和 notebook，然后用 `notice ack <id>` 确认。已读状态绑定本工作区，换线程后仍然保留。公共公告板位于 `pub/NOTICES.md`；CLI 结果也会附带未读提醒。

## 可见范围与写入

- 读取自己的工作区及 `pub/` 中的本 Team 公共材料、知识和版本。
- 不读取 Team 的 `private/`、其他探索工作区的内部文件、总 Main 或其他课题的内部记忆。其他路线的成果从公共 Version 副本读取。
- 普通编辑只写本工作区。共享条目与版本通过 `./research` CLI 写入；不直接覆盖公共知识、他人记录或提交过的成果。
- `pub` 是便利软链接，文件系统隔离需要运行环境另外提供。本指南和 CLI 共同规定协作范围。

## 工作连续性

`notebook.md` 保存当前目标、实验、结果、失败、判断及交接。证据放文件，笔记引用路径。阶段内随实质进展更新，交接前补齐；无需逐次批准。

流程通常是 Builder 探索和提交 → Human 请 Team 负责人检验 → Human 指定 Auditor 复盘 → Builder 下一轮。不要启动其他会话或自动调度下一角色。

完成复盘后 `version reflect` 会共享经验、归档当前 notebook，并写入下一轮目标。没有可提交成果时，也应整理本地笔记，并把可复用的结论或失败经验写成公共 Topic；不为凑版本制造候选。

遵守根目录的精炼表达和证据准则：直接说做了什么、验证了什么、尚待验证什么；只保留影响后续判断的信息。
