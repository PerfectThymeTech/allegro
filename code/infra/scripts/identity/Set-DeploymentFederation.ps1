#Requires -Version 7.0
<#
.SYNOPSIS
Adds or removes the GitHub OIDC federated credential of the deployment identity for one repository and
environment (feature 008, repository rename).

.DESCRIPTION
The deployment identity is a user-assigned managed identity that signs in from GitHub Actions with a federated
credential. Its subject names the repository, so renaming the repository needs a credential for the new name
before the rename and the removal of the old one after it (docs/runbooks/terraform-delivery.md, "Renaming the
repository").

GitHub puts the owner and repository IDs into the subject, so the credential is named
<owner>-<repository name>-environment-<environment>, with issuer https://token.actions.githubusercontent.com,
subject repo:<owner>@<owner id>/<name>@<repository id>:environment:<environment> and audience
api://AzureADTokenExchange. Without -Apply the script only previews. Adding an identical credential and
removing a missing one change nothing. A credential with the same name but another issuer, subject or audience
stops the script, so it never replaces or deletes a credential it did not create. A run makes at most one
change (one Azure CLI call).

Required rights: Managed Identity Contributor on the identity, or Owner or Contributor of its resource group.

Exit codes: 0 success, no change or preview; 1 invalid input, a conflicting credential or a failed Azure CLI
step.

.EXAMPLE
pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -IdentityName <identity> -ResourceGroup <group> -Repository marvinbuss/allegro -OwnerId 34542414 -RepositoryId 1430241032 -Environment int
pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -IdentityName <identity> -ResourceGroup <group> -Repository marvinbuss/allegro -OwnerId 34542414 -RepositoryId 1430241032 -Environment int -Apply
pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -IdentityName <identity> -ResourceGroup <group> -Repository marvinbuss/caller-ai -OwnerId 34542414 -RepositoryId 1430241032 -Environment int -Remove -Apply
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $IdentityName,

    [Parameter(Mandatory = $true)]
    [string] $ResourceGroup,

    # Defaults to the Azure CLI's current subscription.
    [string] $Subscription = '',

    [Parameter(Mandatory = $true)]
    [string] $Repository,

    [Parameter(Mandatory = $true)]
    [string] $OwnerId,

    [Parameter(Mandatory = $true)]
    [string] $RepositoryId,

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

if ($IdentityName -cnotmatch '^[A-Za-z0-9][A-Za-z0-9_-]{2,127}$') { Stop-Script 'Invalid input: -IdentityName must be the managed identity name.' }
if ($ResourceGroup -cnotmatch '^[A-Za-z0-9._()-]{1,90}$' -or $ResourceGroup.EndsWith('.')) { Stop-Script 'Invalid input: -ResourceGroup must be a resource group name.' }
$parsed = [guid]::Empty
if ($Subscription -and -not [guid]::TryParse($Subscription, [ref] $parsed)) { Stop-Script 'Invalid input: -Subscription must be a subscription ID (a GUID).' }
if ($Repository -cnotmatch '^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$' -or ($Repository.Split('/')[1] -in @('.', '..'))) {
    Stop-Script 'Invalid input: -Repository must be <owner>/<name>.'
}
if ($OwnerId -cnotmatch '^[1-9][0-9]{0,19}$' -or $RepositoryId -cnotmatch '^[1-9][0-9]{0,19}$') { Stop-Script 'Invalid input: -OwnerId and -RepositoryId must be the numeric GitHub IDs.' }
if ($Environment -cnotmatch '^[A-Za-z0-9][A-Za-z0-9-]{0,90}$') { Stop-Script 'Invalid input: -Environment must be a GitHub environment name such as int.' }

$owner, $repositoryName = $Repository.Split('/')
$name = "$owner-$($repositoryName.Replace('.', '-'))-environment-$Environment"
if ($name.Length -gt 120) { Stop-Script 'Invalid input: the credential name would be longer than 120 characters.' }
$subject = "repo:$owner@$OwnerId/$repositoryName@$($RepositoryId):environment:$Environment"
$identity = @('--identity-name', $IdentityName, '--resource-group', $ResourceGroup)
if ($Subscription) { $identity += @('--subscription', $Subscription) }
Write-Host 'Requires: Managed Identity Contributor on the identity, or Owner or Contributor of its resource group.'
Write-Host "Credential $name, subject $subject"

$existing = @(Invoke-Az 'read the federated credentials' (@('identity', 'federated-credential', 'list') + $identity)) |
    Where-Object { $null -ne $_ -and $_.name -eq $name } |
    Select-Object -First 1
if ($existing) {
    $same = $existing.issuer -eq $script:Issuer -and $existing.subject -ceq $subject -and
        (@($existing.audiences) -join ' ') -eq $script:Audience
    if (-not $same) {
        Stop-Script "Stopped: $name exists with another subject, issuer or audience. Check it on the managed identity; nothing was changed."
    }
}

if ($Remove) {
    if (-not $existing) { Write-Host "Unchanged $name (not present)"; exit 0 }
    if (-not $Apply) { Write-Host "Would remove $name. Run again with -Apply."; exit 0 }
    Invoke-Az 'remove the federated credential' (@('identity', 'federated-credential', 'delete', '--name', $name, '--yes') + $identity) | Out-Null
    Write-Host "Removed $name"
    exit 0
}

if ($existing) { Write-Host "Unchanged $name (already present)"; exit 0 }
if (-not $Apply) { Write-Host "Would create $name. Run again with -Apply."; exit 0 }
Invoke-Az 'create the federated credential' (@('identity', 'federated-credential', 'create', '--name', $name, '--issuer', $script:Issuer, '--subject', $subject, '--audiences', $script:Audience) + $identity) | Out-Null
Write-Host "Created $name"
exit 0
