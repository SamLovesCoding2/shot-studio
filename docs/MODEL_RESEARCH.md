# Video Generation Model API Research

Researched 2026-12-03 from public docs only (no API keys used). Facts come from official docs where noted; "(3P)" = third-party source; **UNVERIFIED** = not confirmed from a primary source. Model lineups change monthly; re-verify before coding against any of this.

## Headline findings

- **OpenAI Sora 2 / Videos API is shut down** (Sept 24, 2026, no replacement). Do not build a Sora provider except as a legacy stub.
- **Google Veo 3.1 *preview* model IDs were shut down in the Gemini API on Oct 22, 2026.** Google points to `gemini-omni-*-flash` or GA Veo on the "Gemini Enterprise Agent Platform". The Veo parameters below describe the (now retired) Gemini API surface; the GA Vertex/Agent Platform surface is **UNVERIFIED** here.
- **Pika has no first-party public API** that I could confirm; Pika 2.x is served via fal.ai (3P).
- Runway's API now also fronts many third-party models (Veo, Kling, Seedance, Hailuo, Wan, etc.) through one `/v1/image_to_video` endpoint. That is a ready-made aggregator route.

## Comparison table

| Provider | Auth | Flow | Inputs | Durations | Resolutions | Aspect | Audio | Prompt limit | Seed / neg. prompt | Pricing unit |
|---|---|---|---|---|---|---|---|---|---|---|
| Seedance (BytePlus ModelArk) 2.0 / 2.5 / 1.0 | `Authorization: Bearer <API key>` | POST create task -> poll by task id (or webhook callback) -> download `video_url` | text; `first_frame`, `last_frame`, `reference_image` (2.0: up to 9, 2.5: up to 30); `reference_video` (3 / 10); `reference_audio` (3 / 10); 1.0 has no refs/audio | 2.0: 4-15 or -1 (auto); 2.5: 4-30 or -1; 1.0: 2-12 (or `frames` 29-289) | 2.0/2.5: 480p,720p,1080p,4k (fast/mini/flash: 480p,720p); 1.0: 480p-1080p | 16:9, 4:3, 1:1, 3:4, 9:16, 21:9, adaptive | `generate_audio` default true (2.0/2.5) | ~1000 English words / 500 CJK chars (recommended) | seed: 1.0 only; neg. prompt: not listed (UNVERIFIED) | Per token (UNVERIFIED on ModelArk; Runway-routed prices are per second) |
| Google Veo 3.1 (Gemini API, retired preview) | `x-goog-api-key` header | POST `models/{m}:predictLongRunning` -> poll operation until `done` -> fetch `video.uri` with key | text; `image`; `lastFrame` (needs `image`); up to 3 `referenceImages`; `video` for extension | 4, 6, 8 (8 required for 1080p/4k, refs, extension) | 720p, 1080p, 4k | 16:9, 9:16 | Always on | 1,024 tokens | seed on Veo 3 only (not deterministic); negativePrompt not on that page (UNVERIFIED) | Per second (exact $ UNVERIFIED; Runway-routed: 20-40 credits/s) |
| Kling (official, kling.ai) | New API: `Authorization: Bearer <API key>`; legacy: HS256 JWT from access/secret key (exp 30 min) | POST create -> poll `GET /tasks?task_ids=` or callback; results kept 30 days | Model-specific. kling-4.0-flash: text + first frame only. Last frame / multi-ref via other endpoints (Omni Reference) | 4.0-flash: 3-20; older: 5 or 10 (5 only with end frame, 3P) | 4.0-flash: 720p only; std/pro modes on older | Not on 4.0-flash i2v; older: 16:9, 9:16, 1:1 (3P) | Not on 4.0-flash; sound on some newer models (UNVERIFIED) | 26,000 EN / 11,000 non-EN chars (4.0-flash) | None on 4.0-flash; negatives go in prompt | Per second / credits (exact UNVERIFIED) |
| Runway | `Authorization: Bearer <secret>` + required header `X-Runway-Version: 2024-11-06` | POST `/v1/image_to_video` or `/v1/text_to_video` (model-discriminated body) -> poll `GET /v1/tasks/{id}` -> download `output[]` URLs | gen4.5: text or image; gen4_turbo: image only; `promptImage` array with `position` first/last (last for veo3.1, Kling, etc.) | gen4.5 / gen4_turbo: 2-10 | by `ratio` (e.g. 1280:720) | gen4.5 i2v: 1280:720, 720:1280, 1104:832, 960:960, 832:1104, 1584:672; t2v only the first two | Not for gen4.x; yes on routed Veo etc. | 1,000 chars (gen4.5) | seed 0-4294967295; no neg. prompt (UNVERIFIED) | Credits per second ($0.01/credit): gen4_turbo 5, gen4.5 12 |
| Luma Ray 2 / Flash | `Authorization: Bearer <key>` | POST `/dream-machine/v1/generations` -> poll `GET /generations/{id}` (`dreaming`/`completed`/`failed`) or callback -> `assets.video` | text; `keyframes.frame0/frame1` as image URL or prior generation id (extend, reverse-extend, interpolate); concepts | "5s" confirmed; 9s reported (3P) | 540p, 720p, 1080p, 4k listed (exact strings UNVERIFIED) | e.g. 16:9; full list UNVERIFIED | No (UNVERIFIED) | UNVERIFIED | UNVERIFIED | UNVERIFIED on official page; 720p = 2x, 1080p = 4x base (3P/fal) |
| MiniMax Hailuo 2.3 / 02 | `Authorization: Bearer <key>` | POST `https://api.minimax.io/v1/video_generation` -> `task_id` -> query task endpoint -> `file_id` -> retrieve file URL (query/retrieve endpoint details UNVERIFIED) | `first_frame_image` required for 2.3 (URL or base64); first+last frame only on Hailuo-02 | 6 or 10 (1080p: 6 only) | 512P (02 only), 768P, 1080P | Follows first frame (2:5 to 5:2 inputs) | No (UNVERIFIED) | 2,000 chars; bracket camera commands | None listed; `prompt_optimizer` flag | Unverified (Runway-routed hailuo3: 10-15 credits/s) |
| OpenAI Sora 2 | Bearer key | `v1/videos` async | text, image | not specified on page | 720p (sora-2); to 1080p (pro) | portrait/landscape | Yes | n/a | n/a | $0.10/s (sora-2); $0.30-0.70/s (pro). **SHUT DOWN 2026-09-24** |
| Alibaba Wan 2.6 / 2.5 (DashScope / Model Studio) | `Authorization: Bearer $DASHSCOPE_API_KEY`; region-bound key/endpoint | POST video-synthesis with `X-DashScope-Async: enable` -> poll `GET /api/v1/tasks/{id}` -> `video_url` (24h) | t2v; i2v and others on separate refs (not fetched); `audio_url` (wav/mp3, 3-30s) | 2.6: 2-15 int; 2.5: 5 or 10; 2.2/2.1: 5 fixed | `size` as `W*H` (e.g. 1920*1080); 480P-1080P by model | Via `size` | 2.6/2.5 yes by default; 2.2/2.1 silent | 1,500 chars (2.6/2.5), 800 (2.2) | seed 0-2147483647; negative_prompt up to 500 chars | Per second of output, rate by resolution |
| Pika 2.2 | via fal.ai key (3P) | fal queue: submit / status / result | text; first frame; Pikaframes, Pikascenes (3P) | 5 or 10 (3P) | 720p, 1080p (3P) | UNVERIFIED | UNVERIFIED | UNVERIFIED | UNVERIFIED | Per clip: 5s 720p $0.20, 1080p $0.45 (3P) |
| Open: Wan 2.2 via ComfyUI | none by default (self-host; add your own auth/proxy) | `POST /prompt` -> `prompt_id`; poll `GET /history/{id}` or WebSocket `/ws`; fetch `GET /view`; `POST /upload/image` | T2V, I2V (one image), FLF2V (first+last), 5B hybrid | set by frame count in workflow nodes | up to ~720p typical | set by latent size | No (silent) | text encoder limits (UNVERIFIED) | yes, both (workflow nodes) | Your GPU time. Apache 2.0 |

