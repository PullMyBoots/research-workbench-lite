import os
from pathlib import Path
import shutil
import tempfile

from .core import Error, atomic_text, valid_id, write_json
from .notices import board_text


def render(root, name, **values):
    text = (root / ".research/templates" / name).read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def empty_dir(path):
    path.mkdir(parents=True, exist_ok=True)
    (path / ".gitkeep").touch()


def create(root, actor, kind, identifier, goal):
    valid_id(identifier)
    if kind == "route":
        if actor.kind != "team":
            raise Error("请在 Team 根目录创建探索工作区。")
        parent = actor.root / "agents"
    else:
        if actor.kind != "main":
            raise Error("请在总工作台创建 Main、Single 或 Team 项目。")
        parent = root / f"subprojects-{kind}"
    destination = parent / identifier
    if destination.exists():
        raise Error(f"目录已存在：{destination}")
    if not goal.strip():
        raise Error("创建项目需要 --goal 或 --goal-file 描述目标。")
    parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".creating-", dir=parent))
    try:
        atomic_text(temporary / "BRIEF.md", f"# {identifier}\n\n{goal.strip()}\n")
        (temporary / "research").symlink_to(os.path.relpath(root / "research", destination))
        if kind != "main":
            config = {"schema_version": 1, "kind": kind, "id": identifier}
            if kind == "route":
                config["team"] = actor.id
            else:
                config["memory_limits"] = {"summary_chars": 6000, "active_logs": 40}
            write_json(temporary / ".research/workspace.json", config)
            atomic_text(temporary / "AGENTS.md", render(root, kind + ".md", id=identifier))
        if kind == "route":
            (temporary / "pub").symlink_to("../../public", target_is_directory=True)
            atomic_text(temporary / "notebook.md", render(root, "notebook.md", goal=goal.strip()))
            for name in ("builder", "auditor"):
                atomic_text(temporary / "prompts" / f"{name}.md", render(root, name + ".md"))
            for name in ("notebooks", "src", "results"):
                empty_dir(temporary / name)
        elif kind in {"single", "team"}:
            memory = temporary / ("private/memory" if kind == "team" else ".research/memory")
            atomic_text(memory / "summary.md", render(root, "summary.md", goal=goal.strip()))
            empty_dir(memory / "logs")
            knowledge = temporary / ("public/knowledge" if kind == "team" else ".research/knowledge")
            for name in ("items", "topics"):
                empty_dir(knowledge / name)
            if kind == "team":
                # The public brief is the authoritative task description for the team.
                (temporary / "BRIEF.md").replace(temporary / "public/BRIEF.md")
                atomic_text(temporary / "public/CRITERIA.md", render(root, "criteria.md"))
                atomic_text(temporary / "public/NOTICES.md", board_text([]))
                atomic_text(temporary / "private/README.md", render(root, "private.md"))
                for name in ("agents", "public/knowledge/versions", "public/versions", "public/materials", "public/notices", "private/data", "private/runs"):
                    empty_dir(temporary / name)
                (temporary / "private/data/.gitignore").write_text("*\n!.gitignore\n", encoding="utf-8")
                (temporary / "private/runs/.gitignore").write_text("*\n!.gitignore\n", encoding="utf-8")
        temporary.rename(destination)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return {"created": str(destination), "kind": kind, "goal": goal.strip()}
