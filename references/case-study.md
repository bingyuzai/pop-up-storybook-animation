# Case study: a hedgehog postman chases the moon

This is a concrete design example, not a required story or fixed style for future work. A 60-second, eight-spread sequence used a single hedgehog identity, an envelope and a moon as visual threads. It staged receiving the letter, chasing the moon, jumping toward a cloud train, a moon falling into the sea, mistaking a round fish for the moon, chasing it onto a Ferris wheel, catching up, and delivering an invitation. A supporting caption accompanied each beat, but the net, fish, train, moon, envelope and character were positioned to express the event in the picture.

The iteration exposed useful production checks:

- A blank floor makes a pop-up scene feel unfinished; supply a distinct illustrated ground for each world. An illustration of a complete scene used as a single background does not create independently moving paper scenery.
- Generate individual transparent objects and poses from a locked reference. A single image containing many unrelated objects may be hard to separate cleanly. The same character in surprise, running, jumping, net-holding, offering and waving poses makes action legible, while position and timing join the poses into movement.
- A locomotive drawn head-on did not read as moving right. Replace it with a right-facing side-profile asset and move it in the same direction; check its scale relative to the hero.
- The first follow camera changed scale by only about 1–3%, which was nearly imperceptible. A later version smoothly pushed to about 1.53× within a spread, followed the hero, and pulled back to about 1.14× around page turns. Camera movement must be visible and comfortable; preview the actual result and adapt amounts to each scene.
- Keep subject interactions spatially aligned: the fish moves into the net, and the letter moves between the characters. A caption alone does not make an action visible.

The exact scripts from the original case are retained under [case-code/](case-code/) for study: `director_cut_close_follow.py` contains the story, object paths, poses and smooth camera; `popup_render_v2.py` implements scene layers, page textures and projection; `render.py` includes earlier production utilities. These are **historical, case-specific reference code**, not the generic skill runtime. They assume the original case's external image files and fonts and therefore cannot be run standalone from this skill. The configurable and independently tested runtime is `scripts/render_book.py`, described in [renderer.md](renderer.md).