## Per-model notes

### Seedance (BytePlus ModelArk)
- Base: `https://ark.ap-southeast.bytepluses.com/api/v3/contents/generations/tasks` (create). Query endpoint is a "retrieve task" API whose path was not shown on the page I read (UNVERIFIED path; follows the same `/tasks/{id}` pattern).
- Content array item types: `text`, `image_url` (role `first_frame` / `last_frame` / `reference_image`), `video_url` (`reference_video`), `audio_url` (`reference_audio`), `draft_task` (2.5 only). Task-type constraints produce `InvalidParameter.TaskTypeConstraint` / `TaskTypeMismatch`.
- Limits: images 300-6000 px, ratio 0.4-2.5, <30 MB; video mp4/mov <200 MB; audio wav/mp3 <15 MB; body <=64 MB. 2.0 total input media <=15 s; 2.5 <=30 s.
- Useful flags: `return_last_frame` (returns un-watermarked JPEG last frame, fetched via query; ideal for chaining), `watermark`, `priority` 0-9, `execution_expires_after` (default 48 h), `service_tier` (flex not for 2.x), `output_format` mp4/mov (2.5), `camera_fixed` and `seed` (1.0 only).
- Task ids valid 7 days; generated video URL expiry not stated (UNVERIFIED; download immediately). Statuses: `queued`, `running`, `succeeded`, `failed`, `expired`. Webhook retries 3x with 5 s timeout.
- Moderation error codes: not documented on the page (UNVERIFIED). The portrait asset guide (`seedance-portrait-asset-guide`) suggests real-face references need a pre-registration flow; not read.
- Rate limits: per-model RPM / concurrency / TPD quotas on the model list page (not read). Activating 2.0 requires a purchased resource pack.
- Pricing unit: ModelArk is token-based per my prior knowledge but **UNVERIFIED** from this research. Runway lists seedance2 at 14-150 credits/s by resolution.

