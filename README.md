# shot-studio

A small local workspace for planning, generating and reviewing a short brand film shot by shot with a video-generation API. Everything runs on your machine; the only paid calls happen when you press Submit on a shot.

## What it does

- Compiles a structured shot (references, pinned first frame, camera, action) into one API request, and checks the prompt length first.
- Lets you review each take, approve it, and stitch approved takes into a draft cut with ffmpeg.
- Keeps a record of every request, take and export in `data/project.json`, and writes it atomically.
- Binds to localhost only, rejects foreign `Host` and `Origin` headers, and blocks path traversal.

## Other video models

Shots are described once as a provider-neutral `VideoRequest` (`harness/video_models.py`). Each model declares what it can do, and `plan()` tells you before you pay whether the request fits: duration, aspect ratio, pinned last frame, reference counts, native audio, prompt length. It adjusts only what is safe (and says so) and blocks the rest. Long shots can be split into clip lengths a model allows, and `media.last_frame()` pulls a clip's final frame to start the next shot from it.

Adapters (`harness/adapters.py`): `seedance` is built in. Any other async HTTP model can be added without code with a JSON config (`harness/examples/generic_example.json`): endpoints, auth from environment variables, body template, and where to find the task id, status and video URL. It also handles APIs that report errors inside an HTTP 200 body. Capability presets for Kling, Runway, Luma, MiniMax and a local Wan are in `PRESETS`.

Status: the neutral layer and adapters are unit tested with fake HTTP. Only Seedance has been used for real; every other preset is from public docs and must be checked against your account. Research and open gaps: `docs/MODEL_RESEARCH.md`. The review server uses Seedance by default. Set `STUDIO_MODEL=seedance:<model-id>` or `STUDIO_MODEL=path/to/adapter.json` to run shots through another model; the server checks the shot against that model's limits and refuses before anything is submitted.

## Run it

```bash
pip install -r campaign/requirements.txt
cp .env.example .env          # add ARK_API_KEY (never commit it)
mkdir -p campaign/creative_workflow/data
cp campaign/creative_workflow/project.example.json campaign/creative_workflow/data/project.json
python campaign/creative_workflow/server.py
```

You need `ffmpeg` on your PATH (or set `FFMPEG` and `FFPROBE`).

## Test

```bash
cd campaign && PYTHONPATH=. python -m pytest tests creative_workflow/test_workflow.py -q
```

Tests never call the API and never read a key.

## Known limits

Exports left as `running` when the server stops need a manual edit of `project.json`. Concurrent writes to the same project are serialised by one lock, so run a single instance. This is a review tool, not a multi-user service.
