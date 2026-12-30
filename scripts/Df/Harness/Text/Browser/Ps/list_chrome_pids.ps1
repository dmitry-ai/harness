# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract Win32ChromeAdapter inline PowerShell scripts into native .ps1 files":
# https://github.com/dmitry-ai/harness/issues/1383
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$rows = @(Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" -ErrorAction SilentlyContinue | ForEach-Object { @{ cmd = [string]$_.CommandLine; pid = [int]$_.ProcessId; ppid = [int]$_.ParentProcessId } })
@($rows) | ConvertTo-Json -Compress