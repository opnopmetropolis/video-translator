from pathlib import Path
from PyInstaller.utils.hooks import collect_all, copy_metadata

root = Path(SPECPATH).parent

datas = copy_metadata("faster-whisper", recursive=True)
binaries = []
hiddenimports = []

for package in (
    "faster_whisper",
    "ctranslate2",
    "onnxruntime",
    "huggingface_hub",
    "av",
):
    d, b, h = collect_all(package)
    datas += d
    binaries += b
    hiddenimports += h

def analyze(script):
    return Analysis(
        [str(root / script)],
        pathex=[str(root)],
        binaries=binaries,
        datas=datas,
        hiddenimports=hiddenimports,
        excludes=["torch", "tensorflow", "PyQt5", "PyQt6"]
    )

gui = analyze("gui.py")
cli = analyze("translate.py")

gui_exe = EXE(
    PYZ(gui.pure),
    gui.scripts,
    exclude_binaries=True,
    name="VideoTranslator",
    console=False,
    upx=False
)

cli_exe = EXE(
    PYZ(cli.pure),
    cli.scripts,
    exclude_binaries=True,
    name="translate",
    console=True,
    upx=False
)

COLLECT(
    gui_exe,
    cli_exe,
    gui.binaries,
    gui.datas,
    cli.binaries,
    cli.datas,
    strip=False,
    upx=False,
    name="VideoTranslator"
)
