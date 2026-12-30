# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract Win32ChromeAdapter inline PowerShell scripts into native .ps1 files":
# https://github.com/dmitry-ai/harness/issues/1383
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$env:HARNESS_CHROME_HWND)
if (-not $root) { exit 2 }
$pidCond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ProcessIdProperty, $root.Current.ProcessId)
$bt = [System.Windows.Automation.ControlType]::Button
$btn = $null
foreach ($nm in @('Chrome', 'Customize and control Google Chrome')) {
	$cond = New-Object System.Windows.Automation.AndCondition(
		(New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, $bt)),
		(New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, $nm))
	)
	$btn = $root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
	if ($btn) { break }
}
if (-not $btn) { exit 3 }
$btn.GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern).Expand()
Start-Sleep -Milliseconds 500
$mt = [System.Windows.Automation.ControlType]::MenuItem
$exitCond = New-Object System.Windows.Automation.AndCondition(
	$pidCond,
	(New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, $mt)),
	(New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, 'Exit'))
)
$item = [System.Windows.Automation.AutomationElement]::RootElement.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $exitCond)
if (-not $item) { exit 4 }
$item.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()