# Detail catalogue (generated from flib/parts.py: DETAILS by tools/gen_docs.py)

Switch a detail on in the spec only when the listed evidence is visible on the page.
"Read by" lists the templates whose code reads the switch. "Compared with a real product" names the worked example whose
comparison sheet shows the detail; "smoke test only" means it builds and measures right on a made-up product but was never
put next to a photo, so do not promise its look.

| detail | what it builds | evidence that triggers it | read by | compared with a real product |
|---|---|---|---|---|
| `top.edge=square` | crisp edge with 0.8 mm micro-bevel | side photo shows a flat vertical edge | table_4leg, table_pedestal, cabinet (top board) | smoke test only |
| `top.edge=bevel` | chamfered top edge | close-up shows a slanted facet on the edge | table_4leg, table_pedestal | 모모 식탁 (세라믹 모서리 2.5 mm) |
| `top.edge=roundover` | quarter-round top edge | page text "라운드 엣지" or a soft highlight along the edge | table_4leg, table_pedestal, bench_stool (board seat), rug | 아르 식탁 |
| `top.edge=underround` | rounded underside edge | close-up from below shows a soft lower edge | table_4leg, table_pedestal (substrate) | 모모 식탁 (상판 아래판) |
| `top.edge=bullnose` | half-round edge | edge reads as a full roll in the side photo | table_4leg, table_pedestal, bench_stool (board seat) | smoke test only |
| `top.edge=knife` | underside cut back, thin floating edge | spec drawing shows a slanted underside; edge looks thinner than the stated thickness | table_4leg, table_pedestal | 아르 식탁 (아래판) |
| `top.ceramic` | thin ceramic sheet on a substrate, substrate set back or chamfered | page states e.g. "12T 세라믹 + MDF"; two layers visible at the edge | table_4leg, table_pedestal | 모모 식탁, 아르 식탁 |
| `legs.shape=round_taper` | round leg, thinner at the floor | leg outline converges; round highlight | table_4leg, chair_frame, bench_stool, bed_frame, cabinet, hybrid_soft | 모모 식탁, 퓨어 체어 |
| `legs.shape=square_taper` | square leg, thinner at the floor | flat faces with a corner line | table_4leg, chair_frame, bench_stool, bed_frame, cabinet, hybrid_soft | 오크 벤치, 리얼트리 침대 |
| `legs.shape=turned` | lathe profile with beads / vases | close-up shows rings or swellings | table_4leg, bench_stool | smoke test only |
| `legs.shape=tube` | constant metal tube | page says 철제/스틸; constant thickness | table_4leg, chair_frame, bench_stool, bed_frame, hybrid_soft | smoke test only |
| `base.type=sled` | flat bar loop on the floor under a carcass | legs joined along the floor | cabinet | smoke test only (sled bases for tables / chairs: NOT YET) |
| `column (pedestal)` | central column (cone, cylinder, profile) + optional plate and base plate | single central support | table_pedestal | 아르 식탁 (cone); profile + base plate: smoke test only |
| `plinth (recessed)` | column stands on a set-back ring: shadow line at the floor | dark ring where a cone base meets the floor | table_pedestal | 아르 식탁 |
| `legs.splay` | legs lean outwards | front and side photos: foot outside the top joint | table_4leg, bench_stool (degrees); chair_frame (foot / top spacing) | 모모 식탁, 오크 벤치, 퓨어 체어 |
| `legs.shoulder` | leg runs on above the frame to the top underside with a rounded shoulder | close-up of the corner: leg top visible in the shadow gap | table_4leg | 모모 식탁 |
| `legs.post` | foot-end legs are corner posts as high as the rails; rails butt into them | corner photo: leg face continues up beside the rail | bed_frame | 리얼트리 침대 |
| `apron.shadow_gap` | gap between top and frame | dark line under the top in side photos | table_4leg | 모모 식탁 |
| `apron.setback` | rails set in from the leg faces | leg face proud of the rail in close-ups | table_4leg, bench_stool, bed_frame (rails.setback) | 모모 식탁, 오크 벤치, 리얼트리 침대 |
| `apron.recess` | recess in the top edge of the long rails (finger pull) | front photo: the rail dips under the leaf pull | table_4leg | 모모 식탁 |
| `stretchers` | cross stretchers under the top / H-stretcher between the legs | visible in photos | table_4leg (under the top), bench_stool (H-stretcher) | 모모 식탁 (under the top); H-stretcher: smoke test only |
| `glides` | floor glides under feet | close-up of the foot; "수평조절" | table_4leg, table_pedestal, chair_frame, bench_stool, bed_frame | 모모 식탁, 퓨어 체어, 오크 벤치 |
| `hardware.slides` | extension runners, leaf carrier (kept dark and set in) | gif of the mechanism; underside photo | table_4leg | 모모 식탁 |
| `body.joint=mitre|butt|top_over` | how carcass boards meet; each board has its own grain direction | front photo: 45 degree lines at the corners = mitre | cabinet | 리얼트리 협탁 (mitre); others: smoke test only |
| `body.front_chamfer` | front inner edge of the carcass cut back ("picture frame") | front photo: narrow flat face then a slope inwards | cabinet | 리얼트리 협탁 |
| `bays.stack` | drawers / doors / open niches stacked in one bay | front photo: e.g. a drawer above an open niche | cabinet | 리얼트리 협탁 (drawer over niche); door stacks: smoke test only |
| `fronts.gap / recess / grow` | shadow gaps between fronts; inset fronts set back or covering a chamfer | always for cabinets; 3/4 photo shows how far the front sits back | cabinet | 리얼트리 협탁 |
| `handles=bar|knob|edge|none` | handle type per front | close-up of the fronts | cabinet | none: 리얼트리 협탁; bar / knob / edge: smoke test only |
| `headboard.type=flat|panel|channel` | flat board, stiles + panels (+ cap rail), or channel-tufted upholstery | front photo of the headboard | bed_frame | panel + cap rail: 리얼트리 침대; flat / channel: smoke test only |
| `head_cushions` | pillows hung on straps; width clamped per size | front photo; option list ("헤드쿠션 2EA") | bed_frame | 리얼트리 침대 Q (stand-in quality) |
| `cushion.crown` | domed top of a cushion | highlight falls off towards the edges | chair_frame, bench_stool, bed_frame (mattress, pillows) | 퓨어 체어, 오크 벤치 |
| `cushion.piping` | welt cord along the edge | visible cord line in close-ups | chair_frame, bench_stool, bed_frame (mattress) | smoke test only |
| `cushion.seam` | seam line around the side | stitch line in close-ups | chair_frame, bench_stool | 퓨어 체어 |
| `cushion.tufting=channel` | parallel channels | vertical / horizontal rolls | bed_frame (headboard.type=channel) | smoke test only |
| `rug.binding / rug.image` | edge binding tape; a top-view photo mapped once as the pattern | top-view photo of the rug | rug | smoke test only |
| `cushion.stitches` | visible top-stitch thread | NOT YET: needs a normal-map decal; record in remaining differences | - | NOT YET |
| `cushion.tufting=button` | button tufting, diamond folds | NOT YET (needs sculpted folds); use hybrid route | - | NOT YET |
| `curved rear posts, arms` | chair posts that curve into the back rail, armrests | NOT YET | - | NOT YET |
