# Video Subtitle Generator

A fully local subtitle generator for videos containing Spanish and English speech, powered by faster-whisper.

## Features

- Graphical and command-line interfaces
- Multiple-file and folder processing
- Spanish-to-English speech translation
- Optional filtering of English speech
- NVIDIA GPU acceleration with automatic CPU fallback
- Six selectable Whisper models
- Live progress and processing statistics
- No API keys or subscriptions required

## Windows Installation

1. Download and extract the repository ZIP.
2. Run install.bat.
3. Enable NVIDIA GPU support if desired.
4. Run launch.bat.

GPU acceleration requires a compatible NVIDIA GPU and an up-to-date graphics driver.

## Linux Installation

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python gui.py

Tkinter must also be installed.

## Command-Line Usage

    python translate.py video.mp4
    python translate.py video1.mp4 video2.mkv
    python translate.py --folder /path/to/videos
    python translate.py video.mp4 --language es
    python translate.py video.mp4 --model large-v3 --device cuda

Windows users can substitute translate.bat for python translate.py.

## Options

| Argument | Available values | Default |
|---|---|---|
| --model | tiny, base, small, medium, large-v2, large-v3 | small |
| --language | both, es | both |
| --device | auto, cpu, cuda | auto |

## Subtitle Modes

| Mode | English speech | Spanish speech |
|---|---|---|
| All speech | English subtitles | Translated English subtitles |
| Spanish only | Omitted when confidently identified | Translated English subtitles |

Both modes generate a single English SRT file.

## Models

| Model | Parameters |
|---|---:|
| Tiny | 39M |
| Base | 74M |
| Small | 244M |
| Medium | 769M |
| Large-v2 | 1550M |
| Large-v3 | 1550M |

Larger models generally provide better accuracy but require more processing time and memory.

Models are downloaded automatically and cached locally.

## Output

Subtitles are saved alongside the source video as filename.en.srt.

Existing English subtitles are replaced after successful processing. Source videos are not modified. Folder processing is non-recursive.

## Privacy

All speech recognition and translation are performed locally. Internet access is required for installation and initial model downloads.

## Project Status

Beta.

Linux CPU inference has been tested. Windows dependency resolution has been verified, but actual Windows installation and GPU inference remain untested.

Language filtering may be imperfect in recordings containing mixed-language sentences.

## Dependencies

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- [CTranslate2](https://github.com/OpenNMT/CTranslate2)
- [uv](https://github.com/astral-sh/uv)
- Tkinter

## License

MIT
