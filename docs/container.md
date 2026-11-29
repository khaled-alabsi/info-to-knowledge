# Running in a container

The image holds the program, its libraries and the built web page. Models, settings, recordings and run results stay
on your machine and are mounted into the container, so the image stays small and a new model needs no rebuild.

## What is mounted

| On your machine | In the container | Holds |
|---|---|---|
| `playbook.local.json` | `/app/playbook.local.json` | your settings: the model host addresses and your provider sets |
| `inbox/` | `/data/inbox` | recordings to process |
| `output/` | `/data/output` | run folders and finished documents |
| `ui/` | `/data/ui` | the queue and the console of each job |
| `models/` | `/models` | downloaded models (`I2K_MODELS_DIR`, and `HF_HOME` for the Hugging Face cache) |

## Before you start

`podman compose` needs a compose program beside Podman, and Podman's installer brings none: install Docker Compose
(one program, no Python needed) or `pip install podman-compose`. On Windows, install Podman from its installer on
podman.io, which needs WSL 2 (`wsl --install`, as an administrator, once), then put Docker Compose in a folder on your
`Path` and start Podman's Linux machine before each session:

```powershell
$bin = "$env:LOCALAPPDATA\docker-compose"                                    # once: Docker Compose, one file
New-Item -ItemType Directory -Force $bin | Out-Null
curl.exe -sSL -o "$bin\docker-compose.exe" https://github.com/docker/compose/releases/download/v5.8.1/docker-compose-windows-x86_64.exe
[Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path', 'User') + ";$bin", 'User')   # once, then open a new terminal
podman machine init                                   # once
podman machine set --user-mode-networking=true        # once
wsl --shutdown                                        # once, after the line above
Set-Content .env "I2K_HOST_ADDRESS=192.168.127.254" -Encoding ascii   # once, in the folder of compose.yaml
podman machine start
```

The first four lines put `docker-compose.exe` in a folder on your `Path`, where `podman compose` finds it once you open
a new terminal. The `--user-mode-networking` line lets the container reach the model servers on your PC,
and the `.env` file names your PC's address in that network, 192.168.127.254.

When `podman machine start` stops with "route state is missing a default route", the machine's network was left
broken when its last terminal closed. Do what the message says, then start it again:

```powershell
podman machine stop
wsl --shutdown
podman machine start
```

## Start

With Podman (Docker works the same with `docker` in place of `podman`):

```bash
echo '{}' > playbook.local.json                      # your own settings, empty at first
export HF_TOKEN=hf_...                               # only for gated models such as the speaker model
podman compose up --build
```

On Windows, in PowerShell:

```powershell
Set-Content playbook.local.json '{}' -Encoding ascii
$env:HF_TOKEN = "hf_..."
podman compose up --build
```

The container already looks for LM Studio and Ollama on your machine (see "The language model" below), so the settings
file stays empty unless your model server is elsewhere.

To start it again by itself after Windows restarts, save this line as `info-to-knowledge.cmd` in your Startup folder
(press Win+R and open `shell:startup`), with your own path to the folder of `compose.yaml`:

```bat
cd /d "C:\path\to\info-to-knowledge" && podman machine start && podman compose up -d --no-build
```

At each login it starts Podman's machine and the container, then closes its window, and the page keeps answering at
http://localhost:8765. Your model servers start by their own means: LM Studio's setting to run its server at login, or
your `llama-server` lines (below) in the same file, each as `start "" /min llama-server ...` before the line above.

The web page answers at http://localhost:8765. Without an account, anyone who reaches that port can upload, run and
reset. Compose publishes the port on `127.0.0.1` only. Create an account before you open it to your network:

```bash
podman compose run --rm i2k i2k accounts add admin --role admin
```

Run any command instead of the server:

```bash
podman compose run --rm i2k i2k setup-models        # download the recommended models into ./models
podman compose run --rm i2k i2k probe               # check that the model hosts answer
podman compose run --rm i2k i2k run --video /data/inbox/meeting.mp4 --output /data/output/meeting
```

## Build by hand

```bash
podman build -t info-to-knowledge -f Containerfile .
podman build -t info-to-knowledge --build-arg WITH_OFFICE_TOOLS=1 -f Containerfile .   # adds LibreOffice and librsvg
```

The build arguments:

| Argument | Default | What it adds |
|---|---|---|
| `WITH_OFFICE_TOOLS` | `0` | `soffice` (LibreOffice Impress) to turn `.odt` and slide files into `.docx` and PDF, and `rsvg-convert` to draw SVG pictures. About 700 MB. Word, PDF and PowerPoint files read without it. |

