import hashlib
import math
from pathlib import Path
import shutil
import tempfile

from .core import (
    Error, atomic_text, collect_refs, new_id, now, put_record, read_json,
    record, required_text, resolve_ref, valid_id, write_json,
)


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def team_only(actor):
    if actor.kind not in {"team", "route"}:
        raise Error("此命令在 Team 或其探索工作区使用。")
    return actor.owner


def version_record(root, actor, identifier):
    team_only(actor)
    path, data, ref = resolve_ref(root, actor, f"@version:{valid_id(identifier)}")
    return path, data, ref


def submit(root, actor, identifier, summary, body, artifacts, locators, refs):
    team = team_only(actor)
    valid_id(identifier)
    required_text(summary, "版本摘要")
    if not artifacts and not locators:
        raise Error("提交至少一个 --artifact 路径，或一个指向固定成果的 --locator。")
    locators = [required_text(value, "成果位置") for value in locators]
    data = record(actor, "version", identifier, identifier, summary, body,
                  collect_refs(root, actor, [summary, body], refs, public=True))
    record_path = actor.record_dir("version") / f"{identifier}.json"
    destination = team.root / "public/versions" / identifier
    if record_path.exists() or destination.exists():
        raise Error(f"版本 ID 已存在：{identifier}；新成果使用新的 ID。")
    files = {}
    for filename in artifacts:
        source = Path(filename)
        if source.is_symlink():
            raise Error(f"成果请使用实际文件或目录：{filename}")
        source = source.resolve()
        if not source.exists() or not source.is_relative_to(actor.root):
            raise Error(f"成果必须位于当前工作空间内：{filename}")
        if destination.parent.is_relative_to(source):
            raise Error("请选择具体成果目录，避免将公共版本库复制进版本自身。")
        for path in [source, *(sorted(source.rglob("*")) if source.is_dir() else [])]:
            relative = path.relative_to(actor.root)
            if path.is_symlink():
                raise Error(f"快照不跟随软链接：{relative}；请选取实际成果。")
            if any(part in {".research", ".git", "__pycache__"} for part in relative.parts):
                continue
            if path.name == ".gitkeep":
                continue
            if actor.kind == "team" and (not relative.parts or relative.parts[0] != "public"):
                raise Error("Team 负责人提交的成果应先放入 public；private 材料留在检验区。")
            if path.is_file():
                files[str(relative)] = path
    if not files and not locators:
        raise Error("选定路径没有可提交的文件。")
    temporary = Path(tempfile.mkdtemp(prefix=".snapshot-", dir=destination.parent))
    try:
        manifest = {}
        for relative, source in files.items():
            target = temporary / "artifacts" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            manifest[str(Path("artifacts") / relative)] = digest(target)
        data.update(submitted_by=f"route/{actor.id}" if actor.kind == "route" else "team-main",
                    artifact_dir=f"public/versions/{identifier}", files=manifest,
                    locators=locators, reviews=[], reflections=[])
        temporary.rename(destination)
        try:
            ref = put_record(actor, data)
        except Exception:
            shutil.rmtree(destination)
            raise
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return {"ref": ref, "artifact_dir": str(destination), "files": len(files),
            "next": "请切换到 Team 负责人的会话检验此版本，再由 Auditor 复盘。"}


def verify(actor, data):
    team = team_only(actor)
    problems = []
    expected_dir = f"public/versions/{valid_id(data['id'])}"
    if data.get("artifact_dir") != expected_dir:
        return ["版本成果目录与 ID 不一致。"]
    base = team.root / expected_dir
    for relative, expected in data.get("files", {}).items():
        path = base / relative
        if path.is_symlink() or not path.resolve().is_relative_to(base.resolve()):
            problems.append(f"无效成果路径：{relative}")
        elif not path.is_file():
            problems.append(f"成果缺失：{relative}")
        elif digest(path) != expected:
            problems.append(f"成果发生变化：{relative}")
    actual = {str(path.relative_to(base)) for path in base.rglob("*") if path.is_file()}
    for unexpected in sorted(actual - set(data.get("files", {}))):
        problems.append(f"快照出现未记录的文件：{unexpected}")
    return problems


def review(root, actor, identifier, scores, basis, body, refs):
    if actor.kind != "team":
        raise Error("请在 Team 根目录由负责人记录检验和评分。")
    if not isinstance(scores, dict) or not scores:
        raise Error("评分文件是非空 JSON 对象，例如 {\"latency_ms\": 12.3, \"quality\": 4}。")
    for key, value in scores.items():
        if not isinstance(key, str) or not key.strip() or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise Error("评分维度须有名称，分数须为有限数值；单位和优劣方向写入 CRITERIA.md。")
    required_text(basis, "评分口径")
    required_text(body, "检验说明")
    path, data, ref = version_record(root, actor, identifier)
    problems = verify(actor, data)
    if problems:
        raise Error("待检验版本快照不完整：" + "; ".join(problems))
    links = collect_refs(root, actor, [body], refs, public=True)
    data["reviews"].append({"id": new_id(), "created_at": now(), "scores": scores,
                            "basis": basis, "body": body, "refs": links})
    data["refs"] = sorted(set(data["refs"] + links))
    data["updated_at"] = now()
    write_json(path, data)
    return {"ref": ref, "review_count": len(data["reviews"]), "scores": scores, "basis": basis}


def reflect(root, actor, identifier, summary, body, next_plan, refs):
    if actor.kind != "route":
        raise Error("请在所属探索工作区由 Auditor 完成复盘。")
    required_text(summary, "经验摘要")
    required_text(body, "复盘")
    required_text(next_plan, "下一轮目标")
    path, data, ref = version_record(root, actor, identifier)
    if data["submitted_by"] != f"route/{actor.id}":
        raise Error("此工作区只能归档自己提交版本的 notebook。")
    links = collect_refs(root, actor, [summary, body, next_plan], refs, public=True)
    identifier = new_id()
    archived = actor.root / "notebooks" / f"{identifier}.md"
    notebook = actor.root / "notebook.md"
    old = notebook.read_text(encoding="utf-8")
    atomic_text(archived, old)
    data["reflections"].append({"id": identifier, "created_at": now(), "summary": summary,
                                "body": body, "next_plan": next_plan, "refs": links,
                                "notebook": str(archived.relative_to(actor.owner.root))})
    data["summary"] = summary
    data["refs"] = sorted(set(data["refs"] + links))
    data["updated_at"] = now()
    write_json(path, data)
    atomic_text(notebook, f"# 当前探索\n\n## 下一轮目标\n\n{next_plan}\n\n## 上轮经验\n\n{ref}\n\n## 工作记录\n\n")
    return {"ref": ref, "archived_notebook": str(archived), "notebook": str(notebook)}
