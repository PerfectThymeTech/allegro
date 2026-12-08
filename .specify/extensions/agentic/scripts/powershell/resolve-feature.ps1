#!/usr/bin/env pwsh
# Resolve the active SDD feature directory for this checkout and persist it to
# .specify/feature.json. PowerShell twin of scripts/bash/resolve-feature.sh;
# see that file for the resolution order (an explicit issue number or NNN-
# branch prefix always wins over a stale feature.json pointer).
[CmdletBinding()]
param(
    [switch]$Json,
    [switch]$Hook,
    [switch]$Quiet
)
$ErrorActionPreference = 'Continue'

function Exit-Resolver([string]$Message) {
    if ($Hook) { exit 0 }
    [Console]::Error.WriteLine("Error: $Message")
    exit 1
}

function Get-UniqueDir([string]$Pattern) {
    $found = @(Get-ChildItem -Path $Pattern -Directory -ErrorAction SilentlyContinue)
    if ($found.Count -eq 1) { return "specs/$($found[0].Name)" }
    return ''
}

$repoRoot = $env:SPECIFY_INIT_DIR
if (-not $repoRoot) {
    $repoRoot = (& git rev-parse --show-toplevel 2>$null)
    if (-not $repoRoot) { $repoRoot = (Get-Location).Path }
}
Set-Location $repoRoot

$branch = (& git branch --show-current 2>$null)
if (-not $branch) { $branch = '' }
$featureDir = ''
$source = ''

if ($env:SPECIFY_FEATURE_DIRECTORY) {
    $featureDir = $env:SPECIFY_FEATURE_DIRECTORY.TrimEnd('/', '\')
    $source = 'env'
}

# The feature number this session is explicitly about, if any.
$want = ''
$wantSource = ''
if ($env:ISSUE_NUMBER) {
    $n = 0
    if ([int]::TryParse($env:ISSUE_NUMBER.TrimStart('#'), [ref]$n)) { $want = '{0:D3}' -f $n }
    $wantSource = 'issue'
} elseif ($branch) {
    $leaf = ($branch -split '/')[-1]
    if ($leaf -match '^(\d{8}-\d{6})-') { $want = $Matches[1] }
    elseif ($leaf -match '^(\d{3,})-') { $want = $Matches[1] }
    $wantSource = 'branch'
}

if (-not $featureDir -and $want) {
    $featureDir = Get-UniqueDir "specs/$want-*"
    if ($featureDir) { $source = $wantSource }
}

if (-not $featureDir) {
    $defaultRef = (& git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>$null)
    if (-not $defaultRef) { $defaultRef = 'origin/main' }
    & git rev-parse --verify --quiet $defaultRef 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        $base = (& git merge-base HEAD $defaultRef 2>$null)
        if ($base) {
            $paths = @(& git diff --name-only $base -- specs/ 2>$null) + @(& git ls-files --others --exclude-standard -- specs/ 2>$null)
            $dirs = @($paths | Where-Object { $_ } | ForEach-Object { $p = $_ -split '/'; if ($p.Count -gt 2) { "$($p[0])/$($p[1])" } } | Sort-Object -Unique)
            if ($dirs.Count -eq 1 -and (Test-Path $dirs[0] -PathType Container) -and (-not $want -or $dirs[0].StartsWith("specs/$want-"))) {
                $featureDir = $dirs[0]
                $source = 'branch-diff'
            }
        }
    }
}

if (-not $featureDir -and -not $want -and (Test-Path '.specify/feature.json')) {
    try {
        $candidate = (Get-Content '.specify/feature.json' -Raw | ConvertFrom-Json).feature_directory
        if ($candidate -and (Test-Path $candidate -PathType Container)) {
            $featureDir = $candidate.TrimEnd('/', '\')
            $source = 'feature.json'
        }
    } catch { }
}

if (-not $featureDir -and -not $want -and (Test-Path 'specs' -PathType Container)) {
    $open = @(Get-ChildItem 'specs/*/gates.md' -ErrorAction SilentlyContinue | Where-Object {
        -not (Select-String -Path $_.FullName -Pattern '^converge:\s*converged\s*$' -Quiet)
    })
    if ($open.Count -eq 1) {
        $featureDir = "specs/$($open[0].Directory.Name)"
        $source = 'open-ledger'
    }
}

if (-not $featureDir) {
    if ($Json -and -not $Hook) {
        [pscustomobject]@{ FEATURE_DIR = ''; FEATURE_ID = ''; ISSUE = ''; BRANCH = $branch; SOURCE = 'none' } | ConvertTo-Json -Compress
    }
    Exit-Resolver 'no active feature found. Start one with /speckit-agentic-start <issue-number>, or set SPECIFY_FEATURE_DIRECTORY.'
}

$featureDir = $featureDir -replace '\\', '/'
$featureId = Split-Path $featureDir -Leaf
$issue = ''
if ($featureId -match '^(\d{3,7})-' -and $featureId -notmatch '^\d{8}-\d{6}-') { $issue = [string][int]$Matches[1] }

if ($env:SPECIFY_FEATURE_NO_PERSIST -notin @('1', 'true', 'TRUE', 'True') -and (Test-Path '.specify' -PathType Container)) {
    $payload = "{`n  `"feature_directory`": `"$featureDir`"`n}`n"
    [System.IO.File]::WriteAllText((Join-Path (Get-Location).Path '.specify/feature.json'), $payload)
}

if ($Hook) {
    $summary = "Active SDD feature: $featureDir"
    if ($issue) { $summary += " (issue #$issue)" }
    $ledger = Join-Path $featureDir 'gates.md'
    if ((Test-Path $ledger) -and (Select-String -Path $ledger -Pattern '^awaiting:\s*human' -Quiet)) {
        $summary += "; waiting on human answers in $featureDir/questions.md"
    }
    Write-Output "$summary. Run /speckit-agentic-status for details or /speckit-agentic-start to continue."
    exit 0
}

if ($Json) {
    [pscustomobject]@{ FEATURE_DIR = $featureDir; FEATURE_ID = $featureId; ISSUE = $issue; BRANCH = $branch; SOURCE = $source } | ConvertTo-Json -Compress
} elseif (-not $Quiet) {
    Write-Output "FEATURE_DIR: $featureDir"
    Write-Output "FEATURE_ID:  $featureId"
    Write-Output "ISSUE:       $(if ($issue) { $issue } else { 'none' })"
    Write-Output "BRANCH:      $branch"
    Write-Output "SOURCE:      $source"
}
