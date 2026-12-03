# Route B: hybrid for soft upholstery (sofas, armchairs, upholstered beds)

Why: cushions, folds and stitched leather cannot be rebuilt from a spec with today's templates. The AI model from
3daistudio gets the soft shapes roughly right but its legs, bases and metal frames come out lumpy. The hybrid keeps
the first and replaces the second.

## Input (the owner does this first, in 가구스킨스튜디오)
1. AI GLB from 3daistudio opened in the studio app.
2. Real size set (W x D x H, keep proportions), material and colour applied to the cushion parts.
3. Exported GLB handed over together with the product page URL. Put it in `<job>/input/`.

## What the factory does (`"mode": "hybrid"`, `"template": "hybrid_soft"`)
| Step | Status | Notes |
|---|---|---|
| Decode meshopt, import, drop node transforms, floor-centre origin, front to +Z | DONE | `tools/decode.mjs` + template |
| Size CHECK against the page (no silent rescale; mismatch fails QC) | DONE (seen failing on the test) | tolerance `hybrid.size_tolerance_mm` (10); the note states the tolerance |
| Cut away the AI base below `hybrid.base_cut_mm` | DONE | plane cut; choose the height where the real feet end |
| Close the cut with a flat dark underside | DONE | strips that follow the cut outline (`hybrid.underside_inset`); hides the open bottom from low camera angles |
| New parametric feet / legs at `hybrid.legs.positions` | DONE | round taper, square taper, tube; material from the shared library |
| Keep AI cushions + their baked texture untouched | DONE | object `Body_AI` |
| Optional triangle reduction of the body | DONE | Blender collapse decimation to `hybrid.target_tris`; check seams by eye afterwards |
| Same compression, validator, model-viewer test, comparison sheet, delivery note as route A | DONE | `make.py` |
| Metal sled / frame bases rebuilt from the spec | NOT YET | only separate feet today; use `parts.sweep` in a follow-up |
| Size variants (wider sofa = more / wider seat modules, same arms) | NOT YET | needs cushion segmentation; today every size needs its own AI model |
| Colour / material variants of the cushions inside the factory | NOT YET | do them in the studio app before the hand-over (it already does this well) |
| Splitting cushions into separate named parts | NOT YET | |
| Clean-up of AI seams, piping, wobbly edges | NOT YET | no clean-up is applied that could change the cushion shape |
| Moving parts (headrests, recliners, swivel) | NOT YET | static pose only |

## Proven so far (one wiring test, nothing client-ready)
`examples/test_hybrid_sofa.spec.json` runs on a RAW 3daistudio mesh of the 두오 sofa (the swing configuration, not
processed in the studio app; `hybrid.normalize` = `tripo_raw`, which sets only the width). The spec carries the page's
real 3-seater size 2000 x 1100 x 840 (product 2852).
- What ran: node rotation dropped, base cut at 35 mm, underside strips, four new feet, body reduced
  227,519 -> about 120,000 triangles, 1.1 MB, validator 0 errors, preview rendered and looked at.
- Result: **QC FAILS, as it must**: depth 1298 mm against the page's 1100, height 783 against 840, because the input
  is a different configuration and was never sized in the studio app. The delivery note says "납품하지 않아요".
  This shows that the size check compares against the page and cannot be satisfied by copying numbers from the mesh.
What has NOT been shown at all:
- The intended path (`hybrid.normalize: "studio"`, a studio-processed file whose size already equals the page) has
  never been run on a real file, so no sofa has passed QC or been compared with its page photos.
- No size variety: a 3-seater and a 4-seater need two separate AI models from the owner.
- No colour / material variety of the cushions inside the factory, no seam or piping clean-up, no moving parts.
- Foot positions were set by eye; in the preview one new foot and part of the dark underside are visible below the
  chaise front.
Treat route B as "wired, not usable for delivery" until one studio-processed sofa has gone through the full review loop.

## Rules
- Never stretch the AI mesh to hit a size. If the input is off, send it back: "스튜디오에서 크기를 먼저 맞춰 주세요".
- Never claim the cushions were improved: route B only replaces what is under them.
- Say in the delivery note which parts are AI-made and which were rebuilt.
