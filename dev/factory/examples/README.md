# Worked specs
Each file is the `spec.json` of a job that was built and checked with `make.py`. The `review` block in each file is the
honest result of its self-review loop (rounds, what is still different, verdict): read it before reusing the spec.

| File | Product (page) | Template | Files built | Verdict today |
|---|---|---|---|---|
| `momo_table.spec.json` | 모모 확장형 세라믹식탁 (sr100 2905) | `table_4leg` | 12 (3 sizes x 2 colours x closed / opened, Extend / Close clips) | close; cream colour to confirm |
| `ar_round_table.spec.json` | 아르 원형 세라믹식탁 (sr100 3047) | `table_pedestal` | 4 | close; cone diameters and walnut figure to confirm |
| `oak_bench.spec.json` | 오크 패브릭 벤치 (sr100 3015) | `bench_stool` | 4 lengths | close |
| `realtree_nightstand.spec.json` | 리얼트리 협탁 (sr100 2891) | `cabinet` | 2 (drawer clips + opened) | close |
| `realtree_bed.spec.json` | 리얼트리 원목 침대 (sr100 2887) | `bed_frame` | 8 (4 sizes x frame / with mattress + pillows) | frame close; bedding is a stand-in |
| `pure_chair.spec.json` | 퓨어 체어 (sr100 2986) | `chair_frame` | 2 colours | similar only: NOT client-ready |
| `test_cabinet.spec.json` | made-up sideboard | `cabinet` | 8 | test only (never compared with a product) |
| `test_hybrid_sofa.spec.json` | 두오 sofa, raw AI mesh | `hybrid_soft` | 1 | wiring test; FAILS the page size check on purpose |

To rebuild one: `python fetch_page.py <source.url> jobs/<name>`, copy the spec to `jobs/<name>/spec.json`, then
`python make.py jobs/<name>`. `test_hybrid_sofa` needs an AI GLB at `jobs/<name>/input/duo_ai.glb`.
The job folders of these examples in the hand-over (`jobs/raum_*`, `jobs/test_*`) were named by hand before the one naming rule (`<site>_<product no>`) existed; new jobs follow the rule.
