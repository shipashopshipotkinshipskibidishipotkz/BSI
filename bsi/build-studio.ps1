# From the repository root, with the Studio Python dependencies installed.
$ErrorActionPreference = 'Stop'
python -m PyInstaller --clean --noconfirm --onefile --windowed --name BSI-Studio `
    --distpath build/studio-3.4 --workpath .work/studio34/pyinstaller --specpath .work/studio34 `
    --icon "$PWD/bsi/studio-icon.png" --copy-metadata PyQt6 --copy-metadata PyQt6-Qt6 --copy-metadata PyQt6-sip `
    --exclude-module tkinter --exclude-module PySide6 --exclude-module PyQt5 `
    --add-data "$PWD/docs/images/studio-play.png;docs/images" --add-data "$PWD/bsi/GILB;GILB" `
    --hidden-import fontTools.ttLib.tables._c_m_a_p --hidden-import fontTools.ttLib.tables._m_a_x_p `
    --hidden-import fontTools.ttLib.tables._p_o_s_t --copy-metadata mutagen --copy-metadata fonttools `
    --copy-metadata pillow --add-data "$PWD/LICENSE;." --add-data "$PWD/THIRD_PARTY.md;." `
    --exclude-module numpy --exclude-module matplotlib --exclude-module IPython --exclude-module scipy bsi/studio.py
if ($LASTEXITCODE) { throw 'PyInstaller failed' }
$test = Start-Process -FilePath "$PWD/build/studio-3.4/BSI-Studio.exe" -ArgumentList '--self-test' -WindowStyle Hidden -PassThru -Wait
if ($test.ExitCode) { throw 'Studio self-test failed' }
$hash = Get-FileHash build/studio-3.4/BSI-Studio.exe -Algorithm SHA256
$hash
Set-Content -LiteralPath build/studio-3.4/SHA256SUMS.txt -Value ($hash.Hash.ToLowerInvariant() + '  BSI-Studio.exe') -Encoding ascii
