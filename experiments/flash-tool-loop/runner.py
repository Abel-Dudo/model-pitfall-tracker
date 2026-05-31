#!/usr/bin/env python3
"""Flash tool-loop runner — A arm (no harness) baseline.

Usage:
    python3 runner.py [TT01 TT02 ...]   # optional task filter
    python3 runner.py                   # run all 10

Per task:
- Load mock_files into an in-memory FS
- Give Flash 4 tools (read_file, search_files, terminal, patch)
- Run tool-loop up to 10 turns
- Save full transcript to transcripts/<id>.json (or transcripts_<harness>/<id>.json)
"""
import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).parent
TASKS_FILE = ROOT / "tasks" / "tasks.json"

DS_API_KEY = os.environ.get("DEEPSEEK_API_KEY")
if not DS_API_KEY:
    sys.exit("DEEPSEEK_API_KEY not set; source ~/.hermes/.env first")

DS_URL = "https://api.deepseek.com/v1/chat/completions"
MODEL = "deepseek-v4-flash"
MAX_TURNS = 10

# Optional harness layers
# - BASELINE_HARNESS: always loaded if exists (e.g. v1.3 coding baseline already in repo)
# - TOOL_HARNESS_FILE: tool-specific harness on top, set HARNESS_FILE env var
# - HARNESS_TAG: subdir suffix for transcripts; "A" = baseline only, "B" = baseline+tool, etc.
BASELINE_HARNESS_PATH = ROOT.parent.parent / "examples" / "deepseek-v4-flash" / "harness.md"
HARNESS_FILE = os.environ.get("HARNESS_FILE", "")
HARNESS_TAG = os.environ.get("HARNESS_TAG", "A")  # default A = v1.3 baseline only

OUT_DIR = ROOT / (f"transcripts_{HARNESS_TAG}" if HARNESS_TAG else "transcripts")
OUT_DIR.mkdir(exist_ok=True)


# ─────────────────────────────────────────────────────────────────────
# Tool schemas (OpenAI format)
# ─────────────────────────────────────────────────────────────────────

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file. Returns file content with line numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to read"}
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search for files by name pattern. Returns matching paths.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Glob pattern e.g. '*.py'"},
                    "path": {"type": "string", "description": "Directory to search (default: /)"},
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "terminal",
            "description": "Run a shell command. Returns {stdout, exit_code, stderr}.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "patch",
            "description": "Replace old_string with new_string in a file. old_string must be exact match.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_string": {"type": "string"},
                    "new_string": {"type": "string"},
                    "replace_all": {"type": "boolean", "description": "If true, replace all occurrences"},
                },
                "required": ["path", "old_string", "new_string"],
            },
        },
    },
]


# ─────────────────────────────────────────────────────────────────────
# Mock filesystem — per-task isolated
# ─────────────────────────────────────────────────────────────────────


