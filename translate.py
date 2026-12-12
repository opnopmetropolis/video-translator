from pathlib import Path
import argparse
import time
import os
import sysconfig

_dll_handles = []

if os.name == "nt":
    nvidia = Path(sysconfig.get_path("purelib")) / "nvidia"

    for component in ("cublas", "cudnn", "cuda_runtime"):
        for directory in ("bin", "lib"):
            path = nvidia / component / directory
            if path.is_dir():
                _dll_handles.append(os.add_dll_directory(str(path)))
                os.environ["PATH"] = str(path) + os.pathsep + os.environ.get("PATH", "")

import ctranslate2
from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio

def timestamp(seconds):
    ms = round(seconds * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


MODELS = ("tiny", "base", "small", "medium", "large-v2", "large-v3")
LANGUAGES = {
    "both": ("both",),
    "es": ("es",)
}
EXTENSIONS = {
    ".mp4", ".mkv", ".ts", ".avi", ".mov", ".webm",
    ".wmv", ".m4v", ".mpeg", ".mpg", ".flv", ".mts", ".m2ts"
}


def folder_videos(folder):
    folder = Path(folder).expanduser().resolve()
    if not folder.is_dir():
        raise ValueError(f"Folder not found: {folder}")
    return sorted(
        p for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in EXTENSIONS
    )


def load_model(model_name, device, log=print):
    if device == "auto":
        try:
            device = "cuda" if ctranslate2.get_cuda_device_count() else "cpu"
        except (RuntimeError, OSError, ValueError):
            device = "cpu"

    compute_type = "float16" if device == "cuda" else "int8"

    log(f"Loading {model_name} on {device.upper()} ({compute_type})")

    model = WhisperModel(
        model_name,
        device=device,
        compute_type=compute_type,
        cpu_threads=4
    )

    return model, device


def create_subtitles(model, video, language, log=print, progress=None):
    output = video.with_suffix(".en.srt")
    temporary = output.with_suffix(".srt.part")
    spanish_only = language == "es"
    audio = decode_audio(str(video), sampling_rate=16000) if spanish_only else None

    log("Generating English subtitles")
    log("Speech filter: Spanish only" if spanish_only else "Speech filter: All speech")

    segments, info = model.transcribe(
        audio if spanish_only else str(video),
        language="es",
        task="translate",
        beam_size=5,
        vad_filter=True
    )

    words = 0
    subtitle_count = 0

    try:
        with temporary.open("w", encoding="utf-8") as f:
            for segment in segments:
                if progress:
                    progress(min(segment.end / max(info.duration, 0.001), 1.0))

                if spanish_only:
                    begin = max(0, int(segment.start * 16000))
                    finish = min(len(audio), int(segment.end * 16000))
                    sample = audio[begin:finish]

                    if len(sample) >= 1600:
                        detected, confidence, _ = model.detect_language(audio=sample)

                        if detected == "en" and confidence >= 0.70:
                            log(f"Skipped English speech at {timestamp(segment.start)} ({confidence:.0%})")
                            continue

                subtitle_count += 1
                start = timestamp(segment.start)
                end = timestamp(segment.end)
                text = segment.text.strip()

                words += len(text.split())
                f.write(f"{subtitle_count}\n{start} --> {end}\n{text}\n\n")
                log(f"[{start} --> {end}] {text}")

        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)

    if progress:
        progress(1.0)

    log(f"Subtitles saved: {output}")
    return words, info.duration


def process_videos(
    videos,
    model_name="small",
    language="both",
    device="auto",
    log=print,
    progress=None
):
    videos = list(dict.fromkeys(
        Path(v).expanduser().resolve() for v in videos
    ))

    if not videos:
        raise ValueError("No videos selected")

    for video in videos:
        if not video.is_file():
            raise ValueError(f"File not found: {video}")

    languages = LANGUAGES[language]

    outputs = [
        video.with_suffix(".en.srt")
        for video in videos
        for lang in languages
    ]

    if len(outputs) != len(set(outputs)):
        raise ValueError("Multiple videos would produce the same subtitle filename")

    try:
        model, active_device = load_model(model_name, device, log)
    except (RuntimeError, OSError, ValueError) as e:
        if device != "auto":
            raise
        log(f"Automatic initialization failed: {e}")
        model, active_device = load_model(model_name, "cpu", log)

    failures = []

    for index, video in enumerate(videos, 1):
        log(f"\n[{index}/{len(videos)}] {video.name}")
        started = time.perf_counter()

        while True:
            total_words = 0
            duration = 0

            try:
                for task_index, lang in enumerate(languages):
                    def update(fraction):
                        if progress:
                            completed = (
                                (index - 1) * len(languages)
                                + task_index
                                + fraction
                            )
                            progress(completed / (len(videos) * len(languages)))

                    words, duration = create_subtitles(
                        model, video, lang, log, update
                    )
                    total_words += words

                break

            except Exception as e:
                if (
                    device == "auto"
                    and active_device == "cuda"
                    and isinstance(e, (RuntimeError, ValueError))
                ):
                    log(f"GPU processing failed: {e}")
                    log("Retrying on CPU")
                    del model
                    model, active_device = load_model(model_name, "cpu", log)
                    continue

                log(f"Failed: {video.name}: {e}")
                failures.append(video)
                break

        if video not in failures:
            elapsed = time.perf_counter() - started

            stats = [
                ("Model", model_name),
                ("Video duration", timestamp(duration)),
                ("Total elapsed", timestamp(elapsed)),
                ("Total words", f"{total_words:,}"),
                ("Real-time speed", f"{duration / max(elapsed, 0.001):.2f}x")
            ]

            log("\n" + "=" * 40)
            log("TRANSLATION SUMMARY")
            log("=" * 40)

            for label, value in stats:
                log(f"{label:<20} {value}")

            log("=" * 40)

        if progress:
            progress(index / len(videos))

    log(f"\nCompleted: {len(videos) - len(failures)}/{len(videos)} videos")
    return failures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("videos", nargs="*", type=Path)
    parser.add_argument("--folder", type=Path)
    parser.add_argument("--model", choices=MODELS, default="small")
    parser.add_argument("--language", choices=LANGUAGES, default="both")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    args = parser.parse_args()

    try:
        videos = list(args.videos)

        if args.folder:
            videos.extend(folder_videos(args.folder))

        failures = process_videos(
            videos,
            model_name=args.model,
            language=args.language,
            device=args.device,
            log=lambda message: print(message, flush=True)
        )

    except Exception as e:
        parser.exit(1, f"Error: {e}\n")

    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
