# Codex Delegation Skills

[日本語版](README.ja.md)

Experimental Codex skills for bounded delegation to external AI assistants and local agent bridges.

The first included skill is `delegate-to-gemini-agent-bridge`, which lets Codex request a scoped, read-only second opinion from [`gemini-agent-bridge`](https://github.com/daraddara/gemini-agent-bridge).

## Included Skills

- `delegate-to-gemini-agent-bridge`: Delegate bounded read-only review, planning, diagnosis, and documentation checks to Gemini through `gemini-agent-bridge`.

## Layout

```text
skills/
  <skill-name>/
    SKILL.md
    agents/
    scripts/
scripts/
  install.ps1
  validate.ps1
```

## Platform Status

This repository is currently Windows/PowerShell-first. The bundled Python wrapper is intended to be portable, but install and validation scripts are provided as PowerShell scripts.

## Prerequisites

- Codex with local skill support.
- PowerShell for the provided install and validation scripts.
- Python 3.11 or newer for bundled helper scripts.
- `uv` available on `PATH` when using `delegate-to-gemini-agent-bridge`.
- A local `gemini-agent-bridge` checkout, v0.2.0 or newer.
- Gemini API key mode or Vertex AI / ADC configured in the bridge checkout. Keep `.env` and credentials local only.

Codex discovers installed skills from:

```text
$HOME\.codex\skills
```

## Install

Clone this repository, then install the managed skills. This currently installs only `delegate-to-gemini-agent-bridge` into `$HOME\.codex\skills`.

```powershell
pwsh -File .\scripts\install.ps1
```

Existing destination skills are replaced only when `-Force` is supplied.

Advanced option: this repository currently includes one skill. The install script still supports selecting a skill by folder name, which is useful for targeted reinstall/update workflows and for future additional delegation skills:

```powershell
pwsh -File .\scripts\install.ps1 -Skill delegate-to-gemini-agent-bridge
```

## Gemini Agent Bridge Setup

`delegate-to-gemini-agent-bridge` expects a local checkout of `gemini-agent-bridge`.

1. Install and configure `gemini-agent-bridge`, then set the bridge repository location explicitly. This is required by the wrapper:

   ```powershell
   $env:GEMINI_BRIDGE_REPO = "<path-to-gemini-agent-bridge>"
   ```

2. Create the bridge `.env` file in the `gemini-agent-bridge` repository root, which is the directory you set in `GEMINI_BRIDGE_REPO`.

   Do not create this `.env` file in this `codex-delegation-skills` repository, and do not commit `.env` files, API keys, tokens, private keys, or credential stores.

   For Vertex AI mode, use values such as:

   ```env
   VERTEX_AI=true
   GOOGLE_CLOUD_PROJECT=your-project-id
   GOOGLE_CLOUD_LOCATION=global
   ```

   For Gemini API key mode:

   ```env
   VERTEX_AI=false
   GEMINI_API_KEY=your-api-key
   ```

3. Run the skill self-check:

   ```powershell
   python "$HOME\.codex\skills\delegate-to-gemini-agent-bridge\scripts\run_gemini_bridge.py" --self-check
   ```

## Validate

Run repository checks:

```powershell
pwsh -File .\scripts\validate.ps1
```

This checks required skill files, Python syntax for bundled scripts, and accidental generated artifacts.

## Safety

These skills are designed for bounded delegation. External AI calls may send selected file contents outside the local workspace. Keep scopes narrow, request explicit approval for private repository data, and never send secrets.

Even with explicit user approval, Codex or tenant policy may block private workspace data export before the wrapper runs. In that case, the Gemini delegation cannot be used for those files. Fall back to local Codex analysis, or provide a sanitized/public subset that is allowed to be sent externally.

`delegate-to-gemini-agent-bridge` is read-only from Codex's perspective: Gemini is asked for advice, not asked to modify files. Codex remains responsible for verifying findings against local source files and tests.

## License

This repository is published under the MIT License. See [LICENSE](LICENSE).
