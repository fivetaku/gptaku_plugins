#!/usr/bin/env python3
"""gptaku_doctor.py — 마켓플레이스 배포 파이프라인 공용 진단기.

CLAUDE.md의 8단계 배포 체크리스트가 어긋났을 때 생기는 만성 증상
(캐시 버전 불일치, enabledPlugins 미등록, 닷파일 누락, installed_plugins.json
3중 불일치)을 플러그인 17종 전체에 대해 한 번에 대조한다.

상태값 5종 (stale·missing·invalid가 실패 계열 — 하나라도 있으면 종료코드 1):
  aligned    — 축이 일치함. 동작에 지장 없는 잔여물(구버전 캐시 디렉토리,
               내용은 같은데 낡은 gitCommitSha, 미배포 개발 리포 변경)은
               aligned로 두되 정리 처방(fix)을 붙인다.
  stale      — 있긴 한데 낡음 (버전·SHA·내용 불일치)
  missing    — 있어야 할 항목·파일이 없음
  invalid    — 파싱 불가·형식 오류 (깨진 JSON, 0바이트 훅 스크립트)
  unverified — 검증을 수행하지 않음 (네트워크 미사용, 프라이빗 플러그인,
               비활성 플러그인의 훅 등). '없음'이 아니라 '확인 안 함'이다.
               실패로 반올림하지 않는다.
실패 계열 축마다 복붙 가능한 처방 한 줄(fix)이 붙는다.

사용: python3 tools/gptaku_doctor.py [--all] [--json] [--network] [<plugin>...]
  --all      ok 축까지 전부 출력 (기본은 문제 축만)
  --json     기계 판독용 JSON 출력
  --network  gh CLI로 GitHub 릴리즈 태그까지 대조 (기본은 unverified)
"""

import argparse
import configparser
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
MARKET = "gptaku-plugins"
CACHE_ROOT = HOME / ".claude/plugins/cache" / MARKET
# 마켓 클론 위치. 기본은 기존과 같고, 배포 도구·테스트가 env로 바꿔 끼울 수 있다
MARKET_ROOT = Path(os.environ.get("GPTAKU_MARKET_ROOT")
                   or HOME / ".claude/plugins/marketplaces" / MARKET)
INSTALLED_JSON = HOME / ".claude/plugins/installed_plugins.json"
SETTINGS_JSON = HOME / ".claude/settings.json"
TOOLS_DIR = Path(__file__).resolve().parent
DEPLOY = TOOLS_DIR / "plugin_deploy.py"


def main_checkout_plugins():
    """git worktree에서 실행될 때 주 체크아웃의 plugins/ (git common dir의 부모).
    주 체크아웃에서 실행 중이거나 git 실패 시 None."""
    try:
        out = subprocess.run(
            ["git", "-C", str(TOOLS_DIR), "rev-parse", "--path-format=absolute",
             "--git-common-dir"],
            capture_output=True, text=True, timeout=10, check=True).stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return None
    main_plugins = Path(out).parent / "plugins"
    if main_plugins.resolve() == (TOOLS_DIR.parent / "plugins").resolve():
        return None
    return main_plugins if main_plugins.is_dir() else None


# 개발 리포 위치. 테스트가 실제 plugins/를 읽지 않도록 env로 격리 가능
DEV_ROOT = Path(os.environ.get("GPTAKU_DEV_ROOT")
                or TOOLS_DIR.parent / "plugins")
# 서브모듈을 초기화하지 않은 git worktree에서 돌려도 같은 개발 리포를 보도록,
# 플러그인 디렉토리가 비어 있을 때만 주 체크아웃 plugins/로 대신 읽는다.
# env로 DEV_ROOT를 지정했거나 주 체크아웃에서 실행하면 쓰지 않는다(기존 동작).
DEV_FALLBACK = None if os.environ.get("GPTAKU_DEV_ROOT") else main_checkout_plugins()

FAILING = ("stale", "missing", "invalid")
C = {"aligned": "\033[32m", "stale": "\033[33m", "missing": "\033[31m",
     "invalid": "\033[35m", "unverified": "\033[36m", "reset": "\033[0m",
     "bold": "\033[1m"}
