# F5-Auto-English

Independent queue-based English F5-TTS app with script-mode parsing.

## Features

- FIFO text-to-speech queue (`queue.Queue` + background worker)
- One-job-at-a-time processing (`pending`, `processing`, `finished`, `failed`)
- Automatic continue-on-failure behavior
- Auto-save WAV outputs to `outputs/` with incremental names:
  - `default.wav`, `default1.wav`, `default2.wav`, ...
- Script mode parser for mixed narration + cards

## Project Structure

```text
F5-Auto-English/
  app/
    src/
      f5_tts/                  # copied from English Pinokio source
    queue_app.py               # Gradio queue UI
    script_parser.py           # script-mode parser
    script_parser_test_cases.py
  queue_system/
    queue_manager.py
  outputs/
  install.bat
  run.bat
  run.py
```

## Run

From `E:\Lepor\Lepor Voices\F5-Auto-English`:

```bash
install.bat
run.bat
```

Optional:

```bash
run.bat --host 0.0.0.0 --port 7860 --share
```

## Queue Workflow

1. Paste text.
2. Click `Add to Queue`.
3. Click `Start Queue`.
4. Jobs run in FIFO order, one at a time.
5. `Stop Queue` pauses after the current job.

## Script Format Mode

Enable checkbox `Script mode (supports % image % and & sfx &)`.

- `% ... %` is treated as an image card boundary.
- `& ... &` is treated as an SFX card boundary.
- Cards are ignored for TTS.
- Narration between card boundaries is split into independent queue jobs.
- Consecutive cards do not create empty jobs.
- Empty/whitespace narration is discarded.

Example:

```text
% z-image-turbo_0001 %
Hay lugares que desaparecen...
& \4. Terror Kick\Bats Kick.wav &
Uno de esos lugares estaba...
& \4. Terror Kick\HitStereo.wav &
% z-image-turbo_0003 %
Durante años todo parecía normal...
```

Resulting jobs:
1. `Hay lugares que desaparecen...`
2. `Uno de esos lugares estaba...`
3. `Durante años todo parecía normal...`

## Performance / GPU

- `install.bat` installs CUDA PyTorch wheels (`cu121`, fallback `cu118`) using official PyTorch index URLs.
- On NVIDIA systems, install should report `cuda_available True` and print GPU name.
- If CUDA is still false: run `nvidia-smi`, verify NVIDIA driver status/PATH, and re-run `install.bat`.
- PyTorch wheels include CUDA runtime components; local CUDA toolkit is not required.

## Windows Notes

- `torchcodec` is removed in `install.bat` to avoid common DLL/FFmpeg runtime issues on Windows.
- Fallback audio backends are installed/updated: `soundfile`, `librosa`.

## Validation Commands

```bash
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__); print(torch.cuda.is_available())"
.\.venv\Scripts\python.exe -c "from f5_tts.infer.infer_gradio import infer; print('infer ok')"
```

Parser checks:

```bash
.\.venv\Scripts\python.exe -c "from app.script_parser import ParseNarrationSegments; s='% a %\nHello\n& \sfx\hit.wav &\nWorld'; print(ParseNarrationSegments(s))"
.\.venv\Scripts\python.exe .\app\script_parser_test_cases.py
```
