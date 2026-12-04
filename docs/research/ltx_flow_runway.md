# Competitive research: LTX Studio, Google Flow, Runway, Freepik, Krea (video workflow)

Research date: 2026-12-03. Sources fetched via WebFetch/WebSearch. Tags: [V] = read on a primary/vendor page this session; [T] = third party, review or blog (often affiliate/SEO, treat as soft); [C] = competitor-authored; [U] = unverified/conflicting.
Limits of this pass: ltx.io/studio and ltx.studio/pricing failed to fetch (header overflow), Runway help center and several review sites returned 403. Anything LTX-Studio-product-specific therefore leans on [T]/[C] sources, plus vendor snippets surfaced in search results. Prices change often in 2026; re-verify before relying on them.

## 1. LTX Studio (Lightricks; ltx.studio now redirects to ltx.io/studio)

- Storyboard/shot planning: script upload yields an AI shot breakdown; shots can be merged, split, rewritten in a preview panel before frames render; storyboard frames in 16:9, 9:16, 1:1, 4:5. [C] https://lumalabs.ai/news/ltx-studio-review (Luma is a competitor; framing biased)
- Consistency: "Elements" = reusable characters, objects, locations, referenced with "@" tags in shot text (e.g. @Maya). Missed tags are cited as the main cause of inconsistency. [C] same URL. Reviews say character consistency is generally good, background continuity and close-up expressions weaker; 2024 beta review found likenesses close but not always consistent. [T] https://www.aiarty.com/ai-video-generator/ltx-studio-ai.htm , https://vijaytalksai.com/ltx-studio-review/ (7/10), https://www.animationandvideo.com/2024/09/ltx-studio-beta-ai-powered-visual.html , https://digitalbydefault.ai/blog/ltx-studio
- Camera: presets for dolly, pan, tilt, handheld, static, plus text motion description. [C] lumalabs URL above.
- Models: native LTX-2.3 (22B) plus partner models (Kling 3.0 Pro, Seedance 2.0, Veo 3.1); partner models cost materially more credits. [C] lumalabs URL. Pricing page title mentions LTX 2.5 [T-search snippet] https://website.ltx.studio/pricing
- Continuity/editing: "Retake" regenerates 2-16s segments within a shot; Audio-to-Video with lip-sync from uploaded audio; in-browser timeline; "Flows" node-based chaining; Projects group assets by campaign. [C] lumalabs URL.
- Audio: audio-to-video (above). Native generated audio on partner models: [U].
- Export: MP4 and PDF pitch decks. No native connection to external editors ("closed system"). [C] lumalabs URL. Real-time collaboration/approval: not described anywhere found; treat as absent [U].
- Weaknesses (documented): changes usually require regeneration rather than direct edit (e.g. swapping a product in an approved frame); learning curve; enforced planning stage assumes decisions are locked; hard-to-forecast credit costs. [C] lumalabs; [T] https://www.stork.ai/en/ltx
- Pricing (consumer): Free 800 credits one-time; Lite $15/mo (8,000 credits, personal use only); Standard $35/mo (28,000, commercial use); Pro $125/mo (110,000); annual ~20% off. Sources agree but pricing page unread. [T/U] https://ltx.io/blog/ltx-studio-plans (surfaced in search; fetch failed), https://lightricks.zendesk.com/hc/en-us/articles/28325413554962-LTX-plans-and-pricing
- API (LTX-2 family), per second, [V] https://docs.ltx.io/pricing :
  - text-to-video / image-to-video (v2/...): ltx-2-5-fast $0.09 (720p) / $0.13 (1080p) / $0.19 (1440p) / $0.30 (4K); ltx-2-5-pro $0.12 / $0.17 / $0.25 / $0.39; ltx-2-3-fast $0.03 / $0.06 / $0.12 / $0.24; ltx-2-3-pro $0.04 / $0.08 / $0.16 / $0.32.
  - audio-to-video billed on input audio length; retake $0.10/s of input (ltx-2-3-pro); extend $0.10/s, billed on extension plus context frames, capped at 505 frames (~21s at 24fps).
  - extra endpoints: SDR-to-HDR, reframe, alpha gen, upscale (to 8K), compositing.
  - Max duration and rate limits not listed on the page.
  - Note: older docs (docs.ltx.video) show different rates; [U] which is current beyond docs.ltx.io.

## 2. Google Flow (labs.google/flow; Veo 3.1 and Omni Flash)

