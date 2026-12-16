$ErrorActionPreference = 'Stop'
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --clean --noconfirm sa7bi.spec
New-Item -ItemType Directory -Force -Path release | Out-Null
Copy-Item dist\sa7bi.exe release\sa7bi.exe -Force
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (Test-Path $iscc) { & $iscc installer.iss } else { Write-Host 'Inno Setup غير مثبت؛ تم إنشاء EXE فقط.' }
