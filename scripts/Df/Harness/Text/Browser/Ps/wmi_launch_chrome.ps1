# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract Win32ChromeAdapter inline PowerShell scripts into native .ps1 files":
# https://github.com/dmitry-ai/harness/issues/1383
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $env:HARNESS_CHROME_CMD }
@{ launched = (0 -eq $res.ReturnValue); pid = [int]$res.ProcessId; return_value = [int]$res.ReturnValue } | ConvertTo-Json -Compress