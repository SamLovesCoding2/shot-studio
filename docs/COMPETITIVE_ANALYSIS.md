# Where shot-studio stands out

Built from `docs/research/` (Higgsfield, LTX Studio, Google Flow, Runway, Freepik, Krea, and creator pain points). Most competitor evidence is vendor or third-party blogs; claims are tagged there. "Have" means it works in the code today. "Build next" means the research shows open ground but we have not built it.

Across every competitor read, none showed a first-class approval gate, locked brand or product assets, or a way to prove a fix worked. Continuity everywhere is last-frame or last-N-frame extension, and it breaks on voice, audio and background.

| Problem creators hit | What competitors do | Our position |
|---|---|---|
| Brand name / logo blur | Higgsfield claims labels hold but publishes no accuracy numbers; reviewers say text warps and recommend compositing in an editor. No one acknowledges it. | Build next: generate with no legible text, then overlay the real logo asset in the cut (the known fix). Have: references carry roles and file hashes, so the exact logo file is on record. |
| Object shape shift | Reference limits (Flow 3, Runway 3, Higgsfield up to 50) but no check that the object stayed the same. | Have: matched-pair studies comparing with and without a reference under identical settings. Build next: per-shot frame check against the approved still. |
| Unreliable references | Elements bleed between references (Flow); missed @tags cause drift (LTX). | Have: roles per reference and a count check. Build next: per-model rules (Seedance works best with 4-5 assets, a headshot plus full body, no multi-view sheets, captions stripped). |
| Character drift across shots | Higgsfield itself advises chaining only 2-3 clips, then restarting from a fresh portrait. | Have: every shot starts from an approved still, so drift cannot accumulate. Build next: last-frame chaining with the approved still as fallback. |
| State resets (bitten burger) | No product addresses it. | Have: start state and end state per shot, written into the prompt. Build next: one state-specific anchor still per shot. |
| Negation ignored | Not handled; users find out by failing. | Have: negatives are folded into the text with a warning. Build next: rewrite "no X" into positive phrasing (Google's guidance). |
| Counting errors | Not handled. | Review catches it; Studies can prove a fix. No automated check yet. |
| Stitching seams / clip limits | Extension from the last frames; voice and soundtrack change between chained clips (Flow review). | Have: split long shots into allowed clip lengths. Build next: generate extra tail, trim dead frames, join from a frame before the slowdown. |
| Color / lighting mismatch between shots | Left to external tools. | Build next: one shared palette line in every prompt with numeric color temperature, plus a color-match step in the cut. |
| Wasted credits | Failed runs refunded by some, defective successes never; 3-5 attempts per keeper reported; Runway does not refund moderation failures. | Have: nothing spends until you press Submit, drafts first, preflight check before paying, never auto-retry a submit. Build next: cost estimate before Submit and a stop on repeated safety rejections. |
| Which model for which shot | Aggregators put many models in one app but treat them the same. | Have: one shot description, per-model limits checked before paying, switch with `STUDIO_MODEL`. |
| Approval and traceability | None found with a real gate. Flow and Freepik offer sharing or comments. | Have: still-frame approval, take approval, exact prompt and reference hashes stored for every request. |
| Team features, timeline editor, polish | Competitors are ahead (seats, SSO, timelines, plugins). | Gap: single user, local, no timeline. |

## Evidence grades
Rows marked "Have" are tested in code unless the evidence is only a competitor blog read. Competitor absence claims ("none showed an approval gate") come from the pages we could read and are not proof of absence. Several "Build next" rows below are now built: logo overlay in the cut, last-frame chaining (tested against a stand-in, never a live model), negation rewriting, shared palette line, cost estimate and active model in the page. Not built: automatic seam trimming, per-take similarity or logo-legibility checks, audio mixing, an editor timeline.

## Honest limits
- Only Seedance has been run for real. Every other adapter is from public docs and is tested against a local stand-in server, which proves our side of the conversation, not the vendor's.
- No cross-model benchmark of logo or text fidelity exists, so none of this is measured. The studies feature is how we would measure it.
- Reddit and X evidence was unreachable; community evidence is forum and blog based.

## Suggested build order
1. Logo and text overlay in the cut.
2. Last-frame chaining with the approved still as fallback.
3. Prompt rewrite (negation to positive) and per-model reference rules.
4. Seam trimming and a shared-palette line.
5. Cost estimate before Submit, and the active model shown in the page.
