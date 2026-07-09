using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        string projectDirectory = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(
            Path.Combine(Path.Combine(projectDirectory, "venv"), "Scripts"),
            "pythonw.exe"
        );
        string main = Path.Combine(projectDirectory, "main.py");

        if (!File.Exists(python) || !File.Exists(main))
        {
            MessageBox.Show(
                "Os arquivos do Expedire Enterprise não foram encontrados.",
                "Expedire Enterprise",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
            return;
        }

        ProcessStartInfo startInfo = new ProcessStartInfo();
        startInfo.FileName = python;
        startInfo.Arguments = "\"" + main + "\"";
        startInfo.WorkingDirectory = projectDirectory;
        startInfo.UseShellExecute = false;
        Process child = Process.Start(startInfo);
        if (child != null)
        {
            child.WaitForExit();
        }
    }
}
