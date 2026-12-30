# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract WorktreeLockFinder inline PowerShell query into find_win32_processes.ps1":
# https://github.com/dmitry-ai/harness/issues/1382
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-CimInstance Win32_Process | Select-Object ProcessId, Name, CommandLine | ConvertTo-Json -Compress