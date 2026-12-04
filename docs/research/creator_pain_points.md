# Creator pain points with raw AI video models, and workarounds (v2, deeper pass)

Scope: Seedance, Veo, Kling, Runway, Sora-class, Wan, Hailuo. Pages fetched 2026-12-03.

Method: pass 1 used search snippets only. Pass 2 opened pages with WebFetch (listed under "Pages read"). No Reddit or X threads were reachable (search never returned a Reddit URL). "Community" evidence is limited to the Google AI forum, OpenAI community forum, Adobe community, and the Banodoco Wan knowledge base. Many practitioner posts are vendor blogs (Invideo, Hackernoon-hosted guides, WaveSpeed) that sell related tools; treat them as opinion, not benchmarks.

Confidence tags:
- [V] read on an official vendor page (Google Cloud, BytePlus, Runway, Kling) or a primary paper.
- [R] read in full on a secondary page (practitioner blog, forum, vendor FAQ). Opinion, not independently tested.
- [U] not verified by anything I read (search snippet only, or general practice).

Automation rating: High = deterministic, a workflow tool can do it. Med = tool orchestrates and scores, human decides. Low = model-side limit, tool can only route around it.

## Pages read (pass 2)
1. Veo 3.1 prompting guide https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-veo-3-1 [V]
2. BytePlus Seedance 2.0 prompt guide https://docs.byteplus.com/docs/en/modelark/seedance-2-0-prompt-guide.md [V]
3. Runway Seedance 2.0 prompt guide https://runway.com/resources/seedance-2-0-prompt-guide [V]
4. Kling official prompt guide https://kling.ai/blog/kling-ai-prompt-guide [V]
5. Hackernoon, chaining clips https://hackernoon.com/how-to-chain-ai-video-clips-into-one-shot-without-the-hidden-stutter-at-every-cut [R]
6. Hackernoon, text in AI video https://hackernoon.com/how-to-add-text-to-ai-generated-video-without-it-looking-broken [R]
7. Hackernoon, color match https://hackernoon.com/how-to-color-match-ai-video-clips-when-every-model-grades-differently [R]
8. Hackernoon, upscaling https://hackernoon.com/how-to-upscale-ai-generated-video-without-making-the-artifacts-worse [R]
9. Invideo FAQ, character drift when chaining https://invideo.io/faq/how-do-you-fix-character-drift-when-chaining-ai-video/ [R]
10. Invideo FAQ, lip-sync drift https://invideo.io/faq/why-does-ai-lip-sync-fail-or-drift-on-longer-video-clips/ [R]
11. Invideo FAQ, reproduced captions https://invideo.io/faq/why-do-ai-generated-ads-sometimes-reproduce-captions/ [R]
12. WaveSpeed, failed generation billing https://wavespeed.ai/blog/ai-api-pricing/kling-runway-failed-generations-charged/ [R]
13. Google AI forum, reference images ignored https://discuss.ai.google.dev/t/critical-bug-video-generation-model-bypasses-pre-flight-directives-ignores-reference-images-and-hallucinates-unauthorized-objects/176367 [R, one user report, no replies]
14. OpenAI forum, credits charged for moderation blocks https://community.openai.com/t/credits-charged-for-pre-compute-moderation-blocks/1365628 [R, one user, no staff resolution]
15. arXiv 2509.24702 (physics, negative prompting) https://arxiv.org/html/2509.24702v1 [V, paper]
16. Banodoco Wan knowledge base https://nathanshipley.github.io/banodoco-kb/kb/wan/index.html [R, community notes]

Not retrievable: Runway help-center Gen-4 pages (HTTP 403), LTX seams article (parse error), an AI-video mistakes guide (HTTP 402). Search-snippet-only sources are marked [U].

