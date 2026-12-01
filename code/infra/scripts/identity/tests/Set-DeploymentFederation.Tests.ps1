#Requires -Modules @{ ModuleName = 'Pester'; ModuleVersion = '5.0.0' }

BeforeAll {
    $script:Script = (Resolve-Path (Join-Path $PSScriptRoot '../Set-DeploymentFederation.ps1')).Path
    $script:Fake = (Resolve-Path (Join-Path $PSScriptRoot 'FakeAz.ps1')).Path
    $script:Identity = 'deployment-identity'
    $script:Issuer = 'https://token.actions.githubusercontent.com'
    $script:NewSubject = 'repo:marvinbuss@34542414/allegro@1430241032:environment:int'
    $script:OldSubject = 'repo:marvinbuss@34542414/caller-ai@1430241032:environment:int'
    $script:Mutations = 'federated-credential (create|delete)'

    function New-Case {
        param([object[]] $Credentials = @())
        $root = Join-Path ([System.IO.Path]::GetTempPath()) ('federation-test-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $root | Out-Null
        $state = @{ federated = @{ ($script:Identity) = @($Credentials) } }
        $case = [pscustomobject]@{ Root = $root; State = Join-Path $root 'state.json'; Log = Join-Path $root 'az.log' }
        $state | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $case.State -Encoding utf8
        New-Item -ItemType File -Path $case.Log | Out-Null
        return $case
    }

    function Get-Credentials($Case) {
        $state = Get-Content -LiteralPath $Case.State -Raw | ConvertFrom-Json -AsHashtable -Depth 30
        , @($state.federated[$script:Identity])
    }
    function Get-Log($Case) { , @(Get-Content -LiteralPath $Case.Log) }
    function Get-Mutations($Case) { , @((Get-Content -LiteralPath $Case.Log) | Where-Object { $_ -match $script:Mutations }) }

    function Invoke-Federation($Case, [string[]] $Arguments) {
        $env:FAKE_AZ_STATE = $Case.State
        $env:FAKE_AZ_LOG = $Case.Log
        $all = @('-NoProfile', '-File', $script:Script, '-AzPath', $script:Fake) + $Arguments
        $output = & pwsh @all 2>&1 | ForEach-Object { "$_" }
        return [pscustomobject]@{ ExitCode = $LASTEXITCODE; Output = ($output -join "`n") }
    }

    function New-Arguments([string] $Repository = 'marvinbuss/allegro', [string[]] $Extra = @()) {
        @('-IdentityName', $script:Identity, '-ResourceGroup', 'identity-rg', '-Repository', $Repository, '-OwnerId', '34542414', '-RepositoryId', '1430241032', '-Environment', 'int') + $Extra
    }
}

AfterAll {
    Remove-Item Env:FAKE_AZ_STATE, Env:FAKE_AZ_LOG -ErrorAction SilentlyContinue
}

Describe 'Set-DeploymentFederation' {
    AfterEach { Remove-Item -LiteralPath $script:Case.Root -Recurse -Force -ErrorAction SilentlyContinue }

    It 'previews without -Apply and changes nothing' {
        $script:Case = New-Case
        $result = Invoke-Federation $script:Case (New-Arguments)
        $result.ExitCode | Should -Be 0
        $result.Output | Should -Match 'Would create marvinbuss-allegro-environment-int'
        $result.Output | Should -Match 'Managed Identity Contributor'
        (Get-Mutations $script:Case).Count | Should -Be 0
        (Get-Credentials $script:Case).Count | Should -Be 0
    }

    It 'creates exactly the GitHub OIDC credential for the repository and environment' {
        $script:Case = New-Case
        $result = Invoke-Federation $script:Case (New-Arguments -Extra @('-Apply'))
        $result.ExitCode | Should -Be 0
        $result.Output | Should -Match 'Created marvinbuss-allegro-environment-int'
        $result.Output | Should -Match ([regex]::Escape("subject $script:NewSubject"))
        $credential = (Get-Credentials $script:Case) | Select-Object -First 1
        $credential.name | Should -Be 'marvinbuss-allegro-environment-int'
        $credential.issuer | Should -Be $script:Issuer
        $credential.subject | Should -BeExactly $script:NewSubject
        @($credential.audiences) | Should -Be @('api://AzureADTokenExchange')
        (Get-Mutations $script:Case).Count | Should -Be 1
        (Get-Log $script:Case) | Should -Match '--resource-group identity-rg'
    }

    It 'passes the subscription when one is given' {
        $script:Case = New-Case
        $subscription = '00000000-0000-4000-8000-0000000000bb'
        (Invoke-Federation $script:Case (New-Arguments -Extra @('-Subscription', $subscription))).ExitCode | Should -Be 0
        (Get-Log $script:Case) | Should -Match "--subscription $subscription"
    }

    It 'makes adding an identical credential a no-op' {
        $script:Case = New-Case
        (Invoke-Federation $script:Case (New-Arguments -Extra @('-Apply'))).ExitCode | Should -Be 0
        $second = Invoke-Federation $script:Case (New-Arguments -Extra @('-Apply'))
        $second.ExitCode | Should -Be 0
        $second.Output | Should -Match 'Unchanged marvinbuss-allegro-environment-int'
        (Get-Mutations $script:Case).Count | Should -Be 1
        (Get-Credentials $script:Case).Count | Should -Be 1
    }

    It 'makes removing a missing credential a no-op' {
        $script:Case = New-Case
        $result = Invoke-Federation $script:Case (New-Arguments -Repository 'marvinbuss/caller-ai' -Extra @('-Remove', '-Apply'))
        $result.ExitCode | Should -Be 0
        $result.Output | Should -Match 'Unchanged marvinbuss-caller-ai-environment-int'
        (Get-Mutations $script:Case).Count | Should -Be 0
    }

    It 'removes the old repository credential and keeps the new one and unrelated ones' {
        $script:Case = New-Case @(
            @{ name = 'marvinbuss-caller-ai-environment-int'; issuer = $script:Issuer; subject = $script:OldSubject; audiences = @('api://AzureADTokenExchange') },
            @{ name = 'marvinbuss-allegro-environment-int'; issuer = $script:Issuer; subject = $script:NewSubject; audiences = @('api://AzureADTokenExchange') },
            @{ name = 'other-project-dev'; issuer = $script:Issuer; subject = 'repo:someone/other:environment:dev'; audiences = @('api://AzureADTokenExchange') }
        )
        $preview = Invoke-Federation $script:Case (New-Arguments -Repository 'marvinbuss/caller-ai' -Extra @('-Remove'))
        $preview.Output | Should -Match 'Would remove marvinbuss-caller-ai-environment-int'
        (Get-Mutations $script:Case).Count | Should -Be 0
        $result = Invoke-Federation $script:Case (New-Arguments -Repository 'marvinbuss/caller-ai' -Extra @('-Remove', '-Apply'))
        $result.ExitCode | Should -Be 0
        $result.Output | Should -Match 'Removed marvinbuss-caller-ai-environment-int'
        @((Get-Credentials $script:Case) | ForEach-Object { $_.name }) | Should -Be @('marvinbuss-allegro-environment-int', 'other-project-dev')
    }

    It 'stops with exit code 1 when a same-named credential has another subject' {
        $script:Case = New-Case @(
            @{ name = 'marvinbuss-allegro-environment-int'; issuer = $script:Issuer; subject = 'repo:marvinbuss/allegro:environment:int'; audiences = @('api://AzureADTokenExchange') }
        )
        foreach ($extra in @(@('-Apply'), @('-Remove', '-Apply'))) {
            $result = Invoke-Federation $script:Case (New-Arguments -Extra $extra)
            $result.ExitCode | Should -Be 1
            $result.Output | Should -Match 'another subject'
        }
        (Get-Mutations $script:Case).Count | Should -Be 0
        ((Get-Credentials $script:Case) | Select-Object -First 1).subject | Should -Be 'repo:marvinbuss/allegro:environment:int'
    }

    It 'refuses invalid input before any Azure CLI call' {
        $script:Case = New-Case
        $valid = [ordered]@{ IdentityName = $script:Identity; ResourceGroup = 'identity-rg'; Repository = 'marvinbuss/allegro'; OwnerId = '34542414'; RepositoryId = '1430241032'; Environment = 'int' }
        foreach ($change in @(
                @{ IdentityName = 'x' },
                @{ ResourceGroup = 'bad group' },
                @{ Repository = 'allegro' },
                @{ Repository = 'marvinbuss/allegro:environment:prod' },
                @{ OwnerId = 'marvinbuss' },
                @{ RepositoryId = '0' },
                @{ Environment = 'int prod' },
                @{ Subscription = 'not-a-guid' }
            )) {
            $values = [ordered]@{} + $valid
            foreach ($key in $change.Keys) { $values[$key] = $change[$key] }
            $arguments = @($values.GetEnumerator() | ForEach-Object { "-$($_.Key)"; $_.Value })
            $result = Invoke-Federation $script:Case $arguments
            $result.ExitCode | Should -Be 1
        }
        (Get-Log $script:Case).Count | Should -Be 0
    }
}
