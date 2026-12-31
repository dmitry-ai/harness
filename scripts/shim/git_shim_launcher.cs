// 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
using Microsoft.Win32.SafeHandles;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
// 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
// 2026-12-31
// "Land zero-Python C# Git shim binary and launcher tests":
// https://github.com/dmitry-ai/harness/issues/1498
internal static class GitShimLauncher {
	private const int MaxShimDepth = 4;
	internal static readonly string[] AgentEnvKeys = new string[] {
		"ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_TRAJECTORY_ID",
		"ANTIGRAVITY_AGENTAPI_EXE", "ANTIGRAVITY_SOURCE_METADATA",
		"CODEX_HOME", "CODEX_CLI_PATH", "CODEX_SANDBOX", "CODEX_THREAD_ID", "CODEX_CI",
		"CODEX_WINDOWS_REGISTERED_CORE", "OPENCODE_SESSION_ID", "OPENCODE_INSTANCE",
		"OPENCODE_ACCOUNT", "NODE_REPL_NODE_PATH", "SKY_CUA_NATIVE_PIPE",
		"HARNESS_AGENT_GIT", "UPWORK_AGENT_GIT"
	};
	internal static readonly string[] FallbackGitCandidates = new string[] {
		@"C:\tools\git\cmd\git.exe", @"C:\Program Files\Git\cmd\git.exe",
		@"C:\Program Files\Git\bin\git.exe", @"C:\Program Files (x86)\Git\cmd\git.exe",
		@"C:\tools\cygwin\bin\git.exe"
	};
	private static readonly HashSet<string> ReadOnlySubcommands = new HashSet<string>(StringComparer.OrdinalIgnoreCase) {
		"cat-file", "check-ignore", "describe", "diff", "grep", "log",
		"ls-files", "ls-tree", "merge-base", "rev-list", "rev-parse", "show", "status"
	};
	private static readonly HashSet<string> SafeGlobalFlags = new HashSet<string>(StringComparer.Ordinal) {
		"--glob-pathspecs", "--icase-pathspecs", "--literal-pathspecs",
		"--no-optional-locks", "--no-pager", "--noglob-pathspecs"
	};
	private static readonly string[] UnsafePostOptionPrefixes = new string[] {
		"--exec", "--ext-diff", "--open-files-in-pager", "--output", "--textconv", "--upload-pack"
	};
	[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
	private static extern SafeFileHandle CreateFileW(string name, uint access, uint share, IntPtr sec, uint disp, uint flags, IntPtr tmpl);
	[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
	private static extern uint GetFinalPathNameByHandleW(SafeFileHandle handle, StringBuilder buf, uint bufLen, uint flags);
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
	internal static bool IsSafeReadOnlyAgentArgs(string[] args, string shimMode) {
		bool r = false;
		if (null != args && 0 < args.Length && !string.Equals("reject", (shimMode ?? "").Trim(), StringComparison.OrdinalIgnoreCase) && !HasPosixDrivePath(args)) {
			int idx = ScanSafeGlobalOpts(args);
			r = 0 <= idx && idx < args.Length && ReadOnlySubcommands.Contains(args[idx]) && !HasUnsafePostOption(args, idx + 1);
		}
		return r;
	}
	internal static string ResolveRealGit(string shimDir, string pathEnv, string explicitGit) {
		HashSet<string> excluded = BuildExcludedDirs(shimDir);
		string cleaned = CleanPathToken(explicitGit);
		return 0 < cleaned.Length && File.Exists(cleaned)
			? (IsAllowedGitCandidate(cleaned, excluded) ? CanonicalPath(cleaned) : null)
			: (FindGitInPath(pathEnv, excluded) ?? FindGitInFallbacks(excluded));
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
			string norm = NormalizeDir(shimDir);
			dirs.Add(norm);
			string parent = Path.GetDirectoryName(norm);
			if (!string.IsNullOrEmpty(parent)) dirs.Add(NormalizeDir(parent));
		}
		return dirs;
	}
	private static ProcessStartInfo BuildStartInfo(string exe, string arguments, int nextDepth, bool setOptionalLocks) {
		ProcessStartInfo psi = new ProcessStartInfo(exe, arguments) { UseShellExecute = false };
		psi.EnvironmentVariables["HARNESS_GIT_SHIM_DEPTH"] = nextDepth.ToString();
		if (setOptionalLocks) psi.EnvironmentVariables["GIT_OPTIONAL_LOCKS"] = "0";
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
	private static string FindGitInFallbacks(HashSet<string> excluded) {
		string r = null;
		for (int i = 0; i < FallbackGitCandidates.Length && null == r; i++) {
			if (IsAllowedGitCandidate(FallbackGitCandidates[i], excluded)) r = CanonicalPath(FallbackGitCandidates[i]);
		}
		return r;
	}
	private static string FindGitInPath(string pathEnv, HashSet<string> excluded) {
		string r = null;
		string[] entries = (pathEnv ?? "").Split(Path.PathSeparator);
		for (int i = 0; i < entries.Length && null == r; i++) {
			string entry = CleanPathToken(entries[i]);
			string cand = 0 < entry.Length ? Path.Combine(entry, "git.exe") : null;
			if (null != cand && IsAllowedGitCandidate(cand, excluded)) r = CanonicalPath(cand);
		}
		return r;
	}
	private static bool HasPosixDrivePath(string[] args) {
		bool r = false;
		for (int i = 0; i < args.Length && !r; i++) {
			string tok = args[i] ?? "";
			r = tok.StartsWith("/cygdrive/", StringComparison.OrdinalIgnoreCase) || tok.StartsWith("/mnt/", StringComparison.OrdinalIgnoreCase);
		}
		return r;
	}
	private static bool HasUnsafePostOption(string[] args, int startIdx) {
		bool r = false;
		for (int i = startIdx; i < args.Length && !r; i++) {
			string tok = args[i] ?? "";
			if ("--" == tok) break;
			r = IsUnsafePostToken(tok);
		}
		return r;
	}
	private static bool IsAllowedGitCandidate(string candidate, HashSet<string> excluded) {
		bool r = false;
		try {
			if (!string.IsNullOrEmpty(candidate) && File.Exists(candidate)) {
				string full = CanonicalPath(candidate);
				r = !string.Equals("git_shim.py", Path.GetFileName(full), StringComparison.OrdinalIgnoreCase) && !IsShimDir(Path.GetDirectoryName(full), excluded);
			}
		}
		catch (Exception) { r = false; }
		return r;
	}
	private static bool IsFalsyEnv(string val) {
		return string.Equals("0", val, StringComparison.OrdinalIgnoreCase) || string.Equals("false", val, StringComparison.OrdinalIgnoreCase) || string.Equals("no", val, StringComparison.OrdinalIgnoreCase);
	}
	private static bool IsShimDir(string dir, HashSet<string> excluded) {
		string norm = NormalizeDir(dir);
		string parent = Path.GetDirectoryName(norm);
		return excluded.Contains(norm) || File.Exists(Path.Combine(norm, "git_shim.py")) || (string.Equals("shim", Path.GetFileName(norm), StringComparison.OrdinalIgnoreCase) && !string.IsNullOrEmpty(parent) && File.Exists(Path.Combine(parent, "git_shim.py")));
	}
	private static bool IsUnsafePostToken(string tok) {
		bool r = tok.StartsWith("-O", StringComparison.Ordinal);
		for (int j = 0; j < UnsafePostOptionPrefixes.Length && !r; j++) {
			string pfx = UnsafePostOptionPrefixes[j];
			r = string.Equals(tok, pfx, StringComparison.OrdinalIgnoreCase) || tok.StartsWith(pfx + "=", StringComparison.OrdinalIgnoreCase);
		}
		return r;
	}
	private static int LaunchPythonShim(string exeDir, string[] args, int nextDepth) {
		string shimScript = Path.GetFullPath(Path.Combine(exeDir, "..", "git_shim.py"));
		int r = 2;
		if (!File.Exists(shimScript)) {
			Console.Error.WriteLine("ERROR: git_shim.py not found at " + shimScript);
		}
		else {
			string raw = BuildRawArguments(args);
			string pyArgs = 0 < raw.Length ? QuoteArg(shimScript) + " " + raw : QuoteArg(shimScript);
			r = RunProcess(BuildStartInfo(ResolvePython(), pyArgs, nextDepth, true), true);
		}
		return r;
	}
	private static int Main(string[] args) {
		int r = 2;
		int depth = ReadShimDepth();
		if (MaxShimDepth <= depth) {
			Console.Error.WriteLine("ERROR: Recursive git shim invocation detected (depth=" + depth + ")");
		}
		else {
			string exeDir = ResolveExeDir();
			bool isHook = null != args && 2 <= args.Length && "--hook" == args[0];
			bool isAgent = IsAgentContext(Environment.GetEnvironmentVariable);
			string shimMode = Environment.GetEnvironmentVariable("GIT_SHIM_MODE") ?? Environment.GetEnvironmentVariable("UPWORK_GIT_SHIM_MODE") ?? "";
			string realGit = (!isHook && (!isAgent || IsSafeReadOnlyAgentArgs(args, shimMode))) ? ResolveRealGit(exeDir, Environment.GetEnvironmentVariable("PATH"), Environment.GetEnvironmentVariable("UPWORK_REAL_GIT")) : null;
			r = null != realGit ? RunProcess(BuildStartInfo(realGit, BuildRawArguments(args), depth + 1, isAgent), false) : LaunchPythonShim(exeDir, args, depth + 1);
		}
		return r;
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
		string raw = Environment.GetEnvironmentVariable("HARNESS_GIT_SHIM_DEPTH");
		int parsed;
		return string.IsNullOrEmpty(raw) ? 0 : (int.TryParse(raw, out parsed) && 0 <= parsed ? parsed : MaxShimDepth);
	}
	private static string ResolveExeDir() {
		string exePath = Assembly.GetExecutingAssembly().Location;
		return !string.IsNullOrEmpty(exePath) ? Path.GetDirectoryName(exePath) : AppDomain.CurrentDomain.BaseDirectory;
	}
	private static string ResolvePython() {
		string envPy = Environment.GetEnvironmentVariable("HARNESS_PYTHON");
		return !string.IsNullOrEmpty(envPy) && File.Exists(envPy) ? envPy : "python";
	}
	private static int RunProcess(ProcessStartInfo psi, bool logErrors) {
		int r = 127;
		try {
			using (Process proc = Process.Start(psi)) {
				if (null != proc) { proc.WaitForExit(); r = proc.ExitCode; }
			}
		}
		catch (Exception ex) {
			if (logErrors) Console.Error.WriteLine("ERROR: Failed to launch git shim via " + psi.FileName + ": " + ex.Message);
		}
		return r;
	}
	private static int ScanSafeGlobalOpts(string[] args) {
		int idx = 0;
		while (idx < args.Length) {
			string tok = args[idx] ?? "";
			if ("-C" == tok) {
				if (idx + 1 >= args.Length) { idx = -1; break; }
				idx += 2;
			}
			else if (SafeGlobalFlags.Contains(tok)) idx++;
			else { idx = tok.StartsWith("-", StringComparison.Ordinal) ? -1 : idx; break; }
		}
		return idx;
	}
	private static string StripWin32Prefix(string resolved) {
		return resolved.StartsWith(@"\\?\UNC\", StringComparison.Ordinal) ? @"\\" + resolved.Substring(8) : (resolved.StartsWith(@"\\?\", StringComparison.Ordinal) ? resolved.Substring(4) : resolved);
	}
}