---
name: furniture-model-factory
description: Turn a furniture product page (URL and/or reference images, optionally the owner's AI GLB already sized in 가구스킨스튜디오) into 3D models (GLB) for every size and colour option, with exact sizes, shared materials, details, optional motion, a reference-vs-model comparison and an honest Korean delivery note. Use when the owner sends a product link or says things like "이 제품 모델 만들어줘", "이 사이트 가구 3D로", or sends a list of product URLs.
---

# Furniture model factory

One routine for every product. The owner (sunny, Korean, not a developer) sends one line; you do everything else
and reply in plain Korean. The code is the folder `dev/factory/` of the repo `https://github.com/kkrkdtks/3d-model`.

## Accepted inputs
- A product page URL. cafe24-style shops such as sr100.co.kr work with `fetch_page.py <url>`.
- And / or reference images, a spec drawing, a detail-page screenshot: save them in one folder and run
  `fetch_page.py --local <folder> jobs/<job>` (same tiles, contact sheets and INTAKE.md as for a URL).
- Optional: her first-pass AI GLB from 3daistudio after she fixed size / material / colour in 가구스킨스튜디오
  (needed for route B only).
- Optional: a list of URLs as a `.txt` (one per line) or a `.csv` with a column `url` (batch mode). An Excel sheet
  must be saved as CSV first; `.xlsx` is refused with a message.

## Setup (once per machine)
```bash
git clone https://github.com/kkrkdtks/3d-model && cd 3d-model
# If the folder dev/factory is missing on the default branch, it is still on the work branch:
#   git fetch origin claude/project-thread-lfxa8i && git checkout claude/project-thread-lfxa8i
cd dev/factory
pip install uv                    # only if `uv` is missing;  or without uv:  python3.11 -m venv .venv && .venv/bin/pip install "bpy==4.5.*" pillow numpy
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python "bpy==4.5.*" pillow numpy
npm install                       # gltf-transform, meshoptimizer, sharp, gltf-validator, model-viewer 3.5.0 (all local, no CDN)
.venv/bin/python fetch_assets.py  # CC0 studio HDRI + Poly Haven textures into assets/ (cache, not committed)
```
Viewer test needs Playwright + Chromium, which are NOT in `package.json`:
- where they are preinstalled (Claude cloud sessions: `node -e "require('playwright')"` works): do nothing, and never
  run `playwright install`;
- on a fresh machine: `npm run viewer-setup` (= `npm install --no-save playwright && npx playwright install chromium`).
If the viewer test cannot run, `make.py` FAILS every file ("model-viewer test did not run"); it never reports a pass
from an old result. `--no-viewer` skips it on purpose and every report then says "웹 뷰어 확인 안 함".

In the commands below `python` means `.venv/bin/python`. Health check: `python tests/smoke.py /tmp/smoke`
(made-up products for every template, cases that MUST fail the size check, a grey-card colour check of the renderer;
must end with `SMOKE ALL OK`; add `--no-render` for a quick run without pictures).
The Korean label font `assets/NotoSansKR.ttf` is committed with the package. If it is missing the labels fall back to
a system CJK font; if none is found the run prints a loud warning and QC fails with "Korean labels unreadable".
The studio app's material library is read from `../../materials` (same repo).
Normal runs print one line per file; Blender's own output goes to `<job>/build/blender.log` (`--verbose` shows it).

## The routine (same six steps every time)
1. **Intake**  `python fetch_page.py <url> --jobs jobs/` -> folder `jobs/<site>_<product no>` (the one naming rule, also
   used by `batch.py`; give an explicit `<job_dir>` only for tests) with page text, option lists, all images, long strips
   cut into tiles, gifs as frames, contact sheets. Look at `page/sheets/` first, then open only the tiles that matter.
2. **Route** (table below). If C, stop and tell the owner plainly.
3. **Analyse -> spec.json** by following `docs/ANALYSIS_CHECKLIST.md`. Schema: `schema/spec.schema.json`; rules and an
   annotated example: `docs/SPEC.md`. Start from the closest file in `examples/`.
   Every number carries where it came from; every guess goes into `assumptions` in Korean.
4. **Build**  `python make.py jobs/<job>` -> all size x option GLBs, previews, comparison sheets, QC, delivery note.
   During review rounds build only what you compare: `--only 950,walnut` (any mix of size / option ids). Run once
   without `--only` before delivery: QC.md and 납품메모.md list only what the last run built.
5. **Self-review loop** (below), at most 3 rounds.
6. **Deliver** (below).

## Routing
| Route | When | Template | What happens |
|---|---|---|---|
| A rebuild | Tables on 4 legs or one pedestal; chairs with a frame and pads; benches and stools; bed frames; cabinets, nightstands, shelves, sideboards; flat rugs | `table_4leg`, `table_pedestal`, `chair_frame`, `bench_stool`, `bed_frame`, `cabinet`, `rug` | Built from the spec, part by part. Her AI GLB is not needed. |
| B hybrid | Soft upholstery: sofas, armchairs, padded beds | `hybrid_soft` | Needs her studio-processed AI GLB, ONE PER SIZE. Cushions are kept as they are; only base / feet are rebuilt. No size variants, no cushion colour change, no clean-up, no motion (see `docs/HYBRID.md`). Not client-ready: say so. |
| C not yet | Lighting, curtains, organic or sculptural pieces, and any feature no template has: chair arms, curved wooden chair backs, sled / cantilever / swivel bases, sliding or glass doors, storage beds, recliners | - | Do not improvise. Reply what is missing and offer the closest thing that is possible. |
`docs/COVERAGE.md` has the full type table with what is proven and on which product.

## Variety rules (how size, material, colour, detail are applied)
- **Sizes**: one `sizes[]` entry per page option. Templates change only what really changes (longer table or bench =
  longer top / pad and rails, same legs; wider bed = wider rails / headboard, same legs, pillows narrowed if they would
  overlap; wider sideboard = more bays via `overrides`). Never scale a finished model.
- **What the page number measures**: when the page's W/D/H is not the outermost point (chair W = leg footprint) set
  `sizes[].basis` AND `sizes[].bbox_max` (how big the outer box may be, from a photo). QC then checks the stated
  measure within 0.5 mm and fails the file when the outer box is bigger than `bbox_max`. Without `bbox_max` the outer
  box must not exceed the page number at all.
- **Materials**: only ids from the shared library (`docs/MATERIALS.md`; same ids as 가구스킨스튜디오), `ph:<slug>` (Poly Haven
  CC0) or `swatch:<id>` made from the brand's own photo with `python -m flib.swatch ...` (refused when the crop is
  under 512 px or shows less than 30 cm: then take only the colour from it). Texture scale is real-world. Grain
  direction is set per part by the template (table tops along the length, legs along the leg, cabinet sides vertical,
  cabinet top / bottom along the width); override with `"grain"` when a photo shows otherwise.
