from .core import (
    Error, REF_PATTERN, atomic_text, collect_refs, iter_records, new_id, now,
    parse_ref, put_record, read_json, record, required_text, resolve_ref, valid_id, write_json,
)


def health(actor):
    memory = actor.memory
    summary = (memory / "summary.md").read_text(encoding="utf-8")
    logs = [data for _, data in iter_records(actor, ["memory"])]
    limits = actor.config.get("memory_limits", {})
    reasons = []
    if len(summary) > limits.get("summary_chars", 6000):
        reasons.append("摘要过长：提炼当前目标、判断、进展和必要引用。")
    if len(logs) > limits.get("active_logs", 40):
        reasons.append("活跃日志过多：合并重复结论，归档过时或低价值记录。")
    return {"summary_chars": len(summary), "active_logs": len(logs),
            "compact_needed": bool(reasons), "reasons": reasons}


def set_summary(root, actor, text):
    text = required_text(text, "记忆摘要")
    collect_refs(root, actor, [text])
    path = actor.memory / "summary.md"
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    if old.strip() != text:
        if old:
            atomic_text(actor.memory / "history" / f"{new_id()}.md", old)
        atomic_text(path, text + "\n")


def add(root, actor, title, summary, body, identifier=None, refs=(), summary_text=None):
    actor.memory  # Check that this role owns a memory before writing.
    data = record(actor, "memory", identifier or new_id(), title, summary, body,
                  collect_refs(root, actor, [title, summary, body], refs))
    if summary_text is not None:
        # A new summary may cite the log being created; validate before mutation.
        required_text(summary_text, "记忆摘要")
        for kind, target in REF_PATTERN.findall(summary_text):
            reference = f"@{kind}:{target}"
            if parse_ref(reference, actor.scope) != ("memory", actor.scope, data["id"]):
                resolve_ref(root, actor, reference)
    ref = put_record(actor, data)
    if summary_text is not None:
        set_summary(root, actor, summary_text)
    return {"ref": ref, "memory": health(actor)}


def compact(root, actor, summary_text, archive, reason):
    required_text(summary_text, "记忆摘要")
    collect_refs(root, actor, [summary_text])
    paths = []
    for identifier in archive:
        path = actor.memory / "logs" / f"{valid_id(identifier)}.json"
        if not path.exists():
            raise Error(f"日志不存在：{identifier}")
        data = read_json(path)
        paths.append((path, data))
    if paths:
        required_text(reason, "归档理由")
    set_summary(root, actor, summary_text)
    for path, data in paths:
        data.update(archived=True, archive_reason=reason, updated_at=now())
        write_json(path, data)
    return {"archived": [data["id"] for _, data in paths], "memory": health(actor)}
