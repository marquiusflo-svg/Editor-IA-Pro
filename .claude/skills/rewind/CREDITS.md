# Credits

## revideo (MIT)

`scripts/vendor/revideo_audio.py` is `src/revideo/audio.py` from
[revideo / Reverse Engineering Video — Content](https://github.com/TimothyArcher90/reverse-engineering-video-content),
changed only to find ffmpeg with `shutil` instead of revideo's OpenCV-based video module.

```
MIT License

Copyright (c) 2026 TimothyArcher90

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Ideas from

- HyperFrames' `reverse-any-video` skill ([heygen-com/hyperframes](https://github.com/heygen-com/hyperframes),
  Apache-2.0): reading consecutive frames at every cut, timing cuts to the frame, checking the rebuild
  against the original at the end. No code is copied from it; Rewind measures a style rather than
  rebuilding one video pixel for pixel.
- REV, [Reverse Engineer Video](https://github.com/Bajanpunkw/reverse-engineer-video) (MIT): writing a
  style spec from the original before building.

## Rewind itself

The analyser and the tools (`velocity.py`, `flow_retime.py`, `flow_links.py`, `track_patch.py`) were
written for Pivyt's premium-editing training, 2026-11-25.
