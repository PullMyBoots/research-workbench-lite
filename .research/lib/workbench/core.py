from __future__ import annotations

import contextlib
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import re
import tempfile
import uuid


class Error(Exception):
    """An actionable input or workspace error."""


ID_PATTERN = r"[a-z0-9][a-z0-9_-]{0,63}"
REF_PATTERN = re.compile(r"@(memory|item|topic|version|notice):([a-z0-9][a-z0-9_/-]*)")
KINDS = {"memory": "logs", "item": "items", "topic": "topics", "version": "versions", "notice": "notices"}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds")


def new_id():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dt%H%M%S") + "-" + uuid.uuid4().hex[:8]


def valid_id(value):
    if not re.fullmatch(ID_PATTERN, value):
        raise Error("ID 使用 1–64 个小写字母、数字、下划线或连字符，以字母或数字开头。")
    return value


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Error(f"无法读取 JSON：{path}: {exc}") from exc


def atomic_text(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".writing-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_json(path, value):
    atomic_text(path, json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def required_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise Error(f"{label} 不能为空。")
    return value.strip()


def input_text(filename):
    return required_text(Path(filename).read_text(encoding="utf-8"), filename)


@contextlib.contextmanager
def write_lock(root):
    # Short CLI operations share one lock; no worker or background process.
    with (root / ".research" / "write.lock").open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


class Workspace:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.config = read_json(self.root / ".research" / "workspace.json")
        self.kind = self.config["kind"]
        self.id = valid_id(self.config["id"])
        if self.kind not in {"main", "single", "team", "route"}:
            raise Error(f"未知工作空间类型：{self.kind}")

    @property
    def scope(self):
        if self.kind == "route":
            return "team/" + self.config["team"]
        return "main" if self.kind == "main" else f"{self.kind}/{self.id}"

    @property
    def owner(self):
        return Workspace(self.root.parent.parent) if self.kind == "route" else self

    @property
    def memory(self):
        if self.kind == "route":
            raise Error("探索工作区用 notebook.md 接续工作；负责人记忆位于 Team 的 private。")
        return self.root / ("private/memory" if self.kind == "team" else ".research/memory")

    @property
    def knowledge(self):
        owner = self.owner
        return owner.root / ("public/knowledge" if owner.kind == "team" else ".research/knowledge")

    def record_dir(self, kind):
        if kind == "memory":
            return self.memory / "logs"
        if kind in {"version", "notice"} and self.owner.kind != "team":
            raise Error("Version 和 Notice 属于 Team。")
        if kind == "notice":
            return self.owner.root / "public/notices"
        return self.knowledge / KINDS[kind]


def current_workspace(root, cwd):
    cwd = Path(cwd).resolve()
    if not cwd.is_relative_to(root):
        raise Error("当前目录不在此工作台中；用 -C 指定工作台内的目录。")
    for candidate in [cwd, *cwd.parents]:
        if (candidate / ".research" / "workspace.json").is_file():
            return Workspace(candidate)
        if candidate == root:
            break
    raise Error("未找到 .research/workspace.json。")


def get_scope(root, name):
    if name == "main":
        return Workspace(root)
    pieces = name.split("/")
    if len(pieces) != 2 or pieces[0] not in {"single", "team"}:
        raise Error("scope 使用 main、single/<id> 或 team/<id>。")
    valid_id(pieces[1])
    path = root / f"subprojects-{pieces[0]}" / pieces[1]
    if not (path / ".research/workspace.json").is_file():
        raise Error(f"工作空间不存在：{name}")
    return Workspace(path)


def all_scopes(root):
    result = [Workspace(root)]
    for kind in ("single", "team"):
        for path in sorted((root / f"subprojects-{kind}").glob("*/.research/workspace.json")):
            result.append(Workspace(path.parent.parent))
    return result


def parse_ref(reference, context):
    match = re.fullmatch(r"@(memory|item|topic|version|notice):(.+)", reference)
    if not match:
        raise Error(f"引用格式错误：{reference}")
    kind, target = match.groups()
    parts = target.split("/")
    identifier = valid_id(parts[-1])
    scope = context if len(parts) == 1 else "/".join(parts[:-1])
    if scope != "main":
        scope_parts = scope.split("/")
        if len(scope_parts) != 2 or scope_parts[0] not in {"single", "team"}:
            raise Error(f"引用作用域错误：{reference}")
        valid_id(scope_parts[1])
    return kind, scope, identifier


def check_access(actor, scope, kind):
    if actor.kind == "route" and (scope != actor.scope or kind == "memory"):
        raise Error("探索 Agent 的 CLI 视图限于本 Team 的公共知识和版本。")


def resolve_ref(root, actor, reference, context=None):
    kind, scope, identifier = parse_ref(reference, context or actor.scope)
    check_access(actor, scope, kind)
    owner = get_scope(root, scope)
    path = owner.record_dir(kind) / f"{identifier}.json"
    if not path.is_file():
        raise Error(f"引用不存在：@{kind}:{scope}/{identifier}")
    return path, read_json(path), f"@{kind}:{scope}/{identifier}"


def collect_refs(root, actor, texts, explicit=(), public=False):
    candidates = list(explicit)
    for value in texts:
        candidates.extend(f"@{kind}:{target}" for kind, target in REF_PATTERN.findall(value))
    result = set()
    for reference in candidates:
        _, _, canonical = resolve_ref(root, actor, reference)
        kind, scope, _ = parse_ref(canonical, actor.scope)
        if public and (scope != actor.scope or kind == "memory"):
            raise Error("Team 公共条目请引用本 Team 的公共条目；外部资料用 source URL 或公开材料副本。")
        result.add(canonical)
    return sorted(result)


def record(actor, kind, identifier, title, summary, body, refs):
    return {
        "schema_version": 1, "kind": kind, "id": valid_id(identifier),
        "scope": actor.scope, "title": required_text(title, "标题"),
        "summary": required_text(summary, "摘要"), "body": body,
        "refs": refs, "created_at": now(), "updated_at": now(), "archived": False,
    }


def put_record(actor, data, update=False):
    path = actor.record_dir(data["kind"]) / f"{data['id']}.json"
    if path.exists() and not update:
        raise Error(f"ID 已存在：{data['id']}；修改已有条目请用 knowledge update。")
    write_json(path, data)
    return f"@{data['kind']}:{data['scope']}/{data['id']}"


def iter_records(owner, kinds=None, archived=False):
    for kind in kinds or KINDS:
        if kind in {"version", "notice"} and owner.kind != "team":
            continue
        for path in sorted(owner.record_dir(kind).glob("*.json")):
            data = read_json(path)
            if archived or not data.get("archived"):
                yield path, data


def card(data):
    result = {key: data[key] for key in ("kind", "title", "summary", "updated_at")}
    result["ref"] = f"@{data['kind']}:{data['scope']}/{data['id']}"
    result["archived"] = data.get("archived", False)
    if data["kind"] == "version":
        result["submitted_by"] = data["submitted_by"]
        result["reviews"] = len(data.get("reviews", []))
        result["reflections"] = len(data.get("reflections", []))
        if data.get("reviews"):
            review = data["reviews"][-1]
            result.update(scores=review["scores"], basis=review["basis"])
    return result
