#!/usr/bin/env python3
"""plugin_deploy.py — CLAUDE.md 배포 Step 4~6을 plan → backup → apply → readback으로 돈다.

  Step 4  마켓 클론 동기화  (git pull + git submodule update --init plugins/<plugin>)
  Step 5  캐시 교체        (구버전 캐시는 지우지 않고 백업 폴더로 옮긴 뒤,
                            `cp -R src/. staging/` 동등 복사 → .git 제거 → 캐시로 이동
                            → `diff -rq` 대조)
  Step 6  installed_plugins.json 갱신 (installPath·version·gitCommitSha·lastUpdated)
          + enabledPlugins 항목이 아예 없으면 true로 추가 (false는 사용자 선택이라 유지)

기본은 --plan: 무엇이 바뀔지 단계별 {step, action, src, dst, will_change}만 보여 주고
아무것도 바꾸지 않는다. --apply일 때만 실제로 실행한다.

apply 전에 installed_plugins.json·settings.json·기존 캐시 디렉토리를
~/.claude/plugins/.deploy-backups/<plugin>-<ts>/ 에 백업한다. 도중에 실패하면
복원 명령 한 줄을 출력한다:  python3 tools/plugin_deploy.py --restore <백업 폴더>

apply 뒤에는 gptaku_doctor.py <plugin> --json 으로 readback 하고, 실패 계열
(stale/missing/invalid)이 하나라도 있으면 종료 코드 1이다.

사용:
  python3 tools/plugin_deploy.py <plugin> <version>            # plan (기본)
  python3 tools/plugin_deploy.py <plugin> <version> --apply
  python3 tools/plugin_deploy.py --restore <백업 폴더>
옵션:
  --home DIR          HOME 대체 (기본 $HOME). 테스트는 임시 HOME 픽스처로만 돈다.
  --market-root DIR   마켓 클론 경로 (기본 $GPTAKU_MARKET_ROOT 또는
                      <home>/.claude/plugins/marketplaces/gptaku-plugins)
  --no-pull           Step 4의 git pull/submodule update를 건너뜀 (이미 동기화한 경우)
  --json              plan·결과를 JSON으로 출력
"""

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MARKET = "gptaku-plugins"
TOOLS_DIR = Path(__file__).resolve().parent
DOCTOR = TOOLS_DIR / "gptaku_doctor.py"
FAILING = ("stale", "missing", "invalid")


class DeployError(Exception):
    pass


class Paths:
    def __init__(self, home, market_root=None):
        self.home = Path(home)
        plugins = self.home / ".claude/plugins"
        self.installed = plugins / "installed_plugins.json"
        self.settings = self.home / ".claude/settings.json"
        self.cache_root = plugins / "cache" / MARKET
        self.backups = plugins / ".deploy-backups"
        self.market = Path(market_root or os.environ.get("GPTAKU_MARKET_ROOT")
                           or plugins / "marketplaces" / MARKET)


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        raise DeployError(f"{path} JSON 파싱 불가: {e}")


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, path)


