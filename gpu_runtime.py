import os
import sys
import sysconfig
import ctypes
import hashlib
import json
import tempfile
import zipfile
from pathlib import Path
from urllib.request import urlopen

ROOT = (
    Path(sys.executable).parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)

GPU_ROOT = ROOT / "gpu"
HANDLES = {}
LOADED_DLLS = {}

LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR = 0x00000100
LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x00000800
LOAD_LIBRARY_SEARCH_DEFAULT_DIRS = 0x00001000

WHEEL_SHA256 = {
    ("nvidia-cublas-cu12", "12.8.4.1"):
        "47e9b82132fa8d2b4944e708049229601448aaad7e6f296f630f2d1a32de35af",
    ("nvidia-cudnn-cu12", "9.8.0.87"):
        "b4b5cfddc32aa4180f9d390ee99e9a9f55a89e7087329b41aba4319327e22466",
    ("nvidia-cuda-runtime-cu12", "12.9.79"):
        "8e018af8fa02363876860388bd10ccb89eb9ab8fb0aa749aaf58430a9f7c4891"
}

PACKAGES = (
    (
        "nvidia-cuda-runtime-cu12", "12.9.79",
        ("cudart64_12.dll",)
    ),
    (
        "nvidia-cublas-cu12", "12.8.4.1",
        ("cublasLt64_12.dll", "cublas64_12.dll")
    ),
    (
        "nvidia-cudnn-cu12", "9.8.0.87",
        (
            "cudnn64_9.dll",
            "cudnn_ops64_9.dll",
            "cudnn_cnn64_9.dll",
            "cudnn_adv64_9.dll",
            "cudnn_graph64_9.dll",
            "cudnn_heuristic64_9.dll",
            "cudnn_engines_precompiled64_9.dll",
            "cudnn_engines_runtime_compiled64_9.dll"
        )
    )
)


def configure_dlls():
    if os.name != "nt":
        return

    kernel32 = ctypes.WinDLL(
        "kernel32.dll",
        winmode=LOAD_LIBRARY_SEARCH_SYSTEM32
    )

    if not kernel32.SetDefaultDllDirectories(
        LOAD_LIBRARY_SEARCH_DEFAULT_DIRS
    ):
        raise OSError("Unable to configure secure DLL search policy")

    directories = []

    if getattr(sys, "frozen", False):
        directories.extend([
            ROOT,
            Path(getattr(sys, "_MEIPASS", ROOT))
        ])

    for root in (
        GPU_ROOT,
        Path(sysconfig.get_path("purelib")),
        Path(getattr(sys, "_MEIPASS", ROOT))
    ):
        for component in ("cuda_runtime", "cublas", "cudnn"):
            for subdir in ("bin", "lib"):
                directories.append(
                    root / "nvidia" / component / subdir
                )

    shell32 = ctypes.WinDLL(
        "shell32.dll",
        winmode=LOAD_LIBRARY_SEARCH_SYSTEM32
    )

    buffer = ctypes.create_unicode_buffer(260)

    if shell32.SHGetFolderPathW(None, 0x26, None, 0, buffer) == 0:
        program_files = Path(buffer.value)

        cuda = program_files / "NVIDIA GPU Computing Toolkit" / "CUDA"
        cudnn = program_files / "NVIDIA" / "CUDNN"

        directories.extend(sorted(cuda.glob("v12*/bin"), reverse=True))
        directories.extend(sorted(cudnn.glob("v9*/bin"), reverse=True))
        directories.extend(sorted(cudnn.glob("v9*/bin/12*"), reverse=True))

    for directory in directories:
        if not directory.is_absolute() or not directory.is_dir():
            continue

        directory = directory.resolve()

        if directory not in HANDLES:
            HANDLES[directory] = os.add_dll_directory(str(directory))


def has_gpu():
    try:
        driver = ctypes.WinDLL(
            "nvcuda.dll",
            winmode=LOAD_LIBRARY_SEARCH_SYSTEM32
        )
        count = ctypes.c_int()

        return (
            driver.cuInit(0) == 0
            and driver.cuDeviceGetCount(ctypes.byref(count)) == 0
            and count.value > 0
        )
    except (OSError, AttributeError):
        return False


def missing_dlls(names):
    missing = []

    for name in names:
        if name in LOADED_DLLS:
            continue

        for directory in HANDLES:
            candidate = directory / name

            if not candidate.is_file():
                continue

            try:
                LOADED_DLLS[name] = ctypes.WinDLL(
                    str(candidate),
                    winmode=(
                        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR
                        | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS
                    )
                )
                break
            except OSError:
                continue

        if name not in LOADED_DLLS:
            try:
                LOADED_DLLS[name] = ctypes.WinDLL(
                    name,
                    winmode=LOAD_LIBRARY_SEARCH_SYSTEM32
                )
            except OSError:
                missing.append(name)

    return missing


def download_package(package, version):
    expected_hash = WHEEL_SHA256[(package, version)]
    expected_filename = (
        f"{package.replace('-', '_')}-{version}-py3-none-win_amd64.whl"
    )

    url = f"https://pypi.org/pypi/{package}/{version}/json"

    with urlopen(url, timeout=60) as response:
        metadata = json.load(response)

    wheel = next(
        entry for entry in metadata["urls"]
        if entry["filename"] == expected_filename
    )

    if wheel["digests"]["sha256"] != expected_hash:
        raise RuntimeError("Package metadata checksum mismatch")

    print(f"Downloading {package} {version}", flush=True)

    with tempfile.TemporaryDirectory() as directory:
        destination = Path(directory) / wheel["filename"]
        digest = hashlib.sha256()
        downloaded = 0
        reported = -1
        total = wheel["size"]

        with urlopen(wheel["url"], timeout=60) as response:
            with destination.open("wb") as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break

                    output.write(chunk)
                    digest.update(chunk)
                    downloaded += len(chunk)

                    percent = int(downloaded * 100 / total)

                    if percent != reported:
                        print(
                            f"\r{percent}% "
                            f"({downloaded // 1048576} MiB)",
                            end="", flush=True
                        )
                        reported = percent

        print()

        if digest.hexdigest() != expected_hash:
            raise RuntimeError("Download checksum mismatch")

        print(f"Installing {package}", flush=True)
        GPU_ROOT.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(destination) as archive:
            archive.extractall(GPU_ROOT)

    configure_dlls()


def install_gpu():
    if os.name != "nt":
        print("This installer supports Windows only.")
        return 1

    configure_dlls()

    if not has_gpu():
        print("No usable NVIDIA GPU or driver detected.")
        return 1

    try:
        for package, version, names in PACKAGES:
            missing = missing_dlls(names)

            if not missing:
                print(f"{package}: already available, skipping")
                continue

            print("Missing: " + ", ".join(missing))
            download_package(package, version)

            missing = missing_dlls(names)

            if missing:
                raise RuntimeError(
                    "Unable to load: " + ", ".join(missing)
                )

        print("NVIDIA dependency checks passed.")
        return 0

    except Exception as error:
        print(f"GPU installation failed: {error}", flush=True)
        return 1
