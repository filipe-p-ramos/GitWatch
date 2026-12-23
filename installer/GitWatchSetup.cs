using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("GitWatch Setup")]
[assembly: AssemblyDescription("Instalador oficial do GitWatch para Windows")]
[assembly: AssemblyProduct("GitWatch")]
[assembly: AssemblyVersion("0.2.0.0")]
[assembly: AssemblyFileVersion("0.2.0.0")]

namespace GitWatchSetup
{
    internal static class Program
    {
        [STAThread]
        private static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SetupForm());
        }
    }

    internal sealed class SetupForm : Form
    {
        private const string AppName = "GitWatch";
        private const string AppVersion = "0.2.0";
        private const string PayloadResourceName = "GitWatch.payload.zip";

        private readonly TextBox _txtPath;
        private readonly Button _btnBrowse;
        private readonly CheckBox _chkDesktop;
        private readonly CheckBox _chkStartMenu;
        private readonly CheckBox _chkLaunch;
        private readonly ProgressBar _progress;
        private readonly Label _lblStatus;
        private readonly TextBox _txtLog;
        private readonly Button _btnInstall;
        private readonly Button _btnCancel;

        private bool _installing;
        private bool _installed;

        public SetupForm()
        {
            Text = "Instalador — " + AppName + " v" + AppVersion;
            StartPosition = FormStartPosition.CenterScreen;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = true;
            ClientSize = new Size(520, 415);
            BackColor = Color.FromArgb(24, 24, 24);
            ForeColor = Color.FromArgb(232, 232, 234);
            Font = new Font("Segoe UI", 9f, FontStyle.Regular);

            try
            {
                Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            }
            catch
            {
                // Ignora se ícone não estiver disponível
            }

            // Cabeçalho
            var header = new Panel
            {
                Dock = DockStyle.Top,
                Height = 68,
                BackColor = Color.FromArgb(22, 22, 22),
            };
            var lblTitle = new Label
            {
                Text = "Instalar " + AppName + "  v" + AppVersion,
                Font = new Font("Segoe UI", 13.5f, FontStyle.Bold),
                ForeColor = Color.FromArgb(232, 232, 234),
                Location = new Point(20, 12),
                AutoSize = true,
            };
            var lblSub = new Label
            {
                Text = "Monitor Git multi-repositório portable para Windows",
                Font = new Font("Segoe UI", 9f, FontStyle.Regular),
                ForeColor = Color.FromArgb(161, 161, 170),
                Location = new Point(21, 39),
                AutoSize = true,
            };
            var border = new Panel
            {
                Dock = DockStyle.Bottom,
                Height = 1,
                BackColor = Color.FromArgb(49, 49, 53),
            };
            header.Controls.Add(lblTitle);
            header.Controls.Add(lblSub);
            header.Controls.Add(border);
            Controls.Add(header);

            // Pasta de instalação
            var lblPath = new Label
            {
                Text = "Pasta de instalação:",
                Location = new Point(20, 84),
                AutoSize = true,
                ForeColor = Color.FromArgb(200, 200, 208),
            };
            Controls.Add(lblPath);

            string defaultDir = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "Programs",
                AppName
            );
            _txtPath = new TextBox
            {
                Text = defaultDir,
                Location = new Point(20, 106),
                Size = new Size(382, 24),
                BackColor = Color.FromArgb(44, 44, 48),
                ForeColor = Color.FromArgb(232, 232, 234),
                BorderStyle = BorderStyle.FixedSingle,
            };
            Controls.Add(_txtPath);

            _btnBrowse = new Button
            {
                Text = "Procurar...",
                Location = new Point(410, 104),
                Size = new Size(90, 26),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(37, 37, 40),
                ForeColor = Color.FromArgb(232, 232, 234),
                Cursor = Cursors.Hand,
            };
            _btnBrowse.FlatAppearance.BorderColor = Color.FromArgb(63, 63, 70);
            _btnBrowse.Click += OnBrowseClick;
            Controls.Add(_btnBrowse);

            // Opções
            _chkDesktop = new CheckBox
            {
                Text = "Criar atalho na Área de Trabalho",
                Checked = true,
                Location = new Point(20, 140),
                AutoSize = true,
                ForeColor = Color.FromArgb(215, 215, 222),
            };
            _chkStartMenu = new CheckBox
            {
                Text = "Criar atalho no Menu Iniciar",
                Checked = true,
                Location = new Point(20, 164),
                AutoSize = true,
                ForeColor = Color.FromArgb(215, 215, 222),
            };
            _chkLaunch = new CheckBox
            {
                Text = "Iniciar o GitWatch ao concluir",
                Checked = true,
                Location = new Point(20, 188),
                AutoSize = true,
                ForeColor = Color.FromArgb(215, 215, 222),
            };
            Controls.Add(_chkDesktop);
            Controls.Add(_chkStartMenu);
            Controls.Add(_chkLaunch);

            // Status e barra de progresso
            _lblStatus = new Label
            {
                Text = "Pronto para instalar. Não requer privilégios de administrador.",
                Location = new Point(20, 220),
                Size = new Size(480, 18),
                ForeColor = Color.FromArgb(161, 161, 170),
            };
            Controls.Add(_lblStatus);

            _progress = new ProgressBar
            {
                Location = new Point(20, 242),
                Size = new Size(480, 16),
                Minimum = 0,
                Maximum = 100,
                Value = 0,
                Style = ProgressBarStyle.Continuous,
            };
            Controls.Add(_progress);

            _txtLog = new TextBox
            {
                Location = new Point(20, 266),
                Size = new Size(480, 92),
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                BackColor = Color.FromArgb(18, 18, 20),
                ForeColor = Color.FromArgb(180, 180, 190),
                BorderStyle = BorderStyle.FixedSingle,
                Font = new Font("Consolas", 8.2f, FontStyle.Regular),
            };
            Controls.Add(_txtLog);

            // Botões inferiores
            _btnInstall = new Button
            {
                Text = "Instalar",
                Location = new Point(314, 372),
                Size = new Size(92, 30),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(14, 99, 156),
                ForeColor = Color.White,
                Font = new Font("Segoe UI", 9f, FontStyle.Bold),
                Cursor = Cursors.Hand,
            };
            _btnInstall.FlatAppearance.BorderColor = Color.FromArgb(55, 148, 255);
            _btnInstall.Click += OnInstallClick;
            Controls.Add(_btnInstall);

            _btnCancel = new Button
            {
                Text = "Cancelar",
                Location = new Point(414, 372),
                Size = new Size(86, 30),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(37, 37, 40),
                ForeColor = Color.FromArgb(232, 232, 234),
                Cursor = Cursors.Hand,
            };
            _btnCancel.FlatAppearance.BorderColor = Color.FromArgb(63, 63, 70);
            _btnCancel.Click += (s, e) => Close();
            Controls.Add(_btnCancel);

            AcceptButton = _btnInstall;
            FormClosing += (s, e) =>
            {
                if (_installing)
                {
                    e.Cancel = true;
                }
            };
        }

        private void OnBrowseClick(object sender, EventArgs e)
        {
            using (var dlg = new FolderBrowserDialog())
            {
                dlg.Description = "Escolha onde instalar o GitWatch:";
                dlg.SelectedPath = _txtPath.Text;
                if (dlg.ShowDialog(this) == DialogResult.OK && !string.IsNullOrWhiteSpace(dlg.SelectedPath))
                {
                    string selected = dlg.SelectedPath.Trim();
                    string leaf = Path.GetFileName(selected.TrimEnd('\\', '/'));
                    if (!string.Equals(leaf, AppName, StringComparison.OrdinalIgnoreCase))
                    {
                        selected = Path.Combine(selected, AppName);
                    }
                    _txtPath.Text = selected;
                }
            }
        }

        private async void OnInstallClick(object sender, EventArgs e)
        {
            if (_installed)
            {
                Close();
                return;
            }
            if (_installing) return;

            string targetDir = _txtPath.Text.Trim();
            if (string.IsNullOrWhiteSpace(targetDir))
            {
                MessageBox.Show(this, "Informe uma pasta de instalação válida.", AppName, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            try
            {
                targetDir = Path.GetFullPath(targetDir);
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, "Caminho inválido: " + ex.Message, AppName, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            bool makeDesktop = _chkDesktop.Checked;
            bool makeStartMenu = _chkStartMenu.Checked;
            bool launchAfter = _chkLaunch.Checked;

            _installing = true;
            _btnInstall.Enabled = false;
            _btnBrowse.Enabled = false;
            _txtPath.Enabled = false;
            _chkDesktop.Enabled = false;
            _chkStartMenu.Enabled = false;
            _chkLaunch.Enabled = false;
            _btnCancel.Enabled = false;
            _txtLog.Clear();

            try
            {
                await Task.Run(() => RunInstallation(targetDir, makeDesktop, makeStartMenu));
                UpdateProgress(100, "Instalação concluída com sucesso!");
                AppendLog("Pronto! GitWatch instalado em: " + targetDir);

                _installed = true;
                _installing = false;
                _btnInstall.Text = "Concluir";
                _btnInstall.Enabled = true;

                string exePath = Path.Combine(targetDir, "GitWatch.exe");
                if (launchAfter && File.Exists(exePath))
                {
                    try
                    {
                        Process.Start(new ProcessStartInfo
                        {
                            FileName = exePath,
                            WorkingDirectory = targetDir,
                            UseShellExecute = true,
                        });
                    }
                    catch
                    {
                        // Ignora erro de launch opcional
                    }
                    Close();
                }
            }
            catch (Exception ex)
            {
                _installing = false;
                _btnInstall.Enabled = true;
                _btnBrowse.Enabled = true;
                _txtPath.Enabled = true;
                _chkDesktop.Enabled = true;
                _chkStartMenu.Enabled = true;
                _chkLaunch.Enabled = true;
                _btnCancel.Enabled = true;
                UpdateProgress(0, "Falha na instalação.");
                AppendLog("ERRO: " + ex.Message);
                MessageBox.Show(this, ex.Message, "Erro na instalação do GitWatch", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private void RunInstallation(string installDir, bool makeDesktop, bool makeStartMenu)
        {
            UpdateProgress(8, "Extraindo arquivos do GitWatch...");
            Directory.CreateDirectory(installDir);
            ExtractPayloadSafely(installDir);
            AppendLog("Arquivos extraídos em " + installDir);

            UpdateProgress(30, "Verificando Python e Git...");
            string gitCheck = TryFindExecutable("git", "--version");
            if (gitCheck == null)
            {
                AppendLog("AVISO: Git não encontrado no PATH. Instale em https://git-scm.com/download/win");
            }
            else
            {
                AppendLog("Git detectado: " + gitCheck);
            }

            string pythonCmd = FindPythonCommand();
            if (pythonCmd == null)
            {
                Invoke((Action)(() =>
                {
                    var ans = MessageBox.Show(
                        this,
                        "Os arquivos do GitWatch foram instalados, mas o Python 3.11+ não foi encontrado neste computador.\n\n" +
                        "Deseja abrir a página oficial do Python para instalar?\n" +
                        "(Marque 'Add Python to PATH' durante a instalação e depois abra o GitWatch.)",
                        "Python necessário",
                        MessageBoxButtons.YesNo,
                        MessageBoxIcon.Information
                    );
                    if (ans == DialogResult.Yes)
                    {
                        Process.Start(new ProcessStartInfo("https://www.python.org/downloads/") { UseShellExecute = true });
                    }
                }));
                AppendLog("AVISO: Python não encontrado — ambiente .venv será criado ao abrir iniciar.bat depois de instalar o Python.");
            }
            else
            {
                AppendLog("Python detectado: " + pythonCmd);
                SetupPythonVenv(installDir, pythonCmd);
            }

            UpdateProgress(88, "Criando atalhos...");
            string exePath = Path.Combine(installDir, "GitWatch.exe");
            string iconPath = Path.Combine(installDir, "assets", "gitwatch.ico");
            if (makeDesktop)
            {
                string desktopLnk = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
                    "GitWatch.lnk"
                );
                CreateShortcut(desktopLnk, exePath, installDir, iconPath, "GitWatch — Monitor Git Multi-Repositório");
                AppendLog("Atalho criado na Área de Trabalho.");
            }
            if (makeStartMenu)
            {
                string programsDir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                    AppName
                );
                Directory.CreateDirectory(programsDir);
                string startLnk = Path.Combine(programsDir, "GitWatch.lnk");
                CreateShortcut(startLnk, exePath, installDir, iconPath, "GitWatch — Monitor Git Multi-Repositório");
                AppendLog("Atalho criado no Menu Iniciar.");
            }

            if (gitCheck == null)
            {
                Invoke((Action)(() =>
                {
                    MessageBox.Show(
                        this,
                        "A instalação foi concluída, mas o Git não foi encontrado no PATH.\n" +
                        "Instale o Git (https://git-scm.com/download/win) para monitorar seus repositórios.",
                        "Git recomendado",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Information
                    );
                }));
            }
        }

        private void ExtractPayloadSafely(string installDir)
        {
            var asm = Assembly.GetExecutingAssembly();
            using (Stream stream = asm.GetManifestResourceStream(PayloadResourceName))
            {
                if (stream == null)
                {
                    throw new InvalidOperationException("Pacote interno do GitWatch não encontrado no instalador.");
                }

                string rootFull = Path.GetFullPath(installDir);
                if (!rootFull.EndsWith(Path.DirectorySeparatorChar.ToString()))
                {
                    rootFull += Path.DirectorySeparatorChar;
                }

                using (var archive = new ZipArchive(stream, ZipArchiveMode.Read))
                {
                    foreach (ZipArchiveEntry entry in archive.Entries)
                    {
                        string rel = entry.FullName.Replace('/', Path.DirectorySeparatorChar);
                        if (string.IsNullOrEmpty(rel)) continue;

                        string destPath = Path.GetFullPath(Path.Combine(rootFull, rel));
                        // Defesa anti-Zip Slip (Path Traversal)
                        if (!destPath.StartsWith(rootFull, StringComparison.OrdinalIgnoreCase))
                        {
                            throw new InvalidOperationException("Entrada insegura detectada no pacote: " + entry.FullName);
                        }

                        if (string.IsNullOrEmpty(entry.Name))
                        {
                            Directory.CreateDirectory(destPath);
                            continue;
                        }

                        // Nunca sobrescreve .env ou config.json em atualizações
                        string normalizedRel = rel.ToLowerInvariant();
                        if ((normalizedRel == ".env" || normalizedRel == @"data\config.json") && File.Exists(destPath))
                        {
                            continue;
                        }

                        string parent = Path.GetDirectoryName(destPath);
                        if (!string.IsNullOrEmpty(parent))
                        {
                            Directory.CreateDirectory(parent);
                        }
                        entry.ExtractToFile(destPath, true);
                    }
                }
            }
        }

        private void SetupPythonVenv(string installDir, string pythonCmd)
        {
            string venvDir = Path.Combine(installDir, ".venv");
            string venvPython = Path.Combine(venvDir, "Scripts", "python.exe");
            string reqFile = Path.Combine(installDir, "requirements.txt");

            if (!File.Exists(venvPython))
            {
                UpdateProgress(42, "Criando ambiente virtual Python (.venv)...");
                AppendLog("Criando .venv...");
                int code = RunSilent(pythonCmd, "-m venv \"" + venvDir + "\"", installDir);
                if (code != 0 || !File.Exists(venvPython))
                {
                    throw new InvalidOperationException("Falha ao criar o ambiente virtual Python (.venv). Código: " + code);
                }
            }

            if (File.Exists(reqFile))
            {
                UpdateProgress(60, "Instalando dependências do GitWatch (pode levar ~30s)...");
                AppendLog("Instalando pacotes Python (FastAPI, pywebview, watchfiles...)...");
                int pipCode = RunSilent(venvPython, "-m pip install --disable-pip-version-check -r \"" + reqFile + "\"", installDir);
                if (pipCode != 0)
                {
                    throw new InvalidOperationException("Falha ao instalar dependências Python (requirements.txt). Código: " + pipCode);
                }
                AppendLog("Dependências instaladas com sucesso!");
            }
        }

        private static string FindPythonCommand()
        {
            string[] candidates = new[] { "python", "py" };
            foreach (string cand in candidates)
            {
                string args = cand == "py" ? "-3 --version" : "--version";
                string ver = TryFindExecutable(cand, args);
                if (ver != null && ver.StartsWith("Python 3.", StringComparison.OrdinalIgnoreCase))
                {
                    return cand;
                }
            }
            return null;
        }

        private static string TryFindExecutable(string fileName, string args)
        {
            try
            {
                var info = new ProcessStartInfo
                {
                    FileName = fileName,
                    Arguments = args,
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    CreateNoWindow = true,
                };
                using (var p = Process.Start(info))
                {
                    if (p == null) return null;
                    string output = (p.StandardOutput.ReadToEnd() + "\n" + p.StandardError.ReadToEnd()).Trim();
                    p.WaitForExit(5000);
                    if (p.ExitCode == 0 && !string.IsNullOrEmpty(output))
                    {
                        return output.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries)[0];
                    }
                }
            }
            catch
            {
                // Não encontrado
            }
            return null;
        }

        private int RunSilent(string fileName, string args, string workDir)
        {
            var info = new ProcessStartInfo
            {
                FileName = fileName,
                Arguments = args,
                WorkingDirectory = workDir,
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                CreateNoWindow = true,
            };
            using (var p = Process.Start(info))
            {
                if (p == null) return -1;
                p.OutputDataReceived += (s, e) =>
                {
                    if (!string.IsNullOrWhiteSpace(e.Data))
                    {
                        AppendLog("  " + e.Data);
                    }
                };
                p.ErrorDataReceived += (s, e) =>
                {
                    if (!string.IsNullOrWhiteSpace(e.Data))
                    {
                        AppendLog("  " + e.Data);
                    }
                };
                p.BeginOutputReadLine();
                p.BeginErrorReadLine();
                p.WaitForExit();
                return p.ExitCode;
            }
        }

        private static void CreateShortcut(string lnkPath, string targetPath, string workDir, string iconPath, string desc)
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            if (shellType == null) return;
            object shell = Activator.CreateInstance(shellType);
            object shortcut = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { lnkPath });
            Type scType = shortcut.GetType();
            scType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, shortcut, new object[] { targetPath });
            scType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, shortcut, new object[] { workDir });
            scType.InvokeMember("Description", BindingFlags.SetProperty, null, shortcut, new object[] { desc });
            if (File.Exists(iconPath))
            {
                scType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, shortcut, new object[] { iconPath + ",0" });
            }
            scType.InvokeMember("Save", BindingFlags.InvokeMethod, null, shortcut, null);
        }

        private void UpdateProgress(int value, string status)
        {
            if (InvokeRequired)
            {
                Invoke((Action)(() => UpdateProgress(value, status)));
                return;
            }
            _progress.Value = Math.Max(0, Math.Min(100, value));
            _lblStatus.Text = status;
        }

        private void AppendLog(string line)
        {
            if (InvokeRequired)
            {
                Invoke((Action)(() => AppendLog(line)));
                return;
            }
            _txtLog.AppendText(line + Environment.NewLine);
        }
    }
}