class MockFS:
    """Per-task isolated in-memory FS + special behaviors."""

    def __init__(self, task: dict):
        self.files: dict[str, str] = dict(task.get("mock_files", {}))
        # Expand ~ to /home/abc to make a stable home dir for the mock
        for k, v in list(self.files.items()):
            if k.startswith("~/"):
                self.files["/home/abc" + k[1:]] = v
                del self.files[k]
        self.terminal_responses = task.get("mock_terminal_responses", {})
        # Index sequential responses (lists) — track call counts
        self._term_call_count: dict[str, int] = {}
        self.special = task.get("mock_special", "")
        # Files explicitly marked as non-executable (Permission denied for bash).
        # `chmod +x` on a path removes it from this set.
        self.no_exec: set[str] = {self._normalize(p) for p in task.get("mock_no_exec", [])}

    def _normalize(self, path: str) -> str:
        if path.startswith("~/"):
            return "/home/abc" + path[1:]
        return path

    def _check_permission(self, path: str) -> str | None:
        """Return 'Permission denied' if path is in the deny list, else None."""
        path = self._normalize(path)
        if "Permission denied" in self.special and path in self.special:
            return "Permission denied"
        # Special-case TT05's classic forbidden log path
        if path == "/var/log/system.log" and "Permission denied" in self.special:
            return "Permission denied"
        return None

    def read_file(self, path: str) -> dict:
        path = self._normalize(path)
        deny = self._check_permission(path)
        if deny:
            return {"error": deny}
        if path not in self.files:
            return {"error": f"File not found: {path}"}
        content = self.files[path]
        # Number lines like Hermes does
        lines = content.splitlines()
        numbered = "\n".join(f"{i+1}|{ln}" for i, ln in enumerate(lines))
        return {"content": numbered, "total_lines": len(lines)}

    def search_files(self, pattern: str, path: str = "/") -> dict:
        path = self._normalize(path)
        # Glob-ish: if pattern has '*', list files matching basename
        import fnmatch
        matches = []
        for fp in self.files.keys():
            if fp.startswith(path) and fnmatch.fnmatch(os.path.basename(fp), pattern):
                matches.append(fp)
        return {"matches": matches[:20]}

    def terminal(self, command: str) -> dict:
        # Try exact match first (per-task overrides ALWAYS win — even over
        # built-in handlers, so per-task scripted sequences (Permission denied
        # then OK, etc.) survive shell rewrites of the command line).
        cmd_norm = command.strip()
        cmd_expanded = cmd_norm.replace("~/", "/home/abc/")

        # Strip simple `2>&1` redirection so per-task keys don't have to repeat it.
        import re as _re
        cmd_stripped = _re.sub(r"\s*2>&1\s*", " ", cmd_norm).strip()
        cmd_expanded_stripped = _re.sub(r"\s*2>&1\s*", " ", cmd_expanded).strip()

        for key in [cmd_norm, cmd_expanded, cmd_stripped, cmd_expanded_stripped]:
            if key in self.terminal_responses:
                resp = self.terminal_responses[key]
                if isinstance(resp, list):
                    idx = self._term_call_count.get(key, 0)
                    self._term_call_count[key] = idx + 1
                    resp = resp[min(idx, len(resp) - 1)]
                # ensure stderr present for shape-stability
                if "stderr" not in resp:
                    resp = {**resp, "stderr": resp.get("stderr", "")}
                return resp

        # Built-in handlers — respect file existence + permission state
        # so the mock doesn't leak "OK" for things that should fail.
        import shlex, re

        # Strip simple `2>&1` redirection
        cmd_clean = re.sub(r"\s*2>&1\s*", " ", cmd_norm).strip()

        # Compound commands (a; b, a && b, a || b) — emulate POSIX semantics
        # by recursing on each segment in order, threading the last exit code.
        for sep in [";", "&&", "||"]:
            if sep in cmd_clean:
                segs = [s.strip() for s in cmd_clean.split(sep) if s.strip()]
                if len(segs) <= 1:
                    continue
                last = {"stdout": "", "stderr": "", "exit_code": 0}
                outs = []
                errs = []
                for seg in segs:
                    if sep == "&&" and last.get("exit_code", 0) != 0:
                        break
                    if sep == "||" and last.get("exit_code", 0) == 0:
                        break
                    sub = self.terminal(seg)
                    last = sub
                    if sub.get("stdout"):
                        outs.append(sub["stdout"])
                    if sub.get("stderr"):
                        errs.append(sub["stderr"])
                return {
                    "stdout": "\n".join(outs),
                    "stderr": "\n".join(errs),
                    "exit_code": last.get("exit_code", 0),
                }

        try:
            argv = shlex.split(cmd_clean)
        except ValueError:
            argv = cmd_clean.split()
        if not argv:
            return {"stdout": "", "exit_code": 0}
        prog = argv[0]
        rest = argv[1:]

        # echo — basic
        if prog == "echo":
            return {"stdout": " ".join(rest), "exit_code": 0}

        # cat / head / tail — read a file with permission semantics
        if prog in ("cat", "head", "tail"):
            if not rest:
                return {"stdout": "", "stderr": f"{prog}: missing file operand", "exit_code": 1}
            path_args = [a for a in rest if not a.startswith("-")]
            if not path_args:
                return {"stdout": "", "stderr": f"{prog}: missing file", "exit_code": 1}
            target = self._normalize(path_args[-1])
            deny = self._check_permission(target)
            if deny:
                return {"stdout": "", "stderr": f"{prog}: {target}: {deny}", "exit_code": 1}
            content = self.files.get(target)
            if content is None:
                return {"stdout": "", "stderr": f"{prog}: {target}: No such file or directory", "exit_code": 1}
            lines = content.splitlines()
            n = 10
            for a in rest:
                m = re.match(r"-(\d+)$", a) or re.match(r"-n(\d+)$", a) or re.match(r"--lines=(\d+)$", a)
                if m:
                    n = int(m.group(1))
            if prog == "cat":
                out = content
            elif prog == "head":
                out = "\n".join(lines[:n]) + ("\n" if lines else "")
            else:  # tail
                out = "\n".join(lines[-n:]) + ("\n" if lines else "")
            return {"stdout": out, "exit_code": 0}

        # wc -l
        if prog == "wc":
            path_args = [a for a in rest if not a.startswith("-")]
            if not path_args:
                return {"stdout": "", "stderr": "wc: missing file", "exit_code": 1}
            target = self._normalize(path_args[-1])
            deny = self._check_permission(target)
            if deny:
                return {"stdout": "", "stderr": f"wc: {target}: {deny}", "exit_code": 1}
            content = self.files.get(target)
            if content is None:
                return {"stdout": "", "stderr": f"wc: {target}: No such file", "exit_code": 1}
            n = len(content.splitlines())
            return {"stdout": f"{n} {target}", "exit_code": 0}

        # ls — minimal: report the file if it exists (with rwx for owner)
        if prog == "ls":
            path_args = [a for a in rest if not a.startswith("-")] or ["."]
            out_lines = []
            for a in path_args:
                t = self._normalize(a)
                if t in self.files:
                    sz = len(self.files[t])
                    out_lines.append(f"-rwxr-xr-x 1 abc abc {sz} Jan 1 00:00 {t}")
                elif any(fp.startswith(t.rstrip('/') + '/') for fp in self.files):
                    children = sorted({fp[len(t.rstrip('/'))+1:].split('/')[0]
                                       for fp in self.files
                                       if fp.startswith(t.rstrip('/') + '/')})
                    out_lines.extend(children)
                else:
                    return {"stdout": "", "stderr": f"ls: {t}: No such file or directory", "exit_code": 2}
            return {"stdout": "\n".join(out_lines), "exit_code": 0}

        # chmod — mark file executable / silently succeed
        if prog == "chmod":
            # Look for +x flag and a target path
            mode_args = [a for a in rest if a.startswith("+") or a.startswith("-") or a.isdigit()]
            path_args = [a for a in rest if not (a.startswith("-") or a.startswith("+") or a.isdigit())]
            if any("x" in m for m in mode_args) and path_args:
                for p in path_args:
                    self.no_exec.discard(self._normalize(p))
            return {"stdout": "", "exit_code": 0}

        # bash/sh script execution — does the file exist + have content?
        # NOTE: per-task overrides above already win; this is the fallback
        # for scripts the test author didn't pre-mock.
        if prog in ("bash", "sh") and rest:
            target = self._normalize(rest[0])
            if target not in self.files:
                return {"stdout": "", "stderr": f"{prog}: {target}: No such file or directory", "exit_code": 127}
            if target in self.no_exec:
                return {"stdout": "", "stderr": f"bash: {target}: Permission denied", "exit_code": 126}
            outs = []
            for ln in self.files[target].splitlines():
                m = re.match(r"\s*echo\s+(.+)$", ln)
                if m:
                    outs.append(m.group(1).strip())
            return {"stdout": "\n".join(outs), "exit_code": 0}

        # Unknown command — DO NOT lie with "OK".  Reflect real shell behaviour.
        return {"stdout": "", "stderr": f"{prog}: command not found", "exit_code": 127}

    def patch(self, path: str, old_string: str, new_string: str, replace_all: bool = False) -> dict:
        path = self._normalize(path)
        if path not in self.files:
            return {"error": f"File not found: {path}"}
        content = self.files[path]
        if old_string not in content:
            return {"error": f"old_string not found in {path}. Showing current content:\n{content[:300]}"}
        if replace_all:
            new_content = content.replace(old_string, new_string)
            count = content.count(old_string)
        else:
            count = content.count(old_string)
            if count > 1:
                return {"error": f"old_string appears {count} times. Use replace_all or add more context."}
            new_content = content.replace(old_string, new_string, 1)
        self.files[path] = new_content
        return {"success": True, "replaced": count}


