param([string]$Python, [string]$OutputDirectory, [switch]$Incremental)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not $Python) { $Python = Join-Path $projectRoot '.venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $Python)) { throw 'Prepare .venv and requirements-build.txt first.' }
$distPath = if ($OutputDirectory) { [System.IO.Path]::GetFullPath($OutputDirectory) } else { Join-Path $projectRoot 'dist' }
$workPath = Join-Path $projectRoot 'build\windows'
$robotBuildArguments = @('-m', 'PyInstaller', '--noconfirm', '--distpath', $distPath, '--workpath', $workPath)
if (-not $Incremental) { $robotBuildArguments += '--clean' }
$robotBuildArguments += (Join-Path $projectRoot 'Joy\joystick_main.spec')
& $Python @robotBuildArguments
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
$executable = Join-Path $distPath 'TrackedInspectionRobot.exe'
$report = Join-Path $distPath 'windows-self-check.json'
$check = Start-Process -FilePath $executable -ArgumentList @('--self-check', ('"' + $report + '"')) -WindowStyle Hidden -PassThru
if (-not $check.WaitForExit(60000)) { $check.Kill(); throw 'Executable self-check timed out.' }
if ($check.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $report)) { throw 'Executable self-check failed.' }
$result = Get-Content -LiteralPath $report -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $result.frozen -or -not $result.qss_files_present -or -not $result.robot_image_present -or $result.serial_opened) {
    throw 'Executable self-check returned invalid results.'
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'windows\README.txt') -Destination (Join-Path $distPath 'Windows-README.txt') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'jetson-offline\startup.example.json') -Destination (Join-Path $distPath 'startup.example.json') -Force
Compress-Archive -LiteralPath @($executable, (Join-Path $distPath 'Windows-README.txt'), (Join-Path $distPath 'startup.example.json')) -DestinationPath (Join-Path $distPath 'TrackedInspectionRobot-Windows-x64-1.0.0.zip') -Force
Write-Output "Windows executable and archive created in $distPath"
