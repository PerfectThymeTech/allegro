#Requires -Modules @{ ModuleName = 'Pester'; ModuleVersion = '5.0.0' }

BeforeAll {
    $script:User = [guid]::NewGuid().ToString()
    $script:Root = (Resolve-Path "$PSScriptRoot/../../../../..").Path
    $script:Inputs = Get-Content "$Root/code/infra/environments/int/int.tfvars.json" -Raw | ConvertFrom-Json
    $script:App = $Inputs.app_environment.identity.management_app_client_id
    function Invoke-Evaluation([string[]] $Extra) {
        $output = & pwsh -NoProfile -File "$PSScriptRoot/../Initialize-Identity.ps1" -Environment int `
            -Phase evaluation -AzPath "$PSScriptRoot/FakeAz.ps1" @Extra 2>&1
        [pscustomobject]@{ Code = $LASTEXITCODE; Text = $output -join "`n" }
    }
}

Describe 'Evaluation role setup on the configured management registration' {
    BeforeEach {
        $env:FAKE_AZ_STATE = Join-Path $TestDrive 'state.json'
        $env:FAKE_AZ_LOG = Join-Path $TestDrive 'az.log'
        @{
            account = @{ id = $Inputs.environment.subscription_id; tenantId = $Inputs.environment.tenant_id; user = @{ type = 'user' } }
            directoryRoles = @('Cloud Application Administrator')
            users = @($User)
            apps = @(@{ id = 'management-app'; appId = $App; appRoles = @(@{ value = 'existing'; id = 'existing' }) })
            servicePrincipals = @{ ($App) = @{ id = 'management' } }
            assignments = @()
        } | ConvertTo-Json -Depth 10 | Set-Content $env:FAKE_AZ_STATE
    }
    AfterEach { Remove-Item Env:FAKE_AZ_STATE, Env:FAKE_AZ_LOG }

    It 'requires an explicit existing user even in preview' {
        (Invoke-Evaluation @('-WhatIf')).Code | Should -Be 2
        (Invoke-Evaluation @('-AdministratorUserId', [guid]::NewGuid().ToString())).Code | Should -Be 2
        (Get-Content $env:FAKE_AZ_LOG -Raw) | Should -Not -Match 'update|--method post'
    }

    It 'previews then creates user roles once and assigns only the designated administrator' {
        $arguments = @('-AdministratorUserId', $User)
        $preview = Invoke-Evaluation ($arguments + '-WhatIf')
        $preview.Code | Should -Be 0
        $preview.Text | Should -Match 'Would assign.*Allegro.Administrator'
        (Get-Content $env:FAKE_AZ_LOG -Raw) | Should -Not -Match 'update|--method post'
        (Invoke-Evaluation $arguments).Code | Should -Be 0
        $state = Get-Content $env:FAKE_AZ_STATE -Raw | ConvertFrom-Json
        $roles = $state.apps[0].appRoles
        $roles.value | Should -Be @('existing', 'Allegro.Administrator', 'Evaluation.PersonalData.Reader')
        $roles[1].allowedMemberTypes | Should -Be @('User')
        $roles[2].allowedMemberTypes | Should -Be @('User')
        $state.assignments.Count | Should -Be 1
        $state.assignments[0].principalId | Should -Be $User
        $state.assignments[0].appRoleId | Should -Be $roles[1].id
        (Invoke-Evaluation $arguments).Text | Should -Match 'Finished: 0 change'
    }
}
