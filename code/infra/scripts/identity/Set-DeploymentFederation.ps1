#Requires -Version 7.0
<#
.SYNOPSIS
Adds or removes the GitHub OIDC federated credential of the deployment identity for one repository and
environment (feature 008, repository rename).

.DESCRIPTION
The deployment identity signs in from GitHub Actions with a federated credential. Its subject names the
repository, so renaming the repository needs a credential for the new name before the rename and the
removal of the old one after it (docs/runbooks/terraform-delivery.md, "Renaming the repository").

The credential is named github-<repository name>-<environment>, with issuer
https://token.actions.githubusercontent.com, subject repo:<owner/name>:environment:<environment> and audience
api://AzureADTokenExchange. Without -Apply the script only previews. Adding an identical credential and
removing a missing one change nothing. A credential with the same name but another issuer, subject or audience
stops the script, so it never replaces or deletes a credential it did not create. A run makes at most one
change (one Graph call through the Azure CLI).

Required rights: owner of the deployment identity's app registration, or the Application Administrator role.

Exit codes: 0 success, no change or preview; 1 invalid input, a conflicting credential or a failed Azure CLI
step.

.EXAMPLE
pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -ApplicationId <app id> -Repository marvinbuss/allegro -Environment int
pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -ApplicationId <app id> -Repository marvinbuss/allegro -Environment int -Apply
pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -ApplicationId <app id> -Repository marvinbuss/caller-ai -Environment int -Remove -Apply
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $ApplicationId,

    [Parameter(Mandatory = $true)]
    [string] $Repository,

    [Parameter(Mandatory = $true)]
    [string] $Environment,

    [switch] $Remove,

    [switch] $Apply,

    # Test seam: the Azure CLI executable or script to call.
    [string] $AzPath = 'az'
)

$ErrorActionPreference = 'Stop'
$script:Issuer = 'https://token.actions.githubusercontent.com'
$script:Audience = 'api://AzureADTokenExchange'

function Stop-Script {
    param([string] $Message)
    [Console]::Error.WriteLine($Message)
    exit 1
}

function Invoke-Az {
    # Returns parsed JSON. Error text is not echoed; the step name says what failed.
    param([string] $Step, [string[]] $Arguments)
    $output = & $AzPath @Arguments --only-show-errors 2>$null
    if ($LASTEXITCODE -ne 0) { Stop-Script "Azure CLI step failed: $Step. Nothing else was changed." }
    $text = ($output -join "`n").Trim()
    if ([string]::IsNullOrWhiteSpace($text)) { return $null }
    return $text | ConvertFrom-Json -Depth 20
}

$parsed = [guid]::Empty
if (-not [guid]::TryParse($ApplicationId, [ref] $parsed)) { Stop-Script 'Invalid input: -ApplicationId must be the app registration ID (a GUID).' }
if ($Repository -cnotmatch '^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$' -or ($Repository.Split('/')[1] -in @('.', '..'))) {
    Stop-Script 'Invalid input: -Repository must be <owner>/<name>.'
}
if ($Environment -cnotmatch '^[A-Za-z0-9][A-Za-z0-9-]{0,90}$') { Stop-Script 'Invalid input: -Environment must be a GitHub environment name such as int.' }

$name = "github-$($Repository.Split('/')[1])-$Environment"
$subject = "repo:$($Repository):environment:$Environment"
Write-Host 'Requires: owner of the app registration, or the Application Administrator role.'
Write-Host "Credential $name, subject $subject"

$existing = @(Invoke-Az 'read the federated credentials' @('ad', 'app', 'federated-credential', 'list', '--id', $ApplicationId)) |
    Where-Object { $null -ne $_ -and $_.name -eq $name } |
    Select-Object -First 1
if ($existing) {
    $same = $existing.issuer -eq $script:Issuer -and $existing.subject -ceq $subject -and
        (@($existing.audiences) -join ' ') -eq $script:Audience
    if (-not $same) {
        Stop-Script "Stopped: $name exists with another subject, issuer or audience. Check it in the app registration; nothing was changed."
    }
}

if ($Remove) {
    if (-not $existing) { Write-Host "Unchanged $name (not present)"; exit 0 }
    if (-not $Apply) { Write-Host "Would remove $name. Run again with -Apply."; exit 0 }
    Invoke-Az 'remove the federated credential' @('ad', 'app', 'federated-credential', 'delete', '--id', $ApplicationId, '--federated-credential-id', $name) | Out-Null
    Write-Host "Removed $name"
    exit 0
}

if ($existing) { Write-Host "Unchanged $name (already present)"; exit 0 }
if (-not $Apply) { Write-Host "Would create $name. Run again with -Apply."; exit 0 }
# The Azure CLI loses the quotes of inline JSON on Windows, so the parameters go through a file.
$file = Join-Path ([System.IO.Path]::GetTempPath()) ("federation-$([guid]::NewGuid().ToString('N')).json")
try {
    @{ name = $name; issuer = $script:Issuer; subject = $subject; audiences = @($script:Audience); description = "GitHub Actions, $Repository, environment $Environment" } |
        ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $file -Encoding utf8
    Invoke-Az 'create the federated credential' @('ad', 'app', 'federated-credential', 'create', '--id', $ApplicationId, '--parameters', "@$file") | Out-Null
}
finally {
    Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
}
Write-Host "Created $name"
exit 0
