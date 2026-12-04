#!/usr/bin/env python3
"""test_plugin_deploy.py — plugin_deploy.py 회귀 테스트.

임시 HOME에 마켓 클론(git 리포 + 서브모듈 gitlink)·캐시·installed_plugins.json
픽스처를 세운다. 실제 ~/.claude는 건드리지 않는다. 네트워크 단계(git pull·
submodule update)는 모의 함수로 바꿔 호출만 확인한다.

시나리오: plan은 아무것도 안 바꿈 / 정상 apply(백업·.git 제거·닷파일·readback) /
실패 주입(캐시 원본 경로 누락, 버전 불일치, 복사 중 diff 불일치, readback 실패)
에서 종료 코드 1·복원 명령 출력·복원 후 원상태.

사용: python3 tools/test_plugin_deploy.py
"""

import contextlib
import hashlib
import importlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
deploy = importlib.import_module("plugin_deploy")

MARKET = "gptaku-plugins"
SHA_OLD = "a" * 40
SHA_NEW = "b" * 40


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2))


def make_plugin(root, name, version, hook_script=True):
    write_json(root / ".claude-plugin/plugin.json",
               {"name": name, "version": version, "description": "fixture"})
    (root / "README.md").write_text(f"# {name} {version}\n")
    (root / ".hidden-config").write_text("dot entry must be copied\n")
    write_json(root / "hooks/hooks.json", {"hooks": {"Stop": [{"hooks": [
        {"type": "command", "command": 'bash "${CLAUDE_PLUGIN_ROOT}/hooks/go.sh"'}]}]}})
    if hook_script:
        (root / "hooks/go.sh").write_text("#!/bin/bash\necho hi\n")
    (root / ".git").write_text("gitdir: ../../.git/modules/x\n")  # 서브모듈 gitlink 파일


def snapshot(home):
    """HOME 아래 .claude 전체의 (경로 → 해시) — 변경 여부 판정용 (.deploy-backups 제외)."""
    out = {}
    base = home / ".claude"
    for p in sorted(base.rglob("*")):
        rel = p.relative_to(base)
        if rel.parts[:2] == ("plugins", ".deploy-backups") or rel.parts[:2] == ("plugins", "marketplaces"):
            continue
        out[str(rel)] = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir"
    return out


class DeployTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="deploy-test-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home"
        self.market = self.home / ".claude/plugins/marketplaces" / MARKET
        self.cache = self.home / ".claude/plugins/cache" / MARKET
        self.installed = self.home / ".claude/plugins/installed_plugins.json"
        self.settings = self.home / ".claude/settings.json"
        # 마켓: demo 1.1.0 (새 버전)
        make_plugin(self.market / "plugins/demo", "demo", "1.1.0")
        (self.market / ".gitmodules").write_text(
            '[submodule "plugins/demo"]\n\tpath = plugins/demo\n'
            "\turl = https://github.com/test/demo.git\n")
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        g = lambda *a: subprocess.run(["git", "-C", str(self.market), *a], env=env,
                                      check=True, capture_output=True)
        g("init", "-q")
        g("update-index", "--add", "--cacheinfo", f"160000,{SHA_NEW},plugins/demo")
        g("commit", "-q", "-m", "fixture")
        # 설치본: demo 1.0.0
        old = self.cache / "demo/1.0.0"
        make_plugin(old, "demo", "1.0.0")
        (old / ".git").unlink()
        write_json(self.installed, {"version": 2, "plugins": {f"demo@{MARKET}": [{
            "scope": "user", "installPath": str(old), "version": "1.0.0",
            "installedAt": "2026-01-01T00:00:00.000Z",
            "lastUpdated": "2026-01-01T00:00:00.000Z", "gitCommitSha": SHA_OLD}]}})
        write_json(self.settings, {"enabledPlugins": {f"demo@{MARKET}": True}})
        # 개발 리포 축이 실제 레포를 읽지 않도록 격리
        p = patch.dict(os.environ, {"GPTAKU_DEV_ROOT": str(self.home / "dev")})
        p.start()
        self.addCleanup(p.stop)

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = deploy.main(["--home", str(self.home), *args])
        return rc, out.getvalue(), err.getvalue()

    # ── plan ──
    def test_plan_is_default_and_changes_nothing(self):
        before = snapshot(self.home)
        calls = []
        with patch.object(deploy, "git", side_effect=lambda *a, **k: calls.append(a)):
            rc, out, _ = self.run_main("demo", "1.1.0", "--json")
        self.assertEqual(rc, 0)
        self.assertEqual(calls, [], "plan이 git을 호출함")
        self.assertEqual(snapshot(self.home), before)
        self.assertFalse((self.home / ".claude/plugins/.deploy-backups").exists())
        plan = json.loads(out)["plan"]
        for s in plan:
            self.assertEqual(set(s), {"step", "action", "src", "dst", "will_change"})
        self.assertEqual({s["step"] for s in plan}, {4, 5, 6, 7})

    def test_plan_reports_version_mismatch(self):
        rc, out, _ = self.run_main("demo", "9.9.9", "--no-pull")
        self.assertEqual(rc, 1)
        self.assertIn("1.1.0", out)

    # ── 정상 apply ──
    def test_apply_success(self):
        calls = []

        def fake_git(market, *args, **kw):  # 네트워크 단계만 모의, 나머지는 실제 git
            if args[0] in ("pull", "submodule"):
                calls.append(args)
                return subprocess.CompletedProcess(args, 0, "", "")
            return subprocess.run(["git", "-C", str(market), *args],
                                  capture_output=True, text=True)

        with patch.object(deploy, "git", side_effect=fake_git):
            rc, out, err = self.run_main("demo", "1.1.0", "--apply")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([c[0] for c in calls], ["pull", "submodule"])
        new = self.cache / "demo/1.1.0"
        self.assertEqual(sorted(p.name for p in (self.cache / "demo").iterdir()), ["1.1.0"])
        self.assertTrue((new / ".claude-plugin/plugin.json").exists(), "닷 디렉토리 누락")
        self.assertTrue((new / ".hidden-config").exists(), "닷 파일 누락")
        self.assertFalse((new / ".git").exists(), ".git 제거 안 됨")
        entry = json.loads(self.installed.read_text())["plugins"][f"demo@{MARKET}"][0]
        self.assertEqual(entry["version"], "1.1.0")
        self.assertEqual(entry["installPath"], str(new))
        self.assertEqual(entry["gitCommitSha"], SHA_NEW)
        self.assertNotEqual(entry["lastUpdated"], "2026-01-01T00:00:00.000Z")
        backups = list((self.home / ".claude/plugins/.deploy-backups").iterdir())
        self.assertEqual(len(backups), 1)
        self.assertTrue(backups[0].name.startswith("demo-"))
        self.assertTrue((backups[0] / "installed_plugins.json").exists())
        self.assertTrue((backups[0] / "cache/1.0.0/README.md").exists())
        self.assertIn("[readback]", out)
        self.assertNotRegex(out, r"\b(stale|missing|invalid)\b")

    def test_apply_keep_old_cache_leaves_previous_version(self):
        def fake_git(market, *args, **kw):
            if args[0] in ("pull", "submodule"):
                return subprocess.CompletedProcess(args, 0, "", "")
            return subprocess.run(["git", "-C", str(market), *args], capture_output=True, text=True)

        with patch.object(deploy, "git", side_effect=fake_git):
            rc, out, err = self.run_main("demo", "1.1.0", "--apply", "--keep-old-cache")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(sorted(p.name for p in (self.cache / "demo").iterdir()), ["1.0.0", "1.1.0"])
        backups = list((self.home / ".claude/plugins/.deploy-backups").iterdir())
        self.assertTrue((backups[0] / "cache/1.0.0/README.md").exists())
        entry = json.loads(self.installed.read_text())["plugins"][f"demo@{MARKET}"][0]
        self.assertEqual(entry["installPath"], str(self.cache / "demo/1.1.0"))
        self.assertNotRegex(out, r"\b(stale|missing|invalid)\b")

    def test_apply_adds_missing_enable_but_keeps_false(self):
        write_json(self.settings, {"enabledPlugins": {}})
        rc, *_ = self.run_main("demo", "1.1.0", "--apply", "--no-pull")
        self.assertEqual(rc, 0)
        self.assertIs(json.loads(self.settings.read_text())["enabledPlugins"][f"demo@{MARKET}"], True)
        write_json(self.settings, {"enabledPlugins": {f"demo@{MARKET}": False}})
        rc, *_ = self.run_main("demo", "1.1.0", "--apply", "--no-pull")
        self.assertEqual(rc, 0)
        self.assertIs(json.loads(self.settings.read_text())["enabledPlugins"][f"demo@{MARKET}"], False)

    # ── 실패 주입 ──
    def test_missing_source_path_fails_without_changes(self):
        before = snapshot(self.home)
        rc, out, err = self.run_main("ghost", "1.0.0", "--apply", "--no-pull")
        self.assertEqual(rc, 1)
        self.assertIn("플러그인 경로 없음", err)
        self.assertEqual(snapshot(self.home), before)

    def test_version_mismatch_fails_without_changes(self):
        before = snapshot(self.home)
        rc, out, err = self.run_main("demo", "2.0.0", "--apply", "--no-pull")
        self.assertEqual(rc, 1)
        self.assertIn("≠ 요청 2.0.0", err)
        self.assertEqual(snapshot(self.home), before)

    def test_pull_failure_fails_without_changes(self):
        before = snapshot(self.home)
        with patch.object(deploy, "git", return_value=subprocess.CompletedProcess(
                [], 1, "", "network down")):
            rc, _, err = self.run_main("demo", "1.1.0", "--apply")
        self.assertEqual(rc, 1)
        self.assertIn("network down", err)
        self.assertEqual(snapshot(self.home), before)

    def test_diff_mismatch_prints_restore_and_restore_works(self):
        before = snapshot(self.home)
        real_copy = deploy.copy_tree

        def lossy_copy(src, dst):  # 복사 중 파일 하나가 빠지는 고장
            real_copy(src, dst)
            (Path(dst) / "README.md").unlink()

        with patch.object(deploy, "copy_tree", side_effect=lossy_copy):
            rc, _, err = self.run_main("demo", "1.1.0", "--apply", "--no-pull")
        self.assertEqual(rc, 1)
        self.assertIn("diff -rq 불일치", err)
        restore_line = next(l for l in err.splitlines() if "--restore" in l)
        bdir = restore_line.split('--restore "')[1].rstrip('"')
        rc, *_ = self.run_main("--restore", bdir)
        self.assertEqual(rc, 0)
        self.assertEqual(snapshot(self.home), before)

    def test_readback_failure_exits_1_and_restore_works(self):
        # 마켓 원본에 훅 스크립트가 없음 → 배포는 되지만 doctor 훅 축이 missing
        (self.market / "plugins/demo/hooks/go.sh").unlink()
        before = snapshot(self.home)
        rc, out, err = self.run_main("demo", "1.1.0", "--apply", "--no-pull")
        self.assertEqual(rc, 1)
        self.assertRegex(out, r"missing\s+훅")
        self.assertIn("readback 실패", err)
        bdir = err.split('--restore "')[1].split('"')[0]
        rc, *_ = self.run_main("--restore", bdir)
        self.assertEqual(rc, 0)
        self.assertEqual(snapshot(self.home), before)

    def test_readback_catches_cache_path_missing(self):
        # 배포 직후 캐시 경로가 사라진 상태를 doctor readback이 실패로 잡는다
        rc, *_ = self.run_main("demo", "1.1.0", "--apply", "--no-pull")
        self.assertEqual(rc, 0)
        import shutil
        shutil.rmtree(self.cache / "demo/1.1.0")
        rows = deploy.readback(deploy.Paths(self.home), "demo")
        self.assertTrue(any(r["status"] in deploy.FAILING for r in rows), rows)


if __name__ == "__main__":
    unittest.main(verbosity=2)
