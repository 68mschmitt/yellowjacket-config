# Cat layer animation study

Open `index.html` in a desktop browser. No build, server, or dependencies needed.

The preview tours all eleven layers, spending 18 seconds on each: 6 seconds idle,
6 seconds active, 6 seconds sleeping. The layer picker isolates any animation.
Both views render the same 240×240 canvas at 10 fps.
Status values are illustrative; browser fonts approximate the display layout.

Select a scene to inspect it, change speed, or pause. In Interactive mode, A/L
or the paw buttons trigger left/right swats. After 15 seconds without input,
the cat sleeps with its layer props. Input wakes it again. Paw input during the
tour locks onto the currently visible layer. The recording checkbox previews a
recording overlay on any layer.

Press **S** to toggle Serious Mode. The keyboard shortcut on the round receiver
is **hold X, tap S**. Try these in Interactive:

- **Mouse:** press **A** under the left paw or **L** under the right paw
  when the mouse reaches it. Watch for the bounce and stars, or a very
  official verdict.
- **Base:** alternate **A** and **L** six times. **Number** and **Arrows**
  take three taps on either side.
- **Brackets:** type `()`, `[]` or `{}`. The left and right paw buttons
  also stand in for opening and closing braces.

Keep taps less than 900 ms apart. See [all triggers](../../docs/development/display.md).

Scenes: bongo cat / hyperspace, calculator and glasses, pilot and flight stick,
mouse hunt, wizard and wand, headset and console, bracket box, typewriter,
record-selection clapperboard, playback-selection cassette, and recording reels.

The cat uses the original body and four up/down paw PNGs directly from
`src/display/assets/bongo_cat/`, at the firmware's 192×96 size. Keep the preview
inside the repository so these relative paths resolve. Attribution and license
are in that asset directory. Props and accessories are Canvas overlays; moving
paws render above them. Catnaps use lowered paws, gentle breathing, and floating
Zs. In Serious Mode the cat takes a billable nap.

`scripts/convert-cat-overlays.py` uses the preview's `?export` mode to
regenerate the firmware tiles, reaction goals and captions. The browser
animates the drawings continuously; the receiver uses compact poses and
moving tiles.
