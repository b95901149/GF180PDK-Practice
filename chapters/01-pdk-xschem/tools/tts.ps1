# Text-to-speech with Windows OneCore voices (Microsoft Yating / Zhiwei / Hanhan, zh-TW).
# Input: a UTF-8 file with one "id<TAB>text" per line. Output: <OutDir>\<id>.wav
# Usage: powershell -File tts.ps1 -In lines.tsv -OutDir wav -Voice "Microsoft Yating" [-Rate 1.0]
param([string]$In, [string]$OutDir, [string]$Voice = "Microsoft Yating", [double]$Rate = 1.0, [switch]$ListVoices)

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]

$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) {
    $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op))
    $task.Wait(-1) | Out-Null
    $task.Result
}

$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
if ($ListVoices) { [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | ForEach-Object { "$($_.DisplayName) | $($_.Language) | $($_.Gender)" }; return }
$v = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -like "$Voice*" } | Select-Object -First 1
if (-not $v) { throw "voice '$Voice' not found" }
$synth.Voice = $v
$synth.Options.SpeakingRate = $Rate

New-Item -ItemType Directory -Force $OutDir | Out-Null
foreach ($line in [IO.File]::ReadAllLines($In, [Text.Encoding]::UTF8)) {
    if (-not $line.Trim()) { continue }
    $id, $text = $line -split "`t", 2
    $stream = Await ($synth.SynthesizeTextToStreamAsync($text)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
    $reader = New-Object Windows.Storage.Streams.DataReader($stream.GetInputStreamAt(0))
    $n = [uint32]$stream.Size
    $null = Await ($reader.LoadAsync($n)) ([uint32])
    $bytes = New-Object byte[] $n
    $reader.ReadBytes($bytes)
    [IO.File]::WriteAllBytes((Join-Path $OutDir "$id.wav"), $bytes)
    $reader.Dispose(); $stream.Dispose()
    "$id  $n bytes"
}
