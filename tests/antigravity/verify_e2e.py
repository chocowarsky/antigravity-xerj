#!/usr/bin/env python3
"""End-to-end verification harness for XERJ Native Antigravity integration.

Verifies:
1. Root plugin parity with plugins/antigravity/xerj/, static manifest/hook/skill
   contract, `agy plugin validate --strict`, and `agy plugin list --json`.
2. SessionStart hook state matrix (custom-prefix reuse, polyglot launcher,
   missing-binary fail-open, .xerj-no-autoindex opt-out, authenticated loopback
   node via admin.key).
3. True multi-format `xerj autoindex` (Python, TypeScript, Markdown, JSONL, CSV,
   and text-layer PDF) + `index_stale` live reanchoring.
4. Full 25-tool MCP JSON-RPC suite, local `judge` scorer, and loopback
   `--embed-mode proxy` + `[rerank]` stage verification.
5. Optional live audits:
   - `--hub-online`: real `xerj hub sync` + `xerj hub pull 12-factor-agents` + MCP `xerj_hub_*`
   - `--with-model [DIR]`: real XERJ Query-1 (`--facts-model-dir`, `/_facts`, `xerj_facts_ask`)
   - `--postgres-url DSN`: real Postgres logical-replication CDC via `xerj_sources`
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def pick_free_port(preferred: int | None = None) -> int:
    if preferred:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", preferred)) != 0:
                return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def build_minimal_pdf(text: str) -> bytes:
    """Build a valid single-page PDF 1.4 with a searchable Helvetica text stream."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT\n/F1 14 Tf\n72 720 Td\n({escaped}) Tj\nET\n".encode("ascii")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        (
            f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"endstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(out)


def find_xerj_binary(explicit: str | None) -> str:
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return str(p.resolve())
        raise FileNotFoundError(f"xerj binary not found at {explicit}")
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
    raise FileNotFoundError("xerj binary not found on PATH or standard install locations")


def default_model_dir() -> Path:
    env_dir = (os.environ.get("XERJ_FACTS_MODEL_DIR") or os.environ.get("XERJ_MODEL_DIR") or "").strip()
    if env_dir:
        return Path(env_dir)
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        return Path(local_app) / "xerj" / "model"
    return Path.home() / ".local" / "share" / "xerj" / "model"


def wait_node_up(url: str, auth: str | None = None, timeout_s: float = 45.0) -> None:
    deadline = time.time() + timeout_s
    headers = {"Authorization": auth} if auth else {}
    while time.time() < deadline:
        try:
            req = urllib.request.Request(url.rstrip("/") + "/", headers=headers, method="GET")
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if resp.status == 200:
                    return
        except urllib.error.HTTPError as err:
            if auth is None and err.code == 401:
                return
        except Exception:
            pass
        time.sleep(0.35)
    raise TimeoutError(f"XERJ node did not become ready at {url} within {timeout_s}s")


def http_json(
    url: str,
    path: str,
    method: str = "GET",
    body: dict | None = None,
    auth: str | None = None,
) -> dict:
    headers = {}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if auth:
        headers["Authorization"] = auth
    req = urllib.request.Request(url.rstrip("/") + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15.0) as resp:
        return json.loads(resp.read().decode("utf-8"))


class McpClient:
    def __init__(self, xerj_bin: str, url: str, env_extra: dict[str, str] | None = None):
        env = os.environ.copy()
        env["XERJ_URL"] = url
        # rc.107 advertises only core tools unless the full list is requested.
        env["XERJ_MCP_TOOLS"] = "all"
        env["XERJ_DISABLE_FEEDBACK"] = "true"
        if env_extra:
            env.update(env_extra)
        self.proc = subprocess.Popen(
            [xerj_bin, "mcp"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
        )
        self.msg_id = 0
        self.rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "antigravity-e2e", "version": "1.0"},
            },
        )
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()

    def rpc(self, method: str, params: dict | None = None) -> dict:
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.msg_id += 1
        req_id = self.msg_id
        self.proc.stdin.write(
            json.dumps({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}) + "\n"
        )
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                err = self.proc.stderr.read() if self.proc.stderr else ""
                raise RuntimeError(f"MCP EOF waiting for {method}: {err}")
            line = line.strip()
            if not line:
                continue
            msg = json.loads(line)
            if msg.get("id") == req_id:
                if "error" in msg:
                    raise RuntimeError(f"JSON-RPC error in {method}: {msg['error']}")
                return msg

    def call(
        self, name: str, arguments: dict | None = None, allow_error: bool = False
    ) -> tuple[bool, str, float]:
        t0 = time.perf_counter()
        # The suite checks structured fields even when the release defaults to text.
        if name in {"xerj_search", "xerj_def"}:
            arguments = {"format": "json", **(arguments or {})}
        res = self.rpc("tools/call", {"name": name, "arguments": arguments or {}})["result"]
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        txt = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        is_err = bool(res.get("isError"))
        if is_err and not allow_error:
            raise AssertionError(f"MCP tool {name} failed unexpectedly: {txt}")
        return is_err, txt, elapsed_ms

    def close(self) -> None:
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()