SEVERITY = {"invalid": 0, "missing": 1, "stale": 2, "unverified": 3, "aligned": 4}
RUNTIME_CACHE_PATHS = {
    "insane-search": ("skills/insane-search/observations",),
    "pumasi": ("skills/pumasi/.jobs", "skills/pumasi/node_modules"),
}


def load_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def plugin_json_version(plugin_dir):
    data = load_json(plugin_dir / ".claude-plugin/plugin.json")
    return data.get("version") if isinstance(data, dict) else None


def git_submodule_shas():
    """마켓 클론 HEAD가 가리키는 서브모듈 SHA 맵. git 실패 시 None."""
    try:
        out = subprocess.run(
            ["git", "-C", str(MARKET_ROOT), "ls-tree", "HEAD", "plugins/"],
            capture_output=True, text=True, timeout=10, check=True).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    shas = {}
    for line in out.splitlines():
        m = re.match(r"160000 commit ([0-9a-f]{40})\tplugins/(\S+)", line)
        if m:
            shas[m.group(2)] = m.group(1)
    return shas


def gitmodule_repos():
    """플러그인명 → 'owner/repo' 맵 (.gitmodules 기준)."""
    cp = configparser.ConfigParser()
    try:
        cp.read(MARKET_ROOT / ".gitmodules")
    except (OSError, configparser.Error):
        return {}
    repos = {}
    for section in cp.sections():
        path = cp[section].get("path", "")
        url = cp[section].get("url", "")
        m = re.search(r"github\.com[:/]([^/]+/[^/.]+)", url)
        if path.startswith("plugins/") and m:
            repos[path.split("/", 1)[1]] = m.group(1)
    return repos


def hook_script_paths(install_path):
    """hooks.json이 참조하는 ${CLAUDE_PLUGIN_ROOT} 상대 스크립트 경로들."""
    hooks_file = install_path / "hooks/hooks.json"
    if not hooks_file.exists():
        return None, []
    data = load_json(hooks_file)
    if data is None:
        return "unparsable", []
    # ${CLAUDE_PLUGIN_ROOT}/x 와 $CLAUDE_PLUGIN_ROOT/x 둘 다 포착
    paths = re.findall(r"\$\{?CLAUDE_PLUGIN_ROOT\}?([^\s\"'\\]+)", json.dumps(data))
    return "present", sorted(set(paths))


def deploy_fix(name, version):
    """캐시·설치 정보 재배포 처방 (plan→backup→apply→readback)."""
    return f'python3 "{DEPLOY}" {name} {version or "<version>"} --apply'