### Google Veo
- Gemini API (retired preview): see table. 1 video per request, 24 fps, SynthID watermark. Output retained **2 days**. Latency 11 s to 6 min. Blocked generations are not charged. EU/UK/CH/MENA restrict `personGeneration` to `allow_adult`; image-to-video, interpolation and reference images also `allow_adult` only.
- Extension: +7 s per hop, up to 20 hops, input must be a Veo-generated clip <=141 s at 720p, 16:9 or 9:16; final output up to 148 s. Voice only carries over if present in the last second.
- Reference images forum thread reports "not supported" errors despite docs (3P, account-dependent).
- Must treat model IDs as config; preview IDs are dead.

### Kling
- Two API generations: new standard (model in URL path, e.g. `POST https://api-singapore.klingai.com/image-to-video/kling-4.0-flash`, API-key bearer) and legacy (`/v1/videos/image2video`, `model_name` field, JWT HS256 with `iss`=access key, `exp`=+1800 s, `nbf`=-5 s). Base `https://api-singapore.klingai.com` for non-China.
- 4.0-flash: contents array (`prompt`, `first_frame`), `settings.resolution` 720p, `settings.duration` 3-20, `options.callback_url`, `external_task_id`, watermark. Image jpg/png <=30 MB, >=300 px, ratio 2:5-5:2.
- Poll `GET /tasks?task_ids=a,b` (or by `external_task_ids`), or cursor listing via `POST /tasks`. Statuses `submitted`, `processing`, `succeeded`, `failed`. Results kept 30 days.
- Rate/concurrency limits and moderation codes: UNVERIFIED.

### Runway
- One endpoint pair with a `model` discriminator; each model accepts only its own fields. Statuses: `PENDING`, `THROTTLED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED`. Poll no faster than every 5 s. Output URLs expire in 24-48 h; re-fetch the task for fresh URLs.
- `failure` (human text; do not show raw) and `failureCode` (machine code; list not read). `contentModeration.publicFigureThreshold` = `auto`|`low`. 429 on throttling; thresholds UNVERIFIED. `DELETE /v1/tasks/{id}` cancels or deletes.
- Routes many other vendors' models at Runway credit prices, which is a convenient single-key fallback.

### Luma Ray
- Endpoints under `https://api.lumalabs.ai/dream-machine/v1`. Keyframes support extend, reverse-extend, extend-with-end-frame, interpolate (source must be `completed`). Images must be on your own CDN URLs (no upload endpoint noted). Callback retries 3x. Moderation, prompt length, rate limits: UNVERIFIED.

