# Requires https://github.com/ste1lifex/dsh-fam-pet/releases/tag/v1.1.0
# Usage: .\Start-CodexPet.ps1 [-ThreadId <Codex UUID>] [-Status]
[CmdletBinding()]
param([guid]$ThreadId, [switch]$Status)
$ErrorActionPreference = 'Stop'
$folder = Join-Path $env:LOCALAPPDATA 'Programs\FemmeSoule'
$exe = Join-Path $folder 'FemmeSoule.exe'
$root = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$running = Get-Process -Name FemmeSoule -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe }
if ($Status) {
    [pscustomobject]@{
        Installed = Test-Path -LiteralPath $exe
        Running = [bool]$running
        SessionsAvailable = Test-Path -LiteralPath (Join-Path $root 'sessions')
    }
    return
}
if (!(Test-Path -LiteralPath $exe)) { throw "Extract the upstream Windows release to $folder first." }
if ($running) {
    if ($ThreadId) { throw 'Exit the pet from its tray menu before switching threads.' }
    Write-Output 'Already running.'
    return
}
$previous = $env:FAM_CODEX_THREAD
try {
    if ($ThreadId) {
        $match = Get-ChildItem -LiteralPath (Join-Path $root 'sessions') -Recurse -File -Filter "*-$ThreadId.jsonl" | Select-Object -First 1
        if (!$match) { throw 'Thread not found in local Codex sessions.' }
        $env:FAM_CODEX_THREAD = $ThreadId.ToString()
    } else {
        $env:FAM_CODEX_THREAD = $null
    }
    $pet = Start-Process -FilePath $exe -WorkingDirectory $folder -PassThru
    if ($pet.WaitForExit(1800)) { throw "Pet exited during startup ($($pet.ExitCode))." }
    Write-Output "Started FemmeSoule (PID $($pet.Id))."
} finally {
    $env:FAM_CODEX_THREAD = $previous
}
