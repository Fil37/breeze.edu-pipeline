# Third-party notices

breeze's own code (everything outside `app/assets/katex/`, `app/assets/fonts/` and the Lucide icons of
`app/assets/icons/`) belongs to its author. The components below are copied into this repository (or
downloaded into it on first use: `app/render/fonts.py`, `app/agent/agent010_html_renderer.py`,
`app/render/asset_resolver.py`, each pinned and checked) and keep their own licenses, reproduced here
as their packages ship them.

| Component | Version | Where | License |
|---|---|---|---|
| [KaTeX](https://katex.org) (JS, CSS and its fonts) | 0.16.11 (npm `katex`) | `app/assets/katex/` | MIT |
| [Lucide](https://lucide.dev) icons | 0.460.0 (npm `lucide-static`) | `app/assets/icons/*.svg`, but `cannon.svg`, `elevator.svg` and `spring.svg` (breeze's own drawings); the whole set with its `tags.json` in `app/assets/icons/lucide/` (CARD_SCENE) | ISC |
| [Inter](https://github.com/rsms/inter) | 5.3.0 (npm `@fontsource/inter`) | `app/assets/fonts/inter-*.woff2` | SIL OFL 1.1 |
| [Fira Code](https://github.com/tonsky/FiraCode) | 5.3.0 (npm `@fontsource/fira-code`) | `app/assets/fonts/fira-code-*.woff2` | SIL OFL 1.1 |
| [Space Grotesk](https://github.com/floriankarsten/space-grotesk) | 5.3.0 (npm `@fontsource/space-grotesk`) | `app/assets/fonts/space-grotesk-*.woff2` | SIL OFL 1.1 |

The fonts are used unmodified (latin subsets as published by Fontsource), embedded in the rendered
videos' pages and served by the web interface; they are not sold on their own.

The Python packages of `requirements.txt`, Chromium (Playwright) and ffmpeg are installed separately
and are not part of this repository. Voices (ElevenLabs, edge-tts) and LLM answers are produced at run
time under the terms of those services and are not stored in the repository (`app/instance/` and `app/media/`
are git-ignored).

Film clips behind a video's hook come from [Pixabay](https://pixabay.com) under the Pixabay Content
License (or are put in `app/assets/footage/local/` by hand, under their own terms). They are downloaded
into `app/assets/footage/` (git-ignored) and only ever shown reworked: darkened behind a scene, under its
titles, voice and subtitles, never on their own. `app/render/footage.py` takes no clip whose tags name
a face in the foreground (portrait, close-up, selfie) or a brand, and no AI-generated one. `app/assets/footage/index.json` keeps each clip's Pixabay id, page, author, the query
and the day it was fetched; the YouTube description credits the author and the page.

## KaTeX — MIT License

```text
The MIT License (MIT)

Copyright (c) 2013-2020 Khan Academy and other contributors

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

## Lucide — ISC License

```text
ISC License

Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 as part of Feather (MIT). All other copyright (c) for Lucide are held by Lucide Contributors 2022.

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
```

## Inter, Fira Code, Space Grotesk — SIL Open Font License 1.1

```text
Copyright 2016 The Inter Project Authors (https://github.com/rsms/inter) Inter-Italic[opsz,wght].ttf: Copyright 2016 The Inter Project Authors (https://github.com/rsms/inter)

This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is copied below, and is also available with a FAQ at:
http://scripts.sil.org/OFL
```

```text
Copyright 2014-2020 The Fira Code Project Authors (https://github.com/tonsky/FiraCode)

This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is copied below, and is also available with a FAQ at:
http://scripts.sil.org/OFL
```

```text
Copyright 2020 The Space Grotesk Project Authors (https://github.com/floriankarsten/space-grotesk)

This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is copied below, and is also available with a FAQ at:
http://scripts.sil.org/OFL
```

The license, identical for the three fonts:

```text
-----------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
-----------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded,
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, programmer, technical
writer or other person who contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the corresponding
Copyright Holder. This restriction only applies to the primary font name as
presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to promote, endorse or advertise any
Modified Version, except to acknowledge the contribution(s) of the
Copyright Holder(s) and the Author(s) or with their explicit written
permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed entirely under this license, and must not be
distributed under any other license. The requirement for fonts to
remain under this license does not apply to any document created
using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL
DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM
OTHER DEALINGS IN THE FONT SOFTWARE.
```

## Fluent Emoji 3D images

- Source: https://github.com/microsoft/fluentui-emoji (the `3D/*.png` images only, a selection)
- Where: `app/assets/fluent_3d/`, about 500 images (the list in `app/render/fluent3d.py`)
- License: MIT, Copyright (c) Microsoft Corporation, full text in `app/assets/fluent_3d/LICENSE`

## Fritzing parts (breadboard drawings)

- Source: https://github.com/fritzing/fritzing-parts (`svg/core/breadboard`, 15 parts, renamed by part)
- Where: `app/assets/fritzing/` (the list in `app/render/fritzing.py`); a resistor's band colours are changed by the program
- License: Creative Commons Attribution-ShareAlike 3.0 Unported, text in `app/assets/fritzing/LICENSE.txt`.
  A video that shows one credits Fritzing and is offered under CC BY-SA 3.0 in its description (agent007).

## Seeed Studio Fritzing parts (boards and Grove modules)

- Source: https://github.com/Seeed-Studio/fritzing_parts (breadboard views of 10 parts: XIAO ESP32, Seeeduino, Grove
  button, buzzer, light sensor, temperature sensor, potentiometer, 4-digit display, OLED, infrared emitter), copied 2026-12-05
- Where: `app/assets/seeed/` (the list in `app/render/fritzing.py`, `SEEED_PARTS`); a viewBox added from width/height
- License: Creative Commons Attribution-ShareAlike 4.0 International, text in `app/assets/seeed/LICENSE.txt`.
  A video that shows one credits Seeed Studio and is offered under CC BY-SA 4.0 (agent007, `fritzing.credits_for`).

## schemdraw (schematic symbols)

- Source: https://github.com/cdelker/schemdraw (MIT, Copyright (c) Collin J. Delker)
- Used once, by `app/render/schematic_symbols.py`, to draw the capacitor, inductor, Zener diode, photodiode,
  photoresistor, fuse, quartz crystal and motor symbols into `app/assets/schematic/symbols.json`; not needed to render.
- License: MIT (see `app/assets/schematic/LICENSE.txt`).

## Electrical Symbol Library (IEC symbols)

- Source: https://github.com/basverdoes/ElectricalSymbolLibrary (`src/symbols/analog-iec/transducers`: piezo, loudspeaker)
- Where: `app/assets/schematic/esl/` (as they are), turned and recoloured in `symbols.json`
- License: CC0 1.0 Universal (public domain) for the symbols.

## KiCad 3D models (pre-rendered parts)

- Source: https://github.com/KiCad/kicad-packages3D (15 VRML models, the list in `app/render/kicad3d.py`, `PARTS`),
  copied 2026-12-05 into `app/assets/kicad3d/models/` (renamed by part)
- Rendered by `app/render/kicad3d.py` into `app/assets/kicad3d/<part>.png` (12 views around each part)
- License: Creative Commons Attribution-ShareAlike 4.0 International with KiCad's design exception, text in
  `app/assets/kicad3d/LICENSE.md`. A video that shows one (PART_3D) credits KiCad and is offered under CC BY-SA 4.0 (agent007).

## Pocket TTS (the German channel's voice)

- Code: https://github.com/kyutai-labs/pocket-tts (MIT), installed by pip in its own environment, not copied here
- Model: https://huggingface.co/kyutai/pocket-tts, Kyutai, CC BY 4.0: named in the video's description (agent007)
- Voices: "estelle" and "juergen", from Pocket's own catalogue. Kyutai's page of voice licences says nothing about
  the licence of these two recordings (read on 2026-12-16).

## Pronunciation check (model and reference sounds)

- wav2vec2-xlsr-53-espeak-cv-ft, https://huggingface.co/facebook/wav2vec2-xlsr-53-espeak-cv-ft (Apache-2.0), converted to
  ONNX in 8 bits; `app/assets/pronunciation/vocab.json` is its sound list, the model itself is not committed.
- espeak-ng, https://github.com/espeak-ng/espeak-ng (GPL-3.0-or-later), through the `espeakng-loader` package: installed
  by pip, not copied here. Used to check the voice; nothing of either goes into the videos.
