# Copies each chapter's finished video/subtitle/thumbnail into youtube\upload\chNN\ for upload.
# -Source: folder holding the original mp4s (the openPDK working copy, e.g. D:\cursor\openPDK\docs)
param([string]$Source = "D:\cursor\openPDK\docs")
$map = @{
 "00"=@("ngspice_tutorial","ngspice_LNA_tutorial"); "01"=@("xschem_pdk_tutorial","PDK_Xschem_tutorial");
 "02"=@("layout_drc_tutorial","Layout_DRC_tutorial"); "03"=@("lna_design_tutorial","LNA_Design_tutorial");
 "04"=@("rx5g_system_tutorial","RX5G_System_tutorial"); "05"=@("rx5g_improve_tutorial","RX5G_Improve_tutorial"); "06"=@("rx5g_v3_tutorial","RX5G_v3_tutorial"); "07"=@("rx5g_v7_tutorial","RX5G_v31_tutorial"); "08"=@("rx5g_v8_tutorial","RX5G_v4_tutorial"); "A"=@("vacask_tutorial","VACASK_Xyce_tutorial"); "B"=@("vacask_rf_tutorial","VACASK_RF_tutorial") }
$root = Split-Path $PSScriptRoot -Parent
foreach ($n in $map.Keys | Sort-Object) {
  $d = Join-Path $root "youtube\upload\ch$n"; New-Item -ItemType Directory -Force $d | Out-Null
  $pdf = Get-ChildItem (Join-Path $Source "$($map[$n][0])") -Filter "GUIDE_*.pdf" -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike "*.en.pdf" } | Select-Object -First 1
  if ($pdf) { Copy-Item $pdf.FullName "$d\report.pdf" -Force }
  $v = Join-Path $Source "$($map[$n][0])\video"
  if (-not (Test-Path "$v\$($map[$n][1]).mp4")) { Write-Host "ch$n skipped: no video yet ($v)"; continue }
  Copy-Item "$v\$($map[$n][1]).mp4" "$d\video.mp4" -Force
  Copy-Item "$v\$($map[$n][1]).srt" "$d\subtitles.srt" -Force
  $png = Get-ChildItem "$v\preview_*.png" | Select-Object -First 1
  if ($png) { Copy-Item $png.FullName "$d\thumbnail.png" -Force }
  Write-Host "ch$n ready: $d"
}