def manifest_version(plugin_dir):
    try:
        data = json.loads((plugin_dir / ".claude-plugin/plugin.json").read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return data.get("version") if isinstance(data, dict) else None


def git(market, *args, timeout=120):
    return subprocess.run(["git", "-C", str(market), *args], capture_output=True,
                          text=True, timeout=timeout)


def submodule_sha(market, plugin):
    """마켓 HEAD가 가리키는 서브모듈 SHA. in-tree면 마켓 HEAD SHA. 실패 시 None."""
    r = git(market, "ls-tree", "HEAD", f"plugins/{plugin}", timeout=10)
    m = re.match(r"160000 commit ([0-9a-f]{40})\t", r.stdout or "")
    if m:
        return m.group(1)
    r = git(market, "rev-parse", "HEAD", timeout=10)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def installed_entry(installed, plugin):
    raw = (installed or {}).get("plugins", {}).get(f"{plugin}@{MARKET}")
    if isinstance(raw, list) and raw:
        return raw[0]
    return raw if isinstance(raw, dict) else None


# ───────────────────────────────────────────────────────────── plan

def build_plan(paths, plugin, version, pull=True, keep_old=False):
    """단계별 {step, action, src, dst, will_change}. 아무것도 바꾸지 않는다."""
    src = paths.market / "plugins" / plugin
    dst = paths.cache_root / plugin / version
    installed = load_json(paths.installed, {}) or {}
    settings = load_json(paths.settings, {}) or {}
    entry = installed_entry(installed, plugin)
    key = f"{plugin}@{MARKET}"
    existing = sorted(p.name for p in (paths.cache_root / plugin).iterdir()
                      if p.is_dir()) if (paths.cache_root / plugin).is_dir() else []
    mv = manifest_version(src) if src.is_dir() else None
    plan = []
    add = lambda step, action, s, d, change: plan.append(
        {"step": step, "action": action, "src": str(s) if s else None,
         "dst": str(d) if d else None, "will_change": bool(change)})

    if pull:
        add(4, "git pull", str(paths.market), None, True)
        add(4, f"git submodule update --init plugins/{plugin}", str(paths.market), str(src), True)
    add(4, f"마켓 plugin.json 버전 확인 (현재 {mv}, 기대 {version})", str(src), None, False)
    if existing and keep_old:
        add(5, f"기존 캐시 백업(복사)·유지: {', '.join(existing)} — 열린 세션 보호, 재시작 뒤 정리",
            str(paths.cache_root / plugin), "<backup>/cache/", False)
    elif existing:
        add(5, f"기존 캐시 백업·제거: {', '.join(existing)}",
            str(paths.cache_root / plugin), "<backup>/cache/", True)
    add(5, "cp -R src/. staging/ → .git 제거 → 캐시로 이동", str(src), str(dst), True)
    add(5, "diff -rq src dst --exclude=.git 대조", str(src), str(dst), False)
    new_fields = {"installPath": str(dst), "version": version}
    old_fields = {k: (entry or {}).get(k) for k in new_fields}
    add(6, f"installed_plugins.json {key}: {old_fields} → {new_fields} (+gitCommitSha·lastUpdated)",
        None, str(paths.installed), True)
    enabled = settings.get("enabledPlugins", {}).get(key)
    if enabled is None:
        add(6, f"settings.json enabledPlugins에 {key}: true 추가", None, str(paths.settings), True)
    else:
        add(6, f"settings.json enabledPlugins {key}={enabled} 유지", None, str(paths.settings), False)
    add(7, f"gptaku_doctor.py {plugin} readback", None, None, False)

    problems = []
    if not src.is_dir() and not pull:
        problems.append(f"마켓 클론에 플러그인 경로 없음: {src}")
    elif not pull and mv != version:
        problems.append(f"마켓 plugin.json 버전 {mv} ≠ 요청 {version}")
    return plan, problems


# ───────────────────────────────────────────────────────────── backup / restore

def make_backup(paths, plugin):
    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    bdir = paths.backups / f"{plugin}-{ts}"
    (bdir / "cache").mkdir(parents=True)
    meta = {"plugin": plugin, "home": str(paths.home), "created": ts, "files": {}}
    for name, p in (("installed_plugins.json", paths.installed),
                    ("settings.json", paths.settings)):
        if p.exists():
            shutil.copy2(p, bdir / name)
            meta["files"][name] = str(p)
        else:
            meta["files"][name] = None  # 원래 없었음 → 복원 시 삭제
    meta["files"]["_absent"] = [n for n, v in meta["files"].items() if v is None]
    meta["installed_path"] = str(paths.installed)
    meta["settings_path"] = str(paths.settings)
    meta["cache_dir"] = str(paths.cache_root / plugin)
    write_json(bdir / "backup.json", meta)
    return bdir


def restore(bdir):
    bdir = Path(bdir)
    meta = load_json(bdir / "backup.json")
    if not meta:
        raise DeployError(f"백업 메타데이터 없음: {bdir}/backup.json")
    for name, target_key in (("installed_plugins.json", "installed_path"),
                             ("settings.json", "settings_path")):
        target = Path(meta[target_key])
        if (bdir / name).exists():
            shutil.copy2(bdir / name, target)
        elif name in meta["files"].get("_absent", []) and target.exists():
            target.unlink()
    cache_dir = Path(meta["cache_dir"])
    if cache_dir.exists():
        shutil.rmtree(cache_dir)
    saved = bdir / "cache"
    if any(saved.iterdir()):
        cache_dir.mkdir(parents=True, exist_ok=True)
        for v in saved.iterdir():
            shutil.copytree(v, cache_dir / v.name, symlinks=True)
    return meta


def restore_cmd(bdir):
    return f'python3 "{Path(__file__).resolve()}" --restore "{bdir}"'


# ───────────────────────────────────────────────────────────── apply

def copy_tree(src, dst):
    """`cp -R src/. dst/` 동등 — 닷 엔트리 포함 전체 복사."""
    r = subprocess.run(["cp", "-R", f"{src}/.", f"{dst}/"], capture_output=True, text=True)
    if r.returncode != 0:
        raise DeployError(f"cp -R 실패: {r.stderr.strip()}")


def diff_check(src, dst):
    r = subprocess.run(["diff", "-rq", str(src), str(dst), "--exclude=.git"],
                       capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"})
    if r.returncode != 0:
        raise DeployError(f"diff -rq 불일치(rc={r.returncode}):\n{r.stdout}{r.stderr}".rstrip())


def apply(paths, plugin, version, pull=True, log=print, keep_old=False):
    src = paths.market / "plugins" / plugin
    dst = paths.cache_root / plugin / version
    key = f"{plugin}@{MARKET}"

    # Step 4 — 마켓 동기화 (아직 아무것도 바꾸지 않은 단계)
    if pull:
        for args in (("pull", "--ff-only"),
                     ("submodule", "update", "--init", f"plugins/{plugin}")):
            r = git(paths.market, *args)
            if r.returncode != 0:
                raise DeployError(f"git {' '.join(args)} 실패: {r.stderr.strip()}")
            log(f"[4] git {' '.join(args)} 완료")
    if not src.is_dir() or not any(src.iterdir()):
        raise DeployError(f"마켓 클론에 플러그인 경로 없음(또는 빈 서브모듈): {src}")
    mv = manifest_version(src)
    if mv != version:
        raise DeployError(f"마켓 plugin.json 버전 {mv} ≠ 요청 {version} — Step 1~3(bump·push·부모 포인터) 확인")
    installed = load_json(paths.installed, {"version": 2, "plugins": {}}) or {}
    settings = load_json(paths.settings, {}) or {}

    # Step 5 — 백업 후 캐시 교체
    bdir = make_backup(paths, plugin)
    log(f"[백업] {bdir}")
    try:
        cache_dir = paths.cache_root / plugin
        if cache_dir.is_dir():
            for old in sorted(p for p in cache_dir.iterdir() if p.is_dir()):
                if old.name == dst.name:
                    shutil.move(str(old), str(bdir / "cache" / old.name))
                    log(f"[5] 같은 버전 캐시 {old.name} → 백업으로 이동(새로 만든다)")
                elif keep_old:
                    shutil.copytree(str(old), str(bdir / "cache" / old.name), symlinks=True)
                    log(f"[5] 기존 캐시 {old.name} → 백업에 복사, 제자리 유지(재시작 뒤 정리)")
                else:
                    shutil.move(str(old), str(bdir / "cache" / old.name))
                    log(f"[5] 기존 캐시 {old.name} → 백업으로 이동")
        cache_dir.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=f"{plugin}-staging-", dir=cache_dir.parent))
        try:
            copy_tree(src, staging)
            if (staging / ".git").exists() or (staging / ".git").is_symlink():
                p = staging / ".git"
                shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
            staging.rename(dst)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
        diff_check(src, dst)
        log(f"[5] 캐시 {dst} 생성, diff -rq 일치")

        # Step 6 — installed_plugins.json (+ enabledPlugins 누락 시 추가)
        now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        sha = submodule_sha(paths.market, plugin) or ""
        plugins = installed.setdefault("plugins", {})
        entry = installed_entry(installed, plugin)
        if entry is None:
            entry = {"scope": "user", "installedAt": now}
            plugins[key] = [entry]
        entry.update({"installPath": str(dst), "version": version,
                      "gitCommitSha": sha, "lastUpdated": now})
        write_json(paths.installed, installed)
        log(f"[6] installed_plugins.json 갱신 (version {version}, sha {sha[:8]})")
        enabled = settings.setdefault("enabledPlugins", {})
        if key not in enabled:
            enabled[key] = True
            write_json(paths.settings, settings)
            log(f"[6] enabledPlugins에 {key}: true 추가")
    except Exception as e:
        raise DeployError(f"{e}\n복원: {restore_cmd(bdir)}") from e
    return bdir


