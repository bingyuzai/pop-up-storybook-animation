---
name: pop-up-storybook-animation
description: Create a story-driven animated pop-up picture book video with generated layered paper artwork, consistent characters, page turns, and code-controlled camera movement. Use for paper-cut or pop-up book animations that reveal successive scenes, not ordinary static illustrated books or a simple page-flip reader.
---

# Pop-up storybook animation

Create a coherent animated story in which an open book, its illustrated page surfaces, and independently moving paper scenery form successive scenes. Match the user's target length and delivery format. Unless they specify otherwise, a practical starting point is 60 seconds, 1920×1080 MP4, and 24 fps.

## Workflow

1. **Direct the story.** Outline a beginning, pursuit/problem, visual surprise, and resolution. Assign each spread a clear action and cause for the next turn. Design readable interactions first; captions support the action rather than replacing it. Set realistic timing for setup, movement, reaction, and transition. Use as many spreads as the narrative needs.
2. **Lock character identity.** Generate a canonical full-body reference, then generate separate transparent full-body poses from that reference (for example surprise, running, jumping, using a prop, offering, and celebration). Preserve distinctive face, clothing, colors, proportions, and paper texture. Inspect each pose for consistency and complete limbs. Use motion paths and pose changes together; do not represent all acting by sliding one still image.
3. **Prepare independent artwork.** Generate a flat, top-down illustrated ground for each spread plus separately generated transparent PNGs for each independently animated tree, structure, vehicle, character, or prop. Leave generous transparent margins; check alpha edges and avoid combining unrelated assets in an unseparated sprite sheet. Keep art direction consistent, and verify directional assets such as right-facing trains actually match their travel direction. Reuse elements when appropriate. Use the available image-generation workflow for story art; do not replace it with code-drawn placeholders in the final unless the user requests that style.
4. **Stage and animate.** Place individual paper cutouts at different depths over each illustrated page. Anchor each to the page, render ordered occlusion, shadows and optional folded tabs, and animate staggered folding, settling and story-specific movement. Make the turning page carry its illustration; recede to a wider book view for page turns and push in for action. Track the protagonist smoothly with a visible push-in (about 1.4–1.6× can be a useful starting point), leaving room in the direction of movement. Check framing of other story-critical objects and allow deliberate cropping of the book during close shots.
5. **Render and review.** Iterate first with low-resolution previews and selected frames around each action and page turn. Inspect the actual video for continuity, character consistency, interaction alignment, page transitions, legibility, camera drift, direction and timing. Render the full deliverable with appropriate music/effects if requested or suitable, then verify duration, dimensions, frame rate, audio and full decoding. Clearly describe 2.5D compositing versus real 3D and disclose any intermediate upscaling.

The included renderer is a configurable 2.5D starting point; read [references/renderer.md](references/renderer.md) for its manifest, timing, camera model, commands and limitations. It is not a physically simulated book or an automatic script-to-film system. Adapt or replace it when the requested look requires real 3D, articulated animation, or a more elaborate page mechanism. Use separate tools for generating appropriate art and sound; do not imply that the renderer generates those assets.

For an example of adapting the generic workflow to a specific narrative, read [references/case-study.md](references/case-study.md). The original case code is included as reference, not as a required runtime dependency.

Preserve source artwork and provide an editable project or script when useful. Do not claim the reference story, visual quality, or animation meets a new request without reviewing that request's own rendered result.
