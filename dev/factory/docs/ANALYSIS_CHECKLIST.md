# Analysis checklist: product page -> spec.json

Follow it top to bottom for every product. Write each answer straight into `spec.json`
(schema: `schema/spec.schema.json`, worked examples: `examples/*.spec.json`).
Every number that is not a template default is written as `{"v": ..., "from": ..., "note": ...}`.
`from` is one of `page_text`, `spec_drawing`, `measured_photo`, `assumed`, `owner`.

## 0. Intake
1. `python fetch_page.py <url> --jobs jobs/` (job folder = `jobs/<site>_<product no>`, the one naming rule), or for
   images the owner sent without a URL: `python fetch_page.py --local <folder> jobs/<name>`.
2. Read `INTAKE.md` (options and text lines with sizes), then open `page/sheets/sheet_*.jpg` (thumbnails of everything).
3. From the sheets pick and open at full size only: the spec drawing tile, the colour/material tile, one straight front
   photo, one side or 3/4 photo, the close-ups, and the gif frames of anything that moves.

## 1. Route (decide before measuring)
| What you see | Route | Template |
|---|---|---|
| Table on 4 legs (rect / rounded top), with or without an extension leaf | A rebuild | `table_4leg` |
| Table on one central cone / column / base (round, oval, rounded top) | A rebuild | `table_pedestal` |
| Chair with a frame, upholstered seat and back pad (straight or wrapped) | A rebuild | `chair_frame` |
| Bench or stool: a pad or board seat on 3-4 legs, NO back | A rebuild | `bench_stool` |
| Bed frame, headboard flat / panelled / channel-tufted | A rebuild | `bed_frame` |
| Sideboard, TV unit, chest, shelf, nightstand (boxes with doors / drawers / open niches, also stacked in one bay) | A rebuild | `cabinet` |
| Flat rug (rectangle, rounded, round), plain or with a top-view photo of its pattern | A rebuild (smoke-tested only: say so) | `rug` |
| Sofa, armchair, deeply upholstered bed, anything whose look is soft folds | B hybrid (needs the owner's AI GLB) | `hybrid_soft` |
| Lighting, curtains, sculptural / organic one-offs, glass art | C not possible yet: say so | - |

A product that almost fits a template but has one feature the template lacks (arms on a chair, a curved wooden back
band, sled table base, sliding doors): build it without the feature only if the owner agrees; otherwise report C for
that product. Never fake a feature. Each template's docstring ends with its NOT YET list.
Route B needs one studio-processed AI model PER SIZE and cannot change cushion colour or shape: say that before starting.

## 2. Sizes (must equal the page EXACTLY)
- Read every size option: page text first, then the spec drawing. One `sizes[]` entry per option, `from` = where it was read.
- If text and drawing disagree, use the drawing, record the conflict in `assumptions`, tell the owner.
- Check what the page's W/D/H actually measure. If a drawn part is wider than "W" (chair: W = leg footprint; bed:
  "frame size" = mattress size), set `sizes[].basis` to the measure the template reports and say so in `assumptions`.
- Whenever `basis` is used, also measure the OUTER size on a photo and write it as `sizes[].bbox_max` with its
  source, e.g. `"bbox_max": {"W": {"v": 510, "from": "measured_photo", "note": "back pad 270 px vs seat 250 px = 450 mm"}}`.
  QC fails a file whose outer box is bigger. Without `bbox_max` nothing may stick out past the page number (so a
  chair with W 400 can never silently come out 600 wide). Sanity: dining chairs are about 0.45-0.55 m wide.
