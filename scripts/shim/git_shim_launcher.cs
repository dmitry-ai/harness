// 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;
// 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
internal static class GitShimLauncher {
	private const int MaxShimDepth = 4;
	private static string BuildArguments(string shimScript, string[] args) {
		StringBuilder sb = new StringBuilder();
		sb.Append(QuoteArg(shimScript));
		if (null != args) {
			for (int i = 0; i < args.Length; i++) {
				sb.Append(' ');
				sb.Append(QuoteArg(args[i]));
			}
		}
		return sb.ToString();
	}
	private static int Main(string[] args) {
		int r = 2;
		int depth = ReadShimDepth();
		if (MaxShimDepth <= depth) {
			Console.Error.WriteLine("ERROR: Recursive git shim invocation detected (depth=" + depth + ")");
		}
		else {
			string shimScript = ResolveShimScript();
			if (!File.Exists(shimScript)) {
				Console.Error.WriteLine("ERROR: git_shim.py not found at " + shimScript);
			}
			else {
				r = RunShim(ResolvePython(), BuildArguments(shimScript, args), depth + 1);
			}
		}
		return r;
	}
	private static bool NeedsQuoting(string arg) {
		bool r = false;
		for (int i = 0; i < arg.Length; i++) {
			char ch = arg[i];
			if (' ' == ch || '\t' == ch || '\n' == ch || '\r' == ch || '\v' == ch || '"' == ch) {
				r = true;
				break;
			}
		}
		return r;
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
			StringBuilder sb = new StringBuilder(arg.Length + 8);
			sb.Append('"');
			int i = 0;
			while (i < arg.Length) {
				int bs = 0;
				while (i < arg.Length && '\\' == arg[i]) {
					bs++;
					i++;
				}
				if (i == arg.Length) {
					sb.Append('\\', bs * 2);
				}
				else if ('"' == arg[i]) {
					sb.Append('\\', bs * 2 + 1);
					sb.Append('"');
					i++;
				}
				else {
					if (0 < bs) {
						sb.Append('\\', bs);
					}
					sb.Append(arg[i]);
					i++;
				}
			}
			sb.Append('"');
			r = sb.ToString();
		}
		return r;
	}
	private static int ReadShimDepth() {
		int r = 0;
		string raw = Environment.GetEnvironmentVariable("HARNESS_GIT_SHIM_DEPTH");
		if (!string.IsNullOrEmpty(raw)) {
			int parsed;
			r = int.TryParse(raw, out parsed) && 0 <= parsed ? parsed : MaxShimDepth;
		}
		return r;
	}
	private static string ResolvePython() {
		string envPy = Environment.GetEnvironmentVariable("HARNESS_PYTHON");
		return !string.IsNullOrEmpty(envPy) && File.Exists(envPy) ? envPy : "python";
	}
	private static string ResolveShimScript() {
		string exePath = Assembly.GetExecutingAssembly().Location;
		string exeDir = !string.IsNullOrEmpty(exePath) ? Path.GetDirectoryName(exePath) : AppDomain.CurrentDomain.BaseDirectory;
		return Path.GetFullPath(Path.Combine(exeDir, "..", "git_shim.py"));
	}
	private static int RunShim(string pyExe, string arguments, int nextDepth) {
		int r = 127;
		try {
			Environment.SetEnvironmentVariable("GIT_OPTIONAL_LOCKS", "0");
			Environment.SetEnvironmentVariable("HARNESS_GIT_SHIM_DEPTH", nextDepth.ToString());
			ProcessStartInfo psi = new ProcessStartInfo(pyExe, arguments);
			psi.UseShellExecute = false;
			using (Process proc = Process.Start(psi)) {
				if (null != proc) {
					proc.WaitForExit();
					r = proc.ExitCode;
				}
			}
		}
		catch (Exception ex) {
			Console.Error.WriteLine("ERROR: Failed to launch git shim via " + pyExe + ": " + ex.Message);
		}
		return r;
	}
}