# From the repository root, with the Studio Python dependencies installed.
$ErrorActionPreference = 'Stop'
python -m PyInstaller --clean --noconfirm --onefile --windowed --name BSI-Studio `
    --distpath build/studio-2 --workpath build/studio-tmp --specpath build `
    --add-data "$PWD/docs/images/bsi-player.png;docs/images" --add-data "$PWD/bsi/GILB;GILB" `
    --hidden-import fontTools.ttLib.tables._c_m_a_p --hidden-import fontTools.ttLib.tables._m_a_x_p `
    --hidden-import fontTools.ttLib.tables._p_o_s_t --copy-metadata mutagen --copy-metadata fonttools `
    --copy-metadata pillow --add-data "$PWD/LICENSE;." --add-data "$PWD/THIRD_PARTY.md;." `
    --exclude-module numpy --exclude-module matplotlib --exclude-module IPython --exclude-module scipy bsi/studio.py
if ($LASTEXITCODE) { throw 'PyInstaller failed' }
$test = Start-Process -FilePath "$PWD/build/studio-2/BSI-Studio.exe" -ArgumentList '--self-test' -WindowStyle Hidden -PassThru -Wait
if ($test.ExitCode) { throw 'Studio self-test failed' }
Get-FileHash build/studio-2/BSI-Studio.exe -Algorithm SHA256
