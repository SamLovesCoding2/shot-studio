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

## Fixing what every model gets wrong

`harness/craft.py` holds the fixes, each from a documented failure (`docs/research/`, comparison in `docs/COMPETITIVE_ANALYSIS.md`):

- **Logo and text blur:** set a logo image in the project (`logo` on `/api/brief`) and the export composites the real file on top, so the model never has to spell it.
- **Chaining:** turn on `chain_previous` for a shot and it starts from the last frame of the previous shot's approved take. If there is none, it falls back to the approved still.
- **Ignored "no X":** constraints on a shot (`negative`) are rewritten as what should be there instead.
- **Color drift:** the shared color look from the brief is added to every prompt.
- **References:** warnings for too many references, duplicate roles, multi-view sheets and burned-in captions.
- **Cost:** the page shows the active model and a 5 second estimate once you add your own prices (`price` on `/api/brief`); otherwise it says the cost is unknown.
- **Seams:** the export keeps only the first frames of each take that the shot needs, so ask for a little more length than the shot (the source duration on the shot) and the slow-down at the end of each clip is cut off.

All of these have controls in the page: color look, logo, logo corner and width, and your price per second in the Brief; chaining and things to keep out of the frame in each shot; and the active model with its cost estimate in the header.