def validate_plugin_contract(plugin_dir: Path, xerj_bin: str, validate_installed: bool) -> dict:
    manifest = json.loads((plugin_dir / "plugin.json").read_text(encoding="utf-8"))
    assert manifest.get("name") == "xerj", f"Unexpected manifest name: {manifest}"
    assert manifest.get("displayName"), "Missing displayName"
    assert len(manifest.get("suggestedPrompts") or []) == 3, "Expected 3 suggestedPrompts"
    logo_rel = manifest.get("logo")
    assert logo_rel and (plugin_dir / logo_rel).is_file(), f"Missing logo: {logo_rel}"

    hooks = json.loads((plugin_dir / "hooks.json").read_text(encoding="utf-8"))
    ss_entries = hooks["xerj-session-bootstrap"]["SessionStart"]
    assert len(ss_entries) >= 1 and ss_entries[0]["type"] == "command"
    assert (plugin_dir / "hooks" / "session_start.py").is_file()
    assert (plugin_dir / "hooks" / "run_session_start.cmd").is_file()

    mcp_cfg = json.loads((plugin_dir / "mcp_config.json").read_text(encoding="utf-8"))
    assert mcp_cfg["mcpServers"]["xerj"]["args"] == ["mcp"]
    assert mcp_cfg["mcpServers"]["xerj"]["env"]["XERJ_MCP_TOOLS"] == "all"

    rules_txt = (plugin_dir / "rules" / "AGENTS.md").read_text(encoding="utf-8")
    assert "xerj_map" in rules_txt, "rules/AGENTS.md must direct prefix lookup to xerj_map"
    assert "call `xerj_map` / `xerj_sources`" not in rules_txt, (
        "rules/AGENTS.md must not tell agents to list prefixes via xerj_sources"
    )

    expected_skills = ["xerj", "xerj-find", "xerj-hub", "xerj-index", "xerj-memory"]
    for sk in expected_skills:
        skill_file = plugin_dir / "skills" / sk / "SKILL.md"
        assert skill_file.is_file(), f"Missing skill {skill_file}"
    find_skill = (plugin_dir / "skills" / "xerj-find" / "SKILL.md").read_text(encoding="utf-8")
    assert "prefixes and index names with `xerj_map`" in find_skill, (
        "xerj-find/SKILL.md must use xerj_map instead of xerj_sources"
    )

    agy_bin = shutil.which("agy")
    agy_validated = False
    installed_checked = False
    if agy_bin:
        env = os.environ.copy()
        env["PATH"] = str(Path(xerj_bin).parent) + os.pathsep + env.get("PATH", "")
        res = subprocess.run(
            [agy_bin, "plugin", "validate", "--strict", str(plugin_dir)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        assert res.returncode == 0, f"agy plugin validate --strict failed:\n{res.stdout}\n{res.stderr}"
        agy_validated = True

        if validate_installed:
            lst = subprocess.run(
                [agy_bin, "plugin", "list", "--json"],
                capture_output=True,
                text=True,
                env=env,
                check=True,
            )
            plugins = json.loads(lst.stdout)
            entry = next((p for p in plugins if p.get("name") == "xerj"), None)
            assert entry and entry.get("enabled"), f"xerj plugin not enabled in agy plugin list: {entry}"
            assert len(entry.get("skills") or []) == 5, f"Expected 5 skills, got {entry}"
            assert "AGENTS.md" in (entry.get("rules") or []), f"Missing AGENTS.md rule: {entry}"
            assert "xerj" in (entry.get("mcpServers") or []), f"Missing xerj MCP server: {entry}"
            assert "xerj-session-bootstrap" in (entry.get("hooks") or []), f"Missing SessionStart hook: {entry}"
            installed_checked = True

    return {
        "static_contract": "passed",
        "agy_strict_validate": agy_validated,
        "agy_installed_list": installed_checked,
    }


def run_hook(
    hook_py: Path,
    payload: dict,
    env_extra: dict[str, str] | None = None,
    via_launcher: Path | None = None,
) -> tuple[dict, float]:
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    if via_launcher is not None:
        if os.name == "nt":
            cmd = ["cmd.exe", "/c", str(via_launcher)]
        else:
            cmd = ["sh", "-c", '"$1"', "_", str(via_launcher)]
    else:
        cmd = [sys.executable, str(hook_py)]
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        env=env,
        timeout=15,
        check=False,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert proc.returncode == 0, f"SessionStart hook exited {proc.returncode}: {proc.stderr}"
    data = json.loads(proc.stdout.strip())
    msg = data["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert isinstance(msg, str) and len(msg) > 0
    return data, elapsed_ms


def verify_proxy_and_rerank(xerj_bin: str, temp_root: Path, port: int) -> dict:
    """Verify --embed-mode proxy and external [rerank] wire path via loopback stub."""
    calls = {"embeddings": 0, "systemone": 0}

    class StubHandler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if self.path == "/v1/embeddings":
                calls["embeddings"] += 1
                inp = body.get("input", [])
                if isinstance(inp, str):
                    inp = [inp]
                data = []
                for idx, txt in enumerate(inp):
                    low = str(txt).lower()
                    vec = [0.95, 0.05, 0.0, 0.0] if "quorum" in low else [0.1, 0.9, 0.0, 0.0]
                    data.append({"object": "embedding", "index": idx, "embedding": vec})
                resp = {"object": "list", "data": data, "model": "stub-embed"}
            elif self.path == "/v1/systemone":
                calls["systemone"] += 1
                answers = {}
                for qid, qobj in (body.get("questions") or {}).items():
                    doc_txt = str((qobj.get("instructions") or {}).get("document") or "").lower()
                    score = 0.92 if "quorum" in doc_txt else 0.14
                    answers[qid] = {"type": "noul", "noul": score}
                resp = {"model": "stub-rerank-1.0", "answers": answers, "usage": {}}
            else:
                self.send_response(404)
                self.end_headers()
                return
            raw = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    proxy_proc: subprocess.Popen | None = None
    proxy_mcp: McpClient | None = None
    with ThreadingHTTPServer(("127.0.0.1", 0), StubHandler) as stub:
        threading.Thread(target=stub.serve_forever, daemon=True).start()
        stub_port = stub.server_port
        cfg_path = temp_root / "proxy-rerank.toml"
        cfg_data = temp_root / "proxy-data"
        cfg_data.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(
            f'[embedding]\n'
            f'default_endpoint = "http://127.0.0.1:{stub_port}/v1/embeddings"\n\n'
            f'[rerank]\n'
            f'enabled = true\n'
            f'endpoint = "http://127.0.0.1:{stub_port}/v1/systemone"\n'
            f'api_key = "verify-stub-key"\n',
            encoding="utf-8",
        )
        proxy_url = f"http://127.0.0.1:{port}"
        try:
            proxy_proc = subprocess.Popen(
                [
                    xerj_bin,
                    "--config",
                    str(cfg_path),
                    "--insecure",
                    "--port",
                    str(port),
                    "--data-dir",
                    str(cfg_data),
                    "--embed-mode",
                    "proxy",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wait_node_up(proxy_url, timeout_s=25.0)
            http_json(
                proxy_url,
                "/proxy-docs",
                method="PUT",
                body={"mappings": {"properties": {"body": {"type": "semantic_text"}}}},
            )
            http_json(
                proxy_url,
                "/proxy-docs/_doc/1",
                method="PUT",
                body={"body": "Quorum fencing epoch guarantees leader uniqueness."},
            )
            http_json(
                proxy_url,
                "/proxy-docs/_doc/2",
                method="PUT",
                body={"body": "Unrelated styling padding document for rerank comparison."},
            )
            http_json(proxy_url, "/proxy-docs/_refresh", method="POST", body={})

            proxy_mcp = McpClient(xerj_bin, proxy_url)
            _, sem_txt, _ = proxy_mcp.call(
                "xerj_semantic_search",
                {"index": "proxy-docs", "field": "body", "query": "quorum leader safety"},
            )
            sem_obj = json.loads(sem_txt)
            assert sem_obj.get("_xerj", {}).get("embed_mode") == "proxy", sem_obj
            assert sem_obj["hits"]["hits"][0]["_id"] == "1", sem_obj

            _, rr_txt, _ = proxy_mcp.call(
                "xerj_search",
                {
                    "index": "proxy-docs",
                    "query": "quorum epoch",
                    "size": 5,
                    "rerank": {"query": "Which note explains quorum fencing?", "window": 5},
                },
            )
            rr_obj = json.loads(rr_txt)
            assert rr_obj.get("_rerank", {}).get("applied") is True, rr_obj
            assert rr_obj["hits"]["hits"][0]["_id"] == "1", rr_obj
            assert calls["embeddings"] >= 2 and calls["systemone"] >= 1, calls
        finally:
            if proxy_mcp is not None:
                proxy_mcp.close()
            if proxy_proc is not None and proxy_proc.poll() is None:
                proxy_proc.terminate()
                try:
                    proxy_proc.wait(timeout=5)
                except Exception:
                    proxy_proc.kill()
            stub.shutdown()
    return {"proxy_embeddings_calls": calls["embeddings"], "rerank_systemone_calls": calls["systemone"]}


def verify_query1_facts(xerj_bin: str, model_dir: Path, temp_root: Path, port: int) -> dict:
    """Verify XERJ Query-1 (--facts-model-dir, /_facts, and 26th MCP tool xerj_facts_ask)."""
    assert (model_dir / "bundle.json").is_file(), f"XERJ Query-1 bundle.json not found in {model_dir}"
    q_data = temp_root / "query1-data"
    q_data.mkdir(parents=True, exist_ok=True)
    q_url = f"http://127.0.0.1:{port}"
    q_proc: subprocess.Popen | None = None
    q_mcp: McpClient | None = None
    try:
        q_proc = subprocess.Popen(
            [
                xerj_bin,
                "--insecure",
                "--port",
                str(port),
                "--data-dir",
                str(q_data),
                "--embed-mode",
                "lexical",
                "--facts-model-dir",
                str(model_dir),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_node_up(q_url, timeout_s=45.0)
        deadline = time.time() + 45.0
        facts_info = {}
        while time.time() < deadline:
            facts_info = http_json(q_url, "/_facts")
            if (facts_info.get("model") or {}).get("state") == "loaded":
                break
            time.sleep(0.5)
        assert (facts_info.get("model") or {}).get("state") == "loaded", f"/_facts model not loaded: {facts_info}"

        http_json(
            q_url,
            "/_facts/verify-team/_bulk",
            method="POST",
            body={
                "documents": [
                    {"doc_id": "d0", "version": "v1", "text": "Record Ana Bel.\noffice -> Berlin"},
                    {"doc_id": "d1", "version": "v1", "text": "Record Bo Chen.\noffice -> Berlin"},
                    {"doc_id": "d2", "version": "v1", "text": "Record Di Eve.\noffice -> Munich"},
                ],
                "facts": [
                    {
                        "fact_id": "f0",
                        "subject": "Ana Bel",
                        "subject_id": "emp:0",
                        "relation": "office",
                        "kind": "text",
                        "value": "Berlin",
                        "doc_id": "d0",
                        "version": "v1",
                        "start": 26,
                        "end": 32,
                        "quote": "Berlin",
                    },
                    {
                        "fact_id": "f1",
                        "subject": "Bo Chen",
                        "subject_id": "emp:1",
                        "relation": "office",
                        "kind": "text",
                        "value": "Berlin",
                        "doc_id": "d1",
                        "version": "v1",
                        "start": 26,
                        "end": 32,
                        "quote": "Berlin",
                    },
                    {
                        "fact_id": "f2",
                        "subject": "Di Eve",
                        "subject_id": "emp:2",
                        "relation": "office",
                        "kind": "text",
                        "value": "Munich",
                        "doc_id": "d2",
                        "version": "v1",
                        "start": 25,
                        "end": 31,
                        "quote": "Munich",
                    },
                ],
            },
        )
        q_mcp = McpClient(xerj_bin, q_url)
        tools = [t["name"] for t in q_mcp.rpc("tools/list")["result"]["tools"]]
        assert "xerj_facts_ask" in tools and len(tools) >= 26, f"Missing xerj_facts_ask in {tools}"
        _, ask_txt, ask_ms = q_mcp.call(
            "xerj_facts_ask",
            {"namespace": "verify-team", "question": "How many people have office Berlin?"},
        )
        ask_obj = json.loads(ask_txt)
        assert ask_obj.get("final_status") == "ANSWER" and str(ask_obj.get("final_answer")) == "2", ask_obj
        return {
            "tools_count": len(tools),
            "model_state": facts_info["model"]["state"],
            "ask_ms": round(ask_ms, 2),
            "final_answer": ask_obj["final_answer"],
        }
    finally:
        if q_mcp is not None:
            q_mcp.close()
        if q_proc is not None and q_proc.poll() is None:
            q_proc.terminate()
            try:
                q_proc.wait(timeout=5)
            except Exception:
                q_proc.kill()


def verify_postgres_cdc(mcp: McpClient, pg_url: str, pg_pw_env: str, pg_table: str) -> dict:
    """Verify live Postgres CDC via MCP xerj_sources (connect -> status -> live insert -> search)."""
    _, conn_txt, conn_ms = mcp.call(
        "xerj_sources",
        {
            "action": "connect",
            "name": "pgverify",
            "url": pg_url,
            "password_env": pg_pw_env,
            "index_prefix": "pgcdc",
            "tables": [pg_table],
        },
    )
    deadline = time.time() + 30.0
    st_txt = ""
    while time.time() < deadline:
        _, st_txt, _ = mcp.call("xerj_sources", {"action": "status", "name": "pgverify"})
        if "streaming" in st_txt.lower() or "polling" in st_txt.lower():
            break
        time.sleep(0.5)
    assert "streaming" in st_txt.lower() or "polling" in st_txt.lower(), f"Source did not reach streaming: {st_txt}"

    # Search snapshotted seed row (structured DSL targets the table's `item` column)
    _, snap_txt, _ = mcp.call("xerj_search", {"prefix": "pgcdc", "query": {"match": {"item": "seed_cdc_token"}}})
    assert "seed_cdc_token" in snap_txt, f"Snapshot row missing in pgcdc: {snap_txt}"

    # Insert a live row via psql if available and verify logical replication picks it up!
    psql_bin = shutil.which("psql")
    live_replicated = False
    if psql_bin:
        env = os.environ.copy()
        if env.get(pg_pw_env):
            env["PGPASSWORD"] = env[pg_pw_env]
        subprocess.run(
            [psql_bin, pg_url, "-c", f"INSERT INTO {pg_table} (item) VALUES ('live_cdc_token_99');"],
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        rep_deadline = time.time() + 15.0
        while time.time() < rep_deadline:
            _, live_txt, _ = mcp.call("xerj_search", {"prefix": "pgcdc", "query": {"match": {"item": "live_cdc_token_99"}}})
            if "live_cdc_token_99" in live_txt:
                live_replicated = True
                break
            time.sleep(0.5)
        assert live_replicated, "Inserted Postgres row did not replicate to pgcdc-* within 15s"

    _, del_txt, _ = mcp.call(
        "xerj_sources",
        {"action": "delete", "name": "pgverify", "delete_indices": True},
    )
    return {
        "connect_ms": round(conn_ms, 2),
        "live_replicated": live_replicated,
        "deleted": "pgverify" in del_txt or "deleted" in del_txt.lower(),
    }


def run_verification(args: argparse.Namespace) -> dict:
    repo_root = Path(__file__).resolve().parents[2]
    mirror_dir = repo_root / "plugins" / "antigravity" / "xerj"
    root_bundle_files = [
        "plugin.json",
        "mcp_config.json",
        "hooks.json",
        "assets/logo.svg",
        "hooks/session_start.py",
        "hooks/run_session_start.cmd",
        "rules/AGENTS.md",
        "skills/xerj/SKILL.md",
        "skills/xerj-find/SKILL.md",
        "skills/xerj-hub/SKILL.md",
        "skills/xerj-index/SKILL.md",
        "skills/xerj-memory/SKILL.md",
    ]
    for rel in root_bundle_files:
        root_f = repo_root / rel
        mir_f = mirror_dir / rel
        assert root_f.is_file() and mir_f.is_file(), f"Missing plugin file {rel}"
        assert root_f.read_bytes() == mir_f.read_bytes(), (
            f"Root plugin file {rel} drifted from plugins/antigravity/xerj/{rel}"
        )

    plugin_dir = (
        Path.home() / ".gemini" / "config" / "plugins" / "xerj"
        if args.validate_installed
        else repo_root
    )
    xerj_bin = find_xerj_binary(args.binary)
    embed_mode = "neural" if args.neural else "lexical"
    port = pick_free_port(args.port)
    url = f"http://127.0.0.1:{port}"

    print(f"==> Validating plugin contract at {plugin_dir}...")
    contract_summary = validate_plugin_contract(plugin_dir, xerj_bin, args.validate_installed)
    if args.validate_installed:
        validate_plugin_contract(repo_root, xerj_bin, False)
    print(f" ok  Plugin contract passed ({contract_summary})")

    temp_root = Path(tempfile.mkdtemp(prefix="xerj-agy-e2e-"))
    node_proc: subprocess.Popen | None = None
    auth_proc: subprocess.Popen | None = None
    mcp: McpClient | None = None
    try:
        data_dir = temp_root / "data"
        work_dir = temp_root / "workspace"
        iso_home = temp_root / "home"
        data_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "src").mkdir(parents=True, exist_ok=True)
        (work_dir / "docs").mkdir(parents=True, exist_ok=True)
        (work_dir / "data").mkdir(parents=True, exist_ok=True)
        iso_home.mkdir(parents=True, exist_ok=True)

        # Multi-format fixtures: Python, TypeScript, Markdown, JSONL, CSV, PDF
        py_file = work_dir / "src" / "rotator.py"
        py_file.write_text(
            'def rotate_wal_segment(segment_id: int) -> str:\n'
            '    return f"wal-{segment_id + 1:06d}.seg"\n\n'
            'def flush_and_rotate(segment_id: int) -> str:\n'
            '    return rotate_wal_segment(segment_id)\n',
            encoding="utf-8",
        )
        (work_dir / "src" / "auth.ts").write_text(
            "/** Handles JWT session refresh and bearer credential rotation. */\n"
            "export function renewSessionToken(userId: string): string {\n"
            "  return `jwt-refresh-${userId}`;\n"
            "}\n",
            encoding="utf-8",
        )
        (work_dir / "docs" / "failover.md").write_text(
            "# Failover Notes\n\n"
            "Leader election issues a quorum-fencing epoch token.\n\n"
            "See [runbook](runbook.md) for rotation steps.\n",
            encoding="utf-8",
        )
        (work_dir / "docs" / "runbook.md").write_text(
            "# Operations Runbook\n\n"
            "WAL rotation is implemented in `src/rotator.py`.\n",
            encoding="utf-8",
        )
        (work_dir / "data" / "events.jsonl").write_text(
            "\n".join([
                json.dumps({"service": "gateway", "status": "ok", "latency_ms": 12}),
                json.dumps({"service": "gateway", "status": "degraded", "latency_ms": 480}),
                json.dumps({"service": "auth", "status": "ok", "latency_ms": 19}),
            ]) + "\n",
            encoding="utf-8",
        )
        (work_dir / "data" / "metrics.csv").write_text(
            "region,p95_ms,errors\nus-east,24,0\nap-southeast,61,3\n",
            encoding="utf-8",
        )
        (work_dir / "docs" / "policy.pdf").write_bytes(
            build_minimal_pdf("Antigravity Local Retention Policy 42 Days")
        )

        # Tiny local reference corpus git repo for xerj_code_search
        ref_repo = temp_root / "ref-sample"
        ref_repo.mkdir(parents=True, exist_ok=True)
        (ref_repo / "LICENSE").write_text("MIT License\n", encoding="utf-8")
        (ref_repo / "pool.rs").write_text(
            "pub struct ConnectionPool {\n    pub max_idle: usize,\n}\n\n"
            "pub fn drain_idle_connections(pool: &ConnectionPool) -> usize {\n"
            "    pool.max_idle\n}\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "init", "-q"], cwd=ref_repo, check=True)
        subprocess.run(["git", "config", "user.email", "verify@xerj.local"], cwd=ref_repo, check=True)
        subprocess.run(["git", "config", "user.name", "XERJ Verify"], cwd=ref_repo, check=True)
        subprocess.run(["git", "add", "."], cwd=ref_repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=ref_repo, check=True)

        iso_code_home = iso_home / ".xerj-code"
        real_hf = Path.home() / ".cache" / "huggingface"
        if args.neural and real_hf.is_dir():
            iso_hf_parent = iso_home / ".cache"
            iso_hf_parent.mkdir(parents=True, exist_ok=True)
            iso_hf = iso_hf_parent / "huggingface"
            if not iso_hf.exists():
                try:
                    iso_hf.symlink_to(real_hf, target_is_directory=True)
                except OSError:
                    pass
        iso_env = os.environ.copy()
        iso_env["HOME"] = str(iso_home)
        iso_env["USERPROFILE"] = str(iso_home)
        iso_env["XERJ_CODE_HOME"] = str(iso_code_home)
        iso_env["XERJ_DISABLE_FEEDBACK"] = "true"

        print(f"==> Starting isolated XERJ node at {url} (--embed-mode {embed_mode})...")
        node_proc = subprocess.Popen(
            [
                xerj_bin,
                "--insecure",
                "--port",
                str(port),
                "--data-dir",
                str(data_dir),
                "--embed-mode",
                embed_mode,
            ],
            env=iso_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_node_up(url, timeout_s=120.0 if args.neural else 30.0)
        print(f" ok  Node UP at {url}")

        custom_prefix = "custom-agy-ws"
        idx_res = subprocess.run(
            [xerj_bin, "autoindex", str(work_dir), "--prefix", custom_prefix, "--url", url, "--yes"],
            env=iso_env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert idx_res.returncode == 0, f"autoindex failed:\n{idx_res.stdout}\n{idx_res.stderr}"
        print(f" ok  Autoindexed multi-format workspace under '{custom_prefix}'")

        for subcmd in [
            [xerj_bin, "corpus", "add", "--own", "sample-ref", ref_repo.as_uri()],
            [xerj_bin, "corpus", "index", "sample-ref", "--url", url],
        ]:
            cr = subprocess.run(subcmd, env=iso_env, capture_output=True, text=True, check=False)
            assert cr.returncode == 0, f"{subcmd} failed:\n{cr.stdout}\n{cr.stderr}"
        print(" ok  Indexed local reference corpus 'sample-ref'")

        if args.hub_online:
            print("==> Pulling signed Corpus Hub pack '12-factor-agents'...")
            for hub_cmd in [
                [xerj_bin, "hub", "sync", "--url", url],
                [xerj_bin, "hub", "pull", "12-factor-agents", "--url", url, "--quiet"],
            ]:
                hr = subprocess.run(hub_cmd, env=iso_env, capture_output=True, text=True, check=False)
                assert hr.returncode == 0, f"{hub_cmd} failed:\n{hr.stdout}\n{hr.stderr}"
            print(" ok  Signed Hub pack '12-factor-agents' pulled and verified")

        # Dense vector index for xerj_vector_search
        http_json(
            url,
            "/vec-verify",
            method="PUT",
            body={
                "mappings": {
                    "properties": {
                        "title": {"type": "text"},
                        "vec": {"type": "dense_vector", "dims": 3, "index": True, "similarity": "cosine"},
                    }
                }
            },
        )
        http_json(url, "/vec-verify/_doc/v1", method="PUT", body={"title": "alpha-node", "vec": [1.0, 0.0, 0.0]})
        http_json(url, "/vec-verify/_doc/v2", method="PUT", body={"title": "beta-node", "vec": [0.0, 1.0, 0.0]})
        http_json(url, "/vec-verify/_refresh", method="POST", body={})

        print("==> Exercising all 25 MCP tools + local judge over stdio JSON-RPC...")
        mcp = McpClient(
            xerj_bin,
            url,
            env_extra={"HOME": str(iso_home), "USERPROFILE": str(iso_home), "XERJ_CODE_HOME": str(iso_code_home)},
        )
        tool_list = [t["name"] for t in mcp.rpc("tools/list")["result"]["tools"]]
        assert len(tool_list) >= 25, f"Expected >=25 tools, got {len(tool_list)}: {tool_list}"

        timings: dict[str, list[float]] = {}

        def record(name: str, ms: float) -> None:
            timings.setdefault(name, []).append(round(ms, 2))

        _, status_txt, ms = mcp.call("xerj_status")
        record("xerj_status", ms)
        assert "is UP" in status_txt

        _, map_txt, ms = mcp.call("xerj_map", {"index": f"{custom_prefix}-*"})
        record("xerj_map", ms)
        assert f"{custom_prefix}-docs" in map_txt

        _, budget_txt, ms = mcp.call("xerj_index_budget", {"path": str(work_dir), "prefix": "budget-test"})
        record("xerj_index_budget", ms)
        assert '"xerj": "autoindex-budget"' in budget_txt

        _, def_txt, ms = mcp.call("xerj_def", {"symbol": "rotate_wal_segment", "prefix": custom_prefix})
        record("xerj_def", ms)
        assert "rotator.py" in def_txt and "rotate_wal_segment" in def_txt

        _, ref_txt, ms = mcp.call("xerj_references", {"symbol": "rotate_wal_segment", "prefix": custom_prefix})
        record("xerj_references", ms)
        assert "flush_and_rotate" in ref_txt

        _, srch_md, ms = mcp.call("xerj_search", {"prefix": custom_prefix, "query": "quorum-fencing epoch token"})
        record("xerj_search", ms)
        assert "quorum-fencing" in srch_md

        # Local lexical judge verification (zero external API keys)
        _, srch_judge, ms = mcp.call(
            "xerj_search",
            {"prefix": custom_prefix, "query": "quorum-fencing epoch token", "judge": True},
        )
        record("xerj_search_judge", ms)
        judge_obj = json.loads(srch_judge)
        assert judge_obj.get("_judged", {}).get("scorer") == "lexical" or "_p_relevant" in srch_judge, srch_judge

        _, srch_pdf, ms = mcp.call("xerj_search", {"prefix": custom_prefix, "query": "Retention Policy 42 Days"})
        record("xerj_search_pdf", ms)
        assert "policy.pdf" in srch_pdf, f"PDF hit missing: {srch_pdf}"

        _, srch_data, ms = mcp.call("xerj_search", {"prefix": custom_prefix, "query": "degraded"})
        record("xerj_search_jsonl", ms)
        assert "events.jsonl" in srch_data, f"JSONL hit missing: {srch_data}"

        _, srch_csv, ms = mcp.call(
            "xerj_search",
            {"prefix": custom_prefix, "query": {"term": {"region": "ap-southeast"}}},
        )
        record("xerj_search_csv", ms)
        assert "ap-southeast" in srch_csv, f"CSV hit missing: {srch_csv}"

        sem_query = "token expiration renewal" if args.neural else "bearer credential rotation"
        _, sem_txt, ms = mcp.call(
            "xerj_semantic_search",
            {"index": f"{custom_prefix}-docs", "field": "body", "query": sem_query},
        )
        record("xerj_semantic_search", ms)
        assert "auth.ts" in sem_txt, f"Semantic search missed auth.ts for '{sem_query}': {sem_txt}"

        _, hyb_txt, ms = mcp.call(
            "xerj_hybrid_search",
            {
                "index": f"{custom_prefix}-docs",
                "queries": [
                    {"query": {"match": {"body": "quorum-fencing"}}},
                    {"query": {"semantic": {"field": "body", "query": sem_query}}},
                ],
            },
        )
        record("xerj_hybrid_search", ms)
        assert "failover.md" in hyb_txt or "auth.ts" in hyb_txt

        _, vec_txt, ms = mcp.call(
            "xerj_vector_search",
            {"index": "vec-verify", "field": "vec", "query_vector": [0.95, 0.05, 0.0], "k": 1},
        )
        record("xerj_vector_search", ms)
        assert "alpha-node" in vec_txt

        _, batch_txt, ms = mcp.call(
            "xerj_batch_search",
            {
                "prefix": custom_prefix,
                "queries": [
                    {"key": "q1", "query": "epoch token"},
                    {"key": "q2", "query": "renewSessionToken"},
                ],
            },
        )
        record("xerj_batch_search", ms)
        assert "q1" in batch_txt and "q2" in batch_txt

        _, plan_txt, ms = mcp.call(
            "xerj_plan",
            {"index": f"{custom_prefix}-docs", "prompt": "documents with language typescript"},
        )
        record("xerj_plan", ms)
        assert "typescript" in plan_txt

        plan_err, plan_err_txt, _ = mcp.call(
            "xerj_plan",
            {"index": f"{custom_prefix}-docs", "prompt": "rows where nonexistent_xyz_col > 99"},
            allow_error=True,
        )
        assert plan_err or "422" in plan_err_txt or "unresolved" in plan_err_txt.lower()

        _, _, ms = mcp.call(
            "xerj_memory_store",
            {"namespace": "agy-e2e-mem", "text": "Antigravity SessionStart uses injectSteps protojson"},
        )
        record("xerj_memory_store", ms)
        _, mem_txt, ms = mcp.call(
            "xerj_memory_recall",
            {"namespace": "agy-e2e-mem", "query": "injectSteps protojson", "hybrid": True},
        )
        record("xerj_memory_recall", ms)
        assert "injectSteps" in mem_txt

        _, brain_ov, ms = mcp.call("xerj_brain_overview", {"brain": "workspace"})
        record("xerj_brain_overview", ms)
        assert '"exists":true' in brain_ov or '"exists": true' in brain_ov

        search_parsed = json.loads(srch_md)
        docs_hits = search_parsed.get("hits", {}).get("hits", [])
        src_id = docs_hits[0]["_id"] if docs_hits else "node-a"
        dst_id = "manual-target-node"
        _, link_txt, ms = mcp.call(
            "xerj_brain_link",
            {
                "brain": "workspace",
                "src": src_id,
                "dst": dst_id,
                "type": "references",
                "evidence": {"quote": "quorum-fencing epoch token", "source": "docs/failover.md", "offset": 0},
            },
        )
        record("xerj_brain_link", ms)
        link_obj = json.loads(link_txt)
        edge_id = link_obj["edge_id"]

        _, ego_txt, ms = mcp.call("xerj_brain_ego", {"brain": "workspace", "node": src_id, "hops": 1})
        record("xerj_brain_ego", ms)
        assert edge_id in ego_txt

        _, unlink_txt, ms = mcp.call("xerj_brain_unlink", {"brain": "workspace", "edge_id": edge_id})
        record("xerj_brain_unlink", ms)
        assert "invalid_at" in unlink_txt or "retired" in unlink_txt or edge_id in unlink_txt

        _, src_txt, ms = mcp.call("xerj_sources", {"action": "list"})
        record("xerj_sources", ms)
        assert '"sources":[]' in src_txt or '"sources": []' in src_txt

        _, code_txt, ms = mcp.call(
            "xerj_code_search",
            {"corpus": "sample-ref", "query": "drain_idle_connections"},
        )
        record("xerj_code_search", ms)
        assert "pool.rs" in code_txt

        if args.hub_online:
            _, hf_txt, ms = mcp.call("xerj_hub_find", {"question": "twelve factor agent prompts"})
            record("xerj_hub_find", ms)
            assert "12-factor-agents" in hf_txt, f"Hub find missed 12-factor-agents: {hf_txt}"

            _, ha_txt, ms = mcp.call(
                "xerj_hub_ask",
                {"corpus": "12-factor-agents", "question": "own your prompts"},
            )
            record("xerj_hub_ask", ms)
            assert "12-factor-agents" in ha_txt and "Apache-2.0" in ha_txt, f"Hub ask unexpected: {ha_txt}"

            _, hd_txt, ms = mcp.call(
                "xerj_hub_def",
                {"slug": "12-factor-agents", "symbol": "Factor"},
                allow_error=True,
            )
            record("xerj_hub_def", ms)
            assert len(hd_txt.strip()) > 0
        else:
            for hub_tool, hub_args in [
                ("xerj_hub_find", {"question": "http router"}),
                ("xerj_hub_ask", {"question": "http router"}),
                ("xerj_hub_def", {"slug": "tokio", "symbol": "spawn"}),
            ]:
                _, hub_txt, ms = mcp.call(hub_tool, hub_args, allow_error=True)
                record(hub_tool, ms)
                assert len(hub_txt.strip()) > 0

        _, fr_txt, ms = mcp.call(
            "xerj_field_report",
            {
                "agent": "antigravity-e2e",
                "used_for": "E2E plugin verification",
                "verdict": "passed",
                "confirm": False,
            },
        )
        record("xerj_field_report", ms)
        assert "antigravity-e2e" in fr_txt

        _, cf_txt, ms = mcp.call(
            "xerj_corpus_feedback",
            {"corpus": "sample-ref", "usefulness": 5, "found": "yes", "confirm": False},
        )
        record("xerj_corpus_feedback", ms)
        assert "sample-ref" in cf_txt or "feedback" in cf_txt.lower()

        # Live index_stale reanchoring proof (bump mtime +5s for sub-second Linux runners)
        py_file.write_text("\n\n\n\n\n" + py_file.read_text(encoding="utf-8"), encoding="utf-8")
        future_ts = time.time() + 5.0
        os.utime(py_file, (future_ts, future_ts))
        _, stale_def_txt, ms = mcp.call("xerj_def", {"symbol": "rotate_wal_segment", "prefix": custom_prefix})
        record("xerj_def_stale_reanchor", ms)
        stale_obj = json.loads(stale_def_txt)
        hints = stale_obj.get("_xerj", {}).get("hints", [])
        assert any(h.get("code") == "index_stale" for h in hints), f"Expected index_stale hint: {stale_obj}"
        reanchored = any(
            h.get("reanchored") is True
            and h.get("indexed_line") == 1
            and h.get("_source", {}).get("line") == 6
            for h in stale_obj["hits"]["hits"]
        )
        assert reanchored, f"Expected reanchored=true on moved symbol: {stale_obj}"

        # SessionStart Hook Matrix (before deleting custom_prefix)
        print("==> Testing SessionStart hook state matrix & polyglot launcher...")
        hook_py = plugin_dir / "hooks" / "session_start.py"
        launcher = plugin_dir / "hooks" / "run_session_start.cmd"

        bin_path_env = f"{Path(xerj_bin).resolve().parent}{os.pathsep}{os.environ.get('PATH', '')}"
        hook_custom, ms_warm = run_hook(
            hook_py,
            {"workspacePaths": [str(work_dir)], "cwd": str(work_dir), "hookEventName": "SessionStart"},
            env_extra={"PATH": bin_path_env, "XERJ_URL": url, "XERJ_DATA_DIR": str(data_dir), "XERJ_EMBED_MODE": embed_mode},
        )
        record("session_start_warm", ms_warm)
        msg_custom = hook_custom["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert custom_prefix in msg_custom, f"Expected custom prefix '{custom_prefix}' reused, got: {msg_custom}"

        hook_poly, ms_poly = run_hook(
            hook_py,
            {"workspacePaths": [str(work_dir)], "cwd": str(work_dir), "hookEventName": "SessionStart"},
            env_extra={"PATH": bin_path_env, "XERJ_URL": url, "XERJ_DATA_DIR": str(data_dir), "XERJ_EMBED_MODE": embed_mode},
            via_launcher=launcher,
        )
        record("session_start_polyglot", ms_poly)
        assert custom_prefix in hook_poly["injectSteps"][0]["systemMessage"]["systemMessage"]

        rem_err, _, _ = mcp.call("xerj_autoindex_remove", {"prefix": custom_prefix, "confirm": False}, allow_error=True)
        assert rem_err, "Expected confirm=false to be refused"
        _, rem_ok, ms = mcp.call("xerj_autoindex_remove", {"prefix": custom_prefix, "confirm": True})
        record("xerj_autoindex_remove", ms)
        assert '"deleted": true' in rem_ok or '"deleted":true' in rem_ok

        # Postgres CDC check if DSN provided
        pg_result = None
        if args.postgres_url:
            print(f"==> Testing live Postgres CDC via xerj_sources on {args.postgres_table}...")
            pg_result = verify_postgres_cdc(mcp, args.postgres_url, args.postgres_password_env, args.postgres_table)
            print(f" ok  Postgres CDC passed ({pg_result})")

        hook_nobin, _ = run_hook(
            hook_py,
            {"workspacePaths": [str(work_dir)], "cwd": str(work_dir), "hookEventName": "SessionStart"},
            env_extra={"PATH": "", "LOCALAPPDATA": str(temp_root / "nope"), "HOME": str(iso_home)},
        )
        assert "not found" in hook_nobin["injectSteps"][0]["systemMessage"]["systemMessage"]

        opt_out_ws = temp_root / "opt-out-ws"
        opt_out_ws.mkdir()
        (opt_out_ws / ".xerj-no-autoindex").write_text("", encoding="utf-8")
        (opt_out_ws / "a.py").write_text("x = 1\n", encoding="utf-8")
        hook_optout, _ = run_hook(
            hook_py,
            {"workspacePaths": [str(opt_out_ws)], "cwd": str(opt_out_ws), "hookEventName": "SessionStart"},
            env_extra={"PATH": bin_path_env, "XERJ_URL": url, "XERJ_DATA_DIR": str(data_dir)},
        )
        assert "background auto-indexing started" not in hook_optout["injectSteps"][0]["systemMessage"]["systemMessage"]

        auth_port = pick_free_port(port + 10)
        auth_url = f"http://127.0.0.1:{auth_port}"
        auth_data = temp_root / "auth-data"
        auth_data.mkdir()
        auth_proc = subprocess.Popen(
            [xerj_bin, "--port", str(auth_port), "--data-dir", str(auth_data), "--embed-mode", "lexical"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_node_up(auth_url, auth=None, timeout_s=25.0)
        admin_key = (auth_data / "admin.key").read_text(encoding="utf-8").strip()
        assert len(admin_key) > 0, "admin.key was not generated on secure loopback node"
        auth_home = temp_root / "auth-home"
        auth_home.mkdir()
        auth_env = {**os.environ, "HOME": str(auth_home), "USERPROFILE": str(auth_home), "XERJ_DISABLE_FEEDBACK": "true"}
        subprocess.run(
            [
                xerj_bin,
                "autoindex",
                str(work_dir),
                "--prefix",
                "auth-custom",
                "--url",
                auth_url,
                "--api-key",
                admin_key,
                "--yes",
            ],
            env=auth_env,
            check=True,
            capture_output=True,
        )
        hook_auth, _ = run_hook(
            hook_py,
            {"workspacePaths": [str(work_dir)], "cwd": str(work_dir), "hookEventName": "SessionStart"},
            env_extra={"PATH": bin_path_env, "XERJ_URL": auth_url, "XERJ_DATA_DIR": str(auth_data), "XERJ_EMBED_MODE": "lexical"},
        )
        msg_auth = hook_auth["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert "auth-custom" in msg_auth, f"Authenticated admin.key prefix check failed: {msg_auth}"

        # Proxy embeddings + external rerank wire verification
        print("==> Testing --embed-mode proxy + [rerank] wire stage (loopback stub)...")
        proxy_result = verify_proxy_and_rerank(xerj_bin, temp_root, pick_free_port(port + 20))
        print(f" ok  Proxy embeddings + rerank passed ({proxy_result})")

        # Optional XERJ Query-1 verification
        query1_result = None
        if args.with_model is not None:
            model_dir = Path(args.with_model) if args.with_model else default_model_dir()
            print(f"==> Testing XERJ Query-1 (/_facts + xerj_facts_ask) with model at {model_dir}...")
            query1_result = verify_query1_facts(xerj_bin, model_dir, temp_root, pick_free_port(port + 30))
            print(f" ok  XERJ Query-1 passed ({query1_result})")

        total_raw_bytes = sum(p.stat().st_size for p in work_dir.rglob("*") if p.is_file())
        def_bytes = len(def_txt.encode("utf-8"))
        summary = {
            "xerj_version": subprocess.check_output([xerj_bin, "--version"], text=True).strip(),
            "embed_mode": embed_mode,
            "tools_available": query1_result["tools_count"] if query1_result else len(tool_list),
            "tools_verified": 26 if query1_result else 25,
            "contract": contract_summary,
            "hub_online": bool(args.hub_online),
            "proxy_and_rerank": proxy_result,
            "query1_facts": query1_result,
            "postgres_cdc": pg_result,
            "latencies_ms": {
                k: {
                    "min": min(v),
                    "p50": round(statistics.median(v), 2),
                    "max": max(v),
                }
                for k, v in timings.items()
            },
            "payload_efficiency": {
                "workspace_raw_bytes": total_raw_bytes,
                "xerj_def_response_bytes": def_bytes,
                "reduction_factor": round(total_raw_bytes / max(def_bytes, 1), 2),
            },
        }
        if args.json_out:
            Path(args.json_out).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        if args.benchmark:
            print("==> Benchmark receipt:")
            print(json.dumps(summary, indent=2))
        return summary
    finally:
        if mcp is not None:
            mcp.close()
        for proc in (node_proc, auth_proc):
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except Exception:
                    proc.kill()
        shutil.rmtree(temp_root, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="E2E verification for XERJ native Antigravity plugin")
    parser.add_argument("--binary", help="Explicit path to xerj binary")
    parser.add_argument("--port", type=int, default=9299, help="Preferred test node port")
    parser.add_argument("--validate-installed", action="store_true", help="Validate ~/.gemini/config/plugins/xerj")
    parser.add_argument("--neural", action="store_true", help="Test with --embed-mode neural (BERT all-MiniLM-L6-v2)")
    parser.add_argument("--hub-online", action="store_true", help="Pull 12-factor-agents from Hub and test xerj_hub_*")
    parser.add_argument("--with-model", nargs="?", const="", default=None, help="Verify XERJ Query-1 with model dir")
    parser.add_argument("--postgres-url", default="", help="Postgres DSN for live CDC xerj_sources verification")
    parser.add_argument("--postgres-password-env", default="PGVERIFY_PW", help="Env var holding Postgres password")
    parser.add_argument("--postgres-table", default="public.orders", help="Table for live Postgres CDC test")
    parser.add_argument("--benchmark", action="store_true", help="Print latency and payload-reduction benchmark JSON")
    parser.add_argument("--json-out", help="Write JSON verification receipt to path")
    args = parser.parse_args()
    run_verification(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
