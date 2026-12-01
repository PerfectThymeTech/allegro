#Requires -Modules @{ ModuleName = 'Pester'; ModuleVersion = '5.0.0' }

BeforeAll {
    $script:Script = (Resolve-Path (Join-Path $PSScriptRoot '../Set-DeploymentFederation.ps1')).Path
    $script:Fake = (Resolve-Path (Join-Path $PSScriptRoot 'FakeAz.ps1')).Path
    $script:AppId = '00000000-0000-4000-8000-0000000000aa'
    $script:Mutations = 'federated-credential (create|delete)'

    function New-Case {
        param([object[]] $Credentials = @())
        $root = Join-Path ([System.IO.Path]::GetTempPath()) ('federation-test-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $root | Out-Null
        $state = @{ federated = @{ ($script:AppId) = @($Credentials) } }
        $case = [pscustomobject]@{ Root = $root; State = Join-Path $root 'state.json'; Log = Join-Path $root 'az.log' }
        $state | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $case.State -Encoding utf8
        New-Item -ItemType File -Path $case.Log | Out-Null
        return $case
    }

    function Get-Credentials($Case) {
        $state = Get-Content -LiteralPath $Case.State -Raw | ConvertFrom-Json -AsHashtable -Depth 30
        , @($state.federated[$script:AppId])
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
        @('-ApplicationId', $script:AppId, '-Repository', $Repository, '-Environment', 'int') + $Extra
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
        $result.Output | Should -Match 'Would create github-allegro-int'
        $result.Output | Should -Match 'Application Administrator'
        (Get-Mutations $script:Case).Count | Should -Be 0
        (Get-Credentials $script:Case).Count | Should -Be 0
    }

    It 'creates exactly the GitHub OIDC credential for the repository and environment' {
        $script:Case = New-Case
        $result = Invoke-Federation $script:Case (New-Arguments -Extra @('-Apply'))
        $result.ExitCode | Should -Be 0
        $result.Output | Should -Match 'Created github-allegro-int'
        $result.Output | Should -Match 'subject repo:marvinbuss/allegro:environment:int'
        $credential = (Get-Credentials $script:Case) | Select-Object -First 1
        $credential.name | Should -Be 'github-allegro-int'
        $credential.issuer | Should -Be 'https://token.actions.githubusercontent.com'
        $credential.subject | Should -BeExactly 'repo:marvinbuss/allegro:environment:int'
        @($credential.audiences) | Should -Be @('api://AzureADTokenExchange')
        (Get-Mutations $script:Case).Count | Should -Be 1
    }

    It 'makes adding an identical credential a no-op' {
        $script:Case = New-Case
        (Invoke-Federation $script:Case (New-Arguments -Extra @('-Apply'))).ExitCode | Should -Be 0
        $second = Invoke-Federation $script:Case (New-Arguments -Extra @('-Apply'))
        $second.ExitCode | Should -Be 0
        $second.Output | Should -Match 'Unchanged github-allegro-int'
        (Get-Mutations $script:Case).Count | Should -Be 1
        (Get-Credentials $script:Case).Count | Should -Be 1
    }

    It 'makes removing a missing credential a no-op' {
        $script:Case = New-Case
        $result = Invoke-Federation $script:Case (New-Arguments -Repository 'marvinbuss/caller-ai' -Extra @('-Remove', '-Apply'))
        $result.ExitCode | Should -Be 0
        $result.Output | Should -Match 'Unchanged github-caller-ai-int'
        (Get-Mutations $script:Case).Count | Should -Be 0
    }

    It 'removes the old repository credential and keeps the new one' {
        $script:Case = New-Case @(
            @{ name = 'github-caller-ai-int'; issuer = 'https://token.actions.githubusercontent.com'; subject = 'repo:marvinbuss/caller-ai:environment:int'; audiences = @('api://AzureADTokenExchange') },
            @{ name = 'github-allegro-int'; issuer = 'https://token.actions.githubusercontent.com'; subject = 'repo:marvinbuss/allegro:environment:int'; audiences = @('api://AzureADTokenExchange') }
        )
        $preview = Invoke-Federation $script:Case (New-Arguments -Repository 'marvinbuss/caller-ai' -Extra @('-Remove'))
        $preview.Output | Should -Match 'Would remove github-caller-ai-int'
        (Get-Mutations $script:Case).Count | Should -Be 0
        $result = Invoke-Federation $script:Case (New-Arguments -Repository 'marvinbuss/caller-ai' -Extra @('-Remove', '-Apply'))
        $result.ExitCode | Should -Be 0
        $result.Output | Should -Match 'Removed github-caller-ai-int'
        @((Get-Credentials $script:Case) | ForEach-Object { $_.name }) | Should -Be @('github-allegro-int')
    }

    It 'stops with exit code 1 when a same-named credential has another subject' {
        $script:Case = New-Case @(
            @{ name = 'github-allegro-int'; issuer = 'https://token.actions.githubusercontent.com'; subject = 'repo:someone/allegro:environment:int'; audiences = @('api://AzureADTokenExchange') }
        )
        foreach ($extra in @(@('-Apply'), @('-Remove', '-Apply'))) {
            $result = Invoke-Federation $script:Case (New-Arguments -Extra $extra)
            $result.ExitCode | Should -Be 1
            $result.Output | Should -Match 'another subject'
        }
        (Get-Mutations $script:Case).Count | Should -Be 0
        ((Get-Credentials $script:Case) | Select-Object -First 1).subject | Should -Be 'repo:someone/allegro:environment:int'
    }

    It 'refuses invalid input before any Azure CLI call' {
        $script:Case = New-Case
        foreach ($arguments in @(
                @('-ApplicationId', 'not-a-guid', '-Repository', 'marvinbuss/allegro', '-Environment', 'int'),
                @('-ApplicationId', $script:AppId, '-Repository', 'allegro', '-Environment', 'int'),
                @('-ApplicationId', $script:AppId, '-Repository', 'marvinbuss/allegro:environment:prod', '-Environment', 'int'),
                @('-ApplicationId', $script:AppId, '-Repository', 'marvinbuss/allegro', '-Environment', 'int prod')
            )) {
            $result = Invoke-Federation $script:Case $arguments
            $result.ExitCode | Should -Be 1
        }
        (Get-Log $script:Case).Count | Should -Be 0
    }
}
