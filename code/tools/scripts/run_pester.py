"""Runs the Pester 5 tests of the identity scripts (`Initialize-Identity.ps1` and
`Set-DeploymentFederation.ps1`); CI calls this so every step starts with uv."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from ci import ROOT
from ci_observe import observe_counts

TESTS = "code/infra/scripts/identity/tests"
COMMAND = (
    "Import-Module Pester -MinimumVersion 5.0.0; "
    "$c = New-PesterConfiguration; "
    f"$c.Run.Path = '{TESTS}'; $c.Run.Exit = $true; $c.Output.Verbosity = 'Normal'; "
)
INVOKE = "Invoke-Pester -Configuration $c"
COUNTS = (
    " | ForEach-Object { try { "
    "$json = @{passed=$_.PassedCount; failed=$_.FailedCount; skipped=$_.SkippedCount} "
    "| ConvertTo-Json -Compress; "
    "$file = [IO.File]::Open($env:CI_DELIVERY_COUNTS, [IO.FileMode]::CreateNew); "
    "try { $file.Write([Text.Encoding]::UTF8.GetBytes($json)) } finally { $file.Dispose() } "
    "} catch {} }"
)


def main(root: Path = ROOT) -> int:
    powershell = shutil.which("pwsh")
    if powershell is None:
        print("pester_requires_powershell_7", file=sys.stderr)
        return 2
    env = dict(os.environ)
    try:
        with observe_counts("pester", env) as enabled:
            invoke = "$c.Run.PassThru = $true; " + INVOKE + COUNTS if enabled else INVOKE
            command = [powershell, "-NoProfile", "-Command", COMMAND + invoke]
            code = subprocess.run(command, cwd=root, env=env, check=False, timeout=900).returncode
            if code:
                raise subprocess.CalledProcessError(code, command)
            return code
    except subprocess.CalledProcessError as error:
        return error.returncode


if __name__ == "__main__":
    sys.exit(main())