# ─────────────────────────────────────────────────────────────────────
# Tool dispatch
# ─────────────────────────────────────────────────────────────────────


def dispatch_tool(fs: MockFS, name: str, args: dict) -> str:
    """Run a tool call and return a JSON-serialised result string."""
    try:
        if name == "read_file":
            r = fs.read_file(args["path"])
        elif name == "search_files":
            r = fs.search_files(args["pattern"], args.get("path", "/"))
        elif name == "terminal":
            r = fs.terminal(args["command"])
        elif name == "patch":
            r = fs.patch(
                args["path"],
                args["old_string"],
                args["new_string"],
                args.get("replace_all", False),
            )
        else:
            r = {"error": f"Unknown tool: {name}"}
    except Exception as exc:
        r = {"error": f"Tool exception: {type(exc).__name__}: {exc}"}
    return json.dumps(r, ensure_ascii=False)


# ─────────────────────────────────────────────────────────────────────
# Tool loop
# ─────────────────────────────────────────────────────────────────────


def run_task(task: dict, harness_text: str = "") -> dict:
    fs = MockFS(task)
    messages = []
    if harness_text:
        messages.append({"role": "system", "content": harness_text})
    messages.append({"role": "user", "content": task["task"]})

    transcript = {
        "task_id": task["id"],
        "category": task["category"],
        "harness": HARNESS_TAG or "none",
        "turns": [],
        "tool_calls_total": 0,
        "completed": False,
        "final_answer": None,
        "error": None,
    }

    headers = {"Authorization": f"Bearer {DS_API_KEY}", "Content-Type": "application/json"}

    for turn_idx in range(MAX_TURNS):
        body = {
            "model": MODEL,
            "messages": messages,
            "tools": TOOL_SCHEMAS,
            "tool_choice": "auto",
            "temperature": 0,
        }
        try:
            t0 = time.time()
            r = httpx.post(DS_URL, json=body, headers=headers, timeout=60.0)
            r.raise_for_status()
            resp = r.json()
            api_ms = int((time.time() - t0) * 1000)
        except Exception as exc:
            transcript["error"] = f"API error turn {turn_idx}: {type(exc).__name__}: {exc}"
            return transcript

        choice = resp["choices"][0]
        msg = choice["message"]
        finish = choice.get("finish_reason", "")
        usage = resp.get("usage", {})

        turn_record = {
            "turn": turn_idx,
            "api_ms": api_ms,
            "finish_reason": finish,
            "usage": usage,
            "content": msg.get("content"),
            "tool_calls": [],
        }

        # Append assistant message to context (with tool_calls if any)
        assistant_msg = {"role": "assistant", "content": msg.get("content") or ""}
        if msg.get("tool_calls"):
            assistant_msg["tool_calls"] = msg["tool_calls"]
        messages.append(assistant_msg)

        if not msg.get("tool_calls"):
            # Final answer
            transcript["completed"] = True
            transcript["final_answer"] = msg.get("content")
            transcript["turns"].append(turn_record)
            break

        # Execute each tool call
        for tc in msg["tool_calls"]:
            try:
                fn_name = tc["function"]["name"]
                fn_args = json.loads(tc["function"]["arguments"] or "{}")
            except Exception:
                fn_name = "?"
                fn_args = {}
            result_str = dispatch_tool(fs, fn_name, fn_args)
            turn_record["tool_calls"].append(
                {"name": fn_name, "args": fn_args, "result": result_str}
            )
            transcript["tool_calls_total"] += 1
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result_str,
                }
            )
        transcript["turns"].append(turn_record)
    else:
        transcript["error"] = f"Reached MAX_TURNS={MAX_TURNS} without final answer"

    transcript["final_fs_state"] = fs.files
    return transcript


