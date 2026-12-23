using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("GitWatch")]
[assembly: AssemblyDescription("GitWatch — Monitor Git Multi-Repositório Portable")]
[assembly: AssemblyProduct("GitWatch")]
[assembly: AssemblyVersion("0.2.5.0")]
[assembly: AssemblyFileVersion("0.2.5.0")]

namespace GitWatchLauncher
{
    internal static class Program
    {
        [STAThread]
        private static void Main()
        {
            string baseDir = AppDomain.CurrentDomain.BaseDirectory;
            string batPath = Path.Combine(baseDir, "iniciar.bat");
            string pythonwPath = Path.Combine(baseDir, ".venv", "Scripts", "pythonw.exe");
            string launcherPy = Path.Combine(baseDir, "backend", "launcher.py");

            try
            {
                bool canLaunchDirect =
                    File.Exists(pythonwPath) &&
                    File.Exists(launcherPy) &&
                    IsFrontendUpToDate(baseDir);

                if (canLaunchDirect)
                {
                    var directInfo = new ProcessStartInfo
                    {
                        FileName = pythonwPath,
                        Arguments = "\"" + launcherPy + "\"",
                        WorkingDirectory = baseDir,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                    };
                    Process.Start(directInfo);
                    return;
                }

                if (!File.Exists(batPath))
                {
                    MessageBox.Show(
                        "Arquivo 'iniciar.bat' não encontrado na pasta do GitWatch.\n\n" + baseDir,
                        "GitWatch",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Error
                    );
                    return;
                }

                var setupInfo = new ProcessStartInfo
                {
                    FileName = batPath,
                    WorkingDirectory = baseDir,
                    UseShellExecute = true,
                    WindowStyle = ProcessWindowStyle.Normal,
                };
                Process.Start(setupInfo);
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "Não foi possível iniciar o GitWatch:\n\n" + ex.Message,
                    "GitWatch - Erro ao iniciar",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
            }
        }

        private static bool IsFrontendUpToDate(string baseDir)
        {
            string distIndex = Path.Combine(baseDir, "frontend", "dist", "index.html");
            string lockFile = Path.Combine(baseDir, "frontend", "node_modules", ".package-lock.json");
            if (!File.Exists(distIndex) || !File.Exists(lockFile))
            {
                return false;
            }

            DateTime distTime = File.GetLastWriteTimeUtc(distIndex);
            DateTime lockTime = File.GetLastWriteTimeUtc(lockFile);

            string[] pkgFiles = new[]
            {
                Path.Combine(baseDir, "frontend", "package.json"),
                Path.Combine(baseDir, "frontend", "package-lock.json"),
            };
            foreach (string pkg in pkgFiles)
            {
                if (File.Exists(pkg) && File.GetLastWriteTimeUtc(pkg) > lockTime)
                {
                    return false;
                }
            }

            string[] rootSrcFiles = new[]
            {
                Path.Combine(baseDir, "frontend", "index.html"),
                Path.Combine(baseDir, "frontend", "vite.config.js"),
            };
            foreach (string src in rootSrcFiles)
            {
                if (File.Exists(src) && File.GetLastWriteTimeUtc(src) > distTime)
                {
                    return false;
                }
            }

            string srcDir = Path.Combine(baseDir, "frontend", "src");
            if (Directory.Exists(srcDir))
            {
                foreach (string file in Directory.EnumerateFiles(srcDir, "*", SearchOption.AllDirectories))
                {
                    if (File.GetLastWriteTimeUtc(file) > distTime)
                    {
                        return false;
                    }
                }
            }

            return true;
        }
    }
}
