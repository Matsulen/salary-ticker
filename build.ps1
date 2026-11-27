# Build a single-file exe: dist\SalaryTicker.exe
# Requires: Python 3.10+ (with tkinter) and PyInstaller (python -m pip install pyinstaller)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python tools\make_icon.py
python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name SalaryTicker `
    --icon "$PSScriptRoot\assets\icon.ico" `
    --distpath "$PSScriptRoot\dist" `
    --workpath "$PSScriptRoot\build" `
    --specpath "$PSScriptRoot\build" `
    salary_ticker.pyw

Write-Host "Done: $PSScriptRoot\dist\SalaryTicker.exe"
