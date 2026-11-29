# 有维护窗口的课程演示：导入离线演示数据，不修改交易账。
$ErrorActionPreference='Stop'
$taskRoot=Split-Path -Parent $PSScriptRoot
Push-Location $taskRoot
try {
    python scripts/demo-batch.py
    if($LASTEXITCODE -ne 0){throw 'Hadoop演示或报表导入失败，请检查运行记录'}
} finally {
    Pop-Location
}