- Per-size consequences: write what changes besides the outline into `sizes[].overrides`
  (extension opened width, number of cabinet bays, a different base). Everything else follows the template's
  per-size rule (see each template's docstring). Never plan to stretch a whole model.

## 3. Proportions from photos
Use a straight front photo and a side photo. Scale = known dimension / its pixel length **at the same depth**
(the near edge of a top is closer to the camera than the legs: measure legs against H, not against W).
Measure and record with `from: measured_photo` and the mm/px you used:
- top: thickness, visible layers, edge shape, corner radius, overhang beyond the frame
- legs / column: section shape, size at top and at the floor, where the leg meets the top (inset), splay front and side
- apron / rails: height, set-back, shadow gap under the top; stretchers
- chairs: seat width / depth / thickness, seat height, back width / height / thickness / wrap / tilt, where the rear legs go
- benches / stools: pad thickness and corner radius, how far the legs sit in from the pad end, splay front and side,
  rail height. Photos rarely say which size they show: work it out from length / height and write it in `assumptions`
- beds: rail height and height above the floor, leg size, whether the foot-end legs are corner posts as high as the
  rails, headboard thickness, panel division, cap rail, cushion count and size (page text per size!)
- cabinets: bay division per size and what is stacked in each bay (drawer over niche ...), how the carcass corners meet
  (45 degree mitre lines or butt joints), front chamfer, front style (overlay / inset) and how far it sits back, gaps,
  handle type and position, base type and height, drawer inner size if the page gives it

If two photos disagree (it happens: product renders are not always consistent), record all values in the note,
use the middle or the drawing, and list it under remaining differences.

## 4. Materials and colours (per part, per option)
- One `options[]` entry per colour option on the page. Shared parts go in top-level `materials`.
- Pick the material id from `docs/MATERIALS.md` by what the page text says (세라믹 -> stone-ceramic,
  철제 + 분체 -> paint-powder / paint-satin, 실리콘 PU -> leather-pu, 부클레 -> fabric-boucle ...).
- **Stained wood rule**: the page names the timber AND a colour ("고무나무 원목 / 색상: 월넛"). The model must look like
  the colour, the note must say what the page says. So: texture of the look (`wood-walnut` for dark brown stains,
  `wood-oak` for natural light woods), `contrast` about 0.5 (a stain hides most of the figure), `hex` from the chip or
  photo, and `"label": "고무나무 원목 · 월넛 색"`. The delivery note prints the label ("무늬 표현: 월넛" follows in
  brackets). Never write "월넛" as the material when the page says rubberwood, and never use a pale texture under a dark hex.
- Hex: sample the page's own colour chip (`python -m flib.swatch hex <tile> x0,y0,x1,y1`). ONLY if the page has no chip
  sample a lit, unshadowed area of a photo. Always fill `hex_from` in plain Korean (it is printed in the owner's 납품메모).
  Photos under warm light read darker and yellower than chips: when chip and photo differ, deliver the chip and list
  the difference under `review.remaining`.
- A brand's own wood figure, marble or fabric that the library does not have: crop it from a close-up and run
  `python -m flib.swatch <image> x0,y0,x1,y1 <real width cm> <job_dir> <id> [photo|neutral] [--grain-vertical]`, then use
  `swatch:<id>`. The tool refuses crops under 512 px or under 30 cm real width (they tile into blurry stripes) and prints
  the crop's mean colour instead: use that hex on a library texture.
- Grain direction is set per part by the template (tops along the length, legs along the leg, rails along the rail,
  cabinet sides vertical, cabinet top / bottom along the width); override with `"grain"` only when a photo shows otherwise.

## 5. Details (switch on only what a photo shows)
Go through `docs/DETAILS.md` (generated from `flib/parts.py: DETAILS`). For each close-up: edge profile, layer build-up,
leg shape, shadow gaps, glides, hardware, handles, cushion crown / piping / seams, tufting. Note the image that proves it.
Details the catalogue marks NOT YET go to `review.remaining`.

## 6. Moving parts
Look at the gifs. Describe the real sequence in `motions[].evidence`. Supported: `extension_leaf` (table_4leg),
`doors_open`, `drawers_open` (cabinet), or explicit slide / rotate tracks on named parts. Anything else (recliners,
swivel, folding) is NOT YET: build the static closed state and say so.

## 7. References for the self-review
Add 2-4 `references[]`: a front view, a 3/4 or side view, one close-up, and one per extra colour option. Estimate
`yaw` (0 = straight front; positive = the camera moves to the viewer's right, showing the side that is on the right in
a front photo), `elev`, and crop the photo to the product. State which size and option each photo shows.
For colour add `chips`: `[{"role": "frame", "box": [x0, y0, x1, y1], "label": "다리"}]` with the box in ORIGINAL photo
pixels on a lit, flat area of that part. Check every box with `python -m flib.swatch hex <image> x0,y0,x1,y1` (a box
that lands on the floor or a shadow gives a useless chip). The sheet then shows photo chip next to model chip.

## 8. Before building
- `assumptions`: Korean sentences for the owner for everything decided without evidence.
- `delivery`: brand, product, file pattern (Korean names are fine).
- Then `python make.py jobs/<job>` and go to the self-review loop (SKILL.md).
