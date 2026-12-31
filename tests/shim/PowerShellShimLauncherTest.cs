// 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
// 2026-12-31
// "Add opt-in C# PowerShell shim proxy and test suite": https://github.com/dmitry-ai/harness/issues/1512
internal static class PowerShellShimLauncherTest {
	private static class Assert {
		public static void Equal(string expected, string actual, string msg) {
			if (!string.Equals(expected, actual, StringComparison.Ordinal)) {
				throw new InvalidOperationException("ASSERT EQUAL FAILED: " + msg + " expected=" + expected + " actual=" + actual);
			}
		}
		public static void False(bool cond, string msg) {
			if (cond) {
				throw new InvalidOperationException("ASSERT FALSE FAILED: " + msg);
			}
		}
		public static void True(bool cond, string msg) {
			if (!cond) {
				throw new InvalidOperationException("ASSERT TRUE FAILED: " + msg);
			}
		}
	}
	private static int Main(string[] args) {
		int r = 0;
		try {
			string shimExe = null != args && 0 < args.Length ? args[0] : "";
			TestAgentContextDetection();
			TestCompatibilityAndNoProfile();
			TestResolveTargets();
			TestBuildRawArguments();
			if (!string.IsNullOrEmpty(shimExe) && File.Exists(shimExe)) {
				TestLiveCompiledShim(shimExe);
			}
			Console.WriteLine("PowerShellShimLauncherTest: ALL PASSED");
		}
		catch (Exception ex) {
			Console.Error.WriteLine(ex.Message);
			r = 1;
		}
		return r;
	}
	private static void RunShimCase(string shimExe, string arguments, Dictionary<string, string> envOverrides, out int code, out string stdout, out string stderr) {
		ProcessStartInfo psi = new ProcessStartInfo(shimExe, arguments) { UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardError = true };
		foreach (string k in PowerShellShimLauncher.AgentEnvKeys) {
			psi.EnvironmentVariables.Remove(k);
		}
		psi.EnvironmentVariables.Remove("HARNESS_REAL_POWERSHELL");
		psi.EnvironmentVariables.Remove("HARNESS_PWSH_EXE");
		psi.EnvironmentVariables.Remove("HARNESS_PS_SHIM_DEPTH");
		foreach (KeyValuePair<string, string> kv in envOverrides) {
			if (null == kv.Value) psi.EnvironmentVariables.Remove(kv.Key);
			else psi.EnvironmentVariables[kv.Key] = kv.Value;
		}
		StringBuilder errBuf = new StringBuilder();
		using (Process proc = new Process()) {
			proc.StartInfo = psi;
			proc.ErrorDataReceived += (s, e) => { if (null != e.Data) errBuf.AppendLine(e.Data); };
			proc.Start();
			proc.BeginErrorReadLine();
			stdout = proc.StandardOutput.ReadToEnd();
			proc.WaitForExit();
			stderr = errBuf.ToString();
			code = proc.ExitCode;
		}
	}
	private static void TestAgentContextDetection() {
		Dictionary<string, string> empty = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
		Assert.False(PowerShellShimLauncher.IsAgentContext(k => empty.ContainsKey(k) ? empty[k] : null), "empty env must be human");
		Dictionary<string, string> falsy = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) {
			{ "ANTIGRAVITY_AGENT", "0" },
			{ "CODEX_THREAD_ID", "false" },
			{ "HARNESS_AGENT_GIT", "no" }
		};
		Assert.False(PowerShellShimLauncher.IsAgentContext(k => falsy.ContainsKey(k) ? falsy[k] : null), "0/false/no must be human");
		foreach (string key in new string[] { "ANTIGRAVITY_AGENT", "CODEX_THREAD_ID", "OPENCODE_SESSION_ID", "HARNESS_AGENT_GIT" }) {
			Dictionary<string, string> hit = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { { key, "1" } };
			Assert.True(PowerShellShimLauncher.IsAgentContext(k => hit.ContainsKey(k) ? hit[k] : null), "agent key must match: " + key);
		}
	}
	private static void TestBuildRawArguments() {
		string built = PowerShellShimLauncher.BuildRawArguments(new string[] { "-NoProfile", "-Command", "Write-Output \"hi\"", @"C:\my dir\", "" });
		Assert.Equal("-NoProfile -Command \"Write-Output \\\"hi\\\"\" \"C:\\my dir\\\\\" \"\"", built, "quoting");
	}
	private static void TestCompatibilityAndNoProfile() {
		Assert.True(PowerShellShimLauncher.IsPwshCompatibleArgs(new string[] { "-Command", "Write-Output 1" }), "standard -Command must be pwsh-compatible");
		Assert.True(PowerShellShimLauncher.IsPwshCompatibleArgs(new string[] { "-NoProfile", "-c", "git --version" }), "-Version inside -c script must remain compatible");
		Assert.True(PowerShellShimLauncher.IsPwshCompatibleArgs(new string[] { "-ExecutionPolicy", "Bypass", "-File", "run.ps1", "-Version", "5.1" }), "-Version after -File belongs to script");
		Assert.False(PowerShellShimLauncher.IsPwshCompatibleArgs(new string[] { "-Version", "5.1", "-Command", "1" }), "-Version startup option must stay on WinPS 5.1");
		Assert.False(PowerShellShimLauncher.IsPwshCompatibleArgs(new string[] { "-ve", "5.1", "-NoProfile", "-Command", "1" }), "-ve prefix must stay on WinPS 5.1");
		Assert.False(PowerShellShimLauncher.IsPwshCompatibleArgs(new string[] { "-ex", "Bypass", "-vers", "5.1", "-co", "1" }), "-ex Bypass must not truncate -vers detection");
		Assert.False(PowerShellShimLauncher.IsPwshCompatibleArgs(new string[] { "/v", "2", "-c", "1" }), "/v startup option must stay on WinPS 5.1");
		Assert.False(PowerShellShimLauncher.IsPwshCompatibleArgs(new string[] { "-PSConsoleFile", "a.psc1", "-c", "1" }), "-PSConsoleFile must stay on WinPS 5.1");
		Assert.False(PowerShellShimLauncher.IsPwshCompatibleArgs(new string[] { "-ps", "a.psc1", "-c", "1" }), "-ps prefix must stay on WinPS 5.1");
		Assert.False(PowerShellShimLauncher.IsPwshCompatibleArgs(new string[] { "-NoProfile", "-" }), "stdin dash must stay on WinPS 5.1");
		string[] prepended = PowerShellShimLauncher.BuildEffectiveAgentArgs(new string[] { "-Command", "1" });
		Assert.Equal("-NoProfile -Command 1", PowerShellShimLauncher.BuildRawArguments(prepended), "must prepend -NoProfile when absent");
		string[] kept = PowerShellShimLauncher.BuildEffectiveAgentArgs(new string[] { "-NoP", "-Command", "1" });
		Assert.Equal("-NoP -Command 1", PowerShellShimLauncher.BuildRawArguments(kept), "must not duplicate -NoP");
		string[] abbrNoP = PowerShellShimLauncher.BuildEffectiveAgentArgs(new string[] { "-ex", "Bypass", "-noprofi", "-co", "1" });
		Assert.Equal("-ex Bypass -noprofi -co 1", PowerShellShimLauncher.BuildRawArguments(abbrNoP), "must honor abbreviated -ex and -noprofi");
		string[] barePos = PowerShellShimLauncher.BuildEffectiveAgentArgs(new string[] { "-NoProfile", "Write-Output 1" });
		Assert.Equal("-NoProfile -Command \"Write-Output 1\"", PowerShellShimLauncher.BuildRawArguments(barePos), "must insert -Command before bare positional arg");
		string[] bareOnly = PowerShellShimLauncher.BuildEffectiveAgentArgs(new string[] { "Write-Output 1" });
		Assert.Equal("-NoProfile -Command \"Write-Output 1\"", PowerShellShimLauncher.BuildRawArguments(bareOnly), "must prepend -NoProfile and -Command for bare command");
		string[] cmdNoP = PowerShellShimLauncher.BuildEffectiveAgentArgs(new string[] { "-Command", "pwsh -NoProfile" });
		Assert.Equal("-NoProfile -Command \"pwsh -NoProfile\"", PowerShellShimLauncher.BuildRawArguments(cmdNoP), "-NoProfile inside -Command must not suppress outer -NoProfile");
	}
	private static void TestLiveCompiledShim(string shimExe) {
		string isoDir = Path.Combine(Path.GetTempPath(), "df_ps_iso_" + Guid.NewGuid().ToString("N"));
		try {
			Directory.CreateDirectory(isoDir);
			string isoExe = Path.Combine(isoDir, "powershell.exe");
			File.Copy(shimExe, isoExe, true);
			int code;
			string stdout;
			string stderr;
			RunShimCase(isoExe, "-NoProfile -Command \"$PSVersionTable.PSVersion.Major\"", new Dictionary<string, string>(), out code, out stdout, out stderr);
			Assert.True(0 == code && "5" == stdout.Trim() && 0 == stderr.Length, "human pass-through must reach WinPS 5.1 with zero stderr: rc=" + code + " out=" + stdout + " err=" + stderr);
			RunShimCase(isoExe, "-Command \"$PSVersionTable.PSVersion.Major\"", new Dictionary<string, string> { { "ANTIGRAVITY_AGENT", "1" } }, out code, out stdout, out stderr);
			int major;
			Assert.True(0 == code && int.TryParse(stdout.Trim(), out major) && 7 <= major && 0 == stderr.Length, "agent compatible call must redirect to pwsh 7+ with zero stderr: rc=" + code + " out=" + stdout + " err=" + stderr);
			RunShimCase(isoExe, "-Version 5.1 -NoProfile -Command \"$PSVersionTable.PSVersion.Major\"", new Dictionary<string, string> { { "ANTIGRAVITY_AGENT", "1" } }, out code, out stdout, out stderr);
			Assert.True(0 == code && "5" == stdout.Trim() && 0 == stderr.Length, "agent 5.1-only -Version must fall back to WinPS 5.1 cleanly: rc=" + code + " out=" + stdout + " err=" + stderr);
			RunShimCase(isoExe, "-ve 5.1 -NoProfile -Command \"Write-Output OK\"", new Dictionary<string, string> { { "ANTIGRAVITY_AGENT", "1" } }, out code, out stdout, out stderr);
			Assert.True(0 == code && "OK" == stdout.Trim() && 0 == stderr.Length, "agent abbreviated -ve 5.1 must run on WinPS 5.1 cleanly: rc=" + code + " out=" + stdout + " err=" + stderr);
			RunShimCase(isoExe, "-NoProfile \"Write-Output $PSVersionTable.PSVersion.Major\"", new Dictionary<string, string> { { "ANTIGRAVITY_AGENT", "1" } }, out code, out stdout, out stderr);
			Assert.True(0 == code && int.TryParse(stdout.Trim(), out major) && 7 <= major && 0 == stderr.Length, "agent bare positional command must run on pwsh 7+ with zero stderr: rc=" + code + " out=" + stdout + " err=" + stderr);
			string badExe = Path.Combine(isoDir, "corrupt_pwsh.exe");
			File.WriteAllText(badExe, "not-a-pe-binary");
			string badTargetDir = Path.Combine(isoDir, "badbin");
			Directory.CreateDirectory(badTargetDir);
			string badBin = Path.Combine(badTargetDir, "corrupt_pwsh.exe");
			File.Move(badExe, badBin);
			RunShimCase(isoExe, "-Command 1", new Dictionary<string, string> { { "ANTIGRAVITY_AGENT", "1" }, { "HARNESS_PWSH_EXE", badBin } }, out code, out stdout, out stderr);
			Assert.True(127 == code && stderr.Contains("Failed to launch PowerShell"), "launch failure must report stderr diagnostic: rc=" + code + " err=" + stderr);
			RunShimCase(isoExe, "-Command 1", new Dictionary<string, string> { { "ANTIGRAVITY_AGENT", "1" }, { "HARNESS_PWSH_EXE", isoExe } }, out code, out stdout, out stderr);
			Assert.True(2 == code && stderr.Contains("Invalid explicit pwsh"), "explicit shim override must fail closed: rc=" + code + " err=" + stderr);
			RunShimCase(isoExe, "-Command 1", new Dictionary<string, string> { { "HARNESS_PS_SHIM_DEPTH", "4" } }, out code, out stdout, out stderr);
			Assert.True(2 == code && stderr.Contains("Recursive powershell shim"), "depth guard must fail closed: rc=" + code + " err=" + stderr);
		}
		finally {
			if (Directory.Exists(isoDir)) Directory.Delete(isoDir, true);
		}
	}
	private static void TestResolveTargets() {
		string tempDir = Path.Combine(Path.GetTempPath(), "df_ps_shim_t_" + Guid.NewGuid().ToString("N"));
		try {
			string shimDir = Path.Combine(tempDir, "wt1", "scripts", "shim");
			string siblingShimDir = Path.Combine(tempDir, "wt2", "scripts", "shim");
			string sysDir = Path.Combine(tempDir, "sysps");
			Directory.CreateDirectory(shimDir);
			Directory.CreateDirectory(siblingShimDir);
			Directory.CreateDirectory(sysDir);
			File.WriteAllText(Path.Combine(siblingShimDir, "powershell_shim_launcher.cs"), "");
			string fakeShim = Path.Combine(shimDir, "powershell.exe");
			string siblingShim = Path.Combine(siblingShimDir, "powershell.exe");
			string fakeWinPs = Path.Combine(sysDir, "powershell.exe");
			string fakePwsh = Path.Combine(sysDir, "pwsh.exe");
			File.WriteAllText(fakeShim, "");
			File.WriteAllText(siblingShim, "");
			File.WriteAllText(fakeWinPs, "");
			File.WriteAllText(fakePwsh, "");
			string resolvedPs = PowerShellShimLauncher.ResolveRealWinPs(shimDir, shimDir + ";" + siblingShimDir + ";" + sysDir, null);
			Assert.True(string.Equals(Path.GetFullPath(fakeWinPs), Path.GetFullPath(resolvedPs), StringComparison.OrdinalIgnoreCase), "must skip own and sibling shim dirs: " + resolvedPs);
			string resolvedPwsh = PowerShellShimLauncher.ResolvePwsh(shimDir, sysDir, "  \"" + fakePwsh + "\"  ");
			Assert.True(string.Equals(Path.GetFullPath(fakePwsh), Path.GetFullPath(resolvedPwsh), StringComparison.OrdinalIgnoreCase), "must trim explicit pwsh: " + resolvedPwsh);
			Assert.True(null == PowerShellShimLauncher.ResolveRealWinPs(shimDir, sysDir, siblingShim), "explicit sibling shim must fail closed");
			Assert.True(null == PowerShellShimLauncher.ResolvePwsh(shimDir, sysDir, siblingShim), "explicit sibling pwsh shim must fail closed");
		}
		finally {
			if (Directory.Exists(tempDir)) Directory.Delete(tempDir, true);
		}
	}
}