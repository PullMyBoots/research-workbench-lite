import argparse
import json
import os
from pathlib import Path
import sys

from . import memory, notices, scaffold, versions
from .core import (
    Error, KINDS, REF_PATTERN, all_scopes, card, check_access,
    collect_refs, current_workspace, get_scope, input_text, iter_records, new_id,
    now, put_record, read_json, record, required_text, resolve_ref, write_json, write_lock,
)


def parser():
    cli = argparse.ArgumentParser(description="轻量研究工作台：目录、记忆、知识与版本记录。")
    cli.add_argument("-C", "--directory", default=".", help="工作目录，默认当前目录")
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("whoami", help="显示目录身份和上下文入口")
    create = commands.add_parser("new", help="创建空白工作区")
    create.add_argument("kind", choices=["main", "single", "team", "route"])
    create.add_argument("id")
    goal = create.add_mutually_exclusive_group(required=True)
    goal.add_argument("--goal")
    goal.add_argument("--goal-file")
    for name in ("list", "doctor"):
        command = commands.add_parser(name, help="查询记录" if name == "list" else "检查引用和版本成果完整性")
        scope = command.add_mutually_exclusive_group()
        scope.add_argument("--scope", help="main、single/<id> 或 team/<id>")
        scope.add_argument("--all", action="store_true", help="负责人查看全部课题")
        if name == "list":
            command.add_argument("--kind", choices=list(KINDS))
            command.add_argument("--query", default="", help="不区分大小写的全文子串搜索")
            command.add_argument("--archived", action="store_true", help="包含归档记录")
            command.add_argument("--limit", type=int, default=30)
    show = commands.add_parser("show", help="按 @ 引用读取完整记录")
    show.add_argument("ref")
    show.add_argument("--json", action="store_true")
    knowledge = commands.add_parser("knowledge", help="外部资料与综合知识")
    actions = knowledge.add_subparsers(dest="action", required=True)
    add = actions.add_parser("add")
    add.add_argument("kind", choices=["item", "topic"])
    add.add_argument("id")
    add.add_argument("--title", required=True)
    add.add_argument("--summary", required=True)
    add.add_argument("--file", required=True, help="正文 Markdown 文件")
    add.add_argument("--source", action="append", default=[], help="来源 URL 或稳定材料位置，可重复")
    add.add_argument("--ref", action="append", default=[])
    update = actions.add_parser("update")
    update.add_argument("ref")
    for name in ("title", "summary", "file"):
        update.add_argument("--" + name)
    update.add_argument("--source", action="append")
    update.add_argument("--link", action="append", help="替换显式引用，可重复；正文引用仍会自动提取")
    archive = actions.add_parser("archive")
    archive.add_argument("ref")
    archive.add_argument("--reason", required=True)
    mem = commands.add_parser("memory", help="负责人摘要与详细日志")
    actions = mem.add_subparsers(dest="action", required=True)
    actions.add_parser("show")
    actions.add_parser("health")
    add = actions.add_parser("add")
    add.add_argument("--id")
    add.add_argument("--title", required=True)
    add.add_argument("--summary", required=True)
    add.add_argument("--file", required=True)
    add.add_argument("--ref", action="append", default=[])
    add.add_argument("--summary-file", help="同时更新入口摘要")
    summary = actions.add_parser("summary")
    summary.add_argument("--file", required=True)
    compact = actions.add_parser("compact")
    compact.add_argument("--file", required=True, help="Agent 提炼后的完整摘要")
    compact.add_argument("--archive", action="append", default=[], help="移出活跃视图的日志 ID，可重复")
    compact.add_argument("--reason", default="已合并到当前摘要或被后续进展取代")
    version = commands.add_parser("version", help="成果提交、负责人检验与 Auditor 复盘")
    actions = version.add_subparsers(dest="action", required=True)
    submit = actions.add_parser("submit")
    submit.add_argument("id")
    submit.add_argument("--summary", required=True)
    submit.add_argument("--file", help="方法、复现方式与已有证据")
    submit.add_argument("--artifact", action="append", default=[], help="需复制的本地成果文件或目录")
    submit.add_argument("--locator", action="append", default=[], help="大型成果的固定版本 URL/位置")
    submit.add_argument("--ref", action="append", default=[])
    review = actions.add_parser("review")
    review.add_argument("id")
    review.add_argument("--scores-file", required=True)
    review.add_argument("--basis", required=True, help="本次评分口径，例如 latency-v1 / dataset-A")
    review.add_argument("--file", required=True, help="可分享的检验依据、结果和反馈")
    review.add_argument("--ref", action="append", default=[])
    reflect = actions.add_parser("reflect")
    reflect.add_argument("id")
    reflect.add_argument("--summary", required=True)
    reflect.add_argument("--file", required=True)
    reflect.add_argument("--next-file", required=True)
    reflect.add_argument("--ref", action="append", default=[])
    verify = actions.add_parser("verify")
    verify.add_argument("id")
    notice = commands.add_parser("notice", help="Team 公告与各探索工作区的已读状态")
    actions = notice.add_subparsers(dest="action", required=True)
    publish = actions.add_parser("publish")
    publish.add_argument("--id")
    publish.add_argument("--title", required=True)
    publish.add_argument("--summary", required=True)
    publish.add_argument("--file", required=True)
    publish.add_argument("--ref", action="append", default=[])
    listing = actions.add_parser("list")
    listing.add_argument("--unread", action="store_true")
    ack = actions.add_parser("ack")
    ack.add_argument("ids", nargs="+")
    actions.add_parser("status")
    return cli


