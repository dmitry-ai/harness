// 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
// 2026-12-31
// "Land zero-Python C# Git shim binary and launcher tests":
// https://github.com/dmitry-ai/harness/issues/1498
internal static class GitShimLauncherTest {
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
			TestSafeReadOnlyClassification();
			TestResolveRealGit();
			TestBuildRawArguments();
			if (!string.IsNullOrEmpty(shimExe) && File.Exists(shimExe)) {
				TestLiveCompiledShim(shimExe);
			}
			Console.WriteLine("GitShimLauncherTest: ALL PASSED");
		}
		catch (Exception ex) {
			Console.Error.WriteLine(ex.Message);
			r = 1;
		}
		return r;
	}
	private static void RunShimCase(string shimExe, string arguments, Dictionary<string, string> envOverrides, out int code, out string stdout, out string stderr) {
		ProcessStartInfo psi = new ProcessStartInfo(shimExe, arguments);
		psi.UseShellExecute = false;
		psi.RedirectStandardOutput = true;
		psi.RedirectStandardError = true;
		foreach (string k in GitShimLauncher.AgentEnvKeys) {
			psi.EnvironmentVariables.Remove(k);
		}
		psi.EnvironmentVariables.Remove("GIT_SHIM_MODE");
		psi.EnvironmentVariables.Remove("UPWORK_GIT_SHIM_MODE");
		psi.EnvironmentVariables.Remove("UPWORK_REAL_GIT");
		psi.EnvironmentVariables.Remove("HARNESS_GIT_SHIM_DEPTH");
		foreach (KeyValuePair<string, string> kv in envOverrides) {
			if (null == kv.Value) {
				psi.EnvironmentVariables.Remove(kv.Key);
			}
			else {
				psi.EnvironmentVariables[kv.Key] = kv.Value;
			}
		}
		StringBuilder errBuf = new StringBuilder();
		using (Process proc = new Process()) {
			proc.StartInfo = psi;
			proc.ErrorDataReceived += (s, e) => {
				if (null != e.Data) {
					errBuf.AppendLine(e.Data);
				}
			};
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
		Assert.False(GitShimLauncher.IsAgentContext(k => empty.ContainsKey(k) ? empty[k] : null), "empty env must be human");
		Dictionary<string, string> falsy = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) {
			{ "ANTIGRAVITY_AGENT", "0" },
			{ "CODEX_THREAD_ID", "false" },
			{ "HARNESS_AGENT_GIT", "no" }
		};
		Assert.False(GitShimLauncher.IsAgentContext(k => falsy.ContainsKey(k) ? falsy[k] : null), "0/false/no must be human");
		foreach (string key in new string[] { "ANTIGRAVITY_AGENT", "CODEX_THREAD_ID", "OPENCODE_SESSION_ID", "HARNESS_AGENT_GIT" }) {
			Dictionary<string, string> hit = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { { key, "1" } };
			Assert.True(GitShimLauncher.IsAgentContext(k => hit.ContainsKey(k) ? hit[k] : null), "agent key must match: " + key);
		}
	}
	private static void TestBuildRawArguments() {
		string built = GitShimLauncher.BuildRawArguments(new string[] { "status", "a b", "say \"hi\"", @"C:\my dir\", @"C:\dir\", "" });
		Assert.Equal("status \"a b\" \"say \\\"hi\\\"\" \"C:\\my dir\\\\\" C:\\dir\\ \"\"", built, "quoting");
	}
	private static void TestLiveCompiledShim(string shimExe) {
		string isoDir = Path.Combine(Path.GetTempPath(), "df_git_iso_" + Guid.NewGuid().ToString("N"));
		try {
			Directory.CreateDirectory(isoDir);
			string isoExe = Path.Combine(isoDir, "git.exe");
			File.Copy(shimExe, isoExe, true);
			int code;
			string stdout;
			string stderr;
			RunShimCase(isoExe, "--version", new Dictionary<string, string>(), out code, out stdout, out stderr);
			Assert.True(0 == code && stdout.StartsWith("git version ") && 0 == stderr.Length, "isolated human pass-through failed (no git_shim.py): rc=" + code + " err=" + stderr);
			RunShimCase(isoExe, "rev-parse --is-inside-work-tree", new Dictionary<string, string> { { "ANTIGRAVITY_AGENT", "1" } }, out code, out stdout, out stderr);
			Assert.True(0 == code && "true" == stdout.Trim() && 0 == stderr.Length, "isolated safe agent read-only pass-through failed: rc=" + code + " err=" + stderr);
			RunShimCase(isoExe, "status", new Dictionary<string, string> { { "ANTIGRAVITY_AGENT", "1" }, { "UPWORK_REAL_GIT", shimExe } }, out code, out stdout, out stderr);
			Assert.True(2 == code && stderr.Contains("git_shim.py not found"), "UPWORK_REAL_GIT pointing to shim must fail closed without PATH fallback, got rc=" + code + " err=" + stderr);
			RunShimCase(shimExe, "-c core.pager=cat status", new Dictionary<string, string> { { "ANTIGRAVITY_AGENT", "1" }, { "GIT_SHIM_MODE", "reject" } }, out code, out stdout, out stderr);
			Assert.True(2 == code && stderr.Contains("EXEC-5 violation"), "unsafe flag must route to python launcher, got rc=" + code + " err=" + stderr);
			RunShimCase(isoExe, "status", new Dictionary<string, string> { { "HARNESS_GIT_SHIM_DEPTH", "4" } }, out code, out stdout, out stderr);
			Assert.True(2 == code && stderr.Contains("Recursive git shim"), "depth guard must fail closed, got rc=" + code + " err=" + stderr);
		}
		finally {
			if (Directory.Exists(isoDir)) {
				Directory.Delete(isoDir, true);
			}
		}
	}
	private static void TestResolveRealGit() {
		string tempDir = Path.Combine(Path.GetTempPath(), "df_git_shim_t_" + Guid.NewGuid().ToString("N"));
		try {
			string shimDir = Path.Combine(tempDir, "wt1", "scripts", "shim");
			string siblingShimDir = Path.Combine(tempDir, "wt2", "scripts", "shim");
			string sysDir = Path.Combine(tempDir, "sysgit");
			Directory.CreateDirectory(shimDir);
			Directory.CreateDirectory(siblingShimDir);
			Directory.CreateDirectory(sysDir);
			File.WriteAllText(Path.Combine(tempDir, "wt2", "scripts", "git_shim.py"), "");
			string fakeShim = Path.Combine(shimDir, "git.exe");
			string siblingShim = Path.Combine(siblingShimDir, "git.exe");
			string fakeSys = Path.Combine(sysDir, "git.exe");
			File.WriteAllText(fakeShim, "");
			File.WriteAllText(siblingShim, "");
			File.WriteAllText(fakeSys, "");
			string resolved = GitShimLauncher.ResolveRealGit(shimDir, shimDir + ";" + siblingShimDir + ";" + sysDir, null);
			Assert.True(string.Equals(Path.GetFullPath(fakeSys), Path.GetFullPath(resolved), StringComparison.OrdinalIgnoreCase), "must skip own and sibling shim dirs: " + resolved);
			string quoted = GitShimLauncher.ResolveRealGit(shimDir, "", "  \"" + fakeSys + "\"  ");
			Assert.True(string.Equals(Path.GetFullPath(fakeSys), Path.GetFullPath(quoted), StringComparison.OrdinalIgnoreCase), "must trim and unquote UPWORK_REAL_GIT: " + quoted);
			Assert.True(null == GitShimLauncher.ResolveRealGit(shimDir, sysDir, siblingShim), "explicit sibling shim must fail closed without PATH fallback");
			Assert.Equal(@"C:\tools\git\cmd\git.exe", GitShimLauncher.FallbackGitCandidates[0], "host tools git must be first fallback");
		}
		finally {
			if (Directory.Exists(tempDir)) {
				Directory.Delete(tempDir, true);
			}
		}
	}
	private static void TestSafeReadOnlyClassification() {
		Assert.True(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "status" }, ""), "status must be safe");
		Assert.True(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "-C", "repo", "diff", "--stat" }, ""), "-C diff must be safe");
		Assert.True(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "--no-optional-locks", "log", "-n", "5" }, ""), "log must be safe");
		Assert.False(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "status" }, "reject"), "reject mode must route to python");
		Assert.False(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "commit", "-m", "x" }, ""), "commit must route to python");
		Assert.False(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "worktree", "remove", "wt" }, ""), "worktree remove must route to python");
		Assert.False(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "-c", "core.pager=cat", "status" }, ""), "-c must route to python");
		Assert.False(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "diff", "--output=out.txt" }, ""), "--output must route to python");
		Assert.False(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "grep", "-O", "sh", "pat" }, ""), "grep -O must route to python");
		Assert.False(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "grep", "-Ocat", "pat" }, ""), "grep -Ocat must route to python");
		Assert.False(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "--git-dir=.git", "status" }, ""), "--git-dir must route to python");
		Assert.False(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "-C", "/cygdrive/c/work", "status" }, ""), "cygdrive path must route to python");
		Assert.False(GitShimLauncher.IsSafeReadOnlyAgentArgs(new string[] { "--hook", "pre-commit" }, ""), "--hook must route to python");
	}
}