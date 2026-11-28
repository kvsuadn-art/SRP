# Freeplay extras: dumps the file list and the ltx section names of the BASE game for tools/check_assets.py.
# Run it INSIDE the unpacked gamedata folder (the one that contains configs, meshes, sounds, textures, scripts):
#     double click dump_base_game.bat copied there, or:  powershell -ExecutionPolicy Bypass -File dump_base_game.ps1
# Result (written next to the script's working folder = current folder):
#     base_files.txt     - every file, relative path, lower case, forward slashes
#     base_sections.txt  - every [section] name found in configs\**\*.ltx
# Also base_configs.zip: all configs\**\*.ltx and *.xml (a few MB).
# Send the files back (or put them into addons\freeplay_extras\tools\). Nothing is modified or uploaded.
$ErrorActionPreference = "Stop"
$root = (Get-Location).Path.TrimEnd('\')
if (-not (Test-Path (Join-Path $root "configs"))) { Write-Host "Run this in the gamedata folder (no 'configs' here): $root"; exit 1 }
try { [Text.Encoding]::RegisterProvider([Text.CodePagesEncodingProvider]::Instance) } catch {}
$enc = [Text.Encoding]::GetEncoding(1251)
$utf8 = New-Object Text.UTF8Encoding($false)

$files = Get-ChildItem -Path $root -Recurse -File
$list = New-Object 'System.Collections.Generic.List[string]'
foreach ($f in $files) {
    $rel = $f.FullName.Substring($root.Length + 1).Replace('\', '/').ToLowerInvariant()
    if ($rel -eq 'base_files.txt' -or $rel -eq 'base_sections.txt') { continue }
    $list.Add($rel)
}
$list.Sort()
[IO.File]::WriteAllLines((Join-Path $root "base_files.txt"), $list, $utf8)

$secs = New-Object 'System.Collections.Generic.HashSet[string]'
$re = [regex]'^\s*\[([^\]]+)\]'
foreach ($f in (Get-ChildItem -Path (Join-Path $root "configs") -Recurse -File -Filter *.ltx)) {
    foreach ($line in [IO.File]::ReadLines($f.FullName, $enc)) {
        $m = $re.Match($line)
        if ($m.Success) { [void]$secs.Add($m.Groups[1].Value.Trim()) }
    }
}
$sl = New-Object 'System.Collections.Generic.List[string]' (,$secs)
$sl.Sort()
[IO.File]::WriteAllLines((Join-Path $root "base_sections.txt"), $sl, $utf8)
# configs (ltx + text xml) in one zip: lets the tools resolve inheritance, inv_name and string ids of the BASE game
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zipPath = Join-Path $root "base_configs.zip"
if (Test-Path $zipPath) { Remove-Item $zipPath }
$zip = [IO.Compression.ZipFile]::Open($zipPath, [IO.Compression.ZipArchiveMode]::Create)
$cfgRoot = Join-Path $root "configs"
foreach ($f in (Get-ChildItem -Path $cfgRoot -Recurse -File | Where-Object { $_.Extension -in ".ltx", ".xml" })) {
    $entry = $f.FullName.Substring($root.Length + 1).Replace('\', '/')
    [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $f.FullName, $entry)
}
$zip.Dispose()
Write-Host ("files: {0}, sections: {1}. Written to {2}" -f $list.Count, $sl.Count, $root)