def selected_scopes(root, actor, args):
    if args.all:
        if actor.kind == "route":
            raise Error("探索 Agent 使用本 Team 的公共知识视图。")
        return all_scopes(root)
    scope = args.scope or actor.scope
    check_access(actor, scope, "item")
    return [get_scope(root, scope)]


def input_path(actor, filename):
    path = Path(filename).resolve()
    if actor.kind == "route" and not (
        path.is_relative_to(actor.root) or path.is_relative_to(actor.owner.root / "public")
    ):
        raise Error("探索 Agent 的输入文件须在自己的工作区或本 Team 的公共区内。")
    return path


def read_input(actor, filename):
    return input_text(input_path(actor, filename))


def knowledge_command(root, actor, args):
    public = actor.owner.kind == "team"
    if args.action == "add":
        body = read_input(actor, args.file)
        links = collect_refs(root, actor, [args.title, args.summary, body], args.ref, public=public)
        data = record(actor, args.kind, args.id, args.title, args.summary, body, links)
        data["sources"] = [required_text(source, "来源") for source in args.source]
        return {"ref": put_record(actor, data)}
    path, data, ref = resolve_ref(root, actor, args.ref)
    if data["scope"] != actor.scope or data["kind"] not in {"item", "topic"}:
        raise Error("此命令只维护当前工作空间的 Item/Topic。")
    old = dict(data)
    if args.action == "archive":
        data.update(archived=True, archive_reason=required_text(args.reason, "归档理由"))
    else:
        if not any(getattr(args, field) is not None for field in ("title", "summary", "file", "source", "link")):
            raise Error("请指定要更新的字段。")
        for field in ("title", "summary"):
            value = getattr(args, field)
            if value is not None:
                data[field] = required_text(value, field)
        if args.file:
            data["body"] = read_input(actor, args.file)
        if args.source is not None:
            data["sources"] = [required_text(value, "来源") for value in args.source]
        data["refs"] = collect_refs(root, actor, [data["title"], data["summary"], data["body"]],
                                    args.link if args.link is not None else data["refs"], public=public)
        data["archived"] = False
        data.pop("archive_reason", None)
    write_json(actor.knowledge / ".history" / f"{data['kind']}-{data['id']}" / f"{new_id()}.json", old)
    data["updated_at"] = now()
    write_json(path, data)
    return {"ref": ref, "archived": data["archived"]}


def doctor(root, actor, args):
    issues, count = [], 0
    for owner in selected_scopes(root, actor, args):
        kinds = ["item", "topic", "version", "notice"] if actor.kind == "route" else None
        if actor.kind != "route":
            summary = owner.memory / "summary.md"
            try:
                for kind, target in REF_PATTERN.findall(summary.read_text(encoding="utf-8")):
                    resolve_ref(root, actor, f"@{kind}:{target}", context=owner.scope)
            except (OSError, Error) as exc:
                issues.append(f"{summary}: {exc}")
        for path, data in iter_records(owner, kinds, archived=True):
            count += 1
            try:
                if data["scope"] != owner.scope or path.stem != data["id"]:
                    raise Error("记录的 scope/id 与文件位置不符。")
                for field in ("title", "summary", "body", "created_at", "updated_at"):
                    if not isinstance(data[field], str):
                        raise Error(f"{field} 必须是文本。")
                text = json.dumps(data, ensure_ascii=False)
                for kind, target in REF_PATTERN.findall(text):
                    _, linked, _ = resolve_ref(root, actor, f"@{kind}:{target}", context=owner.scope)
                    if owner.kind == "team" and data["kind"] != "memory":
                        if linked["scope"] != owner.scope or linked["kind"] == "memory":
                            raise Error("公共条目引用了当前 Team 公共视图以外的记录。")
                if data["kind"] == "version":
                    issues.extend(f"{path}: {problem}" for problem in versions.verify(owner, data))
            except (Error, KeyError, TypeError) as exc:
                issues.append(f"{path}: {exc}")
    return {"ok": not issues, "records_checked": count, "issues": issues}


