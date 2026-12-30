# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract Win32ChromeAdapter inline PowerShell scripts into native .ps1 files":
# https://github.com/dmitry-ai/harness/issues/1383
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$ws = New-Object -ComObject WScript.Shell
$dir = $env:HARNESS_SHORTCUT_DIR
$out = @()
if ($dir -and (Test-Path $dir)) {
	foreach ($f in Get-ChildItem -Path $dir -Filter '*.lnk' -File -ErrorAction SilentlyContinue) {
		try {
			$sc = $ws.CreateShortcut($f.FullName)
			if ($sc.TargetPath -match 'chrome\.exe$') {
				$out += @{ args = [string]$sc.Arguments; path = $f.FullName; target = [string]$sc.TargetPath }
			}
		}
		catch {}
	}
}
@($out) | ConvertTo-Json -Compress