def check_plugin(name, entry, enabled_map, sub_shas, repos, network):
    """플러그인 1개의 축별 진단. [(axis, status, message, prescription)] 반환.
    status는 aligned/stale/missing/invalid/unverified 중 하나."""
    checks = []
    key = f"{name}@{MARKET}"
    cache_dir = CACHE_ROOT / name

    # ── 축 1: 등록 (installed_plugins.json + enabledPlugins) ──
    if entry is None:
        checks.append(("등록", "missing", "installed_plugins.json에 항목 없음",
                       f"/plugin install {name}@{MARKET}"))
        return checks
    enabled = enabled_map.get(key)
    if enabled is True:
        checks.append(("enable", "aligned", "enabledPlugins 등록됨", None))
    elif enabled is False:
        # 사용자 선택일 수 있어 실패로 보지 않는다. 의도인지는 doctor가 모른다.
        checks.append(("enable", "unverified",
                       "enabledPlugins=false (의도적 비활성이면 정상)", None))
    else:
        checks.append(("enable", "missing",
                       "enabledPlugins에 항목 자체가 없음 — 훅·스킬이 로드되지 않음"
                       " (2026-08-24 ddiring 실사례)",
                       "python3 -c \"import json,pathlib; "
                       "p=pathlib.Path.home()/'.claude/settings.json'; "
                       "d=json.loads(p.read_text()); "
                       f"d.setdefault('enabledPlugins',{{}})['{key}']=True; "
                       "p.write_text(json.dumps(d,indent=2,ensure_ascii=False))\""))

    ver = entry.get("version")
    install_path = Path(entry.get("installPath", ""))

    # ── 축 2: 캐시 단일 버전 ──
    if not cache_dir.is_dir():
        checks.append(("캐시", "missing", "캐시 디렉토리 없음",
                       deploy_fix(name, ver)))
        return checks
    versions = sorted(p.name for p in cache_dir.iterdir() if p.is_dir())
    if versions == [ver]:
        checks.append(("캐시", "aligned", f"단일 버전 {ver}", None))
    elif ver in versions:
        stale = [v for v in versions if v != ver]
        # 현행 버전은 맞게 로드된다 — 잔여물 정리 처방만 붙이고 실패로 보지 않는다
        checks.append(("캐시", "aligned",
                       f"현행 {ver} 로드 정상, 구버전 캐시 잔존: {', '.join(stale)}",
                       " && ".join(f"trash {cache_dir}/{v}" for v in stale)))
    else:
        checks.append(("캐시", "missing",
                       f"installed 버전 {ver}이 캐시에 없음 (캐시: {versions})",
                       deploy_fix(name, ver)))

    # ── 축 3: installPath 실체 + 닷파일 함정 + plugin.json 버전 ──
    if not install_path.is_dir():
        checks.append(("경로", "missing", f"installPath 부재: {install_path}",
                       deploy_fix(name, ver)))
    elif not (install_path / ".claude-plugin/plugin.json").exists():
        checks.append(("닷파일", "missing",
                       ".claude-plugin/plugin.json 누락 — cp -R staging/* 닷파일 함정",
                       f'cp -R "{MARKET_ROOT}/plugins/{name}/." "{install_path}/" '
                       f'&& trash "{install_path}/.git"'))
    else:
        pv = plugin_json_version(install_path)
        if pv == ver:
            checks.append(("버전", "aligned", f"plugin.json == installed == {ver}", None))
        elif pv is None:
            checks.append(("버전", "invalid",
                           f"{install_path}/.claude-plugin/plugin.json 파싱 불가 또는 version 없음",
                           deploy_fix(name, ver)))
        else:
            checks.append(("버전", "stale",
                           f"plugin.json {pv} ≠ installed_plugins.json {ver}",
                           deploy_fix(name, plugin_json_version(
                               MARKET_ROOT / "plugins" / name) or ver)))

    # ── 축 4: 마켓 클론 동기화 ──
    market_dir = MARKET_ROOT / "plugins" / name
    if not market_dir.is_dir() or not any(market_dir.iterdir()):
        checks.append(("마켓", "unverified",
                       "마켓 클론에 없음 (프라이빗/로컬 플러그인이면 정상)", None))
    else:
        mv = plugin_json_version(market_dir)
        if mv != ver:
            checks.append(("마켓", "stale",
                           f"마켓 클론 {mv} ≠ 설치본 {ver} — Step 4(git pull/"
                           f"submodule update) 또는 Step 5(캐시 교체) 누락",
                           deploy_fix(name, mv)))
        else:
            checks.append(("마켓", "aligned", f"마켓 클론 버전 일치 {mv}", None))
        # 기록된 SHA는 캐시 내용의 증거가 아니다. 메타데이터와 독립적으로 대조한다.
        content_differs = None
        try:
            r = subprocess.run(
                ["diff", "-rq", str(market_dir), str(install_path),
                 "--exclude=.git", "--exclude=.in_use",
                 "--exclude=__pycache__", "--exclude=*.pyc",
                 "--exclude=.DS_Store"],
                capture_output=True, text=True, timeout=30,
                env={**os.environ, "LC_ALL": "C"})
            if r.returncode in (0, 1):
                content_differs = r.returncode == 1
                if content_differs:
                    # Ignore only added, documented runtime directories at exact paths.
                    # Shipped files and same-named directories elsewhere remain checked.
                    runtime_additions = set()
                    for relative in RUNTIME_CACHE_PATHS.get(name, ()):
                        runtime = install_path / relative
                        if (runtime.is_dir() and not runtime.is_symlink()
                                and not (market_dir / relative).exists()):
                            runtime_additions.add(f"Only in {runtime.parent}: {runtime.name}")
                    differences = r.stdout.splitlines()
                    content_differs = not differences or any(
                        line not in runtime_additions for line in differences)
            comparison_error = f"diff 종료코드 {r.returncode}: {r.stderr.strip()}"
        except (subprocess.SubprocessError, OSError) as e:
            comparison_error = str(e)
        if content_differs is None:
            checks.append(("내용", "unverified", f"내용 대조 실패: {comparison_error}", None))
        elif content_differs:
            checks.append(("내용", "stale", "캐시 내용이 마켓과 다름",
                           deploy_fix(name, ver)))
        else:
            checks.append(("내용", "aligned", "캐시 내용이 마켓과 일치", None))
        sha = entry.get("gitCommitSha", "")
        if sub_shas is None:
            checks.append(("SHA", "unverified", "git ls-tree 실패 — 대조 안 함", None))
        elif name not in sub_shas:
            checks.append(("SHA", "unverified", "서브모듈 아님 (in-tree)", None))
        elif sha == sub_shas[name]:
            checks.append(("SHA", "aligned", f"gitCommitSha 일치 {sha[:8]}", None))
        else:
            if content_differs:
                checks.append(("SHA", "stale",
                               f"캐시 내용이 마켓과 다름 (동일 버전 {ver}, "
                               f"bump 없이 배포된 fix 미반영 — SHA "
                               f"{sha[:8]}≠{sub_shas[name][:8]})",
                               deploy_fix(name, ver)))
            else:
                # 기록된 SHA만 낡음 — 내용이 같으면 로드에는 지장 없다(실패 아님).
                # 내용 대조 자체가 실패했으면 판단 불가이므로 unverified.
                checks.append(("SHA",
                               "aligned" if content_differs is False else "unverified",
                               f"gitCommitSha {sha[:8]} ≠ 마켓 서브모듈 "
                               f"{sub_shas[name][:8]} ("
                               + ("내용은 일치, 메타데이터만 낡음" if content_differs is False
                                  else "내용 대조 실패") + ")",
                               deploy_fix(name, ver)))

    # ── 축 5: 개발 리포 드리프트 ──
    dev_dir = DEV_ROOT / name
    if DEV_FALLBACK and not (dev_dir.is_dir() and any(dev_dir.iterdir())):
        dev_dir = DEV_FALLBACK / name
    if dev_dir.is_dir() and any(dev_dir.iterdir()):
        dv = plugin_json_version(dev_dir)
        if dv and dv != ver:
            # 설치본은 일관됨 — 미배포 변경은 정보이지 설치 불일치가 아니다
            checks.append(("개발리포", "aligned",
                           f"설치본 일관, 개발 리포 {dv} ≠ 배포본 {ver} — 미배포 변경 있음",
                           f"배포하려면 CLAUDE.md Step 1~3 후 "
                           f'python3 "{DEPLOY}" {name} {dv} --apply, 아니면 무시'))
        elif dv:
            checks.append(("개발리포", "aligned", f"개발 리포 버전 일치 {dv}", None))

    # ── 축 6: 훅 probe (missing / broken / disabled 3분류) ──
    if install_path.is_dir():
        state, paths = hook_script_paths(install_path)
        if state == "unparsable":
            checks.append(("훅", "invalid", "hooks/hooks.json 파싱 불가",
                           f'python3 -m json.tool "{install_path}/hooks/hooks.json"'))
        elif state == "present":
            missing = [p for p in paths if not (install_path / p.lstrip("/")).exists()]
            empty = [p for p in paths if (install_path / p.lstrip("/")).exists()
                     and (install_path / p.lstrip("/")).stat().st_size == 0]
            if missing:
                checks.append(("훅", "missing",
                               f"훅 스크립트 missing: {', '.join(missing)}",
                               deploy_fix(name, ver)))
            elif empty:
                checks.append(("훅", "invalid",
                               f"훅 스크립트 broken(0바이트): {', '.join(empty)}",
                               deploy_fix(name, ver)))
            elif enabled is not True:
                checks.append(("훅", "unverified",
                               f"훅 {len(paths)}개 실체 있으나 플러그인이 disabled라 로드 안 됨",
                               None))
            else:
                checks.append(("훅", "aligned", f"훅 스크립트 {len(paths)}개 실체 확인", None))

    # ── 축 7: GitHub 릴리즈 태그 ──
    repo = repos.get(name)
    if not network:
        checks.append(("릴리즈", "unverified",
                       "네트워크 검증 안 함 (--network로 확인)", None))
    elif not repo:
        checks.append(("릴리즈", "unverified", "리포 주소 미확인 (.gitmodules에 없음)", None))
    else:
        try:
            r = subprocess.run(["gh", "release", "view", f"v{ver}", "-R", repo,
                                "--json", "tagName"],
                               capture_output=True, text=True, timeout=15)
            if r.returncode == 0:
                checks.append(("릴리즈", "aligned", f"v{ver} 릴리즈 존재 ({repo})", None))
            else:
                checks.append(("릴리즈", "missing",
                               f"{repo}에 v{ver} 릴리즈 없음 — Step 2 누락",
                               f"gh release create v{ver} -R {repo} "
                               f"--title 'v{ver} — <요약>' --notes '<변경>' --target main"))
        except (subprocess.SubprocessError, OSError) as e:
            checks.append(("릴리즈", "unverified", f"gh 실행 실패: {e}", None))
    return checks


