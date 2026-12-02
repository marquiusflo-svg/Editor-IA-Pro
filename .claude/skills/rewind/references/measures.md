# What Rewind measures, and where it can be wrong

Analysis runs at 480x270 (270x480 for vertical), so pixel numbers are at that size: multiply by 4
for 1080p.

## Rhythm

| Measure | How | Trust it when | Watch out |
|---|---|---|---|
| Tempo (kicks) | Autocorrelation of low-band onsets, 60-200 BPM | The track has a clear kick | Half or double time; trap often reads at half |
| Tempo (all onsets) | revideo's autocorrelation of spectral flux | Busy, even rhythm | Can lock onto hi-hats or triplets |
| Beat grid | revideo's phase fit on the onset curve | The tempo is right | Drifts if the tempo is off by a little; a drop can sit off the intro's grid |
| Kicks, hits | Top 2% of low-band and broadband onset flux | Percussive music | Misses soft sounds; a rap vocal can be the real sync point |
| Drops | Loudness jumps of 8 dB or more (0.25 s steps) | Clear build-and-drop | Starts and fades in count too: read them |

## Cuts and transitions

- **Cut:** frame difference above 18 (of 255), more than 3.2x the local level, and a histogram
  change above 0.18. Misses dissolves and some whips; can split one flash transition into two.
- **Transition anchor:** sync is measured from the moment that should ride the music: a flash frame,
  the darkest frame of a dip, or the blurriest frame of a blur (all within 4 frames before the cut).
- **Blind spot:** a hard cut hidden inside heavy blur on both sides (a whip) can be missed as a cut;
  it may still show up in "what the frames do". Read the strips.
- **Flash frame:** brightness 35+ above the recent level, back within 4 frames.
- **Soft brightness pulse:** 6%+ lift, back within 0.8 s (velocity-style flash).

- **What the frames do at a transition** (topic 4): *glow* (white share jumps 25+ points), *directional
  blur* (x/y gradient ratio shifts: a horizontal or vertical whip), *radial zoom blur* (tangential
  gradients beat radial ones: a punch through the centre), *blur*, or *sharp* (a hard cut).
- **Dissolve:** a big change over 8-24 frames with no hard cut, every frame in between a straight mix
  of the two ends and the mix rising steadily. Tested on a known 0.6 s cross-fade (found) and an
  animated pattern (no false hits).
- **Restraint:** effects a minute (flashes, brightness pulses, zoom pulses, colour split) and the share
  of time in shots of 4+ beats.

## Sync (always read against chance)

- **Cuts vs hits / vs beat grid:** share of cut starts within 50 ms, and the share random times
  would get. Within 50 ms well above chance = the editor cuts to that. Near chance = not that.
- **Velocity:** motion peaks within 80 ms of a hit, against chance. Dense music raises chance
  (4 hits a second gives about 45%).

## Camera

- **Pan:** whole-frame phase correlation, + = content moving right / down, px per second.
  Unreliable in heavy blur (it locks onto smears): read the strips.
- **Zoom:** least-squares fit of 12 block shifts; + = pushing in. Zoom pulses are bursts above
  0.35 per second; they include zooms inside the footage itself, and miss gentle 2% pulses.
- **Shake:** jitter left after smoothing the pan over 0.25 s. Large in anime and handheld anyway:
  animation drawn on 2s/3s moves in steps, which reads as jitter even with no shake added, while a
  smooth added drift barely registers. Compare shake only between edits of similar footage.
- **Repeated frames:** frames that barely change (anime drawn on 2s/3s, low frame rates).

## Effects and look

- **Colour split:** horizontal shift between red and blue channels of 3 px or more.
- **Sharpness at cuts:** Laplacian variance relative to the median (1.0 = normal); a dip = blur on
  the transition.
- **Look per shot:** contrast (luma spread), saturation, warmth (red minus blue), 2nd and 98th
  percentile levels, vignette (centre minus corners), letterbox (bars present in all samples).

## Text (topic 5)

- **Text cells:** the frame is split into a grid (1/20 of the width) and searched at three scales
  for patches that look like lettering: strong contrast, a light/dark split of 12-60%, and many
  light/dark switches along rows and columns. No OCR: it finds where type is, not what it says.
- **Text changes:** new lettering that is still there 3 frames later, ignoring the frames around a
  cut, with changes within 0.2 s counted as one (the letters of one word). In word-by-word
  typography edits this lands near one change per sung word.
- **Text vs onsets:** text changes within 80 ms of a music onset or hit, against chance. Dense
  music puts chance near 50%, and Rewind cannot separate the vocal, so a near-chance number here
  does not mean the words are off the lyrics: check by ear.
- **Blind spots:** busy textures (film strips, shards, foliage) read as text; heavily blurred,
  very thin or dim type is missed; a word added to a block already on screen can be missed.
  Checked with an overlay on real frames: clean bold type found, motion-blurred type missed.
- Validated on our JFK kinetic-type piece: 7 of 9 stressed words found within 120 ms; text on
  screen 91%.

## Validated on

- Our 60 fps velocity edit (topic 1): 3 shots, both cuts on hits, all 8 zoom pulses within 30 ms
  of the hits, velocity 78% vs 34% chance, tempo 93 BPM (true 94).
- Iruzen, "FUK SUMN" flow edit (YouTube `wdAVB-Ia_J0`): cuts follow the 142 BPM beat grid (55% within
  50 ms vs 26% chance) and not the hits (30% vs 31%); 10 of 20 transitions are flashes; letterboxed.