## Container mode (`I2K_CONTAINER`)

The image sets `I2K_CONTAINER=1`. It tells the program that Python, its libraries, ffmpeg and Tesseract are installed
already, so nothing on the machine is set up from the page. Unset (a run on your own machine), everything is on.

| With `I2K_CONTAINER=1` | |
|---|---|
| Setup wizard | never opens and has no button; the Settings page has no "Setup wizard" |
| Models download from the page (`POST /api/setup/models`) | refused with 409 and the reason |
| `i2k setup-mlx` | refused with exit code 2 (mlx-vlm needs Apple silicon) |
| Model providers (the models, their addresses and keys, `providers`) | stay editable in Settings |
| A model a run calls that has no reachable provider | named on the Settings page (the gear shows a mark), and a run started from the page is refused with the model's name and the reason: no model set, a host that does not answer, a host without the model, an API without its key |

`GET /api/setup` carries the mode as `is_container` and the missing providers as `missing_providers`; in a container it
lists no runtimes and no recommended models. `i2k setup-models` on the command line still downloads into `./models`.

## The language model

No language model is inside the image. It runs outside the container, in LM Studio, Ollama or llama.cpp on your
machine or another machine. Inside the container your machine is `host.containers.internal`, and the `container`
settings profile (switched on by the image through `I2K_PROFILE=container`) already names it:

```json
{
  "hosts": {
    "lmstudio": {"url": "http://host.containers.internal:1234/v1"},
    "ollama": {"url": "http://host.containers.internal:11434"}
  }
}
```

The default settings call two models: `qwen3.6-35b-a3b-mtp` writes the notes and the document, and `lfm2.5-vl-3b`
(LiquidAI/LFM2.5-VL-3B-GGUF, `Q8_0` with its `F16` picture reader) drops repeated frames. LM Studio serves both from
port 1234. llama.cpp's `llama-server` serves one model, so start one server per model, each with its picture reader
and the name the settings ask for:

```powershell
llama-server -m Qwen3.6-35B-A3B.gguf --mmproj mmproj-qwen3.6-35b-a3b-f16.gguf --alias qwen3.6-35b-a3b-mtp --host 0.0.0.0 --port 1234 --jinja
llama-server -m LFM2.5-VL-3B-Q8_0.gguf --mmproj mmproj-LFM2.5-VL-3B-F16.gguf --alias lfm2.5-vl-3b --host 0.0.0.0 --port 1235 -ngl 0 --jinja
```

`-ngl 0` keeps the small model on the processor when the graphics card is full with the large one. Then name the
second server in `playbook.local.json`:

```json
{
  "hosts": {"picture-server": {"url": "http://host.containers.internal:1235/v1"}},
  "models": {"lfm-vl-3b": {"host": "picture-server"}}
}
```

Restart the container after you change the file (`podman compose down`, then `podman compose up -d`). The Settings
page names any model whose server does not answer.

A provider set, or a host added to `hosts` and named in a model's `host`, in `playbook.local.json` can reach any other machine. Compose adds
`host.containers.internal` with `extra_hosts`, so it also works with Docker on Linux.

## Limits

- MLX and Apple's text recognizer need macOS, so the container uses faster-whisper on the CPU and Tesseract. Speech
  recognition is slower than on an Apple silicon Mac.
- The container has no GPU by default. For an NVIDIA card, start it with GPU access (`--device nvidia.com/gpu=all` in
  Podman) and install a CUDA build of torch in a derived image.
- The image holds CPU builds of torch. Models stay outside, so the first `setup-models` run downloads several GB into
  `./models`. Check your free disk first.
- Tesseract (text on frames) and the two small OpenCV models that find faces and people (`weights/`, 0.2 MB and 3.8 MB)
  are inside the image and run on the CPU. Nothing needs to be set for them.
- The scanned-page reader (`tools/unlimited-ocr`) runs on Apple silicon only, so the container profile reads scanned
  pages with Tesseract, unless `providers.chat.host` names a chat server that serves the Unlimited OCR model
  (`pdf.unlimitedOcrModel`): then that server reads each page.
- The d1 decision model (`tools/d1-knowledge-filter`) is optional and is not built in the image. In the container it
  loads from the models volume (`/models`) and runs on the CPU, which is slow. On a Mac, where a container has no GPU,
  run `i2k serve-models` natively on the Mac, add a host at
  `http://host.containers.internal:8790/v1` to `hosts` and name it in `providers.decision.host` (start it with `--host 0.0.0.0` so the container can reach it). See
  [models](models.md).
