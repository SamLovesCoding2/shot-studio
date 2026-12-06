# shot-studio

A small local workspace for planning, generating and reviewing a short brand film shot by shot with a video-generation API. Everything runs on your machine; the only paid calls happen when you press Submit on a shot.

## What it is

A local, spend-safe workspace for making or revising a short brand film shot by shot with a video-generation API. Its strengths are control and proof, not a timeline: nothing is billed until you press Submit on a shot, every request is recorded with hashes, and every shot needs a human approval before it goes in the cut. It is not a full editor: there is no timeline, audio mixing or team seats (export the film and finish in an editor).

## What it does

- **Start from nothing or from an existing film.** Add shots in the page, set their length, reorder them, choose the film's shape (16:9, 9:16, 1:1, 4:3, 21:9), final quality (1080p or 4K) and frame rate (24, 25, 30). Or load a project built around an existing master film, where shots follow that film.
- Builds one API request per shot (approved still, camera, action, continuity, states, palette), checks it against the chosen model's limits where the model declares them, and only then lets you pay.
- Review each take, approve it or send it back with feedback, and stitch approved takes into a cut with ffmpeg. Takes of the wrong shape are cropped to the film's shape, never stretched.
- Soundtrack: upload an audio file, or use the master film's own sound. With neither, the export carries a silent track and the record says so. Generated clips' own audio is not used.
- Keeps a record of every request, take and export in `data/project.json`, and writes it atomically.
- After a crash or restart, takes that were mid-submit are marked uncertain (they may have billed) and unfinished exports are marked failed. For an uncertain take the page offers "I checked: nothing was billed" or "use this task id" so you are never stuck.
- Binds to localhost only, rejects foreign `Host` and `Origin` headers, and blocks path traversal.

## Other video models

Shots are described once as a provider-neutral `VideoRequest` (`harness/video_models.py`). Each model declares what it can do, and `plan()` tells you before you pay whether the request fits: duration, aspect ratio, pinned last frame, reference counts, native audio, prompt length. It adjusts only what is safe (and says so) and blocks the rest. Long shots can be split into clip lengths a model allows, and `media.last_frame()` pulls a clip's final frame to start the next shot from it.

Adapters (`harness/adapters.py`): `seedance` is built in. Any other async HTTP model can be added without code with a JSON config (`harness/examples/generic_example.json`): endpoints, auth from environment variables, body template, and where to find the task id, status and video URL. It also handles APIs that report errors inside an HTTP 200 body. Capability presets for Kling, Runway, Luma, MiniMax and a local Wan are in `PRESETS`.

Ready-made configs for Runway, MiniMax, Kling and Luma are in `campaign/harness/examples/`. Kling's signed-token auth, MiniMax's two-step download and string-or-number fields are handled. Set `STUDIO_MODEL=campaign/harness/examples/runway.json` plus that vendor's key in the environment.

What is proven and what is not:

- **Proven, by test:** the whole path (submit, poll, download, review, chain) runs through the real server against a local stand-in HTTP server for each vendor, using real ffmpeg video. The stand-in answers in the shape each vendor's public docs describe and rejects wrong field types, missing auth and bad values. A chaining test checks that the next shot really receives the previous take's last frame (a blue frame), not the red approved still.
- **Not proven:** that any vendor still behaves as its docs say. Only Seedance has been used with a live account. Chaining has not been run against a live model. The configs say so in their `_note`. Luma needs public image URLs, so its config is text-only and the studio refuses it for still-driven shots before you pay.
- A definite rejection (HTTP 400, 401, 403, 404, 413, 415, 422, an error code inside a 200 reply to the submit, or a refused connection) marks the take failed so you can fix and resubmit. A timeout, 408, 409, 425, 429 or 5xx is treated as uncertain and blocks resubmitting until you check the vendor's console, because it may have billed. Tests cover 500, 503, 429 and a hang, and check that an echoed key is redacted.

Research and open gaps: `docs/MODEL_RESEARCH.md`. The review server uses Seedance by default. Set `STUDIO_MODEL=seedance:<model-id>` or a config path to run shots through another model; the server checks the shot against that model's limits and refuses before anything is submitted. Drafts use the cheapest resolution the active model offers.

The film's length, frame rate and shape (for example 30 fps vertical) come from the project, not from fixed values.

## Run it

```bash
pip install -r campaign/requirements.txt
cp .env.example .env          # add ARK_API_KEY (never commit it)
python campaign/creative_workflow/server.py     # starts an empty project the first time
```

First hour: Brief tab (name, shape, quality, upload a storyboard image per shot), Shots tab (add shots, open one, choose its image, approve the frame), then generate a draft.

You need `ffmpeg` on your PATH (or set `FFMPEG` and `FFPROBE`).

## Test

```bash
cd campaign && PYTHONPATH=. python -m pytest tests creative_workflow/test_workflow.py -q
```

Tests never call the API and never read a key.

## Known limits

Concurrent writes to the same project are serialised by one lock, so run a single instance. This is a review tool, not a multi-user service.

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
