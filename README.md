# shot-studio

A small local workspace for planning, generating and reviewing a short brand film shot by shot with a video-generation API. Everything runs on your machine; the only paid calls happen when you press Submit on a shot.

## What it does

- Compiles a structured shot (references, pinned first frame, camera, action) into one API request, and checks the prompt length first.
- Lets you review each take, approve it, and stitch approved takes into a draft cut with ffmpeg.
- Keeps a record of every request, take and export in `data/project.json`, and writes it atomically.
- Binds to localhost only, rejects foreign `Host` and `Origin` headers, and blocks path traversal.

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
