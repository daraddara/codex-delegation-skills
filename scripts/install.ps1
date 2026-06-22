[CmdletBinding()]
param(
    [string]$Skill,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$skillsRoot = Join-Path $repoRoot "skills"
$destinationRoot = Join-Path $HOME ".codex\skills"

if (-not (Test-Path -LiteralPath $skillsRoot -PathType Container)) {
    throw "Skills directory not found: $skillsRoot"
}

$sources = if ($Skill) {
    $source = Join-Path $skillsRoot $Skill
    if (-not (Test-Path -LiteralPath $source -PathType Container)) {
        throw "Managed skill not found: $Skill"
    }
    @(Get-Item -LiteralPath $source)
} else {
    @(Get-ChildItem -LiteralPath $skillsRoot -Directory)
}

New-Item -ItemType Directory -Path $destinationRoot -Force | Out-Null

foreach ($source in $sources) {
    $destination = Join-Path $destinationRoot $source.Name
    if (Test-Path -LiteralPath $destination) {
        if (-not $Force) {
            throw "Destination exists: $destination. Re-run with -Force to replace it."
        }
        Remove-Item -LiteralPath $destination -Recurse -Force
    }

    Copy-Item -LiteralPath $source.FullName -Destination $destination -Recurse
    Write-Output "Installed $($source.Name) -> $destination"
}

