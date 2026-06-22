#!/usr/bin/env python3
"""Run gemini-agent-bridge with bounded, JSON-only defaults."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any
SENSITIVE_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
}
SENSITIVE_PARTS = {
    ".git",
    ".ssh",
    ".aws",
    ".azure",
    ".gcp",
    "credentials",
    "secrets",
    "private_keys",
}
VALID_MODES = ("review", "plan", "diagnose", "analyze", "summarize", "compare")
BROAD_INCLUDE_PATTERNS = {"*", "*.*", "**", "**/*", "**/*.*", "./**/*", ".\\**\\*"}
MAX_INCLUDE_MATCHES_WITHOUT_APPROVAL = 50


def _configure_utf8_stdio() -> None:
    """Prefer UTF-8 for wrapper JSON output on Windows cp932 consoles."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def _json_dump(data: dict[str, Any]) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _bridge_repo() -> Path:
    configured = os.environ.get("GEMINI_BRIDGE_REPO")
    if not configured:
        raise ValueError("GEMINI_BRIDGE_REPO must be set to the local gemini-agent-bridge checkout.")
    repo = Path(configured).expanduser()
    if not repo.is_absolute():
        raise ValueError("GEMINI_BRIDGE_REPO must be an absolute path.")
    return repo.resolve()


def _is_relative_to(path: Path, base: Path) -> bool:
    try:
        path.relative_to(base)
    except ValueError:
        return False
    return True


def _is_sensitive_path(value: str) -> bool:
    normalized = value.replace("\\", "/").strip("/")
    parts = [part.lower() for part in normalized.split("/") if part]
    if not parts:
        return False
    if parts[-1] in SENSITIVE_NAMES:
        return True
    return any(part in SENSITIVE_PARTS for part in parts)


def _pattern_may_match_sensitive(value: str) -> bool:
    normalized = value.replace("\\", "/").strip("/")
    parts = [part.lower() for part in normalized.split("/") if part]
    for part in parts:
        if part in SENSITIVE_PARTS:
            return True
        if any(fnmatch.fnmatchcase(name, part) for name in SENSITIVE_NAMES):
            return True
    return False


def _looks_broad_include(value: str) -> bool:
    normalized = value.replace("\\", "/").strip()
    return normalized in BROAD_INCLUDE_PATTERNS


def _matches_any_pattern(relative_path: str, patterns: list[str]) -> bool:
    normalized = relative_path.replace("\\", "/")
    return any(fnmatch.fnmatchcase(normalized, pattern.replace("\\", "/")) for pattern in patterns)


def _expand_include_matches(workspace: Path, includes: list[str], excludes: list[str]) -> list[Path]:
    matches: list[Path] = []
    for file_path in workspace.rglob("*"):
        if not file_path.is_file():
            continue
        resolved = file_path.resolve()
        if not _is_relative_to(resolved, workspace):
            continue
        rel = resolved.relative_to(workspace).as_posix()
        if _matches_any_pattern(rel, includes) and not _matches_any_pattern(rel, excludes):
            matches.append(resolved)
    return matches


def _validate_workspace(path: str) -> Path:
    workspace = Path(path).expanduser()
    if not workspace.is_absolute():
        raise ValueError("--workspace must be an absolute path")
    workspace = workspace.resolve()
    if not workspace.exists() or not workspace.is_dir():
        raise ValueError(f"--workspace does not exist or is not a directory: {workspace}")
    return workspace


def _validate_files(workspace: Path, files: list[str]) -> None:
    for file_path in files:
        candidate = Path(file_path)
        if candidate.is_absolute():
            raise ValueError(f"--files must be workspace-relative, not absolute: {file_path}")
        resolved = (workspace / candidate).resolve()
        if not _is_relative_to(resolved, workspace):
            raise ValueError(f"--files path escapes workspace: {file_path}")
        if resolved.is_dir():
            raise ValueError(f"--files must refer to a file, not a directory: {file_path}")
        if _is_sensitive_path(file_path):
            raise ValueError(f"Refusing to pass sensitive path via --files: {file_path}")


def _validate_patterns(values: list[str], option_name: str, allow_broad_include: bool = False) -> None:
    for value in values:
        if option_name == "--include" and _looks_broad_include(value) and not allow_broad_include:
            raise ValueError(
                f"Refusing broad include pattern without --allow-broad-include: {value}"
            )
        if _is_sensitive_path(value):
            raise ValueError(f"Refusing to pass sensitive path via {option_name}: {value}")
        if option_name == "--include" and _pattern_may_match_sensitive(value):
            raise ValueError(f"Refusing include pattern that may match sensitive files: {value}")


def _validate_include_scope(
    workspace: Path,
    includes: list[str],
    excludes: list[str],
    allow_broad_include: bool,
) -> None:
    if not includes:
        return
    matches = _expand_include_matches(workspace, includes, excludes)
    sensitive_matches = [
        path.relative_to(workspace).as_posix()
        for path in matches
        if _is_sensitive_path(path.relative_to(workspace).as_posix())
    ]
    if sensitive_matches:
        preview = ", ".join(sensitive_matches[:5])
        raise ValueError(f"Refusing include patterns that match sensitive files: {preview}")
    if len(matches) > MAX_INCLUDE_MATCHES_WITHOUT_APPROVAL and not allow_broad_include:
        raise ValueError(
            "Refusing include patterns that match "
            f"{len(matches)} files without --allow-broad-include"
        )


