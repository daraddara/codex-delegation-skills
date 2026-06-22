---
name: delegate-to-gemini-agent-bridge
description: Delegate a bounded, read-only analysis task to `gemini-agent-bridge` as an advisory second-opinion subagent. Use when Codex or the user asks for Gemini bridge, Gemini subagent, second opinion, external review, independent review, code review, security review, architecture/design review, debugging hypotheses, documentation gap review, release/checklist review, or a bounded real-project smoke review where selected local files can be safely scoped. Do not use for simple edits, secrets or credential review, tasks requiring broad unbounded workspace context, destructive actions, direct subagent file mutation, or when the bridge runtime is not configured.
---

# Delegate To Gemini Agent Bridge

Use `gemini-agent-bridge` as a bounded, read-only second reviewer. Keep Codex responsible for task decomposition, source verification, edits, tests, and the final answer.

## Policy

- Delegate selectively when a second model perspective is likely to improve correctness, risk detection, planning, or diagnosis.
- Prefer bounded CLI invocation from the bridge checkout configured by `GEMINI_BRIDGE_REPO`.
- Always use `uv run gemini-agent run`.
- Always pass `--json`.
- Always restrict context with repeated `--files` or `--include` whenever possible.
- Avoid full workspace scans. Use a broad workspace only when explicitly justified and still exclude generated, vendor, binary, and private directories.
- Treat Gemini output as advisory, not authoritative.
- Verify every useful finding against source files, line numbers, tests, logs, or docs before acting on it.
- Report bridge failures separately from analysis findings.

## External Data Approval

Gemini/Vertex calls send selected file contents outside the local workspace. Before sending private repository files, proprietary project documents, unpublished source, or other non-public local files, ask for explicit user approval.

- List the exact workspace and files or globs that would be sent.
- State that the selected contents will be sent to Gemini/Vertex for read-only analysis.
- Do not proceed on vague approval such as "use Gemini" or "go ahead" when private data export is involved.
- Accept approval only when it clearly names the private data scope, for example: `You may send private repo files design/roadmap.md, design/level-design.md, and design/prototype-plan.md to Gemini for third-party review.`
- If the user refuses or does not answer, skip Gemini delegation and continue with local Codex analysis.
- If Codex or tenant policy blocks private workspace data export even after user approval, do not retry or bypass the policy. Fall back to local Codex analysis, or ask for a sanitized/public subset that can be sent externally.
- Never include `.env`, secrets, credentials, private keys, tokens, or unrelated private directories even with broad approval.

## Do Not Use

- Simple edits, routine commands, or direct factual answers where delegation overhead is not useful.
- Tasks involving secrets, `.env`, credential stores, private keys, tokens, API keys, auth cookies, or unrelated private directories.
- Work that requires the subagent to mutate files, run destructive actions, authenticate, or operate external systems.
- Tasks where the needed context cannot be bounded safely.
- Live API calls when runtime configuration is missing or the user has not approved cost-bearing smoke tests.
- `--dangerously-skip-permissions` or any equivalent permission bypass.

## Run A Delegation

Prefer the wrapper to avoid Windows quoting bugs and to get a parsed JSON envelope:

```powershell
python "<skill-dir>\scripts\run_gemini_bridge.py" `
  --workspace "<target-workspace>" `
  --mode review `
  --files src/main.py `
  --files tests/test_main.py `
  --prompt "Review the selected files for correctness. Return findings with file and line references."
```

For globs:

```powershell
python "<skill-dir>\scripts\run_gemini_bridge.py" `
  --workspace "<target-workspace>" `
  --mode analyze `
  --include "src/**/*.py" `
  --exclude "src/generated/**" `
  --prompt "Analyze error-handling consistency. Cite concrete files and lines."
```

Broad include patterns such as `**/*` require explicit approval and the wrapper flag `--allow-broad-include`. Prefer narrower file lists or globs.

Underlying preferred CLI shape:

```powershell
uv run gemini-agent run --json --mode <mode> --workspace <target-workspace> --files <file> --prompt "<prompt>"
```

Supported modes: `review`, `plan`, `diagnose`, `analyze`, `summarize`, `compare`.

## Prompt Contract

Write concise prompts with these fields when useful:

```text
ROLE
Act as an independent read-only reviewer.

TASK
<one bounded question or deliverable>

CONTEXT
<selected files, constraints, symptoms, test output, or release criteria>

RULES
- Do not modify files.
- Do not request secrets or unrelated directories.
- State uncertainty and assumptions.
- Cite local file paths and line numbers for code findings.

OUTPUT
Return concise findings ordered by severity, with evidence.
```

Do not leak Codex's suspected answer when independence matters. Pass raw artifacts and neutral task context.

## Output Handling

The bridge JSON contract contains `success`, `mode`, `summary`, `findings`, `evidence`, `usage`, and `error`.

- Parse JSON before summarizing.
- If the process exits `0` and `success` is true, inspect `summary`, `findings`, and `evidence`.
- If exit code is `2` or `error.code` is `REQUEST_ERROR`, treat it as configuration, argument, or request failure; do not treat it as model advice.
- If exit code is `1`, `RUNTIME_ERROR`, or `PARSE_ERROR`, report the bridge failure and continue with Codex's own work when possible.
- If the wrapper returns `WRAPPER_ERROR`, fix the local invocation, workspace path, file bounds, prompt options, or configuration before retrying.
- If the wrapper returns `TIMEOUT` or exit code `124`, report that delegation timed out and continue locally unless a narrower retry is clearly useful.
- Ignore unsupported claims, broad speculation, or findings without enough file/path grounding.
- Cross-check every referenced path and line number before presenting it as a verified finding.
- Mention token `usage` only when it is useful for cost or scope awareness.

## Windows Notes

- Use absolute paths for `--workspace` and the bridge repository. Set `GEMINI_BRIDGE_REPO` before using the wrapper.
- Pass workspace-relative paths to `--files`; absolute paths, directories, and paths that escape the workspace should be rejected.
- Prefer the wrapper because it calls `subprocess.run([...])` without shell quoting.
- The wrapper configures UTF-8 stdout/stderr and passes `PYTHONUTF8=1` / `PYTHONIOENCODING=utf-8` to child Python processes.
- If bypassing the wrapper on Windows, use `python -X utf8` or set `PYTHONUTF8=1` to avoid cp932 encode failures.
- For long or quote-heavy prompts, use `--prompt-file` with the wrapper.

## Self-Check

Run this before first use in a fresh environment:

```powershell
python "<skill-dir>\scripts\run_gemini_bridge.py" --self-check
```

The self-check must verify:

- The configured bridge checkout exists (`GEMINI_BRIDGE_REPO`).
- `uv run gemini-agent --help` succeeds from that directory.

Do not require live Gemini or Vertex connectivity for self-check.
