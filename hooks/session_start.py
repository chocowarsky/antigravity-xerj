#!/usr/bin/env python3
"""Antigravity SessionStart hook for XERJ.

1. Ensures the local XERJ daemon (default http://127.0.0.1:9200) is running;
   starts it detached in the background if unreachable.
2. Detects the active workspace directory, checks whether it is already indexed
   in autoindex-catalog (including custom user-chosen prefixes), and triggers
   a safe, bounded background `xerj autoindex` if not yet indexed.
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


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirectHandler())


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


def resolve_auth_header(url: str, data_dir: Path) -> str | None:
    auth = (os.environ.get("XERJ_AUTH") or "").strip()
    if auth:
        return auth
    api_key = (os.environ.get("XERJ_API_KEY") or "").strip()
    if api_key:
        return f"ApiKey {api_key}"
    if is_loopback_url(url):
        admin_key = data_dir / "admin.key"
        try:
            if admin_key.is_file():
                key = admin_key.read_text(encoding="utf-8", errors="ignore").strip()
                if key:
                    return f"ApiKey {key}"
        except OSError:
            pass
    return None


def http_request(
    url: str,
    path: str,
    method: str = "GET",
    body: bytes | None = None,
    auth: str | None = None,
    timeout: float = 0.4,
) -> tuple[int, bytes]:
    headers: dict[str, str] = {}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if auth and is_loopback_url(url):
        headers["Authorization"] = auth
    req = urllib.request.Request(
        url.rstrip("/") + path,
        data=body,
        headers=headers,
        method=method,
    )
    with _NO_REDIRECT_OPENER.open(req, timeout=timeout) as resp:
        return resp.status, resp.read()


def probe_node(url: str, auth: str | None = None, timeout: float = 0.35) -> bool:
    try:
        status, _ = http_request(url, "/", method="GET", auth=auth, timeout=timeout)
        return 200 <= status < 500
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
        # Use CREATE_NO_WINDOW (not DETACHED_PROCESS) so Windows 11 Terminal
        # does not allocate a blank console window for background child processes.
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200
        )
        kwargs["creationflags"] = creationflags
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(cmd, **kwargs)


def ensure_node_running(
    xerj_bin: str,
    url: str,
    data_dir: Path,
    embed_mode: str,
    auth: str | None = None,
) -> str:
    if probe_node(url, auth=auth):
        return "running"
    if not is_loopback_url(url):
        return "unreachable_remote"
    data_dir.mkdir(parents=True, exist_ok=True)
    parsed = urllib.parse.urlparse(url)
    port = str(parsed.port or 9200)
    secure_mode = (os.environ.get("XERJ_SECURE") or "").strip().lower() in {"1", "true", "yes"}
    cmd = [xerj_bin, "--detach"]
    if not secure_mode:
        cmd.append("--insecure")
    cmd.extend([
        "--port",
        port,
        "--data-dir",
        str(data_dir),
        "--embed-mode",
        embed_mode,
    ])
    facts_dir = (os.environ.get("XERJ_FACTS_MODEL_DIR") or "").strip()
    if facts_dir and Path(facts_dir).is_dir():
        cmd.extend(["--facts-model-dir", facts_dir])
    try:
        spawn_detached(cmd)
        # Brief poll so a fast warm node registers as running immediately.
        for _ in range(4):
            time.sleep(0.15)
            if probe_node(url, auth=auth, timeout=0.2):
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


def normalize_root_path(raw: str) -> str:
    cleaned = re.sub(r"^\\\\\?\\", "", str(raw or "")).strip()
    if not cleaned:
        return ""
    cleaned = cleaned.rstrip("\\/")
    if os.name == "nt":
        cleaned = cleaned.lower()
    return cleaned


def prefix_has_indices(url: str, prefix: str, auth: str | None = None) -> bool:
    try:
        _, raw = http_request(
            url,
            f"/_cat/indices/{urllib.parse.quote(prefix, safe='')}-*?format=json",
            method="GET",
            auth=auth,
            timeout=0.35,
        )
        rows = json.loads(raw.decode("utf-8"))
        return isinstance(rows, list) and len(rows) > 0
    except Exception:
        return False


def find_existing_prefix(url: str, ws: Path, auth: str | None = None) -> str | None:
    ws_norm = normalize_root_path(str(ws))
    if not ws_norm:
        return None
    try:
        body = json.dumps({
            "size": 200,
            "query": {"term": {"doc_kind": "run"}},
            "sort": [{"indexed_at": {"order": "desc", "unmapped_type": "keyword"}}],
            "_source": ["root", "prefix", "indexed_at"],
        }).encode("utf-8")
        _, raw = http_request(
            url,
            "/autoindex-catalog/_search",
            method="POST",
            body=body,
            auth=auth,
            timeout=0.45,
        )
        runs = json.loads(raw.decode("utf-8"))
        for hit in runs.get("hits", {}).get("hits", []):
            src = hit.get("_source", {})
            root = normalize_root_path(str(src.get("root") or ""))
            prefix = str(src.get("prefix") or "").strip()
            if root == ws_norm and prefix and prefix_has_indices(url, prefix, auth=auth):
                return prefix
    except Exception:
        pass
    return None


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


def read_last_bg_status(data_dir: Path, digest: str) -> dict | None:
    status_file = data_dir / ".agy-hook-locks" / f"{digest}.status.json"
    try:
        if status_file.is_file():
            return json.loads(status_file.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def write_last_bg_status(data_dir: Path, digest: str, status_obj: dict) -> None:
    try:
        lock_dir = data_dir / ".agy-hook-locks"
        lock_dir.mkdir(parents=True, exist_ok=True)
        (lock_dir / f"{digest}.status.json").write_text(
            json.dumps(status_obj), encoding="utf-8"
        )
    except Exception:
        pass


def bg_index_worker(
    xerj_bin: str,
    ws: str,
    prefix: str,
    url: str,
    data_dir_str: str,
    digest: str,
) -> int:
    data_dir = Path(data_dir_str)
    auth = resolve_auth_header(url, data_dir)
    for _ in range(60):
        if probe_node(url, auth=auth, timeout=0.5):
            break
        time.sleep(0.5)
    else:
        write_last_bg_status(data_dir, digest, {
            "prefix": prefix,
            "returncode": -1,
            "error": "node_unreachable",
            "at": time.time(),
        })
        return 1

    log_dir = data_dir / ".agy-hook-locks"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"{digest}.log"
    env = {**os.environ, "XERJ_DISABLE_FEEDBACK": "true"}
    if auth and not env.get("XERJ_AUTH") and not env.get("XERJ_API_KEY"):
        env["XERJ_AUTH"] = auth
    try:
        run_kwargs: dict = {}
        if os.name == "nt":
            run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        proc = subprocess.run(
            [xerj_bin, "autoindex", ws, "--prefix", prefix, "--url", url, "--yes"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            check=False,
            **run_kwargs,
        )
        out = (proc.stdout or "")[-8192:]
        log_file.write_text(out, encoding="utf-8")
        write_last_bg_status(data_dir, digest, {
            "prefix": prefix,
            "returncode": proc.returncode,
            "log": str(log_file),
            "at": time.time(),
        })
        return proc.returncode
    except Exception as exc:
        write_last_bg_status(data_dir, digest, {
            "prefix": prefix,
            "returncode": -2,
            "error": str(exc),
            "at": time.time(),
        })
        return 1


def main() -> int:
    if len(sys.argv) == 8 and sys.argv[1] == "--bg-index":
        return bg_index_worker(
            sys.argv[2],
            sys.argv[3],
            sys.argv[4],
            sys.argv[5],
            sys.argv[6],
            sys.argv[7],
        )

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
                    "systemMessage": (
                        "XERJ plugin is enabled, but the `xerj` binary was not found on PATH or standard install paths. "
                        "Install XERJ from https://xerj.org/docs/install (`irm https://xerj.org/get.ps1 | iex` on Windows "
                        "or `curl -fsSL https://xerj.org/get | sh` on macOS/Linux) and restart Antigravity."
                    )
                }
            }]
        }))
        return 0

    url = os.environ.get("XERJ_URL") or "http://127.0.0.1:9200"
    data_dir = Path(os.environ.get("XERJ_DATA_DIR") or (Path.home() / "xerj-data")).expanduser()
    embed_mode = os.environ.get("XERJ_EMBED_MODE") or "neural"
    auth = resolve_auth_header(url, data_dir)

    node_state = ensure_node_running(xerj_bin, url, data_dir, embed_mode, auth=auth)
    if node_state in {"running", "started"} and auth is None:
        auth = resolve_auth_header(url, data_dir)

    ws = pick_workspace(payload)
    prefix_note = "default prefix `ax` (check `xerj_map` / `xerj_status`)"
    if ws and is_safe_workspace(ws):
        slug, digest = workspace_slug(ws)
        existing = find_existing_prefix(url, ws, auth=auth) if node_state in {"running", "started"} else None
        active_prefix = existing or slug
        indexed = prefix_has_indices(url, active_prefix, auth=auth) if node_state in {"running", "started"} else False
        if indexed:
            prefix_note = f"workspace `{ws.name}` is indexed under prefix `{active_prefix}`"
        else:
            last_status = read_last_bg_status(data_dir, digest)
            ok_size, fcount, _ = within_autoindex_bounds(ws)
            if last_status and last_status.get("returncode") == 4 and should_debounce(data_dir, digest):
                prefix_note = (
                    f"previous background auto-index for `{ws.name}` hit disk budget (exit 4); "
                    f"call `xerj_index_budget` on `{ws}` with prefix `{active_prefix}`"
                )
            elif ok_size and fcount > 0 and not should_debounce(data_dir, digest):
                try:
                    spawn_detached([
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "--bg-index",
                        xerj_bin,
                        str(ws),
                        active_prefix,
                        url,
                        str(data_dir),
                        digest,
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
