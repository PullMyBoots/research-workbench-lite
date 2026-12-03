from .core import (
    Error, Workspace, atomic_text, card, collect_refs, iter_records, new_id, now,
    put_record, read_json, record, resolve_ref, valid_id, write_json,
)


def team_only(actor):
    if actor.kind not in {"team", "route"}:
        raise Error("请在 Team 或其探索工作区使用公告功能。")
    return actor.owner


def records(actor):
    data = [data for _, data in iter_records(team_only(actor), ["notice"])]
    return sorted(data, key=lambda value: value["created_at"], reverse=True)


def board_text(data):
    text = "# Team 公告板\n\n负责人在这里通知评分口径、目标、材料和协作约定的变化。通过 CLI 发布；更正请追加新公告。\n"
    if not data:
        return text + "\n暂无公告。\n"
    for notice in data:
        ref = f"@notice:{notice['scope']}/{notice['id']}"
        text += f"\n## {notice['title']}\n\n{ref} · {notice['created_at']}\n\n{notice['summary']}\n\n{notice['body']}\n"
    return text


def publish(root, actor, identifier, title, summary, body, refs):
    if actor.kind != "team":
        raise Error("公告由 Team 负责人在 Team 根目录发布。")
    data = record(actor, "notice", identifier or new_id(), title, summary, body,
                  collect_refs(root, actor, [title, summary, body], refs, public=True))
    ref = put_record(actor, data)
    board = actor.root / "public/NOTICES.md"
    atomic_text(board, board_text(records(actor)))
    return {"ref": ref, "board": str(board), "next": "各探索工作区的 CLI 将提示这条未读公告。"}


def read_state(actor):
    if actor.kind != "route":
        return {}
    path = actor.root / ".research/notices-read.json"
    return read_json(path) if path.exists() else {}


def inbox(actor, unread_only=False):
    data = records(actor)
    seen = read_state(actor)
    result = []
    for notice in data:
        read = notice["id"] in seen if actor.kind == "route" else None
        if unread_only and read:
            continue
        item = card(notice)
        item["id"] = notice["id"]
        item["read"] = read
        result.append(item)
    return {"notices": result, "unread_count": sum(item["read"] is False for item in result)}


def acknowledge(root, actor, identifiers):
    if actor.kind != "route":
        raise Error("已读状态属于探索工作区，请在对应目录确认。")
    for identifier in identifiers:
        resolve_ref(root, actor, f"@notice:{valid_id(identifier)}")
    seen = read_state(actor)
    seen.update({identifier: now() for identifier in identifiers})
    write_json(actor.root / ".research/notices-read.json", seen)
    return {"acknowledged": identifiers, "unread_count": inbox(actor, True)["unread_count"]}


def status(actor):
    if actor.kind != "team":
        raise Error("公告送达情况由 Team 负责人查看。")
    routes = []
    for path in sorted((actor.root / "agents").glob("*/.research/workspace.json")):
        route = Workspace(path.parent.parent)
        unread = inbox(route, True)
        routes.append({"route": route.id, "unread_count": unread["unread_count"],
                       "unread_ids": [item["id"] for item in unread["notices"]]})
    return {"routes": routes}
