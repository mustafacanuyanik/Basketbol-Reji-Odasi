$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
foreach ($program in 'python','ffmpeg','ffprobe') {
    if (-not (Get-Command $program -ErrorAction SilentlyContinue)) {throw "$program is required on PATH"}
}
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE) {throw 'Cannot create virtual environment'}
}
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE) {throw 'Dependency installation failed'}
New-Item -ItemType Directory -Force outputs | Out-Null
$dest=Join-Path $PSScriptRoot 'outputs\yolo11s.pt'
$expected='85A76FE86DD8AFE384648546B56A7A78580C7CB7B404FC595F97969322D502D5'
if (-not (Test-Path -LiteralPath $dest)) {
    $tmp=$dest+'.part'
    Invoke-WebRequest -Uri 'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11s.pt' -OutFile $tmp
    if ((Get-FileHash -LiteralPath $tmp).Hash -ne $expected) {throw 'Model checksum mismatch'}
    Move-Item -LiteralPath $tmp -Destination $dest
}
if ((Get-FileHash -LiteralPath $dest).Hash -ne $expected) {throw 'Check the model file before running the application'}
& .\.venv\Scripts\python.exe -B Basketbol.pyw --test
if ($LASTEXITCODE) {throw 'Startup test failed'}
Write-Host 'OK. Open Baslat.cmd.'
