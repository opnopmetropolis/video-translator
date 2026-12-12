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
HANDLES = []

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

    directories = []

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

    for key, value in os.environ.items():
        if key.startswith(("CUDA_PATH", "CUDNN_PATH")):
            directories.append(Path(value) / "bin")

    program_files = Path(
        os.environ.get("ProgramFiles", r"C:\Program Files")
    )

    cuda = program_files / "NVIDIA GPU Computing Toolkit" / "CUDA"
    cudnn = program_files / "NVIDIA" / "CUDNN"

    directories.extend(sorted(cuda.glob("v12*/bin"), reverse=True))
    directories.extend(sorted(cudnn.glob("v9*/bin"), reverse=True))
    directories.extend(sorted(cudnn.glob("v9*/bin/12*"), reverse=True))

    paths = []

    for directory in dict.fromkeys(directories):
        if directory.is_dir():
            try:
                HANDLES.append(os.add_dll_directory(str(directory)))
                paths.append(str(directory))
            except OSError:
                pass

    paths.extend(os.environ.get("PATH", "").split(os.pathsep))
    os.environ["PATH"] = os.pathsep.join(dict.fromkeys(paths))


def has_gpu():
    try:
        driver = ctypes.WinDLL("nvcuda.dll")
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
        try:
            ctypes.WinDLL(name, winmode=0)
        except OSError:
            missing.append(name)

    return missing


def download_package(package, version):
    url = f"https://pypi.org/pypi/{package}/{version}/json"

    with urlopen(url, timeout=60) as response:
        metadata = json.load(response)

    wheel = next(
        entry for entry in metadata["urls"]
        if entry["filename"].endswith("win_amd64.whl")
    )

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

        if digest.hexdigest() != wheel["digests"]["sha256"]:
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
