# Configurable 2.5D renderer

Use `scripts/render_book.py` when independent transparent paper cutouts, an illustrated ground, page turns, and a smoothly tracking camera are an appropriate starting point. It projects flat cards into a book-like perspective, orders them by depth, animates an approximate fold on each spread, and flips a textured paper leaf between spreads. It does not perform genuine mesh-based folding, automatic character acting, text-to-image generation, or audio generation. Give it prepared art, a timed manifest, and optionally a premixed audio file. The built-in scene must be reviewed for narrative clarity and may need custom work.

## Dependencies and commands

Python 3, `numpy`, `opencv-python`, `Pillow`, and `imageio-ffmpeg`. `imageio-ffmpeg` supplies FFmpeg; its executable must have H.264/AAC encoders. Supply a Unicode font with the needed glyphs if the default platform font lacks them.

```bash
python /path/to/skill/scripts/render_book.py project/story.json --preview 1,7.4,8,15 --preview-dir project/previews
python /path/to/skill/scripts/render_book.py project/story.json --output project/final.mp4
```

Preview timestamps are seconds and JPEG previews show the 1600×900 internal render. The MP4 is encoded at `output_size`; the default is 1920×1080. **The renderer composes internally at 1600×900 and scales to the requested output**, so it is not native 1080p detail. It does not add audio if `audio` is absent. If a supplied audio file is shorter than the movie it pads silence and trims the output to the story duration. Mix music, dialogue and sound effects beforehand when the story requires them.

For a first-pass visual audit, run `python /path/to/skill/scripts/review_story.py project/story.json --output-dir project/review`. The tool checks keyframe and pose references and creates contact sheets showing scene quarters, caption beats and both sides of page turns. It does not understand whether an interaction is convincing or whether an image contains an unwanted painted character: inspect the sheets and original floor art visually, then view the actual movie.

For a dependency/animation smoke test only, use the deliberately simple vector-like placeholder demo. It is not an acceptable substitute for final generated story art:

```bash
python /path/to/skill/scripts/make_smoke_demo.py scratch/demo
python /path/to/skill/scripts/render_book.py scratch/demo/story.json --output scratch/demo/test.mp4
```

## Manifest

Images and audio are paths relative to `story.json`; an absolute path also works. Each `floor` is a flat top-down landscape image printed across the book. Each object's `image` and each `poses` image must be an individual transparent RGBA PNG. The renderer trims transparent margins; inspect objects for unwanted glows and use `alpha_cutoff` only when necessary. Changing `alpha_cutoff` can harm soft edges. `font` is an absolute path or a path relative to the manifest.

```json
{
  "fps": 24,
  "output_size": [1920, 1080],
  "font": "C:/Windows/Fonts/msyh.ttc",
  "audio": "sound/mix.wav",
  "follow": "hero",
  "wide_zoom": 1.14,
  "close_zoom": 1.53,
  "camera_smoothing": 1.0,
  "camera_transition": 1.65,
  "look_ahead": 100,
  "turn_seconds": 1.1,
  "scenes": [
    {
      "duration": 8,
      "floor": "art/forest_floor.png",
      "captions": [
        {"start": 0, "end": 3, "text": "小邮差收到一封信。"},
        {"start": 3, "end": 8, "text": "出发！"}
      ],
      "objects": [
        {"id": "tree", "image": "art/tree.png", "x": 2.6, "y": -1.2, "height": 3.0, "delay": 0.1},
        {
          "id": "hero", "image": "art/hero_stand.png", "x": -3.5, "y": 0.8, "height": 1.8,
          "poses": {"run": "art/hero_run.png", "jump": "art/hero_jump.png"},
          "pose_keys": [{"t": 1.0, "pose": "run"}, {"t": 4.5, "pose": "jump"}],
          "keyframes": [
            {"t": 0, "x": -3.5},
            {"t": 4.5, "x": 0.4, "jump": 0},
            {"t": 5.1, "x": 1.0, "jump": 0.6},
            {"t": 5.8, "x": 1.8, "jump": 0}
          ]
        }
      ]
    },
    {"duration": 7, "floor": "art/cloud_floor.png", "caption": "火车朝右驶去。", "objects": []}
  ]
}
```

Each scene's `duration` is in seconds; total duration is their sum. Object positions are in book coordinates: x roughly −6 to +6 from left to right; y roughly −2.5 (back) to +2.5 (front), used for depth sorting; `height` is a paper-card size in the same conceptual units. Keyframe `t` values are local to the spread. `x`, `y`, `height`, `angle` (degrees), and `jump` (height above page) interpolate with smoothstep; omitted values inherit the previous keyframe and default to the object's initial values. Before the first keyframe its values apply; after the last they hold. `pose_keys` switch immediately to one of the `poses` entries; include enough poses and timed switches to communicate specific actions. `delay` and `rise` control staggered folding; optional `shadow` and `tab` default to true and can be disabled for airborne sprites. Objects with larger y draw over objects with smaller y. The scene is redrawn from its own assets after a page turn; use coordinated paths and staging to suggest continuity.

