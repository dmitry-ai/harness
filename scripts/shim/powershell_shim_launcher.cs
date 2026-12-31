// 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
using Microsoft.Win32.SafeHandles;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
// 2026-12-31
// "Add opt-in C# PowerShell shim proxy and test suite": https://github.com/dmitry-ai/harness/issues/1512
internal static class PowerShellShimLauncher {
	private const int MaxShimDepth = 4;
	internal static readonly string[] AgentEnvKeys = new string[] {
		"ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_TRAJECTORY_ID",
		"ANTIGRAVITY_AGENTAPI_EXE", "ANTIGRAVITY_SOURCE_METADATA",
		"CODEX_HOME", "CODEX_CLI_PATH", "CODEX_SANDBOX", "CODEX_THREAD_ID", "CODEX_CI",
		"CODEX_WINDOWS_REGISTERED_CORE", "OPENCODE_SESSION_ID", "OPENCODE_INSTANCE",
		"OPENCODE_ACCOUNT", "NODE_REPL_NODE_PATH", "SKY_CUA_NATIVE_PIPE",
		"HARNESS_AGENT_GIT", "UPWORK_AGENT_GIT"
	};
	internal static readonly string[] FallbackPwshCandidates = new string[] {
		@"C:\Program Files\PowerShell\7\pwsh.exe",
		@"C:\Program Files\PowerShell\7-preview\pwsh.exe",
		@"C:\Program Files (x86)\PowerShell\7\pwsh.exe",
		@"C:\tools\pwsh\pwsh.exe"
	};
	internal static readonly string[] FallbackWinPsCandidates = new string[] {
		@"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
		@"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe"
	};
	[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
	private static extern SafeFileHandle CreateFileW(string name, uint access, uint share, IntPtr sec, uint disp, uint flags, IntPtr tmpl);
	[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
	private static extern uint GetFinalPathNameByHandleW(SafeFileHandle handle, StringBuilder buf, uint bufLen, uint flags);
	internal static string[] BuildEffectiveAgentArgs(string[] args) {
		string[] src = null != args ? args : new string[0];
		bool addNoP = !ScanStartupFlags(src, IsNoProfileFlag);
		int posIdx = FindPositionalCommandIndex(src);
		List<string> r = new List<string>(src.Length + 2);
		if (addNoP) r.Add("-NoProfile");
		for (int i = 0; i < src.Length; i++) {
			if (i == posIdx) r.Add("-Command");
			r.Add(src[i]);
		}
		return r.ToArray();
	}
	internal static string BuildRawArguments(string[] args) {
		StringBuilder sb = new StringBuilder();
		for (int i = 0; null != args && i < args.Length; i++) {
			if (0 < i) sb.Append(' ');
			sb.Append(QuoteArg(args[i]));
		}
		return sb.ToString();
	}
	internal static bool IsAgentContext(Func<string, string> envGetter) {
		bool r = false;
		for (int i = 0; i < AgentEnvKeys.Length && !r; i++) {
			string t = (null != envGetter ? envGetter(AgentEnvKeys[i]) ?? "" : "").Trim();
			r = 0 < t.Length && !IsFalsyEnv(t);
		}
		return r;
	}
	internal static bool IsPwshCompatibleArgs(string[] args) {
		bool r = !ScanStartupFlags(args, IsWinPsOnlyFlag);
		if (r) {
			int posIdx = FindPositionalCommandIndex(args);
			string tok = 0 <= posIdx ? (args[posIdx] ?? "") : "";
			r = "-" != tok && "--" != tok;
		}
		return r;
	}
	internal static string ResolvePwsh(string shimDir, string pathEnv, string explicitExe) {
		return ResolveTarget(shimDir, pathEnv, explicitExe, "pwsh.exe");
	}
	internal static string ResolveRealWinPs(string shimDir, string pathEnv, string explicitExe) {
		return ResolveTarget(shimDir, pathEnv, explicitExe, "powershell.exe");
	}
	private static void AppendQuotedBody(StringBuilder sb, string arg) {
		for (int i = 0; i < arg.Length; ) {
			int bs = 0;
			while (i < arg.Length && '\\' == arg[i]) { bs++; i++; }
			if (i == arg.Length) sb.Append('\\', bs * 2);
			else if ('"' == arg[i]) { sb.Append('\\', bs * 2 + 1).Append('"'); i++; }
			else sb.Append('\\', bs).Append(arg[i++]);
		}
	}
	private static HashSet<string> BuildExcludedDirs(string shimDir) {
		HashSet<string> dirs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
		if (!string.IsNullOrEmpty(shimDir)) {
			dirs.Add(NormalizeDir(shimDir));
		}
		return dirs;
	}
	private static ProcessStartInfo BuildStartInfo(string exe, string arguments, int nextDepth) {
		ProcessStartInfo psi = new ProcessStartInfo(exe, arguments) { UseShellExecute = false };
		psi.EnvironmentVariables["HARNESS_PS_SHIM_DEPTH"] = nextDepth.ToString();
		return psi;
	}
	private static string CanonicalPath(string path) {
		string r = Path.GetFullPath(path);
		try {
			using (SafeFileHandle h = CreateFileW(r, 0, 7, IntPtr.Zero, 3, 0x02000000, IntPtr.Zero)) {
				if (null != h && !h.IsInvalid) {
					StringBuilder sb = new StringBuilder(512);
					uint n = GetFinalPathNameByHandleW(h, sb, (uint)sb.Capacity, 0);
					if (0 < n && n < sb.Capacity) r = StripWin32Prefix(sb.ToString());
				}
			}
		}
		catch (Exception) { }
		return r;
	}
	private static string CleanPathToken(string raw) {
		return (raw ?? "").Trim().Trim('"').Trim();
	}
	private static int ExecuteTarget(string exeDir, string[] args, int nextDepth) {
		int r = 2;
		if (IsAgentContext(Environment.GetEnvironmentVariable) && IsPwshCompatibleArgs(args)) {
			string explicitPwsh = CleanPathToken(Environment.GetEnvironmentVariable("HARNESS_PWSH_EXE"));
			string pwsh = ResolvePwsh(exeDir, Environment.GetEnvironmentVariable("PATH"), explicitPwsh);
			if (null != pwsh) {
				r = RunProcess(BuildStartInfo(pwsh, BuildRawArguments(BuildEffectiveAgentArgs(args)), nextDepth));
			}
			else if (0 < explicitPwsh.Length) {
				Console.Error.WriteLine("ERROR: Invalid explicit pwsh target: " + explicitPwsh);
			}
			else {
				r = RunWinPs(exeDir, args, nextDepth);
			}
		}
		else {
			r = RunWinPs(exeDir, args, nextDepth);
		}
		return r;
	}
	private static string ExtractFlagBody(string tok) {
		string r = "";
		if (!string.IsNullOrEmpty(tok) && 2 <= tok.Length && ('-' == tok[0] || '/' == tok[0]) && '-' != tok[1]) {
			int colon = tok.IndexOf(':');
			string head = 1 < colon ? tok.Substring(1, colon - 1) : (1 == colon ? "" : tok.Substring(1));
			r = head.ToLowerInvariant();
		}
		return r;
	}
	private static string FindExeInFallbacks(string[] candidates, HashSet<string> excluded) {
		string r = null;
		for (int i = 0; i < candidates.Length && null == r; i++) {
			if (IsAllowedTarget(candidates[i], excluded)) r = CanonicalPath(candidates[i]);
		}
		return r;
	}
	private static string FindExeInPath(string pathEnv, string exeName, HashSet<string> excluded) {
		string r = null;
		string[] entries = (pathEnv ?? "").Split(Path.PathSeparator);
		for (int i = 0; i < entries.Length && null == r; i++) {
			string entry = CleanPathToken(entries[i]);
			string cand = 0 < entry.Length ? Path.Combine(entry, exeName) : null;
			if (null != cand && IsAllowedTarget(cand, excluded)) r = CanonicalPath(cand);
		}
		return r;
	}
	private static int FindPositionalCommandIndex(string[] args) {
		int r = -1;
		for (int i = 0; null != args && i < args.Length; i++) {
			string tok = args[i] ?? "";
			string body = ExtractFlagBody(tok);
			if (0 == body.Length) { r = i; break; }
			if (IsCommandStopFlag(body)) break;
			if (IsValueTakingFlag(body) && 0 > tok.IndexOf(':')) i++;
		}
		return r;
	}
	private static bool IsAllowedTarget(string candidate, HashSet<string> excluded) {
		bool r = false;
		try {
			if (!string.IsNullOrEmpty(candidate) && File.Exists(candidate)) {
				string full = CanonicalPath(candidate);
				r = !IsShimDir(Path.GetDirectoryName(full), excluded);
			}
		}
		catch (Exception) { r = false; }
		return r;
	}
	private static bool IsCommandStopFlag(string body) {
		return "e" == body || "ec" == body || MatchesPrefix(body, "command", 1) || MatchesPrefix(body, "file", 1) || MatchesPrefix(body, "encodedcommand", 2);
	}
	private static bool IsFalsyEnv(string val) {
		return string.Equals("0", val, StringComparison.OrdinalIgnoreCase) || string.Equals("false", val, StringComparison.OrdinalIgnoreCase) || string.Equals("no", val, StringComparison.OrdinalIgnoreCase);
	}
	private static bool IsNoProfileFlag(string body) {
		return MatchesPrefix(body, "noprofile", 3);
	}
	private static bool IsShimDir(string dir, HashSet<string> excluded) {
		string norm = NormalizeDir(dir);
		string parent = Path.GetDirectoryName(norm);
		return excluded.Contains(norm) || File.Exists(Path.Combine(norm, "powershell_shim_launcher.cs")) || File.Exists(Path.Combine(norm, "git_shim_launcher.cs")) || (string.Equals("shim", Path.GetFileName(norm), StringComparison.OrdinalIgnoreCase) && !string.IsNullOrEmpty(parent) && File.Exists(Path.Combine(parent, "git_shim.py")));
	}
	private static bool IsValueTakingFlag(string body) {
		return "ea" == body || "ep" == body || "if" == body || "of" == body || "wd" == body
			|| MatchesPrefix(body, "configurationfile", 3) || MatchesPrefix(body, "configurationname", 3)
			|| MatchesPrefix(body, "encodedarguments", 8) || MatchesPrefix(body, "executionpolicy", 2)
			|| MatchesPrefix(body, "inputformat", 2) || MatchesPrefix(body, "outputformat", 1)
			|| MatchesPrefix(body, "windowstyle", 1) || MatchesPrefix(body, "workingdirectory", 2);
	}
	private static bool IsWinPsOnlyFlag(string body) {
		return MatchesPrefix(body, "version", 1) || MatchesPrefix(body, "psconsolefile", 2) || MatchesPrefix(body, "importsystemmodules", 3);
	}
	private static int Main(string[] args) {
		int r = 2;
		int depth = ReadShimDepth();
		if (MaxShimDepth <= depth) {
			Console.Error.WriteLine("ERROR: Recursive powershell shim invocation detected (depth=" + depth + ")");
		}
		else {
			r = ExecuteTarget(ResolveExeDir(), null != args ? args : new string[0], depth + 1);
		}
		return r;
	}
	private static bool MatchesPrefix(string body, string full, int minLen) {
		return minLen <= body.Length && body.Length <= full.Length && full.StartsWith(body, StringComparison.Ordinal);
	}
	private static bool NeedsQuoting(string arg) {
		bool r = false;
		for (int i = 0; i < arg.Length && !r; i++) {
			char ch = arg[i];
			r = ' ' == ch || '\t' == ch || '\n' == ch || '\r' == ch || '\v' == ch || '"' == ch;
		}
		return r;
	}
	private static string NormalizeDir(string dir) {
		return CanonicalPath(dir).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
	}
	private static string QuoteArg(string arg) {
		string r;
		if (null == arg || 0 == arg.Length) {
			r = "\"\"";
		}
		else if (!NeedsQuoting(arg)) {
			r = arg;
		}
		else {
			StringBuilder sb = new StringBuilder(arg.Length + 8).Append('"');
			AppendQuotedBody(sb, arg);
			r = sb.Append('"').ToString();
		}
		return r;
	}
	private static int ReadShimDepth() {
		string raw = Environment.GetEnvironmentVariable("HARNESS_PS_SHIM_DEPTH");
		int parsed;
		return string.IsNullOrEmpty(raw) ? 0 : (int.TryParse(raw, out parsed) && 0 <= parsed ? parsed : MaxShimDepth);
	}
	private static string ResolveExeDir() {
		string exePath = Assembly.GetExecutingAssembly().Location;
		return !string.IsNullOrEmpty(exePath) ? Path.GetDirectoryName(exePath) : AppDomain.CurrentDomain.BaseDirectory;
	}
	private static string ResolveTarget(string shimDir, string pathEnv, string explicitExe, string exeName) {
		HashSet<string> excluded = BuildExcludedDirs(shimDir);
		string cleaned = CleanPathToken(explicitExe);
		string[] fallbacks = string.Equals("pwsh.exe", exeName, StringComparison.OrdinalIgnoreCase) ? FallbackPwshCandidates : FallbackWinPsCandidates;
		return 0 < cleaned.Length
			? (IsAllowedTarget(cleaned, excluded) ? CanonicalPath(cleaned) : null)
			: (FindExeInPath(pathEnv, exeName, excluded) ?? FindExeInFallbacks(fallbacks, excluded));
	}
	private static int RunProcess(ProcessStartInfo psi) {
		int r = 127;
		try {
			using (Process proc = Process.Start(psi)) {
				if (null != proc) { proc.WaitForExit(); r = proc.ExitCode; }
			}
		}
		catch (Exception ex) {
			Console.Error.WriteLine("ERROR: Failed to launch PowerShell via " + psi.FileName + ": " + ex.Message);
		}
		return r;
	}
	private static int RunWinPs(string exeDir, string[] args, int nextDepth) {
		int r = 2;
		string explicitWinPs = CleanPathToken(Environment.GetEnvironmentVariable("HARNESS_REAL_POWERSHELL"));
		string winPs = ResolveRealWinPs(exeDir, Environment.GetEnvironmentVariable("PATH"), explicitWinPs);
		if (null != winPs) {
			r = RunProcess(BuildStartInfo(winPs, BuildRawArguments(args), nextDepth));
		}
		else {
			Console.Error.WriteLine(0 < explicitWinPs.Length ? "ERROR: Invalid explicit powershell target: " + explicitWinPs : "ERROR: Unable to resolve real powershell.exe");
		}
		return r;
	}
	private static bool ScanStartupFlags(string[] args, Func<string, bool> matcher) {
		bool r = false;
		for (int i = 0; null != args && i < args.Length && !r; i++) {
			string tok = args[i] ?? "";
			string body = ExtractFlagBody(tok);
			if (0 == body.Length) break;
			if (matcher(body)) { r = true; break; }
			if (IsCommandStopFlag(body)) break;
			if (IsValueTakingFlag(body) && 0 > tok.IndexOf(':')) i++;
		}
		return r;
	}
	private static string StripWin32Prefix(string resolved) {
		return resolved.StartsWith(@"\\?\UNC\", StringComparison.Ordinal) ? @"\\" + resolved.Substring(8) : (resolved.StartsWith(@"\\?\", StringComparison.Ordinal) ? resolved.Substring(4) : resolved);
	}
}