- **Stained wood**: "고무나무 원목, 월넛 색" is a light wood with a dark stain. Use the wood texture of the look
  (`wood-walnut`) at low `contrast` (about 0.5) and write what the page calls it into `label`; the delivery note prints
  the label, not the library name.
- **Colours**: one `options[]` entry per colour option. Hex from the page's own colour chip
  (`python -m flib.swatch hex <image> x0,y0,x1,y1`); only if the page has no chip, from a lit photo area. `hex_from`
  always filled in Korean. Page chip and photo usually disagree: the chip is what is delivered, the difference is shown
  in the chip row of the comparison sheet and written into `review.remaining`.
- **Details**: switch on only what a photo proves; catalogue with evidence, the templates that read each switch and the
  real product each was compared with in `docs/DETAILS.md`. "smoke test only" there means: do not promise the look.
- **Motion**: `extension_leaf` (table_4leg), `doors_open`, `drawers_open` (cabinet), or explicit slide / rotate tracks;
  animated file + static opened file. Anything else is NOT YET.

## Self-review loop (max 3 rounds)
1. Open every `out/<brand>/<product>/비교_*.jpg` (reference left, model right at a SIMILAR angle set by eye; it is not an
   overlay) and `out/QC.md`.
2. Judge shape on the pictures and colour on the chip row under them (left chip = sampled from that photo, right chip =
   what the model uses). Renders are colour-calibrated (a #808080 card renders as #808080 within 1 step), photos are not.
   Add `references[].chips` boxes on the product itself, check each with `python -m flib.swatch hex` before trusting it.
3. Write down the differences, most visible first: silhouette and proportions, then part positions, then edge / leg
   shape, then colour and material, then small details.
4. Change the **spec** (never patch geometry by hand; fix a template only if it is wrong for every product), add one line
   to `review.rounds` in Korean, rebuild.
5. Stop after round 3 or when the remaining differences are small. Write what is still different into `review.remaining`
   and a one-line `review.verdict`, then `python make.py jobs/<job> --note-only`.
Reference camera: `yaw` 0 = straight front; positive yaw moves the camera to the viewer's right, so the side of the
furniture that is on the right in a front photo becomes visible. A mirrored-looking pair means the sign is wrong.

## Quality bar (all must hold before delivery)
- `QC.md`: every file OK = the stated measure equals the page within 0.5 mm (route B: within the tolerance written in
  the spec, default 10 mm, and the note says so), the outer box respects `bbox_max`, the compressed file measures the
  same, Khronos validator 0 errors, triangles and MB inside the budget, expected animation clips present, the file
  loaded in model-viewer 3.5.0 with the meshopt decoder IN THIS RUN, and for files with clips the picture changed
  after playing the clip.
- Files are metres, origin at the floor centre, +Y up, front +Z, parts named, materials carry `{material, colorHex}`.
- You looked at every comparison sheet yourself.
- Photos that contradict each other or the drawing are reported, not silently averaged.
- A verdict that says "not client-ready" is a valid result. Deliver it as such, never upgrade it in the reply.

## Delivery
- Copy `out/<brand>/<product>/` (GLBs, 미리보기, 비교_*.jpg, 납품메모.md) to `/mnt/project-files/<브랜드>/<제품>/`.
- Reply in plain Korean, short: what was made (sizes x colours, moving or not), attach one comparison image, the size
  check result, then **아직 다른 점** from `review.remaining` exactly as written, then what you need from her (e.g. a real
  dimension or colour to confirm). No technical terms, no claims beyond what QC and your own eyes confirmed.

## Batch mode (many products at once)
```bash
python batch.py fetch urls.txt jobs/      # or a .csv with a column "url"; job folders = jobs/<site>_<product no>
# analyse each job -> spec.json (the only manual step; route C products get no spec)
python batch.py build jobs/               # builds every job that has a spec
python batch.py status jobs/              # table: page / spec / files / checks / verdict
```
Reply with one table: product, route, files made, verdict, what is still different. Products of the same family
(same template, same brand) reuse the previous spec as a starting point.

## What is proven today (do not promise more; details in `docs/COVERAGE.md`)
Real product pages that went through the whole loop (every file passed QC incl. the viewer test, sheets looked at):
- 4-leg extension table (모모, 2905): 12 files, shape / size / motion close. Cream colour: page chip vs photos disagree, owner must confirm.
- Round pedestal table (아르, 3047): 4 files, close. Cone diameters (page sources disagree) and walnut figure need the owner.
- Bench (오크 패브릭 벤치, 3015): 4 lengths, close after 3 rounds.
- Nightstand (리얼트리 협탁, 2891): drawer over open niche, mitred frame, drawer opens in the viewer; close.
- Bed frame (리얼트리, 2887): 8 files, frame close; mattress / pillows are stand-ins, no bedding.
- Chair (퓨어, 2986): sizes exact, outer width inside the limit, shape only "similar". NOT client-ready; curved back bands are NOT YET.
Not proven on any real product: multi-bay sideboards, doors and handles, rugs, tube / turned / square table legs, bullnose
edges, piping, channel headboards (all smoke test only). Sofa hybrid: one wiring test that fails the real size check;
no size / colour / detail variety. Lighting: no code.

## Rules
- Reply to the owner in Korean, plain words.
- Sizes must equal the page exactly; if the page contradicts itself, say so and state which number you used.
- Never overpromise. "됨" only for what was built from a real product page and looked at. "아직" for everything else.
- Record every assumption in the spec (`from: assumed`, `assumptions[]`).
- Do not stretch models, do not invent features, do not hide a failed check.
- Do not push to git or write outside the job folder and the delivery folder unless asked.

## Files
`fetch_page.py` intake (URL or `--local` folder) · `fetch_assets.py` CC0 assets · `make.py` build + QC + notes ·
`batch.py` many products · `flib/materials.py` library · `flib/swatch.py` hex + swatch materials ·
`flib/parts.py` part generators + detail catalogue · `flib/motions.py` motions -> glTF clips ·
`flib/render.py` calibrated previews + comparison sheets with chip rows · `flib/report.py` QC.md, 납품메모.md ·
`templates/*.py` (each docstring lists the spec fields it reads and what is NOT YET) · `tools/finish.mjs` compress +
validate + measure · `tools/viewer_check.cjs` model-viewer 3.5.0 test · `tools/decode.mjs` meshopt -> plain ·
`tools/gen_docs.py` regenerates `docs/MATERIALS.md` and `docs/DETAILS.md` · `tests/smoke.py` variety + must-fail test ·
`docs/` spec guide, checklist, coverage, materials, details, hybrid · `examples/` worked specs with their honest verdicts.
