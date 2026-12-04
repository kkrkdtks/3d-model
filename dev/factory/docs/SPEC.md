# spec.json: the one file that describes a product

Schema: `schema/spec.schema.json` (`"schema": "furniture-spec/1"`). Worked files: `examples/*.spec.json`.
`make.py` reads nothing else: if it is not in the spec (or a template default), it is not in the model.

## Rules
- All lengths are **mm** in the spec; files come out in metres.
- A value is either plain (`"t": 12`) or carries its source: `{"v": 12, "from": "spec_drawing", "note": "12T 포세린"}`.
  `from` is one of `page_text`, `spec_drawing`, `measured_photo`, `assumed`, `owner`. Values the spec does not set are
  recorded as `template_default` in the delivery note.
- `sizes[]` = the page's size options; `options[]` = the page's colour / material options. Files = sizes x options.
- `sizes[].overrides` / `options[].overrides` replace any dotted path for that variant only, e.g.
  `"overrides": {"parts.bays": [...]}` or `"overrides": {"motions.0.open_W": 1500}`.
- `sizes[].basis` says what the page number measures when it is not the outermost point, e.g. a chair whose W is the leg
  footprint: `"basis": {"W": "leg_footprint_W"}`. The names come from the template (`measures` in its docstring).
- `sizes[].bbox_max` bounds the outer box on an axis that uses `basis`: `"bbox_max": {"W": {"v": 510, "from":
  "measured_photo", "note": "..."}}`. QC fails when the model is bigger. Missing = the page number itself is the limit.
- Materials: `"material"` is a shared-library id (`docs/MATERIALS.md`), `ph:<slug>` or `swatch:<id>`; `"hex"` is the target
  colour and `"hex_from"` says where it was sampled (plain Korean: it is printed in 납품메모.md); optional `contrast`,
  `roughness`, and `"label"` = what the PAGE calls the material ("고무나무 원목 · 월넛 색"); the note prints the label
  and adds the library texture in brackets.
- `references[]`: page photos to compare against. `yaw` 0 = straight front, positive = camera moved to the viewer's right;
  `elev` degrees above the horizon; `lens` mm; `crop` [x0, y0, x1, y1] in the photo; optional `fit`, `target_mm` for close-ups;
  `size` / `option` / `pose` choose which variant is rendered next to it; `chips` = `[{"role", "box", "label"}]` colour
  samples in original photo pixels, drawn as photo chip vs model chip under the pair.
- `assumptions[]` (Korean) and `review` (`rounds[]`, `remaining[]`, `verdict`, Korean) go into 납품메모.md unchanged.

## Annotated example (shortened from `examples/momo_table.spec.json`)
```jsonc
{
  "schema": "furniture-spec/1",
  "source": {"url": "https://sr100.co.kr/product/detail.html?product_no=2905", "brand": "라움에스알", "name": "모모 확장형 세라믹식탁"},
  "type": "table", "template": "table_4leg", "mode": "rebuild",
  "sizes": [                                   // one entry per size option on the page
    {"id": "950",  "W": 950,  "D": 750, "H": 750, "from": "page_text + spec drawing", "overrides": {"motions.0.open_W": 1200}},
    {"id": "1200", "W": 1200, "D": 800, "H": 750, "from": "page_text + spec drawing", "overrides": {"motions.0.open_W": 1500}}
  ],
  "options": [                                 // one entry per colour option
    {"id": "walnut", "label": "월넛", "materials": {"frame": {"material": "wood-walnut", "hex": "#4B3123", "contrast": 0.5,
        "label": "고무나무 원목 · 월넛 색", "hex_from": "대표 사진의 월넛 다리 평균 색 (페이지에 월넛 칩 없음)"}}},
    {"id": "cream",  "label": "크림", "materials": {"frame": {"material": "paint-satin", "hex": "#F0EBD8",
        "label": "고무나무 원목 · 크림 도장", "hex_from": "페이지 색상 칩: 크림 #F0EBD8"}}}
  ],
  "materials": {                               // roles shared by every option
    "top": {"material": "stone-ceramic", "hex": "#E0DBC5", "hex_from": "top surface in main photos"}
  },
  "parts": {                                   // only the fields the template's docstring lists
    "top": {"shape": "rounded", "corner_r": {"v": 45, "from": "measured_photo"},
            "ceramic": {"t": {"v": 12, "from": "spec_drawing"}, "sub_t": {"v": 18, "from": "measured_photo"}}},
    "legs": {"shape": "round_taper", "r_top": 37, "r_bottom": 18.5, "shoulder": true, "inset_x": 105, "inset_y": 95}
  },
  "details": {"glides": {"h": {"v": 6, "from": "measured_photo"}}},
  "motions": [{"kind": "extension_leaf", "clip": "Extend", "reverse_clip": "Close", "open_W": 1200,
               "evidence": "gifs on the page: halves slide apart, leaf rises"}],
  "delivery": {"brand": "라움에스알", "product": "모모_확장형_세라믹식탁", "file": "모모식탁_{size}_{option}",
               "static_open": true, "open_suffix": "_펼침"},
  "references": [{"image": "page/images/main_01.jpg", "label": "정면", "yaw": 0, "elev": 9, "lens": 70,
                  "size": "950", "option": "walnut", "crop": [250, 380, 750, 800],
                  "chips": [{"role": "frame", "box": [305, 660, 325, 730], "label": "다리"}]}],
  "assumptions": ["월넛 프레임 색은 사진에서 뽑았어요. 조명 때문에 실제 색과 조금 다를 수 있어요."],
  "review": {"rounds": [], "remaining": [], "verdict": ""}
}
```

## Which example to start from
| Product looks like | Start from | Its verdict today |
|---|---|---|
| 4-leg table, with or without an extension leaf | `examples/momo_table.spec.json` | close; cream colour to confirm |
| Round / oval table on one pedestal | `examples/ar_round_table.spec.json` | close; cone diameters to confirm |
| Bench or stool | `examples/oak_bench.spec.json` (4 lengths) | close |
| Nightstand, cabinet with drawers / niches / doors | `examples/realtree_nightstand.spec.json` (stack, mitre, inset front, drawer motion) | close |
| Wider sideboard with several bays, doors, handles (made-up product) | `examples/test_cabinet.spec.json` | test only |
| Bed frame with wooden headboard, optional mattress / cushions | `examples/realtree_bed.spec.json` | frame close; bedding stand-in |
| Chair with frame and pads | `examples/pure_chair.spec.json` (uses `basis` + `bbox_max`) | similar only, not client-ready |
| Sofa with the owner's AI model (route B) | `examples/test_hybrid_sofa.spec.json` | wiring test; fails the real size check on purpose |
More small specs for other shapes (oval pedestal, channel headboard, plinth chest, open shelf, stool, tube-leg bench,
rug): `tests/smoke.py`.
