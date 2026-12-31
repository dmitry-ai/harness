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
# 2026-12-31
# "Add opt-in C# PowerShell shim proxy and test suite": https://github.com/dmitry-ai/harness/issues/1512
$stageDir = Join-Path ([System.IO.Path]::GetTempPath()) ('df_shim_build_' + $PID)
$testExe = Join-Path $stageDir 'GitShimLauncherTest.exe'
$psSrc = Join-Path $repoRoot 'scripts/shim/powershell_shim_launcher.cs'
$psShimExe = Join-Path $repoRoot 'scripts/shim/powershell.exe'
$psTestSrc = Join-Path $PSScriptRoot 'PowerShellShimLauncherTest.cs'
$psTestExe = Join-Path $stageDir 'PowerShellShimLauncherTest.exe'
try {
	New-Item -ItemType Directory -Path $stageDir -Force | Out-Null
	$gitSrcCopy = Join-Path $stageDir 'git_shim_launcher.cs'
	$gitTestCopy = Join-Path $stageDir 'GitShimLauncherTest.cs'
	Copy-Item -LiteralPath $src -Destination $gitSrcCopy -Force
	Copy-Item -LiteralPath $testSrc -Destination $gitTestCopy -Force
	& $csc /nologo /optimize+ /main:GitShimLauncherTest /target:exe "/out:$testExe" $gitSrcCopy $gitTestCopy
	Assert-ZeroExit $LASTEXITCODE 'csc'
	& $testExe $shimExe
	Assert-ZeroExit $LASTEXITCODE 'GitShimLauncherTest'
	$psSrcCopy = Join-Path $stageDir 'powershell_shim_launcher.cs'
	$psTestCopy = Join-Path $stageDir 'PowerShellShimLauncherTest.cs'
	Copy-Item -LiteralPath $psSrc -Destination $psSrcCopy -Force
	Copy-Item -LiteralPath $psTestSrc -Destination $psTestCopy -Force
	& $csc /nologo /optimize+ /main:PowerShellShimLauncherTest /target:exe "/out:$psTestExe" $psSrcCopy $psTestCopy
	Assert-ZeroExit $LASTEXITCODE 'csc:PowerShellShimLauncherTest'
	& $psTestExe $psShimExe
	Assert-ZeroExit $LASTEXITCODE 'PowerShellShimLauncherTest'
}
finally {
	if (Test-Path -LiteralPath $stageDir) {
		Remove-Item -LiteralPath $stageDir -Recurse -Force -ErrorAction SilentlyContinue
	}
}