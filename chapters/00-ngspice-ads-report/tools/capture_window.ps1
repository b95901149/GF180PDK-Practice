# Capture one top-level window (matched by title regex, optionally by process name) to PNG.
# Usage: powershell -File capture_window.ps1 -Title "ngspice" -Out shot.png [-Process ngspice] [-List]
param([string]$Title = ".", [string]$Out = "", [string]$Process = "", [switch]$List)
Add-Type -AssemblyName System.Drawing
if (-not ("CapWin" -as [type])) {
Add-Type @"
using System; using System.Runtime.InteropServices; using System.Text;
public class CapWin {
  public delegate bool EP(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EP f, IntPtr p);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern int GetWindowThreadProcessId(IntPtr h, out int pid);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int a, out RECT r, int s);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
}
"@
}
$wins = New-Object System.Collections.ArrayList
$cb = [CapWin+EP]{ param($h, $p)
  if ([CapWin]::IsWindowVisible($h)) {
    $sb = New-Object Text.StringBuilder 512; [void][CapWin]::GetWindowText($h, $sb, 512)
    $procId = 0; [void][CapWin]::GetWindowThreadProcessId($h, [ref]$procId)
    if ($sb.Length -gt 0) { [void]$wins.Add([pscustomobject]@{ H = $h; T = $sb.ToString(); P = (Get-Process -Id $procId -ErrorAction SilentlyContinue).ProcessName }) }
  }; $true }
[void][CapWin]::EnumWindows($cb, [IntPtr]::Zero)
$m = $wins | Where-Object { $_.T -match $Title -and ($Process -eq "" -or $_.P -eq $Process) }
if ($List) { $m | Format-Table P, T -AutoSize | Out-String -Width 200; return }
$w = $m | Select-Object -First 1
if (-not $w) { throw "no window matches '$Title' $Process" }
$r = New-Object CapWin+RECT; [void][CapWin]::GetWindowRect($w.H, [ref]$r)
$v = New-Object CapWin+RECT; $ok = [CapWin]::DwmGetWindowAttribute($w.H, 9, [ref]$v, 16)   # visible frame, no shadow
$bmp = New-Object Drawing.Bitmap ($r.R - $r.L), ($r.B - $r.T)
$g = [Drawing.Graphics]::FromImage($bmp); $dc = $g.GetHdc(); [void][CapWin]::PrintWindow($w.H, $dc, 2); $g.ReleaseHdc($dc); $g.Dispose()
if ($ok -eq 0) {
  $crop = New-Object Drawing.Rectangle ($v.L - $r.L), ($v.T - $r.T), ($v.R - $v.L), ($v.B - $v.T)
  $bmp2 = $bmp.Clone($crop, $bmp.PixelFormat); $bmp.Dispose(); $bmp = $bmp2
}
$bmp.Save($Out, [Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
"saved $Out  [$($w.P)] $($w.T)"