### MiniMax Hailuo
- Error codes seen: `1002` rate limit, `1004` auth, `1008` balance, `1026` sensitive prompt (moderation), `2013` invalid params, `2049` invalid key. Errors arrive in `base_resp` with HTTP 200, so a client must check `base_resp.status_code`.
- Callback needs a challenge echo within 3 s. Task statuses `processing` / `success` / `failed`; success carries `file_id`, which then needs a separate file-retrieve call to get the download URL (endpoints `GET /v1/query/video_generation` and `GET /v1/files/retrieve` are from memory: **UNVERIFIED**).
- Camera control via bracketed commands, max ~3 per bracket.
- Newer Hailuo 3 appears on Runway's list (5-15 s); direct API for it not researched.

### OpenAI Sora
- Shut down; keep only as a historical note. Historic prices per second as in table. Rate limits by tier were 50 / 200 / 375 RPM.

### Alibaba Wan
- Region-locked: key, endpoint and model must match region (Beijing, Singapore, Virginia, Frankfurt, workspace-id host form shown in the doc). Docs conflict on duration lists between pages; the legacy reference page (2-15 for 2.6) was used. `prompt_extend` default true (rewrites prompt, slower); `shot_type: multi` (2.6 only, requires prompt_extend) yields multi-shot clips. `video_url` and task id expire in 24 h; poll about every 15 s; do not create duplicate tasks; query API 20 RPS. Moderation code (`DataInspectionFailed`) is from memory: **UNVERIFIED** on the pages read. Wan 3 / Wan 2.7 exist (Runway lists wan3, 2-30 s); not researched directly.

### Pika
- No confirmed official API. fal.ai hosts v2.1, v2.2 (t2v, i2v, Pikaframes, Pikascenes) and v2.5 (3P). Treat as "via aggregator".

### Open / self-hosted: Wan 2.2 (ComfyUI)
- Variants: TI2V-5B (hybrid t2v/i2v; ComfyUI says fits ~8 GB with offloading; Alibaba recommends 24 GB, sources disagree), T2V-A14B, I2V-A14B (MoE, high-noise + low-noise files), FLF2V workflow for first+last frame. Apache 2.0, commercial use OK.
- ComfyUI server: `POST /prompt` (API-format workflow JSON), `GET /history/{prompt_id}`, `GET /view`, `POST /upload/image`, WebSocket `/ws` events (`executing`, `progress`, `executed`). No built-in auth. A provider adapter would need a per-workflow template with parameter injection.
- Alternatives named by sources: LTX-Video / LTX-2.x (fast, 12 GB+ for older), HunyuanVideo 1.5 (~14 GB with FP8 offload). All 3P claims.

## Cross-model limitations for a shot-by-shot workflow

Sources here are practitioner/vendor blogs (Kling blog, CapCut, DEV, Artlist, HF forum); treat as guidance, not measured benchmarks. Per-model numbers are UNVERIFIED unless stated.