`caption` remains a shorthand for one line across the entire scene. For storytelling, prefer `captions` with scene-local `start`, `end`, and `text`, timed to actions and reactions; cues must not overlap or extend past the scene. Gaps are allowed. When `captions` is present it takes precedence over `caption`. This prevents a punchline appearing before its action. Optional `review_times` is a list of scene-local seconds the contact-sheet tool should inspect in addition to its automatic samples.

Each scene must use unique object IDs; keyframe times must increase strictly within the scene, referenced poses must exist, heights must be positive, and camera timing and zoom values must be positive. Ground contact shadows use a soft falloff and adjust with jump height; inspect them at the actual output size.

`follow` names an object id present in each relevant scene. The position track is smoothed across page boundaries. The camera pulls out near page turns and pushes in during action; increase or decrease `close_zoom` deliberately after inspecting critical framing. `look_ahead` is an internal-pixel offset in the direction of motion; change its sign for a left-facing character. `camera_smoothing` and `camera_transition` are seconds; use positive values. Camera smoothing does not repair incorrect story timing or object interaction. The video is a single continuous raster shot with subtitles anchored to the screen, not a 3D camera in a modeled world.

### Optional directed shots and paper-puppet joints

For narrative shot planning, entry/interior continuity and asset preparation see [acting-and-shots.md](acting-and-shots.md). A scene may override the automatic camera using ordered scene-local `camera_keys`. Coordinates `cx` and `cy` are in the 1600×900 pre-camera image, and `zoom` is a positive scale. Missing fields inherit from the preceding key (or automatic camera at the current time for the first key). Values ease between keys. `"cut": true` on the destination key holds the previous framing until that key and then cuts; otherwise motion eases. Explicitly key a wide view around page turns. Example:

```json
"camera_keys": [
  {"t": 0, "zoom": 1.15, "cx": 800, "cy": 535},
  {"t": 2, "zoom": 2.1, "cx": 720, "cy": 500},
  {"t": 4, "zoom": 3.5, "cx": 900, "cy": 515, "cut": true},
  {"t": 7, "zoom": 1.15, "cx": 800, "cy": 535}
]
```

An object can additionally have `rig`, which replaces its full-image pose while active. `image` remains required as a fallback and for legacy tools. `parts` are drawn in listed order; each parent must appear before its child. Joint, anchor and size coordinates are fractions of the square rig canvas. The joint is the pivot position in the unrotated rig, while anchor is the pivot position within the trimmed part image; size is width and height relative to the rig canvas. Rotation angles are degrees, clockwise in image coordinates. Child transforms inherit their parent's rotation. Angle keys must have increasing scene-local times. Example:

```json
"rig": {"resolution": 512, "parts": [
  {"id":"body", "image":"art/body.png", "joint":[0.5,0.45], "anchor":[0.5,0.5], "size":[0.7,0.8]},
  {"id":"arm", "parent":"body", "image":"art/arm.png", "joint":[0.6,0.55], "anchor":[0.1,0.1], "size":[0.3,0.2],
   "keys":[{"t":0,"angle":-15},{"t":1,"angle":15},{"t":2,"angle":-15}]}
]}
```

This is a rigid paper-cut hierarchy, not mesh deformation, inverse kinematics or 3D. Parts need matching scale, overlapping joints and appropriate layer order; parent-first drawing restricts layering. The square canvas is projected as a single card and therefore requires adequate transparent padding. Use full-pose objects where expressions or complex motions are better represented by separate drawings. The renderer does not automatically switch between a rig and `pose_keys` within one object.

## Production and verification

- Before full rendering, check the scene composition and identity at several action moments, before and during each page turn, and at the ending. Check that a fish actually reaches the net, a letter reaches the recipient, and vehicles face their travel direction. Use image assets generated separately for objects that must move independently.
- Avoid an empty paper floor unless the scene calls for one. Use a coherent ground illustration and distinct foreground/background pieces; balance close-up storytelling with an occasional visible book edge.
- A single camera trajectory can overcrop important action; set the framing or extend the renderer when a close shot needs two subjects. Preview with actual assets, not only synthetic tests.
- Verify the finished file using a media probe and a full decode; confirm frame dimensions, fps, duration, expected audio and last frame. Inspect motion around boundaries and pose switches. Keep the manifest, scripts, generated assets and final MP4 in the user's requested workspace.