def readback(paths, plugin):
    env = {**os.environ, "HOME": str(paths.home), "GPTAKU_MARKET_ROOT": str(paths.market)}
    r = subprocess.run([sys.executable, str(DOCTOR), plugin, "--json"],
                       capture_output=True, text=True, env=env, timeout=300)
    try:
        rows = json.loads(r.stdout[r.stdout.find("{"):]).get(plugin, [])
    except (json.JSONDecodeError, ValueError):
        return [{"axis": "doctor", "status": "invalid",
                 "message": f"doctor 출력 파싱 불가 rc={r.returncode}: {r.stderr.strip()[:300]}",
                 "fix": None}]
    return rows


# ───────────────────────────────────────────────────────────── CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plugin", nargs="?")
    ap.add_argument("version", nargs="?")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="변경 미리보기 (기본)")
    mode.add_argument("--apply", action="store_true", help="실제 실행")
    mode.add_argument("--restore", metavar="BACKUP_DIR", help="백업 폴더로 되돌림")
    ap.add_argument("--home", default=os.environ.get("HOME"))
    ap.add_argument("--market-root")
    ap.add_argument("--no-pull", action="store_true")
    ap.add_argument("--keep-old-cache", action="store_true",
                    help="이전 버전 캐시를 지우지 않고 남김(열린 세션이 그 경로를 쓰므로 재시작 뒤 정리)")
    ap.add_argument("--json", action="store_true", dest="as_json")
    a = ap.parse_args(argv)

    if a.restore:
        try:
            meta = restore(a.restore)
        except DeployError as e:
            print(f"복원 실패: {e}", file=sys.stderr)
            return 1
        print(f"복원 완료: {meta['plugin']} ← {a.restore}")
        return 0
    if not (a.plugin and a.version):
        ap.error("<plugin> <version>이 필요하다")
    paths = Paths(a.home, a.market_root)
    pull = not a.no_pull

    try:
        plan, problems = build_plan(paths, a.plugin, a.version, pull=pull, keep_old=a.keep_old_cache)
    except DeployError as e:
        print(f"계획 실패: {e}", file=sys.stderr)
        return 1
    if not a.apply:
        if a.as_json:
            print(json.dumps({"plan": plan, "problems": problems}, ensure_ascii=False, indent=2))
        else:
            print(f"[plan] {a.plugin} {a.version} — 아무것도 바꾸지 않음 (--apply로 실행)")
            for s in plan:
                mark = "변경" if s["will_change"] else "확인"
                arrow = f"  {s['src'] or ''} → {s['dst'] or ''}" if (s["src"] or s["dst"]) else ""
                print(f"  Step {s['step']} [{mark}] {s['action']}{arrow}")
            for p in problems:
                print(f"  ✗ {p}")
        return 1 if problems else 0

    log = (lambda m: print(m, file=sys.stderr)) if a.as_json else print
    try:
        bdir = apply(paths, a.plugin, a.version, pull=pull, log=log, keep_old=a.keep_old_cache)
    except DeployError as e:
        print(f"배포 실패: {e}", file=sys.stderr)
        return 1
    rows = readback(paths, a.plugin)
    bad = [r for r in rows if r["status"] in FAILING]
    if a.as_json:
        print(json.dumps({"backup": str(bdir), "readback": rows}, ensure_ascii=False, indent=2))
    else:
        print(f"[readback] gptaku_doctor.py {a.plugin}")
        for r in rows:
            print(f"  {r['status']:10} {r['axis']}: {r['message']}")
            if r["status"] in FAILING and r.get("fix"):
                print(f"             └ 처방: {r['fix']}")
    if bad:
        print(f"readback 실패 {len(bad)}건 — 복원: {restore_cmd(bdir)}", file=sys.stderr)
        return 1
    print(f"배포 완료. 백업: {bdir}", file=sys.stderr if a.as_json else sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