- **Character/product consistency**: identity drifts across independent generations. Mitigations: reference images (Seedance up to 9/30, Veo up to 3 on retired preview, Kling Omni Reference, Hailuo-3 refs), a fixed "character bible" text block pasted verbatim in every prompt, same seed where supported (Seedance 1.0, Runway, Wan, Veo 3), and starting each shot from a locked still. Expect to regenerate; hands and close-ups fail most.
- **Counting and negation**: diffusion/video models handle "no X" and "exactly 3 Y" poorly; negation often introduces the thing. Prefer positive phrasing ("empty street") and a real `negative_prompt` field where one exists (Wan up to 500 chars, ComfyUI). Kling 4.0-flash docs say to write negatives into the prompt. Verify counts by review, not by trust.
- **State persistence**: props, damage, wardrobe, liquid levels, door open/closed state change between and within clips. Re-state state explicitly in every shot's prompt and keep a per-shot "state ledger" in the tool.
- **Text rendering**: on-screen text, logos and labels are unreliable (Kling blog lists it as a weak spot). Composite text/logos in post; if label legibility matters, use an image reference, and QA frame by frame.
- **Clip length and stitching**: hard per-call caps (Runway 10 s, Veo 8 s, Hailuo 6-10 s, Kling 4.0-flash 20 s, Seedance 2.0 15 s / 2.5 30 s, Wan 2.6 15 s). Longer scenes mean multiple clips, cut or crossfaded in an editor. Veo extension chains +7 s up to 148 s but is Veo-only and 720p. Luma supports extend/interpolate by generation id.
- **Last-frame chaining**: use clip N's last frame as clip N+1's first frame. Seedance `return_last_frame` gives a clean JPEG; otherwise extract with ffmpeg. Quality degrades (blur, colour/contrast drift, identity drift) over several hops; re-anchor with the original reference image every 2-3 hops and color-match in post. Providers with true first+last-frame (Seedance, Veo, Luma, Runway-routed Kling/Veo, Hailuo-02, Wan FLF2V) let you pin both ends of a shot instead of chaining.
- **Lip sync**: only models that generate or accept audio can do it (Veo, Seedance 2.x, Wan 2.5/2.6 with `audio_url`, Sora historically). Works best for short, clear speech; fast dialogue and complex expressions are weak. Otherwise do a dedicated lip-sync pass in post. Models without audio (Runway gen4.x, Luma, Hailuo 2.3 per docs read) need separate audio.
- **Prompting differences**: Veo takes dialogue/SFX/ambient cues inline (1,024-token cap); Seedance prefers structured subject/action/camera prose and role-tagged references; Hailuo uses `[Pan left]`-style bracket camera commands and an optional prompt optimizer; Wan rewrites prompts by default (`prompt_extend`), so disable for exact control; Runway gen4.5 caps prompts at 1,000 chars and is image-led; Kling accepts very long prompts. Prompt rewriters are a source of non-determinism; expose an on/off flag.
- **Moderation**: expect public-figure/real-face, minors, brand and violence rejections, sometimes after charging or queueing time. Behaviors seen: Veo blocks (uncharged), MiniMax returns code 1026 in HTTP 200 body, Runway returns `FAILED` with `failureCode` and has a public-figure threshold option, Wan filters outputs too (code UNVERIFIED), Seedance codes UNVERIFIED.

## What a provider abstraction must cover

1. **Capability descriptor per (provider, model)**: supported inputs (text, first, last, N refs images, ref video, ref audio, extend-from-video), allowed duration set or range, resolution set, aspect-ratio set (some use `ratio` pixel strings, `W*H`, or follow the first frame), audio generated yes/no/optional, seed, negative prompt, prompt max length and unit (chars / words / tokens), max refs, input media limits. The planner must validate and clamp before submitting.
2. **Auth strategies**: static bearer (Seedance, Kling new, Runway, Luma, MiniMax, DashScope), custom header (`x-goog-api-key`, `X-Runway-Version`, `X-DashScope-Async`), JWT signing (Kling legacy), no-auth self-host. Region/base-URL binding (Wan, Kling Singapore vs China).
3. **Uniform async job model**: `submit() -> job id`, `poll(id) -> {queued|running|succeeded|failed|cancelled|expired, progress?, outputs?, error?}`, `cancel()`, optional webhook. Map vendor statuses (`dreaming`, `PENDING/THROTTLED`, `processing`, `queued`, etc.). Polling intervals differ (Runway >=5 s, Wan ~15 s). Idempotency: avoid duplicate submits (Wan warns).
4. **Two-step results**: MiniMax returns `file_id` that needs another call; Veo needs the key to download; Luma/Runway/Kling return URLs.
5. **Download-immediately persistence**: URL TTLs are short (Wan 24 h, Runway 24-48 h, Veo 2 days, Kling 30 days, Seedance unspecified). Always copy to local storage and record provenance (provider, model, params, seed, task id, cost).
6. **Input staging**: some need public URLs (Luma own-CDN, Kling/MiniMax accept URL or base64, Seedance, Veo inline). Provide an uploader/base64 path and per-provider size/format validation (jpg/png/webp, 300 px min, <20-30 MB, aspect limits).
7. **Normalized error taxonomy**: auth, quota/rate (429, 1002, THROTTLED), insufficient balance (1008), moderation/policy, invalid params, transient/timeout, expired. HTTP-200-with-error-body must be handled (MiniMax). Moderation rejections should be non-retryable with a "rephrase" hint and surfaced distinct from technical failures; track whether the provider charged.
8. **Cost model**: per-second (Runway credits, Veo, Wan, Kling), per-token (Seedance, UNVERIFIED), per-clip (Pika via fal). Provide an estimate-before-submit function with resolution/audio multipliers, and record actual cost.
9. **Rate limiting and concurrency**: per-provider semaphore and backoff; limits mostly undocumented in sources read.
10. **Continuity helpers**: last-frame extraction (native `return_last_frame` or ffmpeg), first+last-frame pinning, reference-image sets, provider-native extension (Veo, Luma) as optional capabilities, not baseline.
11. **Model ID as config, with deprecation handling**: IDs retire quickly (Veo 3.1 preview, Sora 2). Detect "model not found" and surface an actionable message.
12. **Prompt adapters**: per-provider length trimming, camera-command syntax, audio/dialogue cue syntax, optional prompt-rewriter toggle, negative prompt either as field or folded into text.
13. **Aggregator providers** (Runway router, fal.ai, Replicate) as a single adapter exposing many models, with the same capability descriptors.
14. **Self-hosted adapter**: workflow-template + parameter injection for ComfyUI, WebSocket or history polling, local auth proxy, GPU queueing.