def execute(root, actor, args):
    command = args.command
    if command == "whoami":
        names = {"main": "总 Main Agent", "single": "独立课题负责人", "team": "Team 负责人",
                 "route": "探索 Agent；Builder / Auditor 由 Human 指定"}
        result = {"role": names[actor.kind], "workspace": str(actor.root), "scope": actor.scope}
        if actor.kind == "route":
            result.update(startup=["AGENTS.md", "BRIEF.md", "pub/BRIEF.md", "pub/CRITERIA.md", "pub/NOTICES.md", "notebook.md"],
                          knowledge=str(actor.knowledge), role_prompts=["prompts/builder.md", "prompts/auditor.md"])
        else:
            result.update(memory=str(actor.memory / "summary.md"), knowledge=str(actor.knowledge),
                          brief=str(actor.root / ("public/BRIEF.md" if actor.kind == "team" else "BRIEF.md")))
            relative = Path.cwd().relative_to(root)
            if actor.kind == "main" and len(relative.parts) >= 2 and relative.parts[0] == "subprojects-main":
                result["project_brief"] = str(root / relative.parts[0] / relative.parts[1] / "BRIEF.md")
        return result
    if command == "new":
        goal = args.goal if args.goal is not None else read_input(actor, args.goal_file)
        collect_refs(root, actor, [goal])
        result = scaffold.create(root, actor, args.kind, args.id, goal)
        result["log"] = memory.add(root, actor, f"创建 {args.kind}/{args.id}", goal,
                                   f"目标：{goal}\n工作区：{Path(result['created']).relative_to(root)}")
        result["next"] = "负责人按目标开始协作，并把工作区入口加入自己的记忆摘要。"
        return result
    if command == "list":
        if args.limit < 1:
            raise Error("--limit 必须大于 0。")
        if actor.kind == "route" and args.kind == "memory":
            raise Error("探索 Agent 通过 notebook 与公共 Version 恢复上下文。")
        kinds = [args.kind] if args.kind else (["item", "topic", "version", "notice"] if actor.kind == "route" else None)
        records = []
        for owner in selected_scopes(root, actor, args):
            for _, data in iter_records(owner, kinds, args.archived):
                if args.query.casefold() in json.dumps(data, ensure_ascii=False).casefold():
                    records.append(data)
        records.sort(key=lambda data: data["updated_at"], reverse=True)
        return {"total": len(records), "returned": min(len(records), args.limit),
                "records": [card(data) for data in records[:args.limit]]}
    if command == "show":
        _, data, ref = resolve_ref(root, actor, args.ref)
        if args.json:
            return data
        result = f"# {data['title']}\n\n{ref}\n\n{data['summary']}\n\n{data['body']}\n"
        extras = {key: value for key, value in data.items() if key not in {"title", "summary", "body"}}
        return result + "\n```json\n" + json.dumps(extras, ensure_ascii=False, indent=2) + "\n```"
    if command == "knowledge":
        return knowledge_command(root, actor, args)
    if command == "notice":
        if args.action == "publish":
            return notices.publish(root, actor, args.id, args.title, args.summary,
                                   read_input(actor, args.file), args.ref)
        if args.action == "ack":
            return notices.acknowledge(root, actor, args.ids)
        if args.action == "status":
            return notices.status(actor)
        return notices.inbox(actor, args.unread)
    if command == "memory":
        if args.action == "show":
            return (actor.memory / "summary.md").read_text(encoding="utf-8")
        if args.action == "health":
            return memory.health(actor)
        if args.action == "add":
            return memory.add(root, actor, args.title, args.summary, read_input(actor, args.file), args.id,
                              args.ref, read_input(actor, args.summary_file) if args.summary_file else None)
        if args.action == "summary":
            memory.set_summary(root, actor, read_input(actor, args.file))
            return {"memory": memory.health(actor)}
        return memory.compact(root, actor, read_input(actor, args.file), args.archive, args.reason)
    if command == "version":
        if args.action == "submit":
            return versions.submit(root, actor, args.id, args.summary, read_input(actor, args.file) if args.file else "",
                                   args.artifact, args.locator, args.ref)
        if args.action == "review":
            return versions.review(root, actor, args.id, read_json(input_path(actor, args.scores_file)), args.basis,
                                   read_input(actor, args.file), args.ref)
        if args.action == "reflect":
            return versions.reflect(root, actor, args.id, args.summary, read_input(actor, args.file),
                                    read_input(actor, args.next_file), args.ref)
        _, data, ref = versions.version_record(root, actor, args.id)
        issues = versions.verify(actor, data)
        return {"ref": ref, "ok": not issues, "issues": issues,
                "unchecked_locators": data.get("locators", [])}
    return doctor(root, actor, args)


def main(root):
    args = parser().parse_args()
    try:
        os.chdir(args.directory)
        actor = current_workspace(root, Path.cwd())
        mutating = args.command in {"new", "knowledge"} or (
            args.command == "memory" and args.action not in {"show", "health"}) or (
            args.command == "version" and args.action != "verify") or (
            args.command == "notice" and args.action in {"publish", "ack"})
        if mutating:
            with write_lock(root):
                result = execute(root, actor, args)
        else:
            result = execute(root, actor, args)
        if actor.kind == "route" and args.command != "notice":
            unread = notices.inbox(actor, True)
            if isinstance(result, dict):
                result["notifications"] = unread
            elif unread["unread_count"]:
                print("未读 Team 公告：" + ", ".join(item["ref"] for item in unread["notices"]), file=sys.stderr)
        print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if isinstance(result, dict) and result.get("ok") is False else 0
    except (Error, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