def failing(counts):
    return sum(counts[s] for s in FAILING)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plugins", nargs="*", help="특정 플러그인만 진단 (기본: 전체)")
    ap.add_argument("--all", action="store_true", help="aligned 축까지 전부 출력")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--network", action="store_true", help="GitHub 릴리즈 태그 대조")
    args = ap.parse_args()

    installed = load_json(INSTALLED_JSON) or {}
    settings = load_json(SETTINGS_JSON) or {}
    enabled_map = settings.get("enabledPlugins", {})
    plugin_entries = installed.get("plugins", {})
    sub_shas = git_submodule_shas()
    repos = gitmodule_repos()

    names = set()
    for k in plugin_entries:
        if k.endswith(f"@{MARKET}"):
            names.add(k.rsplit("@", 1)[0])
    if CACHE_ROOT.is_dir():
        names.update(p.name for p in CACHE_ROOT.iterdir() if p.is_dir())
    for k in enabled_map:
        if k.endswith(f"@{MARKET}"):
            names.add(k.rsplit("@", 1)[0])
    if args.plugins:
        unknown = set(args.plugins) - names
        if unknown:
            sys.exit(f"미설치 플러그인: {', '.join(sorted(unknown))}")
        names = set(args.plugins)

    report = {}
    for name in sorted(names):
        raw = plugin_entries.get(f"{name}@{MARKET}")
        entry = raw[0] if isinstance(raw, list) and raw else (
            raw if isinstance(raw, dict) else None)
        report[name] = check_plugin(name, entry, enabled_map, sub_shas, repos,
                                    args.network)

    counts = {"aligned": 0, "stale": 0, "missing": 0, "invalid": 0, "unverified": 0}
    for checks in report.values():
        for _, status, _, _ in checks:
            counts[status] += 1

    # 종료코드는 두 출력 모드에서 동일해야 한다 — --json도 CI 게이트로 쓰인다
    if args.as_json:
        print(json.dumps({n: [dict(zip(("axis", "status", "message", "fix"), c))
                              for c in cs] for n, cs in report.items()},
                         ensure_ascii=False, indent=2))
        sys.exit(1 if failing(counts) else 0)

    for name, checks in report.items():
        worst = min((c[1] for c in checks), key=SEVERITY.get)
        shown = checks if args.all else [
            c for c in checks if c[1] != "aligned" or c[3]]
        if not shown and not args.all:
            continue
        print(f"{C['bold']}{name}{C['reset']}  "
              f"[{C[worst]}{worst}{C['reset']}]")
        for axis, status, msg, fix in shown:
            print(f"  {C[status]}{status:10}{C['reset']} {axis}: {msg}")
            if fix:
                print(f"             └ 처방: {fix}")
    total = sum(counts.values())
    print(f"\n{C['bold']}합계{C['reset']} 축 {total}개 — "
          + ", ".join(f"{C[s]}{s} {n}{C['reset']}" for s, n in counts.items()))
    if not args.network:
        print("(릴리즈 태그는 unverified — 미검증이지 실패가 아님. --network로 대조 가능)")
    sys.exit(1 if failing(counts) else 0)


if __name__ == "__main__":
    main()