## Sources

Official (primary)
- Seedance create task: https://docs.byteplus.com/docs/en/modelark/create-video-generation-task-api.md
- Seedance 2.0 / 2.5 / tutorial: https://docs.byteplus.com/docs/en/modelark/seedance-2-0.md , https://docs.byteplus.com/docs/en/modelark/seedance-2-5.md , https://docs.byteplus.com/docs/en/modelark/video-generation-tutorial.md (listed in search, not fully read)
- Veo (Gemini API): https://ai.google.dev/gemini-api/docs/veo (md at https://aistudio.google.com/docs/veo.md.txt)
- Kling auth: https://kling.ai/document-api/api/get-started/authentication.md
- Kling 4.0-flash i2v: https://kling.ai/document-api/api/video/4-0-flash/image-to-video.md
- Runway API reference: https://docs.dev.runwayml.com/api/
- Runway pricing: https://docs.dev.runwayml.com/guides/pricing/
- Luma: https://docs.lumalabs.ai/docs/video-generation.md
- MiniMax i2v: https://platform.minimax.io/docs/api-reference/video-generation-i2v.md
- MiniMax first/last frame: https://platform.minimax.io/docs/api-reference/video-generation-fl2v.md
- OpenAI Sora 2 model page (shutdown notice): https://developers.openai.com/api/docs/models/sora-2.md
- Wan (Alibaba Model Studio): https://help.aliyun.com/en/model-studio/legacy-wan-text-to-video-api-reference
- ComfyUI Wan 2.2: https://docs.comfy.org/tutorials/video/wan/wan2_2.md
- ComfyUI server routes: https://docs.comfy.org/development/comfyui-server/comms_routes

Third-party (3P, lower confidence)
- Pika via fal: https://fal.ai/models/fal-ai/pika/v2.2/image-to-video/llms.txt , https://blog.fal.ai/pika-api-is-now-powered-by-fal
- Luma on fal / Bedrock: https://fal.ai/models/fal-ai/luma-dream-machine/ray-2/llms.txt , https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-luma.html
- Veo reference-image forum thread: https://discuss.ai.google.dev/t/veo-3-1-reference-images-docs-say-available-api-says-not-supported/111853
- Sora pricing history: https://eesel.ai/blog/sora-2-in-the-api-pricing
- Limitations: https://kling.ai/blog/limitations-of-current-ai-video-generation-technology , https://capcut.com/create/ai-video-limitations-2026 , https://capcut.com/create/ai-video-character-drift-prevention , https://dev.to/julykk/how-to-keep-characters-consistent-in-ai-video-generation-1nad
- Open-source VRAM guides: https://www.nvidia.com/en-gb/geforce/news/rtx-ai-video-generation-guide , https://www.thundercompute.com/blog/best-open-source-ai-video-generation-models

## Gaps to close before implementing
- Seedance: retrieve-task path, token pricing, moderation error codes, rate limits, video URL TTL.
- Veo: GA surface (Vertex / Gemini Enterprise Agent Platform) parameters, negativePrompt, pricing, limits.
- Kling: older models' full parameter tables, Omni Reference endpoint, sound flag, rate limits, moderation codes.
- Runway: `failureCode` list, rate limits, text_to_video model list beyond the first screen of docs.
- Luma: duration/resolution enums, prompt length, rate limits, moderation, audio.
- MiniMax: query + file-retrieve endpoint docs, Hailuo 3 direct API, pricing, audio.
- Wan: i2v/FLF2V endpoints, moderation code, pricing figures, Wan 2.7/3 specifics.
- Pika: any first-party API.
