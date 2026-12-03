# Coverage: furniture type -> route -> what is automatic -> quality today

Status words: DONE = code + a real product page went through the full loop and the comparison sheet was looked at;
PARTIAL = code runs, limits listed; SMOKE = code runs on a made-up product only (sizes checked, never put next to a
photo); NOT YET = no code, do not promise. "Proven on" names the worked example in `examples/`; each example's
`review.remaining` / `review.verdict` is the honest result and is printed in its 납품메모.md.

| Type | Route / template | Sizes | Materials + colours | Details | Motion | Proven on (real page) | Quality today |
|---|---|---|---|---|---|---|---|
| Dining / desk table on 4 legs | A `table_4leg` | DONE: top, rails, runners follow W x D; legs keep section, inset, splay | DONE (ceramic top, stained-wood frame, painted frame) | DONE: bevel / underround edges, ceramic on substrate, round-taper legs with shoulder, apron set-back + recess, shadow gap, dark set-in hardware, glides. SMOKE: square / turned / tube legs, bullnose / knife edges | DONE: extension leaf (Extend / Close clips + static opened file; the viewer test confirms the picture changes) | 모모 확장형 세라믹식탁 (2905), 3 sizes x 2 colours x 2 poses = 12 files | Shape, size and motion close to the photos. Cream colour: page chip and photos disagree (owner must confirm). Leaf pull plate simplified. |
| Round / oval pedestal table | A `table_pedestal` | DONE: top follows; pedestal fixed unless overridden | DONE (page chips); brand wood figure only when a big enough swatch exists | DONE: cone, knife underside, recessed plinth. SMOKE: profiled column, base plate, oval top | NOT YET (round extension tables) | 아르 원형 세라믹식탁, 2 sizes x 2 colours = 4 files | Shape and size close. Cone diameters differ between the page's drawing, photos and video: owner must confirm. Walnut grain figure is a library texture (page swatch too small). |
| Bench / stool (pad or board seat on legs) | A `bench_stool` | DONE: seat and rails follow W; legs keep section, inset, splay | DONE | DONE: rounded pad with crown, square-taper splayed legs, long rails. SMOKE: round stool, turned legs, H-stretcher, tube legs, piping, board seat | - | 오크 패브릭 벤치 (3015), 4 lengths = 4 files | All four lengths exact; shape close after 3 rounds. Pad ends are not thinned like the photo; no fabric wrinkles. |
| Nightstand / cabinet / sideboard / shelf | A `cabinet` | DONE: bay list per size (`overrides`) | DONE, grain per board (sides vertical, top / bottom along the width) | DONE on the nightstand: drawer above an open niche (`stack`), mitred carcass with front chamfer, inset front, no handle, drawer box from the page's inner size. SMOKE: doors, shelves, overlay fronts, bar / knob / edge handles, legs / plinth / sled base, several bays | DONE: drawers slide (Open / Close clips + static opened file, picture change confirmed). SMOKE: doors swing | 리얼트리 협탁 (2891), 1 size x 1 colour x 2 poses = 2 files | Nightstand: size exact, shape and colour close. Everything wider than that product (multi-bay sideboards, doors, handles) is only smoke-tested: NOT validated against a real page. NOT YET: glass / framed doors, sliding doors, tambour, curved fronts, drawer runners. |
| Bed frame + headboard | A `bed_frame` | DONE: rails, platform, headboard follow W; pillows narrowed so they never overlap | DONE | DONE: foot-end corner posts, tapered legs, panel headboard with cap rail, mattress and strap-hung pillows as stand-ins. SMOKE: flat and channel-tufted headboards. NOT YET: storage drawers, LED, bedding | NOT YET | 리얼트리 원목 침대, 4 sizes x 2 set-ups = 8 files | Frame: sizes exact, shape close. Set-up with mattress + pillows is reference quality only (plain box mattress, smooth pillows, no bedding). |
| Chair with frame + pads | A `chair_frame` | DONE by construction (H, SH, D, leg footprint) + outer-width limit (`bbox_max`) | DONE | PARTIAL: wrapped / flat back pad, D-shaped seat, crown, seam line, round / square / tube legs, V or box seat frame. NOT YET: curved wooden back bands and posts that flow into them, arms, sled / cantilever / swivel bases, stitching | NOT YET | 퓨어 체어, 2 colours = 2 files | Sizes exact, outer width inside the limit; shape only "similar": the back rail is a plain round bar and the back pad outline differs. NOT client-ready. Straight wooden chairs: SMOKE only. |
| Rug | A `rug` | SMOKE | SMOKE (pile material or one top-view photo as pattern) | SMOKE: rounded edge, binding | - | none | Builds a flat rug of the right size; never compared with a product. Do not promise the look. |
| Sofa / armchair | B `hybrid_soft` | NOT YET (each size needs its own AI model) | body: in the studio app before hand-over; new feet: DONE | NOT YET for cushions | NOT YET | one wiring test on a RAW 두오 sofa AI mesh | Not client-ready. With the page's real size the test FAILS the size check, as it must (input is not the studio-processed file). See `docs/HYBRID.md`. |
| Mattress | part of `bed_frame` (`parts.mattress`) | DONE | DONE | PARTIAL: piping, crown; quilting NOT YET | - | with 리얼트리 | Stand-in quality |
| Lighting | C | NOT YET | NOT YET | NOT YET | - | - | No code. Not possible yet. |
| Organic / sculptural one-offs, glass art, plants, curtains | C | - | - | - | - | - | Not possible yet |

## Variety covered only by the smoke test
`python tests/smoke.py <out_dir>` builds made-up products and checks their sizes (contact sheet `다양성_시험.jpg`):
solid-oak table with bullnose edge and square legs; marble top with knife edge on steel tube legs; turned-leg table;
oval marble pedestal table with profiled column and base plate; wooden chair with flat back pad and piping;
channel-tufted velvet bed with mattress; plinth drawer chest with knobs; open bookcase on sled legs;
mixed cabinet (2 drawers + door / open niche + drawer stacked in bays, with open / close motions); round wooden stool
with board seat, turned legs and stretcher; steel-leg bench with velvet pad and piping; rug with rounded corners and
binding.
It also runs cases that MUST FAIL (a chair wider than its page width without `bbox_max`; a bed whose pillow straps
go over the top and stick out past the frame size), checks that pillows on a narrow bed are clamped, that the detail catalogue names only
existing templates, and that the renderer is colour-neutral (grey card).
These prove that the code paths run and hit the requested size. They do NOT prove likeness to any real product.

## Known gaps that apply to every type
- Colour: hex values come from page chips or photos; chips and photos often disagree. The page chip is delivered, the
  difference is shown as chips on the comparison sheet. A real chip from the owner wins.
- Reference camera angles are set by eye (`yaw`, `elev`, `lens`): "similar angle", side by side, not an overlay.
- Wood figure: only library textures unless the page has a swatch of at least 512 px showing 30 cm or more.
- Ambient-occlusion maps and anisotropy are not exported.
- `ph:fabric_pattern_07` has no colour map on Poly Haven's API listing: do not use it until `fetch_assets.py` is extended.
- The viewer test needs Playwright + Chromium (not an npm dependency of this package; see SKILL.md setup).
