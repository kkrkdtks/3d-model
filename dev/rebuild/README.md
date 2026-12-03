# Code-built furniture (headless Blender)

Parametric rebuilds of hard-surface furniture from a product page's spec and photos,
instead of AI photo-to-3D. Pilot: 라움sr 모모 확장형 세라믹식탁 (sr100 product 2905).

Setup (cloud, no Blender install needed):
    uv venv -p python3.11 bv && uv pip install -p bv/bin/python bpy==4.5.* pillow numpy
Build:   bv/bin/python build_momo.py 0.95 0.75 walnut out.glb      (EXT=1.2 for the opened state)
Render:  bv/bin/python render.py out.glb out.png 35 22 96 1400     (TGT=x,y,z LENS=300 for close-ups)
Textures: Poly Haven CC0 (american_walnut_veneer, studio_small_09 HDRI); walnut tinted to the brand hex.
Paths inside the scripts point at the session scratch folder; adjust WORK/TEX before reuse.