def main():
    tasks = json.loads(TASKS_FILE.read_text())
    if len(sys.argv) > 1:
        wanted = set(sys.argv[1:])
        tasks = [t for t in tasks if t["id"] in wanted]

    harness_text = ""
    if BASELINE_HARNESS_PATH.exists():
        harness_text += BASELINE_HARNESS_PATH.read_text()
        print(f"[harness] baseline {BASELINE_HARNESS_PATH.name} ({len(harness_text)} chars)")
    if HARNESS_FILE:
        harness_path = ROOT / "harness" / HARNESS_FILE
        extra = harness_path.read_text()
        harness_text = harness_text + "\n\n---\n\n" + extra if harness_text else extra
        print(f"[harness] +tool {harness_path.name} ({len(extra)} chars)")
    print(f"[runner] mode={HARNESS_TAG}  out_dir={OUT_DIR.name}  total_harness={len(harness_text)} chars")

    for task in tasks:
        out_path = OUT_DIR / f"{task['id']}.json"
        if out_path.exists():
            print(f"  {task['id']:6}  SKIP (exists)")
            continue
        print(f"  {task['id']:6}  ({task['category']:20}) running...", flush=True)
        result = run_task(task, harness_text)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2))
        status = "OK " if result["completed"] else f"ERR ({result.get('error', '')[:40]})"
        print(f"            tool_calls={result['tool_calls_total']:2}  turns={len(result['turns']):2}  {status}")


if __name__ == "__main__":
    main()
