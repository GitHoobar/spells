# Motion, cinematography and the build

## Choose a renderer by the hardest shot

| Dominant need | Good starting point | Test before committing |
|---|---|---|
| Actual interaction | Controlled capture of a fixture account, with a clean cursor pass | Can the viewer see the changed state and distinguish simulation from capture? |
| Type, editorial layouts, diagrams | SVG, Canvas, a deterministic browser timeline or a vector renderer | Fonts loaded before frame zero, legal line breaks, small-screen contrast |
| Stitches, tactile characters, dramatic lenses | Modeled geometry in Blender or a shader-based 3D renderer | Close-up contact, silhouette, light response and a short motion render |
| Existing great footage | A timecoded edit, selective compositing, restrained reframes | Drift, cut points, voice over music, crop limits |
| Hybrid | Render separate background, object, matte and sharp interface layers | Perspective, occlusion, shadow and color transfer match at contact |

Prefer what is available and appropriate. A simple scene with one good lighting setup is often the best test of a hard production idea. Separate platform-dependent work from portable exports.

## Stage a shot

- **Choose the first fixation.** Squint at the composition. The brightest edge, biggest contrast and fastest motion should generally point to the same subject. Move a label into the viewer's existing line of sight. Check the last useful frame of shot A against the first useful frame of shot B.
- **Give the camera a reason to move.** A tracking shot follows ownership. A slow push isolates the one decision. A pullback reveals scale. A static wide lets the audience compare simultaneous actions. An insert answers “how?” Keep reflections and background details quieter than the action. A zoom changes framing. A dolly changes perspective.
- **Maintain geography.** Block the path first. Preserve screen direction across a handoff. If an object exits right, let it enter the next space from the left. For a deliberate reversal, stage a neutral frontal view or show the turn. Parent the camera to a smoothed path, independent of impact vibration.
- **Cut where attention is already moving.** In a match cut, align position, silhouette and direction of travel. In a sound bridge, begin the next room's sound a few frames early. In a reveal, delay the wide until the audience understands the local rule. Resist decorating every cut.
- **Design holds.** A word's useful reading time begins once it is readable. Preview the smallest destination crop at normal speed. Check two-line wraps, high-contrast edges, platform controls, the CTA and caption interference. For vertical, reblock the actors and text. A center crop may remove the cause of an action.

## Make objects act

For a handoff, key gaze toward the incoming object before the torso follows. Load weight away from the target, commit, make contact, allow a small recoil, settle. Let the receiver predict, then react. Offset breathing, eye darts and blinks between characters. Include a still pose long enough to recognize the emotion. Use a silhouette pass with all labels hidden. If the characters seem interchangeable, change how one notices, decides or moves.

A practical starting point at 30 fps is a 3-frame eye lead, 5-frame anticipation, 7-frame reach, 2-frame impact, 8-frame settle and 12-frame look. Tune the rhythm to weight and personality. Avoid smoothing every key equally. Keep contact points pinned while the body moves. In a physical scene, feet, cables and shadows must share the same world.

For a knitted object, construct loops along the surface and alternate the crossing depth. Give the active strand a continuous path into the next loop. Reveal geometry by traveled arc length, then tighten, compress the row beneath it and relax. Check for slipping at the advancing edge and intersections on the far side. Layer plies, occasional stray fibers, directional sheen and soft contact shadows at close range. Reduce surface complexity at distance. A transparency wipe cannot demonstrate interlocking. Describe an approximation honestly if you did not simulate tension or collisions.

## One clock, several scales

Compute shot boundaries from absolute times. Use half-open intervals. At a fractional rate, use a rational timebase such as 30000/1001. Derive audio offsets independently from the same seconds at the audio sample rate. Rounding the length of every shot and summing the results accumulates error.

```python
from fractions import Fraction

fps = Fraction(30000, 1001)
boundaries = [round(Fraction(t) * fps) for t in ("0", "1.4", "4.12", "10")]
for first, after in zip(boundaries, boundaries[1:]):
    for frame in range(first, after):
        t = frame / fps
        sample = round(t * 48000)
        # Evaluate camera, objects and overlays at this same absolute t.
```

Seed randomness. Make any frame independently reproducible or cache the simulation. Inspect cuts at frames −3, −1, 0, +1 and +3. Motion blur must sample within the current shot. Render temporal samples for fast silhouettes and spokes. Composite sharp type after the blur. Check antialiasing, tiny fibers, gradients and blacks in the compressed export.

## Production order

1. Render style frames at delivery aspect, then an inexpensive full-duration animatic with voice and sound cues.
2. Pick a hero shot, a product proof shot and the transition most likely to fail. Check them at final size before an expensive render. Preserve intermediates so a new voice or caption does not force a 3D rebuild.
3. Export with explicit frame rate, pixel format, color handling and sample rate. For common SDR delivery use a correctly converted Rec.709 picture, H.264 4:2:0 and AAC stereo at 48 kHz when appropriate. Metadata alone does not convert color spaces. Preserve a high-quality intermediate for further edits.
4. Check playback after upload only if distribution was authorized. Otherwise hand over the local master, cover frame where useful, subtitle file and build instructions.
