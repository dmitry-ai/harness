# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-31
# "Land zero-Python C# Git shim binary and launcher tests":
# https://github.com/dmitry-ai/harness/issues/1498
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$ExtraArgs)
$ErrorActionPreference = 'Stop'
function Assert-ZeroExit([int]$code, [string]$stage) {
	if (0 -ne $code) {
		throw "ASSERT FAILED at $stage (exit=$code)"
	}
}
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$src = Join-Path $repoRoot 'scripts/shim/git_shim_launcher.cs'
$shimExe = Join-Path $repoRoot 'scripts/shim/git.exe'
$testSrc = Join-Path $PSScriptRoot 'GitShimLauncherTest.cs'
$csc = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$testExe = Join-Path $PSScriptRoot ('.git_shim_test_' + $PID + '.exe')
try {
	& $csc /nologo /optimize+ /main:GitShimLauncherTest /target:exe "/out:$testExe" $src $testSrc
	Assert-ZeroExit $LASTEXITCODE 'csc'
	& $testExe $shimExe
	Assert-ZeroExit $LASTEXITCODE 'GitShimLauncherTest'
}
finally {
	if (Test-Path -LiteralPath $testExe) {
		Remove-Item -LiteralPath $testExe -Force -ErrorAction SilentlyContinue
	}
}