## 1. Brand name, logo and text blur or garbling
- Why: video diffusion predicts plausible frames, not spelling. Letters are small and dense, so the model learns "text-shaped marks"; fine from afar, gibberish up close [R, #6].
- Evidence: a Veo 3.1 render with jumbled letters used 400 credits and was unusable [U, snippet] https://community.adobe.com/bug-reports-403/wrong-spelling-output-jumbled-letters-generation-was-perfect-except-the-spelling-was-wrong-veo-3-1-16-9-it-used-400-credits-not-usable-video-1641585
- Workaround:
  1. Informational text (titles, slogans, subtitles) goes in post as editor text layers [R, #6].
  2. In-world text: generate the sign or label as a still with a typography-strong image model, check it, then image-to-video with slow camera near the text (whip pans smear lettering) [R, #6].
  3. Seedance: for strict logo fidelity use multi-image reference and state where the logo appears; do not rely on style matching [V, #2].
  4. Save the approved logo or sign file and reuse it across shots [R, #6].
  5. If the audience need not read it, blur or angle it [R, #6].
- The Veo 3.1 guide has no text or logo section [V, #1].
- Automation: High. Composite the real vector logo with a tracked mask, keep text as an editor layer, OCR-check output, keep a locked-asset library.

## 2. Product and object shape shift between frames or shots
- Why: the model does not store your product; without anchors it invents a new one each generation [U, snippets: https://www.producthunt.com/p/vertical-ai/the-perfect-product-consistency-in-ai-video-generation , https://magichour.ai/blog/how-to-keep-products-consistent-in-ai-videos]. Seedance warping rises with sprinting, large jumps and violent motion [V, #3].
- Workaround:
  - Several reference images and a described display, such as close-up then rotation [V, #2].
  - Define the subject by 2 to 3 stable features and reuse the same label [V, #2, #3].
  - Mark the reference as sole authority on silhouette, material and markings; add "the product stays identical in every shot" [V, #3].
  - Kling: Element Reference or Video Element Reference with clean source material; keep the description steady while scene, angle and action change [V, #4].
  - If regeneration will not converge, composite a real product cutout or use approved footage [U].
- Automation: Med. Build the reference set, inject label and persistence phrases per model, score each take against the product photo; human approves.

## 3. Reference images ignored or unreliable
- Why: an unlabeled reference lets the model borrow anything from it; too many assets dilute priority [V, #3]. One user reports the Google video model ignoring reference frames, adding unrequested items despite negative constraints, and burning rate limit [R, #13; single unreplied report].
- Seedance limits: 2.0 takes 9 images, 3 videos, 3 audio; 2.5 takes up to 50 references and 30 s; video and audio references share one 15 s budget; reference videos 720p or lower; the page conflicts with itself on the 2.0 total (9/3/3 vs 15) [V, #3]. Aim for 4 to 5 assets [V, #2, #3].
- Workaround:
  - One job and one label per reference; put the most critical first [V, #2].
  - Characters: close-up headshot plus full-body image. Multi-view sheets are discouraged on Seedance (ID drift, duplicate characters) [V, #2, #3]. This differs from advice for other tools (item 4).
  - Strip burned-in captions and text from references; the model cannot tell an overlay from the scene and recreates it [R, #11; V, #2].
  - Public figures in references may be moderated or rejected [V, #3].
- Automation: High. Preprocess references (strip text, crop headshot, cap count), generate the label block, verify the index map.

## 4. Character face and outfit drift
- Why: chaining last frames compounds deviations ("each new clip anchors to the previous clip, not to your original character"); start/end-frame chaining gives one frame of context [R, #9]. A small face in a mixed reference gets too little weight [V, #2, #3]. Wan defaults to certain demographics unless specified [R, #16].
- Workaround:
  - Locked turnaround sheets and a fixed style block re-attached to every clip; use reference-to-video rather than extend [R, #9].
  - Seedance: dedicated close-up headshot, state its role [V, #2].
  - Veo 3.1: generate character and setting stills first, then ingredients-to-video [V, #1].
  - Per-beat sheets when outfit or damage changes; on drift fix the sheet and regenerate only affected shots [R, #9].
  - Wan: Lynx strength about 0.6 (1.0+ gives a "glued-on face"); Phantom less stable above 480p; vary seed [R, #16].
- Automation: High for anchoring, prompt-block reuse and re-anchoring. Med for face-similarity gating.

## 5. Counting errors
- Why: numeric alignment is weak [U, snippet papers]. Seedance duplicates characters when roles are unclear or three-view images are used, and stability drops past 4 reference characters [V, #2].
- Workaround: "each character appears only once per frame" as a global constraint [V, #2]; for groups of 3 to 4, generate a still first, then image-to-video [V, #2]; show the correct count in the start frame; VLM count check and retry.
- Automation: Med.

## 6. Negation ignored
- Why: two measured gaps in negative prompting: lagged suppression (the positive prompt sets layout early; the negative effect only grows later) and cumulative trajectory bias (correcting content already locked in) [V, #15].
- Workaround: describe what you want ("a desolate landscape with no buildings or roads" instead of "no man-made structures") [V, #1]. Runway's guide: positive description, constraints at the end [V, #3]. Seedance explicit phrases: "keep it subtitle-free", "do not generate a watermark", "do not generate a logo" [V, #2]. Subtitles cannot be fully prevented; landscape output reduces them versus portrait [V, #2]. Kling's guide documents no negative prompt [V, #4].
- Automation: High. Prompt linter that rewrites negations and appends a per-model constraint block.

## 7. State persistence (bitten burger resets)
- Why: each generation is independent and has no object-state memory [R, #7, #9 imply this; no page I read tests the burger case directly]. Benchmark claim that failures concentrate in precise temporal sequences is [U].
- Workaround: split into shots with one start frame per state (generate the bitten burger as its own still), chain with first/last frame, cut away before a reset can show [U; practitioner consensus, not stated verbatim on a page I read].
- Automation: High. State ledger per object, state-specific anchor frames.

## 8. Hands and physics
- Why: physical reasoning is learned only implicitly from video-text data; physical phenomena are underrepresented and prompts omit the physical process [V, #15]. Sora 2 improved but long clips lose consistency; reports are anecdotal [U, snippets: https://www.unite.ai/sora-2-review , https://zilliz.com/ai-faq/why-does-sora-struggle-with-object-physics].
- Workaround: shorter clips and single actions; describe the physical process; avoid sprints and large jumps [V, #3]; inpaint warped hands and faces before upscaling [R, #8]; generate N variants and select.
- Automation: Med.

## 9. Lip-sync
- Why: sync holds a few seconds; each segment boundary adds an offset that never resets; two speakers in one frame is a major weakness. One vendor's test of 30+ outputs found a 6 to 7 s ceiling for one speaker [R, #10; single model, vendor's own test].
- Workaround: 6 to 8 s takes, one speaker and one line per take, cut at speech pauses and insert reaction or B-roll [R, #10]. Seedance voice matching from reference audio is not guaranteed, so describe the voice [V, #2]. Veo: dialogue in quotation marks, short lines [V, #1].
- Automation: High. Script splitter, per-line generation, offset check.

## 10. Audio and music issues
- Why: audio is generated in the same pass as video [V, #3]; narration often leaves noise at the end of a Seedance clip; unwanted subtitles appear [V, #2, #3].
- Workaround: Veo cues: quotes for dialogue, "SFX:", "Ambient noise:" [V, #1]. Seedance: regenerate or fade out noisy tails; mark non-English/Chinese language; homophone substitution for rare Chinese characters [V, #2, #3]. Silent video plus music in post for control [U].
- Automation: High. Mux and mix in post, fade tails, normalize loudness.

## 11. Clip-length limits and stitching seams
- Limits: Veo 3.1 clips are 4, 6 or 8 s [V, #1]. Seedance 2.0 up to 15 s, 2.5 up to 30 s [V, #3]; track completion up to 3 clips and 15 s total [V, #2]. One article claims about 16 s (Runway Gen-4.5), about 15 s (Kling 3.0) and up to 60 s (Veo 3.1) [R, #5]; the Veo figure conflicts with Google's guide, so prefer vendor numbers.
- Why: generators decelerate toward the end of a clip, so seeding the next clip from the last frame restarts from rest; matched pixels do not mean matched velocity [R, #5]. Repeated extension degrades quality [V, #2]. Last-frame-only chaining loses context [R, #9].
- Workaround:
  - Generate 5 to 6 s for about 4 s usable; find the deceleration zone (often the last 10 to 15 percent); seed from before it; trim the dead tail; short speed ramp [R, #5].
  - Seedance: trim about 6 frames from the end of the earlier clip and 1 from the start of the next; align keyframes in the editor; avoid stacking extensions; extension for continuous takes, stitching for plot turns [V, #2].
  - Wan: last-frame chaining; one-frame-overlap sliding windows [R, #16].
  - Review in motion, not stills [R, #5].
- Automation: High. Auto-trim, choose seed frame from motion analysis, overlap and ramp, seam detection.

## 12. Camera-control failures
- Why: combining camera moves destabilizes the shot; text descriptions of effects are unreliable; precise timing like "0-3 seconds" is unreliable [V, #2, #3].
- Workaround: one camera move per shot with standard terms (fixed shot, slow push-in, smooth lateral tracking); a camera-motion reference video for a specific style [V, #2, #3]. Veo 3.1 vocabulary (dolly, tracking, crane, aerial, slow pan, POV) and timestamp prompting that splits 8 s into 2 s segments [V, #1]. Kling: subject, action, scene, camera, lighting; plain-language camera direction; Custom Multi-Shot with per-shot camera [V, #4].
- Wan: WanAnimate often too strong, start at 0.5; ReCamMaster needs 81+ frames [R, #16]. VACE-based camera control on Wan 2.2 versus prompt-only on 2.5 [U, vendor snippet https://docs.imagine.art/ai-models/video/wan-2-2].
- Hailuo: bracketed camera commands (about 15) on some models, not assumed to work in subject-reference mode [U, snippets; MiniMax docs not read].
- Automation: Med. Camera-move enum in the shot spec, per-model syntax adapters, one-move linter; visual review still needed.

## 13. Color and lighting mismatch between shots
- Why: each generation is independent; models lean warm or cool differently; mood words give clashing palettes [R, #7].
- Workaround:
  1. Prompts: numeric color temperatures (3200K, 6500K) instead of mood words; the same short palette line in every prompt; shared reference image or first frame; generate the establishing wide first and use it to reference close-ups [R, #7]. Seedance "Throughout" phrasing for persistent lighting [V, #3].
  2. Post: a color-match pass before editing with DaVinci Resolve Shot Match or Colourlab AI fingerprint matching; build a reusable LUT from the best sequence [R, #7]. Correct white balance and exposure per clip, match to a hero clip, apply the look LUT last [U, snippets].
  3. Review at full resolution; lighting direction is separate from palette [R, #7].
  4. Wan: color drift past about 1 minute in long I2V; FP8 can give a yellow hue; regular VAE decode can wash out frames (use tiled VAE decode) [R, #16].
- Automation: High. Palette-line injection, histogram or LUT transfer from a hero frame, a single grade node.

## 14. Wasted credits on failed generations
- Why: billing rules differ. Runway API: `SAFETY.INPUT.*` failures are not refunded; the docs table says "not stated" for several other failure codes. Kling has no public rule found; users report paying per retry for low-motion or near-identical results [R, #12]. A Sora user was charged for pre-compute moderation blocks, with no staff resolution in the thread [R, #14]. A Google user reports bad outputs consuming daily limits [R, #13]. Kling 4K is listed at 30 credits per second [V, #4].
- Workaround: validate inputs (dimensions, size, duration, format) before submitting; screen prompts and references (real people, logos, watermarks, overlaid text are common triggers); never auto-retry safety failures; draft cheaply (short, low resolution) then render once; log failure codes and charges; track cost per accepted clip [R, #12]. Verify text and logos on stills before spending video credits [R, #6].
- Automation: High. Preflight validator, draft-then-final tiers, budget caps, cost ledger.

## 15. Moderation false positives
- Why: real people, logos, watermarks and overlaid text are common triggers [R, #12]; public figures in references can be rejected [V, #3]; charged-for-block complaint [R, #14]. Claims that aggregators cannot override upstream classifiers, and the Seedance avatar-prompt trigger, are [U, snippets].
- Workaround: remove real-person references or use generated portraits; neutral rewording (anecdotal); try another model; request refunds for confirmed false positives; never retry unchanged [R, #12]. Do not evade policy for genuinely prohibited content.
- Automation: Med. Pre-screen, rewrite on block, route to another model.

## 16. Resolution and upscaling artifacts
- Why: generic upscalers are tuned for camera footage and reinforce the generator's over-sharpened edges, make smooth skin waxy, and amplify halos (Veo rings around edges). Upscaling enlarges invented detail and cannot fix structural errors. Grading before upscaling gets the grade treated as texture [R, #8]. Output tiers: Veo 720p/1080p [V, #1]; Seedance 480/720/1080, Fast and Mini max 720p [V, #3].
- Workaround: skip upscaling if native 4K is clean; upscale before grading; per-shot mode (Topaz Astra Precise for faces and close-ups, Creative for stylized wides, Creativity and Sharpness 1 to 5); Proteus manual: sharpen down (Runway and Kling over-sharpen), dehalo up (Veo), denoise low, recover detail sparingly; test a full-length shot and watch in motion; log settings per shot; inpaint warped hands and faces first [R, #8]. Vendor sources disagree on Artemis, Proteus, Iris or Astra, and Invideo sells Astra access, so test on your own clip [U, snippets: https://invideo.io/faq/what-are-the-best-topaz-video-ai-settings-for-upscaling/]. Apply logo and text overlays at target resolution after upscaling (inference).
- Automation: High for order and settings logs; Med for per-shot mode.

## 17. Wan notes [R, #16]
- Chaining: last frame into I2V; MultiTalk capped near 15 s (201 frames); FLF2V needs (length-1) divisible by 4; I2V needs 81+ frames (49 gives max_seq_len errors); poorer below 720p.
- VACE: slow (about 40 min for 720p 14B on a 4090); Fun VACE 2.2 judged better than 2.1.
- Automation: High for frame-count validation and presets. Low for model quality.

## 18. Hailuo notes [U]
- Bracketed camera commands on certain T2V, I2V and first/last-frame models; subject reference documented separately (S2V-01); one camera move and one subject action per prompt. Sources are snippets only: https://www.veed.io/learn/hailuo-prompts , https://phygital.plus/blog/hailuo-ai-prompts-guide-character-consistency/ , https://help.scenario.com/articles/8094765856-minimax-hailuo-video-the-essentials
- Automation: High for syntax adapters once checked against MiniMax docs.

## Where official guidance conflicts with common advice
- Character sheets: generic advice says multi-angle turnarounds [R, #9]; BytePlus and Runway say multi-view images on Seedance can cause ID drift or look like several people, and recommend headshot plus full body [V, #2, #3]. A tool must adapt per model.
- Veo clip length: 4, 6 or 8 s per Google [V, #1] versus up to 60 s in one article [R, #5].
- Seedance 2.0 reference totals conflict within the Runway page [V, #3].

## Implications for shot-studio
1. Own the anchors: per-shot start frames for product, character and state; the model fills motion between anchors.
2. Do deterministic things in post: logos, text, captions, audio, grade, upscale order.
3. Per-model adapters: reference binding and limits, constraint phrases, camera vocabulary, clip length, billing and refund behavior.
4. Verification loop: cheap drafts, then scores (OCR, product and face similarity, count, seam and motion discontinuity), then finals.
5. Ledgers: object state, failure codes and cost per task, locked-asset library.

## Remaining gaps
- No Reddit or X threads retrieved; "most creators say" statements are unverified.
- Runway Gen-4 help pages returned 403; Runway guidance comes via its Seedance guide and second-hand API billing.
- Hailuo and Wan 2.5/2.6 official docs not read; Sora 2 limits anecdotal; state persistence and counting have no directly read test.
- No quantitative benchmarks for logo or text fidelity across models were found.