def _self_check(timeout: int) -> int:
    checks: list[dict[str, Any]] = []
    bridge_repo = _bridge_repo()
    repo_ok = bridge_repo.exists() and bridge_repo.is_dir()
    checks.append({"name": "bridge_repo_exists", "ok": repo_ok, "path": str(bridge_repo)})
    if not repo_ok:
        _json_dump({"ok": False, "checks": checks})
        return 1

    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        completed = subprocess.run(
            ["uv", "run", "gemini-agent", "--help"],
            cwd=str(bridge_repo),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
    except FileNotFoundError:
        checks.append({"name": "uv_run_gemini_agent_help", "ok": False, "error": "uv not found"})
        _json_dump({"ok": False, "checks": checks})
        return 1
    except subprocess.TimeoutExpired:
        checks.append({"name": "uv_run_gemini_agent_help", "ok": False, "error": "timeout"})
        _json_dump({"ok": False, "checks": checks})
        return 1

    help_ok = completed.returncode == 0 and "Gemini Agent Bridge CLI" in completed.stdout
    checks.append(
        {
            "name": "uv_run_gemini_agent_help",
            "ok": help_ok,
            "returncode": completed.returncode,
            "stdout_preview": completed.stdout[:300],
            "stderr_preview": completed.stderr[:300],
        }
    )
    _json_dump({"ok": all(check["ok"] for check in checks), "checks": checks})
    return 0 if all(check["ok"] for check in checks) else 1


def _read_prompt(args: argparse.Namespace) -> str:
    if bool(args.prompt) == bool(args.prompt_file):
        raise ValueError("Provide exactly one of --prompt or --prompt-file")
    if args.prompt_file:
        prompt_path = Path(args.prompt_file)
        if not prompt_path.exists() or not prompt_path.is_file():
            raise ValueError(f"--prompt-file does not exist or is not a file: {prompt_path}")
        return prompt_path.read_text(encoding="utf-8")
    return args.prompt


def _parse_json_stdout(stdout: str) -> tuple[Any | None, str | None]:
    stripped = stdout.strip()
    if not stripped:
        return None, None
    try:
        return json.loads(stripped), None
    except json.JSONDecodeError as first_error:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None, str(first_error)
        try:
            return json.loads(stripped[start : end + 1]), None
        except json.JSONDecodeError as second_error:
            return None, str(second_error)


def _run(args: argparse.Namespace) -> int:
    bridge_repo = _bridge_repo()
    workspace = _validate_workspace(args.workspace)
    files = args.files or []
    includes = args.include or []
    excludes = args.exclude or []
    _validate_files(workspace, files)
    _validate_patterns(includes, "--include", allow_broad_include=args.allow_broad_include)
    _validate_patterns(excludes, "--exclude")
    _validate_include_scope(workspace, includes, excludes, args.allow_broad_include)
    prompt = _read_prompt(args)

    if not files and not includes and not args.diff:
        raise ValueError("Refusing unbounded run: provide --files, --include, or --diff")

    command = [
        "uv",
        "run",
        "gemini-agent",
        "run",
        "--json",
        "--mode",
        args.mode,
        "--workspace",
        str(workspace),
    ]
    for file_path in files:
        command.extend(["--files", file_path])
    for pattern in includes:
        command.extend(["--include", pattern])
    for pattern in excludes:
        command.extend(["--exclude", pattern])
    if args.diff:
        command.append("--diff")
    command.extend(["--prompt", prompt])

    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    completed = subprocess.run(
        command,
        cwd=str(bridge_repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=args.timeout,
        env=env,
    )

    parsed, parse_error = _parse_json_stdout(completed.stdout)

    _json_dump(
        {
            "ok": completed.returncode == 0 and isinstance(parsed, dict) and parsed.get("success") is True,
            "returncode": completed.returncode,
            "result": parsed,
            "parse_error": parse_error,
            "stderr": completed.stderr.strip(),
            "command": {
                "cwd": str(bridge_repo),
                "mode": args.mode,
                "workspace": str(workspace),
                "files": files,
                "include": includes,
                "exclude": excludes,
                "diff": args.diff,
            },
        }
    )
    return completed.returncode


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true", help="Verify local bridge CLI availability only.")
    parser.add_argument("--workspace", help="Absolute target workspace path.")
    parser.add_argument("--mode", choices=VALID_MODES, default="review")
    parser.add_argument("--files", action="append", default=[], help="Workspace-relative file path. Repeatable.")
    parser.add_argument("--include", action="append", default=[], help="Workspace-relative glob. Repeatable.")
    parser.add_argument("--exclude", action="append", default=[], help="Workspace-relative glob. Repeatable.")
    parser.add_argument(
        "--allow-broad-include",
        action="store_true",
        help="Allow broad include patterns such as **/* after explicit approval.",
    )
    parser.add_argument("--diff", action="store_true", help="Include git diff context from the target workspace.")
    parser.add_argument("--prompt", help="Concise prompt text.")
    parser.add_argument("--prompt-file", help="UTF-8 prompt file to read locally and pass as prompt text.")
    parser.add_argument("--timeout", type=int, default=300)
    return parser


def main() -> int:
    _configure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.self_check:
            return _self_check(args.timeout)
        if not args.workspace:
            raise ValueError("--workspace is required unless --self-check is used")
        return _run(args)
    except subprocess.TimeoutExpired:
        _json_dump({"ok": False, "error": {"code": "TIMEOUT", "message": "gemini-agent timed out"}})
        return 124
    except Exception as exc:
        _json_dump({"ok": False, "error": {"code": "WRAPPER_ERROR", "message": str(exc)}})
        return 2


if __name__ == "__main__":
    sys.exit(main())
