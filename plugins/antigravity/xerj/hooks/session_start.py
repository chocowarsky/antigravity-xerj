#!/usr/bin/env python3
"""Antigravity SessionStart hook for XERJ.

1. Ensures the local XERJ daemon (default http://127.0.0.1:9200) is running;
   starts it detached in the background if unreachable.
2. Detects the active workspace directory, checks whether it is already indexed
   in autoindex-catalog, and triggers a safe, bounded background `xerj autoindex`
   if not yet indexed.
3. Emits a SessionStart `injectSteps` systemMessage giving the agent the active
   XERJ endpoint, workspace prefix, and Search-First routing reminder.

Always exits 0 and fails open so a session is never blocked.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

MAX_AUTOINDEX_FILES = 2500
MAX_AUTOINDEX_BYTES = 150 * 1024 * 1024
SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "target",
    "dist",
    "build",
    "out",
    ".next",
    ".venv",
    "venv",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".cache",
}
DEBOUNCE_SECONDS = 600


def find_xerj_binary() -> str | None:
    found = shutil.which("xerj")
    if found:
        return found
    candidates = []
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        candidates.append(Path(local_app) / "Programs" / "xerj" / "xerj.exe")
    candidates.append(Path.home() / ".local" / "bin" / "xerj")
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def is_loopback_url(url: str) -> bool:
    try:
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        return host in {"127.0.0.1", "localhost", "::1"}
    except Exception:
        return False


def probe_node(url: str, timeout: float = 0.35) -> bool:
    try:
        req = urllib.request.Request(url.rstrip("/") + "/", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 500
    except Exception:
        return False


def spawn_detached(cmd: list[str], extra_env: dict[str, str] | None = None) -> None:
    env = os.environ.copy()
    env.setdefault("XERJ_DISABLE_FEEDBACK", "true")
    if extra_env:
        env.update(extra_env)
    kwargs: dict = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "env": env,
    }
    if os.name == "nt":
        creationflags = getattr(subprocess, "DETACHED_PROCESS", 0x00000008) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200
        )
        kwargs["creationflags"] = creationflags
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(cmd, **kwargs)


def ensure_node_running(xerj_bin: str, url: str, data_dir: Path, embed_mode: str) -> str:
    if probe_node(url):
        return "running"
    if not is_loopback_url(url):
        return "unreachable_remote"
    data_dir.mkdir(parents=True, exist_ok=True)
    parsed = urllib.parse.urlparse(url)
    port = str(parsed.port or 9200)
    cmd = [
        xerj_bin,
        "--detach",
        "--insecure",
        "--port",
        port,
        "--data-dir",
        str(data_dir),
        "--embed-mode",
        embed_mode,
    ]
    try:
        spawn_detached(cmd)
        # Brief poll so a fast warm node registers as running immediately.
        for _ in range(4):
            time.sleep(0.15)
            if probe_node(url, timeout=0.2):
                return "started"
        return "starting"
    except Exception:
        return "start_failed"


def pick_workspace(payload: dict) -> Path | None:
    candidates = []
    for p in payload.get("workspacePaths") or []:
        if isinstance(p, str) and p.strip():
            candidates.append(p.strip())
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd.strip():
        candidates.append(cwd.strip())
    for raw in candidates:
        if raw.startswith("file:///"):
            raw = urllib.parse.unquote(raw[8:] if os.name == "nt" else raw[7:])
        try:
            path = Path(raw).resolve()
            if path.is_dir():
                return path
        except Exception:
            continue
    return None


def is_safe_workspace(ws: Path) -> bool:
    home = Path.home().resolve()
    if ws == home or ws == Path(ws.anchor):
        return False
    # Never autoindex system/config roots directly.
    for blocked in [home / ".gemini", home / "AppData", home / ".local"]:
        try:
            if ws == blocked.resolve():
                return False
        except Exception:
            pass
    if (ws / ".xerj-no-autoindex").exists():
        return False
    return True


def workspace_slug(ws: Path) -> tuple[str, str]:
    raw_name = re.sub(r"[^a-z0-9]+", "-", ws.name.lower()).strip("-") or "workspace"
    digest = hashlib.sha1(str(ws).encode("utf-8", errors="ignore")).hexdigest()[:6]
    return f"agy-{raw_name[:28]}-{digest}", digest


def find_existing_prefix(url: str, ws: Path) -> str | None:
    try:
        body = json.dumps({
            "size": 50,
            "query": {"term": {"doc_kind": "dataset"}},
            "_source": ["index_name", "root", "prefix"],
        }).encode("utf-8")
        req = urllib.request.Request(
            url.rstrip("/") + "/autoindex-catalog/_search",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=0.4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        ws_norm = str(ws).lower().rstrip("\\/")
        for hit in data.get("hits", {}).get("hits", []):
            src = hit.get("_source", {})
            root = str(src.get("root") or "").lstrip("\\\\?\\").lower().rstrip("\\/")
            if root == ws_norm and src.get("prefix"):
                return str(src["prefix"])
        # Fallback: check run docs which store root
        body_runs = json.dumps({
            "size": 50,
            "query": {"term": {"doc_kind": "run"}},
            "_source": ["root", "id"],
        }).encode("utf-8")
        req2 = urllib.request.Request(
            url.rstrip("/") + "/autoindex-catalog/_search",
            data=body_runs,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req2, timeout=0.4) as resp2:
            runs = json.loads(resp2.read().decode("utf-8"))
        for hit in runs.get("hits", {}).get("hits", []):
            src = hit.get("_source", {})
            root = str(src.get("root") or "").lstrip("\\\\?\\").lower().rstrip("\\/")
            if root == ws_norm:
                return None  # indexed, prefix checked by deterministic slug
    except Exception:
        pass
    return None


def prefix_has_indices(url: str, prefix: str) -> bool:
    try:
        req = urllib.request.Request(url.rstrip("/") + f"/_cat/indices/{prefix}-*?format=json", method="GET")
        with urllib.request.urlopen(req, timeout=0.35) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
            return isinstance(rows, list) and len(rows) > 0
    except Exception:
        return False


def within_autoindex_bounds(ws: Path) -> tuple[bool, int, int]:
    files = 0
    total_bytes = 0
    for root, dirs, filenames in os.walk(ws):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".xerj")]
        for fn in filenames:
            files += 1
            if files > MAX_AUTOINDEX_FILES:
                return False, files, total_bytes
            try:
                total_bytes += (Path(root) / fn).stat().st_size
            except OSError:
                pass
            if total_bytes > MAX_AUTOINDEX_BYTES:
                return False, files, total_bytes
    return True, files, total_bytes


def should_debounce(data_dir: Path, key: str) -> bool:
    lock_dir = data_dir / ".agy-hook-locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock_file = lock_dir / f"{key}.ts"
    now = time.time()
    try:
        if lock_file.exists():
            prev = float(lock_file.read_text(encoding="utf-8").strip() or "0")
            if now - prev < DEBOUNCE_SECONDS:
                return True
        lock_file.write_text(str(now), encoding="utf-8")
    except Exception:
        pass
    return False


def bg_index_worker(xerj_bin: str, ws: str, prefix: str, url: str) -> int:
    for _ in range(60):
        if probe_node(url, timeout=0.5):
            break
        time.sleep(0.5)
    else:
        return 1
    try:
        subprocess.run(
            [xerj_bin, "autoindex", ws, "--prefix", prefix, "--url", url, "--yes"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "XERJ_DISABLE_FEEDBACK": "true"},
            check=False,
        )
    except Exception:
        return 1
    return 0


def main() -> int:
    if len(sys.argv) == 6 and sys.argv[1] == "--bg-index":
        return bg_index_worker(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])

    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        payload = {}

    xerj_bin = find_xerj_binary()
    if not xerj_bin:
        print(json.dumps({
            "injectSteps": [{
                "systemMessage": {
                    "systemMessage": "XERJ plugin is enabled, but the `xerj` binary was not found on PATH. Run `scripts/install-antigravity.ps1` (Windows) or `scripts/install-antigravity.sh` (macOS/Linux) to install it."
                }
            }]
        }))
        return 0

    url = os.environ.get("XERJ_URL") or "http://127.0.0.1:9200"
    data_dir = Path(os.environ.get("XERJ_DATA_DIR") or (Path.home() / "xerj-data")).expanduser()
    embed_mode = os.environ.get("XERJ_EMBED_MODE") or "neural"

    node_state = ensure_node_running(xerj_bin, url, data_dir, embed_mode)

    ws = pick_workspace(payload)
    prefix_note = "default prefix `ax` (check `xerj_sources` / `xerj_map`)"
    if ws and is_safe_workspace(ws):
        slug, digest = workspace_slug(ws)
        existing = find_existing_prefix(url, ws) if node_state in {"running", "started"} else None
        active_prefix = existing or slug
        indexed = prefix_has_indices(url, active_prefix) if node_state in {"running", "started"} else False
        if indexed:
            prefix_note = f"workspace `{ws.name}` is indexed under prefix `{active_prefix}`"
        else:
            ok_size, fcount, _ = within_autoindex_bounds(ws)
            if ok_size and fcount > 0 and not should_debounce(data_dir, digest):
                try:
                    if node_state in {"running", "started"}:
                        spawn_detached([
                            xerj_bin,
                            "autoindex",
                            str(ws),
                            "--prefix",
                            active_prefix,
                            "--url",
                            url,
                            "--yes",
                        ])
                    else:
                        # Node is still loading (e.g. neural BERT model): wait in background before indexing.
                        spawn_detached([
                            sys.executable,
                            str(Path(__file__).resolve()),
                            "--bg-index",
                            xerj_bin,
                            str(ws),
                            active_prefix,
                            url,
                        ])
                    prefix_note = (
                        f"background auto-indexing started for `{ws.name}` under prefix `{active_prefix}` "
                        f"({fcount} files)"
                    )
                except Exception:
                    prefix_note = f"workspace `{ws.name}` can be indexed with `xerj autoindex \"{ws}\" --prefix {active_prefix}`"
            elif not ok_size:
                prefix_note = (
                    f"workspace `{ws.name}` exceeds auto-index quick cap; call `xerj_index_budget` "
                    f"on `{ws}` with prefix `{active_prefix}` before indexing"
                )
            else:
                prefix_note = f"workspace `{ws.name}` prefix `{active_prefix}`"

    msg = (
        f"XERJ Search Engine ({node_state}) at {url} ({embed_mode} mode); {prefix_note}. "
        "Make XERJ your #1 choice before `grep_search`, `find_by_name`, or scanning whole files: "
        "use `xerj_def` for definitions, `xerj_references` for callers, `xerj_hybrid_search`/`xerj_search` for code & docs, "
        "`xerj_batch_search` for multi-query lookups, and `xerj_memory_recall` for prior session context."
    )
    print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