- Ingredients to Video: multiple reference images guide characters, objects, style. [V] https://blog.google/innovation-and-ai/products/veo-updates-flow/ ; help center says up to 3 subjects/locations/objects, or a style. [T-search summary of help] https://support.google.com/flow/answer/16352836
- Frames to Video: first and/or last frame plus prompt. [V] blog above.
- Extend / scene continuation: continues from the last frame(s); help says last 24 frames considered. Veo Extend retired 2026-11-05; extending now needs a paid plan and Omni Flash 1.2 (3-10s extensions, up to 3 images, web only). [V] https://support.google.com/flow/answer/16352836
- Model matrix [V] same help page: Omni Flash 1.2 3-15s on paid tiers (3-10s free), supports frames, ingredients, video-to-video; Veo 3.1 Lite/Fast ingredients 8s only; Veo 3.1 Quality no ingredients; Veo 3.1 Fast, Quality and Omni Flash 1.1 retire 2026-12-05. 360p costs one-third of 720p; Omni 360p upscalable to 1080p (4K for Ultra). Custom voices (preset voice plus style description) in Omni Flash. Absolute credit numbers not published on that page.
- Insert (add objects with lighting/shadow handling); Remove announced "coming soon" in Oct 2025. [V] blog above. Hands-on: insert worked but placed items outside the selected region; removal not found/did not work. [T] https://www.datacamp.com/tutorial/veo-3-1-complete-guide-with-examples
- Scenebuilder: entry point for extend/assembling clips. [T] datacamp URL; hard to discover.
- Audio: Veo 3.1 generates native audio across frames/ingredients/extend (described as experimental). [V] blog.
- Camera control: no dedicated structured camera controls found in sources read; prompt-driven [U].
- Team review/approval: not found [U]. Export/editing: basic; author needed external software to cut clips. [T] datacamp.
- API: Gemini API/Vertex have Veo 3.1; ingredients, first-last frame and scene extension listed "coming" in Oct 2025 (current status [U]); add/remove object not in API. [V] blog. Runway's API reseller pricing lists veo3.1 at 40 credits/s with audio ($0.40/s), veo3.1_fast 15 ($0.15/s). [V] https://docs.dev.runwayml.com/guides/pricing/
- Pricing: Flow requires Google AI Pro/Ultra; ~1,000 monthly credits ≈ 50 Veo 3.1 Fast clips or 10 Veo 3.1 (region varies, Oct 2025). [T] datacamp. Current plan prices [U].
- Weaknesses: ingredients bleed (trees from outfit image appeared in location; neutral backgrounds advised); with both end frames the model hit the endpoints but did not make a natural transition; single-frame chaining gave voice and soundtrack discontinuity between clips; generic failure errors with no reason; Extend only on Flow-generated clips (at time of review); API docs weak. [T] https://www.datacamp.com/tutorial/veo-3-1-complete-guide-with-examples. Tier fragmentation (ingredients not on Quality; extend not on Fast) is a documented inconsistency [V] help page.

## 3. Runway

- Models/pricing (API, 1 credit = $0.01) [V] https://docs.dev.runwayml.com/guides/pricing/ : gen4.5 12 credits/s; gen4_turbo 5; aleph2 28 (min 56); act_two 5; multi_shot_video 13 (720p)/17 (1080p), 5-15s; third-party models also hosted (Veo 3.1, Kling, Seedance, Gemini Omni Flash, etc.).
- Gen-4 Image References: up to three reference images, tagged image_1..3 in prompt; resolution cap 720x720 (1:1) / 1280x720 (16:9). The Scenario help article claims availability only via Scenario API, not web UI, as of Dec 2025 [T, dated, may be stale] https://help.scenario.com/en/articles/runway-gen-4-the-essentials/. Runway's own help page now flags Gen-4 video as an older generation and points to Edit Studio / Aleph 2.0 [V-search snippet] https://help.runwayml.com/hc/en-us/articles/37327109429011-Creating-with-Gen-4-Video
- Aleph 2.0 / Edit Studio [T, detailed] https://professionalstoolkit.com/articles/runway-aleph-video-editing : instruction-based edits (add, remove, change, replace, relight, restyle) on existing footage, no masks; input 2-30s, 480-1080p, 24-30fps, up to 10 cuts; Standard ($15/mo) or higher; keyframe preview before applying (5-20 credits) then 28 credits/s, 56 min; Premiere Pro, After Effects, Resolve Studio 19+ plugins; Expand Ratio web only; mask Inpainting retired July 2026; 4K needs separate upscale; ProRes/PNG sequence output Max/Enterprise (+5 credits/s). Credits refunded only on errors, not bad results; misread instructions still cost credits; moderation cannot be disabled; consumer terms allow training on inputs/outputs, no-training is an Enterprise term. Not a lip-sync model.
- Act-Two: driving performance video (3-30s, face in frame) transfers facial/body/hand performance to a character. [T] search summaries; help article on multi-character dialogue: extend base clip, Aleph environmental edits, rerun Act-Two for lip-sync, composite Act-Two outputs as overlay tracks. https://help.runwayml.com/hc/en-us/articles/41748090660499-Creating-Multi-Character-Dialogues-with-Act-Two (surfaced in search; not fetched; [U] detail)
- Workflows: node-based editor; input, media-model, LLM, output nodes; Run all or per node; templates for team reuse; models include Gen-4, Gen-4 Turbo, Flash 2.5, Veo 3.1. Page says model auto-selected; no Workflows API, permissions or limits documented. [V] https://runway.com/workflows
- Plans: Free 125 one-time credits; Standard 625 credits/mo ($15); Pro 2,250; Max 9,500; top-up $10 per 1,000 credits. Team plan ($69/seat) [U, single secondary source]. [T] professionalstoolkit + search summary.
- Storyboard/timeline: multi-shot video model and overlay-track compositing exist; dedicated storyboard/approval tooling [U]. Camera control: Gen-4 prompt-based; structured controls [U].
- Weaknesses: credits burn on unsatisfactory results; resolution ceiling of 1080p; references capped at 3 and small resolution; Gen-4 line being superseded. (See above sources.)

