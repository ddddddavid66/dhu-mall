# 只备份 Secrets Engine 的 IPC 目录；目录移动被拒绝时需用户在系统 PowerShell 中执行。
[CmdletBinding()]
param([string]$LogPath, [switch]$PlanOnly, [string]$WslDistribution = 'Ubuntu')
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ($LogPath) { Start-Transcript -LiteralPath $LogPath -Append | Out-Null }
trap {
    Write-Host $_.Exception.GetBaseException().Message
    Write-Host $_.InvocationInfo.PositionMessage
    if ($LogPath) { Stop-Transcript | Out-Null }
    exit 1
}

$dockerRoot = 'C:\Program Files\Docker\Docker'
$ipcRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'docker-secrets-engine'))
if ((Split-Path $ipcRoot -Parent) -ne [IO.Path]::GetFullPath($env:LOCALAPPDATA)) {
    throw 'Unexpected Docker IPC directory; aborting.'
}
$backupName = 'docker-secrets-engine.stale-{0}-{1}' -f [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss'), [guid]::NewGuid().ToString('N').Substring(0, 8)
$backupPath = Join-Path (Split-Path $ipcRoot -Parent) $backupName
if ([string]::IsNullOrWhiteSpace($backupPath) -or (Split-Path $backupPath -Parent) -ne (Split-Path $ipcRoot -Parent)) {
    throw 'Invalid IPC backup destination; aborting before stopping Docker.'
}
if ($PlanOnly) {
    [pscustomobject]@{ Source = $ipcRoot; Destination = $backupPath; DockerExecutable = Join-Path $dockerRoot 'Docker Desktop.exe' } | ConvertTo-Json
    if ($LogPath) { Stop-Transcript | Out-Null }
    return
}
$dockerCommand = (Get-Command docker -CommandType Application -ErrorAction Stop).Source

function ConvertTo-WslPath([string]$WindowsPath) {
    $absolutePath = [IO.Path]::GetFullPath($WindowsPath)
    if ($absolutePath -notmatch '^([A-Za-z]):\\') { throw 'Only local drive paths are supported.' }
    return '/mnt/' + $Matches[1].ToLowerInvariant() + $absolutePath.Substring(2).Replace('\', '/')
}

Get-Process | Where-Object {
    $_.ProcessName -match 'docker' -and $_.Path -like 'C:\Program Files\Docker\*'
} | Stop-Process -Force
Start-Sleep -Seconds 3

if (Test-Path -LiteralPath $ipcRoot) {
    # 损坏的 AF_UNIX 套接字可能无法单独删除，因此保留整个目录作备份。
    try {
        [IO.Directory]::Move($ipcRoot, $backupPath)
        Write-Host "IPC backup: $backupPath"
    } catch {
        # 某些 Windows 文件系统映射拒绝本机改名；已验证 WSL 的原子改名可恢复。
        Write-Host ('Windows directory rename failed: ' + $_.Exception.GetBaseException().Message)
        $helper = ConvertTo-WslPath (Join-Path $PSScriptRoot 'repair-docker-ipc.py')
        $linuxSource = ConvertTo-WslPath $ipcRoot
        $linuxDestination = ConvertTo-WslPath $backupPath
        & wsl.exe -d $WslDistribution --exec python3 $helper $linuxSource $linuxDestination
        if ($LASTEXITCODE -ne 0) { throw 'WSL IPC backup failed; no Docker data reset was attempted.' }
    }
}
[IO.Directory]::CreateDirectory($ipcRoot) | Out-Null
Start-Process -FilePath (Join-Path $dockerRoot 'Docker Desktop.exe') -WindowStyle Hidden
Write-Host 'Docker Desktop restarted. Database disks and volumes were not modified.'

for ($attempt = 0; $attempt -lt 60; $attempt++) {
    $engineVersion = $null
    $LASTEXITCODE = -1
    try { $engineVersion = & $dockerCommand version --format '{{.Server.Version}}' 2>$null } catch { }
    if ($LASTEXITCODE -eq 0 -and $engineVersion) {
        Write-Host "Docker engine ready: $engineVersion"
        if ($LogPath) { Stop-Transcript | Out-Null }
        exit 0
    }
    Start-Sleep -Seconds 2
}
throw 'Docker did not become ready within 120 seconds. Inspect the Desktop error; do not reset data.'
