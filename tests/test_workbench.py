"""Exercise real CLI processes in disposable clones, never in the blank template."""
import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1]


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="research-lite-test-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / "workspace with spaces"
        shutil.copytree(SOURCE, self.root, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", "__pycache__", "write.lock"))

    def run_cli(self, *args, cwd=None, ok=True, as_json=True):
        result = subprocess.run([str(self.root / "research"), *args], cwd=cwd or self.root,
                                text=True, capture_output=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            return result
        return json.loads(result.stdout) if as_json else result.stdout

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return str(path)

    def team(self, identifier="trees"):
        self.run_cli("new", "team", identifier, "--goal", "探索更快的树构建算法")
        return self.root / "subprojects-team" / identifier

    def route(self, team, identifier="route-a"):
        self.run_cli("new", "route", identifier, "--goal", "比较不同索引方案", cwd=team)
        return team / "agents" / identifier

    def submit(self, route, identifier="v1"):
        source = route / "src" / "solve.py"
        source.write_text("print('candidate')\n", encoding="utf-8")
        return self.run_cli("version", "submit", identifier, "--summary", "索引方案候选", "--artifact", "src", cwd=route)

    def test_blank_template_and_directory_identity(self):
        self.assertEqual(self.run_cli("list", "--all")["total"], 0)
        self.assertEqual(list((self.root / "subprojects-team").glob("*/.research/workspace.json")), [])
        self.run_cli("new", "main", "release", "--goal", "整合发布版")
        main = self.root / "subprojects-main/release"
        self.assertEqual(self.run_cli("whoami", cwd=main)["scope"], "main")
        self.assertTrue((main / "research").is_file())
        self.run_cli("new", "single", "optimize", "--goal", "优化读取性能")
        single = self.root / "subprojects-single/optimize"
        self.assertEqual(self.run_cli("whoami", cwd=single)["scope"], "single/optimize")
        team = self.team()
        self.assertEqual(list((team / "agents").glob("*/.research/workspace.json")), [])
        route = self.route(team)
        nested = route / "src"
        self.assertIn("Builder", self.run_cli("whoami", cwd=nested)["role"])
        self.assertEqual((route / "pub").resolve(), (team / "public").resolve())
        self.assertTrue(self.run_cli("doctor", "--all")["ok"])

    def test_full_manual_loop_and_shared_artifact(self):
        team = self.team()
        route = self.route(team)
        other = self.route(team, "route-b")
        submitted = self.submit(route)
        self.assertEqual(submitted["ref"], "@version:team/trees/v1")
        (route / "src/solve.py").write_text("print('next idea')\n", encoding="utf-8")
        version = self.run_cli("show", "@version:v1", "--json", cwd=other)
        artifact = team / version["artifact_dir"] / "artifacts/src/solve.py"
        self.assertEqual(artifact.read_text(), "print('candidate')\n")
        scores = self.write("scores.json", '{"latency_ms": 12.3, "quality": 4}')
        note = self.write("review.md", "使用小型数据集比较；中位耗时为 12.3 ms。")
        self.run_cli("version", "review", "v1", "--scores-file", scores, "--basis", "small-v1", "--file", note, cwd=route, ok=False)
        for _ in range(2):
            self.run_cli("version", "review", "v1", "--scores-file", scores, "--basis", "small-v1", "--file", note, cwd=team)
        lesson = self.write(route / "results/lesson.md", "索引减少重复查找；继续验证大规模输入。")
        next_plan = self.write(route / "results/next.md", "降低大输入时的峰值内存，参考 @version:v1。")
        (route / "notebook.md").write_text("本轮实验与失败记录", encoding="utf-8")
        self.run_cli("version", "reflect", "v1", "--summary", "索引改善查找性能", "--file", lesson, "--next-file", next_plan, cwd=other, ok=False)
        result = self.run_cli("version", "reflect", "v1", "--summary", "索引改善查找性能", "--file", lesson, "--next-file", next_plan, cwd=route)
        self.assertEqual(Path(result["archived_notebook"]).read_text(), "本轮实验与失败记录")
        self.assertIn("降低大输入", (route / "notebook.md").read_text())
        version = self.run_cli("show", "@version:v1", "--json", cwd=other)
        self.assertEqual(len(version["reviews"]), 2)
        self.assertEqual(len(version["reflections"]), 1)
        self.assertTrue(self.run_cli("doctor", "--all")["ok"])

    def test_memory_cross_scope_compaction_and_stable_references(self):
        team = self.team()
        self.run_cli("new", "single", "io", "--goal", "优化 IO")
        single = self.root / "subprojects-single/io"
        note = self.write("progress.md", "读取阶段耗时降低，结果见 results。")
        self.run_cli("memory", "add", "--id", "io-result", "--title", "读取改进", "--summary", "减少一次数据复制", "--file", note, cwd=single)
        linked = self.write("team-progress.md", "可复用 @memory:single/io/io-result 的方法。")
        self.run_cli("memory", "add", "--id", "reuse", "--title", "复用工程结果", "--summary", "采用读取改进", "--file", linked, cwd=team)
        summary = self.write("summary.md", "# 当前进展\n\n参考 @memory:team/trees/reuse。")
        self.run_cli("memory", "summary", "--file", summary)
        self.run_cli("memory", "compact", "--file", summary, "--archive", "reuse", cwd=team)
        self.assertNotIn("reuse", [r["ref"].split("/")[-1] for r in self.run_cli("list", "--kind", "memory", cwd=team)["records"]])
        self.assertTrue(self.run_cli("show", "@memory:team/trees/reuse", "--json")["archived"])
        self.assertTrue(list((team / "private/memory/history").glob("*.md")))
        self.assertTrue(self.run_cli("doctor", "--all")["ok"])
        route = self.route(team)
        self.run_cli("show", "@memory:team/trees/reuse", cwd=route, ok=False)
        self.run_cli("list", "--all", cwd=route, ok=False)
        self.run_cli("list", "--scope", "single/io", cwd=route, ok=False)

    def test_knowledge_lifecycle_and_no_candidate_lessons(self):
        team = self.team()
        route = self.route(team)
        source = self.write(route / "paper.md", "索引相关资料与关键结果。")
        self.run_cli("knowledge", "add", "item", "paper", "--title", "参考资料", "--summary", "索引技巧", "--source", "https://example.org/paper", "--file", source, cwd=route)
        lesson = self.write(route / "failure.md", "@item:paper 的方法在稀疏输入上无收益。")
        self.run_cli("knowledge", "add", "topic", "negative", "--title", "负结果", "--summary", "稀疏场景不适用", "--file", lesson, cwd=route)
        self.run_cli("knowledge", "update", "@topic:negative", "--summary", "只在高密度输入上值得继续", cwd=team)
        self.assertTrue(list((team / "public/knowledge/.history/topic-negative").glob("*.json")))
        self.run_cli("knowledge", "archive", "@item:paper", "--reason", "已有更完整综述", cwd=team)
        self.assertEqual(self.run_cli("list", "--kind", "item", cwd=route)["total"], 0)
        self.assertTrue(self.run_cli("show", "@item:paper", "--json", cwd=route)["archived"])
        self.assertEqual(self.run_cli("list", "--query", "高密度", cwd=route)["total"], 1)
        self.assertTrue(self.run_cli("doctor", cwd=route)["ok"])

    def test_invalid_writes_leave_existing_data_intact(self):
        team = self.team()
        route = self.route(team)
        self.submit(route)
        self.submit_duplicate(route)
        invalid = self.write(route / "broken.md", "不存在的 @item:missing")
        self.run_cli("knowledge", "add", "topic", "broken", "--title", "不应写入", "--summary", "缺引用", "--file", invalid, cwd=route, ok=False)
        self.assertFalse((team / "public/knowledge/topics/broken.json").exists())
        self.run_cli("new", "single", "../escape", "--goal", "无效目录", ok=False)
        self.assertFalse((self.root / "escape").exists())
        scores = self.write("scores.json", '{"quality": NaN}')
        note = self.write("note.md", "公开反馈")
        self.run_cli("version", "review", "v1", "--scores-file", scores, "--basis", "v1", "--file", note, cwd=team, ok=False)
        self.assertEqual(self.run_cli("show", "@version:v1", "--json", cwd=team)["reviews"], [])

    def submit_duplicate(self, route):
        self.run_cli("version", "submit", "v1", "--summary", "不能覆盖", "--artifact", "src", cwd=route, ok=False)
        self.assertTrue(self.run_cli("version", "verify", "v1", cwd=route)["ok"])

    def test_tampering_and_private_snapshot_boundaries(self):
        team = self.team()
        route = self.route(team)
        secret = team / "private/data/secret.txt"
        secret.write_text("private test input", encoding="utf-8")
        self.run_cli("knowledge", "add", "item", "private-leak", "--title", "禁止读取", "--summary", "内部材料", "--file", str(secret), cwd=route, ok=False)
        self.assertFalse((team / "public/knowledge/items/private-leak.json").exists())
        (route / "src/leak").symlink_to(secret)
        self.run_cli("version", "submit", "leak", "--summary", "不应复制", "--artifact", "src", cwd=route, ok=False)
        self.assertFalse((team / "public/versions/leak").exists())
        (route / "src/leak").unlink()
        self.submit(route)
        artifact = team / "public/versions/v1/artifacts/src/solve.py"
        artifact.write_text("changed", encoding="utf-8")
        self.run_cli("version", "verify", "v1", cwd=route, ok=False)
        self.run_cli("doctor", "--all", ok=False)
        self.run_cli("version", "submit", "private", "--summary", "内部材料", "--artifact", str(secret), cwd=team, ok=False)

    def test_memory_threshold_and_new_log_summary_reference(self):
        config_path = self.root / ".research/workspace.json"
        config = json.loads(config_path.read_text())
        config["memory_limits"] = {"summary_chars": 50, "active_logs": 1}
        config_path.write_text(json.dumps(config), encoding="utf-8")
        note = self.write("progress.md", "已得到结果。")
        summary = self.write("summary.md", "结果见 @memory:main/first。")
        self.run_cli("memory", "add", "--id", "first", "--title", "进展", "--summary", "记录结果", "--file", note, "--summary-file", summary)
        self.run_cli("memory", "add", "--id", "second", "--title", "补充", "--summary", "补充信息", "--file", note)
        self.assertTrue(self.run_cli("memory", "health")["compact_needed"])
        result = self.run_cli("memory", "compact", "--file", summary, "--archive", "first")
        self.assertFalse(result["memory"]["compact_needed"])
        self.assertTrue(self.run_cli("doctor")["ok"])

    def test_concurrent_shared_writes_do_not_overwrite(self):
        team = self.team()
        note = self.write("note.md", "共享资料。")
        command = [str(self.root / "research"), "knowledge", "add", "item", "same-id", "--title", "并发资料", "--summary", "唯一条目", "--file", note]
        def run():
            return subprocess.run(command, cwd=team, capture_output=True, text=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: run(), range(2)))
        self.assertEqual(sorted(r.returncode for r in results), [0, 2])
        self.assertEqual(self.run_cli("list", "--kind", "item", cwd=team)["total"], 1)

    def test_notice_broadcast_acknowledgements_and_new_routes(self):
        team = self.team()
        a = self.route(team)
        b = self.route(team, "route-b")
        body = self.write(team / "public/change.md", "从下一轮使用 v2 口径，新增峰值内存指标。旧分数保留 v1 标记。")
        command = ["notice", "publish", "--id", "score-v2", "--title", "评分标准更新", "--summary", "新增内存维度", "--file", body]
        self.run_cli(*command, cwd=a, ok=False)
        self.run_cli(*command, cwd=team)
        self.assertIn("score-v2", (team / "public/NOTICES.md").read_text())
        self.assertEqual(self.run_cli("whoami", cwd=a)["notifications"]["unread_count"], 1)
        notice = self.run_cli("show", "@notice:score-v2", "--json", cwd=a)
        self.assertIn("从下一轮", notice["body"])
        self.assertEqual(self.run_cli("notice", "list", "--unread", cwd=a)["unread_count"], 1)
        self.run_cli("notice", "ack", "score-v2", cwd=a)
        self.assertEqual(self.run_cli("whoami", cwd=a)["notifications"]["unread_count"], 0)
        self.assertEqual(self.run_cli("whoami", cwd=b)["notifications"]["unread_count"], 1)
        c = self.route(team, "route-c")
        self.assertEqual(self.run_cli("notice", "list", "--unread", cwd=c)["unread_count"], 1)
        status = self.run_cli("notice", "status", cwd=team)["routes"]
        self.assertEqual({row["route"]: row["unread_count"] for row in status}, {"route-a": 0, "route-b": 1, "route-c": 1})
        self.run_cli("notice", "ack", "missing", cwd=a, ok=False)
        self.run_cli(*command, cwd=team, ok=False)
        self.assertEqual(self.run_cli("list", "--all", "--kind", "notice")["total"], 1)
        self.assertTrue(self.run_cli("doctor", "--all")["ok"])

    def test_new_notice_reminds_previously_acknowledged_route(self):
        team = self.team()
        route = self.route(team)
        body = self.write(team / "public/change.md", "使用更新的评分维度。")
        self.run_cli("notice", "publish", "--id", "first", "--title", "首次口径", "--summary", "确定维度", "--file", body, cwd=team)
        self.run_cli("notice", "ack", "first", cwd=route)
        self.run_cli("notice", "publish", "--id", "second", "--title", "口径更正", "--summary", "修正单位", "--file", body, "--ref", "@notice:first", cwd=team)
        result = self.submit(route)
        self.assertEqual(result["notifications"]["unread_count"], 1)
        self.assertEqual(result["notifications"]["notices"][0]["id"], "second")
        scores = self.write(team / "scores.json", '{"time_ms": 12}')
        self.run_cli("version", "review", "v1", "--scores-file", scores, "--basis", "v2", "--file", body, "--ref", "@notice:second", cwd=team)
        version = self.run_cli("show", "@version:v1", "--json", cwd=route)
        self.assertIn("@notice:team/trees/second", version["refs"])
        self.assertTrue(self.run_cli("doctor", "--all")["ok"])

    @unittest.skipUnless(shutil.which("git"), "需要 Git 验证真实克隆")
    def test_real_git_clone_is_ready_to_use(self):
        def git(*args, cwd=None):
            return subprocess.run(["git", *args], cwd=cwd or self.root, capture_output=True, text=True, check=True)
        git("init", "-b", "main")
        git("add", ".")
        git("-c", "user.name=Template Test", "-c", "user.email=test@example.invalid", "commit", "-m", "Template")
        cloned = self.base / "fresh clone"
        git("clone", str(self.root), str(cloned))
        self.root = cloned
        self.assertEqual(self.run_cli("list", "--all")["total"], 0)
        route = self.route(self.team())
        self.assertTrue(os.access(route / "research", os.X_OK))
        result = subprocess.run(["./research", "whoami"], cwd=route, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout)["scope"], "team/trees")
        self.submit(route)
        self.assertTrue(self.run_cli("doctor", "--all")["ok"])


if __name__ == "__main__":
    unittest.main()