## 4. Freepik (now Magnific branding per reviews)

- Spaces: node canvas wiring prompt, upload, image/video generator, upscaler, audio (voice, SFX, music) nodes; List node batches variations; Kling video node can animate storyboard frames; autosave; templates. [T] https://hackceleration.com/labs/review/freepik-spaces
- Models: aggregates Veo 3.1, Kling, Sora, OmniHuman, LTX, Minimax, Wan, Seedance, PixVerse. [T] https://www.aiarty.com/knowledge-base/freepik-reviews.htm (via search summary)
- Collaboration: share with edit/view access, comments on canvas, guests need account; Business plan has admin permissions. [T] hackceleration. Krea frames Spaces as team-oriented. [C] https://www.krea.ai/blog/freepik-spaces-vs-krea-nodes
- Pricing: Premium $20/mo ($14.50 annual) 240k credits/yr; Premium+ $45 ($33.75) 600k; Pro Starter $110 ($82.50) 1.5M. Veo 3.1 4s 4K with audio = 2,080 credits; Kling 3.0 Motion Control Pro 3s = 450 credits. [T] hackceleration (other sources quote different tiers; plan lineup changed several times in 2026).
- API: generates images/video but cannot run a Space; no native Slack/Notion/Drive connectors. [T] hackceleration.
- Weaknesses: credits drain fast (reported 41,000 unexpected credits), dashboard vs Spaces balance mismatch, refund refusals, slow support, no loops/conditionals so an upstream error repeats across every List variation; stock-asset integration trades off direct model control. [T] hackceleration, krea blog [C].
- No product-specific consistency (character/brand lock) feature documented beyond per-model references [U].

## 5. Krea

- Krea Nodes: canvas chaining 50+ models (image, video, audio, 3D); shareable workflows and templates; individual-creator framing; included in Basic ($9/mo, $5 annual). [C] https://www.krea.ai/blog/freepik-spaces-vs-krea-nodes
- Video models listed (Veo 3.1, Kling 3.0, Hailuo 3, Wan 3.0, Seedance 2.5, Runway Gen-4, LTX-2); best video models gated to Pro ($35/mo, 20,000 units); Basic 5,000 units; free 100 units/day; Krea does not publish unit cost per video model. [T] https://www.freeaivideohub.com/krea-pricing and search summary
- Storyboard, team approval, brand lock: not found [U].

## 6. Cross-product failure modes (general, no tool-specific evidence)

- Text/logo rendering is the weakest point; letters distort between frames; generate clean visuals and add text in post. Product drift compounds across clips; supply multi-angle reference packs and avoid blind rerolls. [T, SEO-grade] https://diyai.io/ai-tools/video-generation/ai-product-video-generator/ , https://www.domoai.app/blog/ai-product-videos-without-warping-the-product , https://pctechmag.com/2026/07/from-face-drift-to-product-distortion-how-to-fix-ai-video-consistency/ . Statistics in some of these were not traceable [U]; no Reddit/user-forum evidence was retrieved for Flow, Runway or LTX specifically.

## 7. Takeaways for a shot-studio harness

1. Nobody offers a first-class approval gate with locked brand/product assets; closest are LTX planning stage (Elements + @tags) and Runway Workflows templates. Review/approval is a gap for all five [partly U].
2. Keyframe-preview-before-spend (Aleph) is a credit-waste mitigation worth copying; refunds only on technical failure everywhere seen.
3. Continuity is mostly last-frame or last-N-frames extension (Flow 24 frames, LTX extend with context frames, Runway extend) and is documented as breaking on audio/voice and background; plan for deterministic last-frame handoff plus external audio.
4. Model churn is fast (Veo 3.1 Fast/Quality retire 2026-12-05; Veo Extend retired 2026-11-05; Runway Inpainting retired July 2026): keep provider abstraction thin.
5. Text/logo overlays should be composited in post, not generated.
