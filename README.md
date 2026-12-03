# Research Workbench Lite

一个可以直接克隆开始研究的空白工作台。以工作目录确定 Agent 身份，以文件保存记忆、知识和成果，由 Human 切换会话推动协作。

保留 Main / Single / Team、Builder / Auditor、两层记忆、共享知识和版本经验。Team 负责人负责定义评价维度、检验成果和调整方向。无控制面板、无头运行器、资源调度或注册式评测接口。

仅需 **Python 3.9+，macOS 或 Linux**，无需安装 Python 包。Windows 可在 WSL 中使用。研究工具、模型和实验环境按课题自行准备。

## 保存为自己的 GitHub 模板

先在自己的 GitHub 账户下创建空仓库，在本目录执行下面的命令，将 `YOUR_NAME` 替换成自己的用户名。这个目录保留空白模板；具体课题另行克隆。

```bash
git init -b main
git add .
git commit -m "Create lightweight research workspace template"
git remote add origin https://github.com/YOUR_NAME/research-workbench-lite.git
git push -u origin main
```

## 开始一个课题

将本目录保存为自己的 GitHub 仓库。以后每个总课题克隆一份：

```bash
git clone https://github.com/YOUR_NAME/research-workbench-lite.git my-research
cd my-research
./research whoami
codex
```

然后直接告诉 Main Agent：

> 我要开发一套系统发育工具。先和我明确要解决的问题，把目标写入 BRIEF.md。复杂算法用 Team 探索，工程优化用 Single，最终软件放在 Main 工作区整合。工作过程中自动维护记忆和知识。

模板最初没有课题、资料、实验或评分记录。Agent 会根据目标创建需要的工作区；下面的命令也可手动执行。

## 三种工作区

```text
my-research/                         总 Main：总课题、整合、总体记忆
├── AGENTS.md
├── BRIEF.md
├── research                        唯一 CLI 入口
├── .research/
│   ├── memory/                     summary.md + logs/
│   ├── knowledge/                  items/ + topics/
│   ├── templates/                  工作区与角色指南
│   └── lib/                        Python 标准库实现
├── subprojects-main/               Main 的软件、报告等直接工作
├── subprojects-single/             各自有负责人、记忆和知识的独立课题
└── subprojects-team/               各自有负责人和多条探索路线的 Team
```

例如在根目录创建：

```bash
./research new main toolkit --goal '整合并发布系统发育工具'
./research new single io --goal '优化输入数据的加载性能'
./research new team fast-tree --goal '探索更快且结果可靠的树构建算法'
```

进入 `subprojects-main/toolkit` 启动，仍是总 Main；进入 Single 或 Team 根目录启动，就是该课题负责人。所有工作区都有可直接运行的 `./research` 入口，移动整个仓库后仍有效。

## Team 怎么运作

进入 Team 根目录启动会话，与负责人商议目标、材料和评价维度。负责人按需要创建探索空间：

```bash
cd subprojects-team/fast-tree
./research new route route-a --goal '探索索引与增量构建方法'
./research new route route-b --goal '探索另一类算法'
```

```text
fast-tree/
├── AGENTS.md                       Team 负责人
├── research
├── .research/workspace.json        目录类型和记忆长度建议
├── public/
│   ├── BRIEF.md                    目标与当前方向
│   ├── CRITERIA.md                 评价维度与评分口径，自由文本
│   ├── NOTICES.md                  全部探索路线共享的公告板
│   ├── notices/                    公告记录，可用 @notice 引用
│   ├── materials/                  公开资料、数据、基线等
│   ├── knowledge/                  items/、topics/、versions/
│   └── versions/                   提交成果的公共副本
├── private/
│   ├── memory/                     负责人摘要与日志
│   ├── data/                       按需使用的内部检验材料
│   └── runs/                       检验运行副本与结果
└── agents/
    ├── route-a/
    │   ├── AGENTS.md
    │   ├── BRIEF.md
    │   ├── notebook.md             本轮工作记录
    │   ├── notebooks/              历轮归档
    │   ├── prompts/                builder.md、auditor.md
    │   ├── research
    │   ├── pub -> ../../public
    │   ├── src/
    │   └── results/
    └── route-b/
```

一个通常的循环：

1. 在探索目录启动，告诉 Agent「你是 Builder」。它接手目标，广泛探索并寻找信号，筛选和组合有价值的信号，把方案打磨成品，再交接可检验的成果。
2. 切换到 Team 负责人的会话，请它检验该版本。检验可以用公开数据、私有材料、自选脚本或有明确标尺的人工分析，记录多维分数与反馈。
3. 回到该探索目录，告诉 Agent「你是 Auditor」。它结合公共版本和反馈提炼经验，写入 Version，归档 notebook，提出下一轮目标。
4. 再由 Builder 继续。总 Main 按需整合各课题成果。

你可以开新会话，也可以继续已有会话；目录和文件提供连续性。可以重复检验、补充实验、改变方向或停止某条路线。没有候选成果时，仍可把失败经验保存为公共 Topic。

评分标准、目标或材料有变化时，负责人更新现行说明并发布公告。每个探索工作区分别保存已读状态，启动和调用 CLI 时会显示未读提醒，提交与复盘前也会检查。负责人可查看哪些路线尚未确认。公告不依赖后台轮询；正在执行长任务的会话在下次读取时收到变更。

Public/Private 是协作和 CLI 视图边界，软链接本身不提供操作系统权限隔离。若课题要求硬隔离，再为探索会话配置独立账户或沙箱。

## 记忆和查询

Main、Single、Team 负责人都有「短摘要 + 详细日志」。Agent 随工作自动维护，无需逐次批准；需要压缩时，Agent 提炼摘要，CLI 归档旧记录并保留可追溯引用。没有后台任务，也没有额外模型 API 调用。

```bash
./research memory show
./research list --all --query '索引'
./research list --scope team/fast-tree --kind version
./research show '@version:team/fast-tree/v1'
./research doctor --all
```

探索 Agent 只查询本 Team 公共知识；其他负责人的内部记忆由负责人之间引用。知识正文和记忆保持具体、简练：做了什么、得到什么证据、形成什么判断、下一步是什么。

日常操作可直接用自然语言交给 Agent。完整命令见 [CLI 使用说明](docs/CLI.md)，数据与身份约定见 [结构说明](docs/ARCHITECTURE.md)。

## 验证模板

```bash
python3 -m unittest discover -s tests -v
./research doctor --all
```

测试在临时副本中执行，包括真实 Git 克隆和一次完整协作循环，不向模板写入研究数据。

设计参考 [research-workbench](https://github.com/PullMyBoots/research-workbench) 的研究协作思路；这里的轻量 CLI 与模板独立实现。
