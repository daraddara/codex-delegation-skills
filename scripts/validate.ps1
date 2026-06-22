[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$skillsRoot = Join-Path $repoRoot "skills"

if (-not (Test-Path -LiteralPath $skillsRoot -PathType Container)) {
    throw "Skills directory not found: $skillsRoot"
}

function Get-PythonCommand {
    foreach ($candidate in @("python", "python3")) {
        $command = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($command) {
            return $command.Source
        }
    }
    throw "Python not found. Install Python 3.11+ and ensure python or python3 is on PATH."
}

$python = Get-PythonCommand

$generated = Get-ChildItem -LiteralPath $skillsRoot -Recurse -Force |
    Where-Object {
        $_.Name -eq "__pycache__" -or
        $_.Name -like "*.pyc" -or
        $_.Name -eq ".env" -or
        $_.Name -like ".env.*"
    }

if ($generated) {
    $paths = $generated | ForEach-Object { $_.FullName }
    throw "Generated or secret-like files must not be committed:`n$($paths -join "`n")"
}

foreach ($skill in Get-ChildItem -LiteralPath $skillsRoot -Directory) {
    $skillMd = Join-Path $skill.FullName "SKILL.md"
    if (-not (Test-Path -LiteralPath $skillMd -PathType Leaf)) {
        throw "Missing SKILL.md: $($skill.FullName)"
    }

    $content = Get-Content -LiteralPath $skillMd -Raw -Encoding UTF8
    if ($content -notmatch "(?s)^---\s*`r?`nname:\s*$([regex]::Escape($skill.Name))`r?`n") {
        throw "SKILL.md frontmatter name does not match folder: $($skill.Name)"
    }
    if ($content -notmatch "(?m)^description:\s*\S") {
        throw "SKILL.md missing non-empty description: $($skill.Name)"
    }

    $pythonScripts = Get-ChildItem -LiteralPath $skill.FullName -Recurse -File -Filter "*.py"
    foreach ($script in $pythonScripts) {
        & $python -c "import ast, pathlib, sys; path = pathlib.Path(sys.argv[1]); ast.parse(path.read_text(encoding='utf-8'), filename=str(path))" $script.FullName
    }
}

Write-Output "Validation passed."
