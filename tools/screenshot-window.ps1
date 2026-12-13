Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class DpiHelper {
    [DllImport("shcore.dll")]
    public static extern int SetProcessDpiAwareness(int value);
}
public class WindowHelper {
    [DllImport("user32.dll")]
    public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);
    [DllImport("user32.dll")]
    public static extern bool PrintWindow(IntPtr hWnd, IntPtr hdc, uint flags);
    [DllImport("user32.dll")]
    public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")]
    public static extern bool ShowWindow(IntPtr hWnd, int cmd);
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT { public int Left, Top, Right, Bottom; }
}
'@

try { [void][DpiHelper]::SetProcessDpiAwareness(2) } catch { }

$proc = Get-Process | Where-Object { $_.MainWindowTitle -like "*SongFix*" } | Select-Object -First 1
if (-not $proc) {
    Write-Output "no SongFix window found"
    exit 1
}

$handle = $proc.MainWindowHandle
[void][WindowHelper]::ShowWindow($handle, 5)
[void][WindowHelper]::SetForegroundWindow($handle)
Start-Sleep -Milliseconds 700

$rect = [WindowHelper+RECT]::new()
[void][WindowHelper]::GetWindowRect($handle, [ref]$rect)
$width = $rect.Right - $rect.Left
$height = $rect.Bottom - $rect.Top

$bitmap = New-Object System.Drawing.Bitmap $width, $height
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$hdc = $graphics.GetHdc()
$ok = [WindowHelper]::PrintWindow($handle, $hdc, 2)
$graphics.ReleaseHdc($hdc)

$target = Join-Path (Get-Location) "shot-window.png"
$bitmap.Save($target, [System.Drawing.Imaging.ImageFormat]::Png)
$graphics.Dispose()
$bitmap.Dispose()
Write-Output "saved $target ($width x $height) printwindow=$ok"
