# Carts and first-tee buildings

Use [course_props.csv](course_props.csv) for both levels of each object. The two lot carts are Fir and Clay. Flats is the **one** broken cart on 7 at the end of the dirt track. Clubhouse includes the north wing. Teal replaces building 12 in the automatic list. Omit 12 when assembling the other buildings.

## Unity 2018.2 built-in renderer

1. Copy the FBX and PNG files together from [carts](carts/) and [clubhouse](clubhouse/). Each FBX is one static mesh, Y up, units in metres, with a ground pivot and no animation. Use scale factor 1, file units enabled. Check that Fir is 2.36 m long.
2. Assign an opaque Standard material with a white albedo tint, Metallic 0 and Smoothness about 0.24. Use the matching EG_Fir, EG_Clay or EG_Flats PNG as Albedo for each cart. Both buildings use EG_Buildings. Keep sRGB and mipmaps on. The UVs overlap by design. Generate a separate lightmap UV set if baking.
3. For each object, use one LOD Group with colocated LOD0 and LOD1 children. Only draw one level at a time. Try switching around 10% screen height and inspect transitions on the target PC. No colliders or course physics are included.
4. The CSV gives EPSG:26910 positions and offsets from the southwest corner (679878.31 E, 5209551.51 N) in [the terrain package](../handoff/terrain_1400m.zip). For a southwest origin with Unity +X east and +Z north use the last two columns for X and Z. Y is navd88_m minus **your scene's vertical zero**. Only the reference package assumes 474.0 m. In Blender the buildings follow [the reference OBJ](../tools/terrain.py), with -X east and -Y north. The cart fronts point along local +Z in FBX. Pick their headings on site.
5. Verify that the north wing points toward the cart lot and Teal's three bays face northeast toward the first tee. Align the main flat roof to 493.0 m. The pivots are at the low foundation elevations, so snapping their centres to terrain would raise the buildings. The road-side lot nearly covers the rear wall. Check the bank for gaps and the tires for contact after final terrain fitting.

| Asset | Blender reimport bounds in metres, E × N × height | LOD0 triangles | LOD1 triangles |
|---|---|---:|---:|
| Fir | 1.23 × 2.36 × 1.85 | 7,156 | 1,460 |
| Clay | 1.23 × 2.36 × 1.85 | 7,064 | 1,448 |
| Flats | 1.32 × 2.36 × 1.85 | 7,108 | 1,460 |
| Clubhouse | 38.70 × 44.85 × 5.37 | 5,244 | 1,596 |
| Teal | 18.47 × 18.20 × 6.86 | 2,480 | 728 |

## Evidence and estimates

- [Survey and licences](../data/SOURCES.md) and [surroundings](../handoff/surroundings.json) supply the two clubhouse roof outlines and 493.0 and 492.7 m roof levels, the cart spots and the initial teal building location. Ground returns near the wing drop to about 488.2 m. The main course-side wall meets grade near 490.1 m and the road-side lot is about 492.5 m. Skirts extend down to meet the slope.
- The 2019 USGS 3DEP roof points on building 12 extend past its automatic 9.5 × 11.1 m rectangle. Fitting the two slopes near 680263.45 E, 5210023.65 N gave gradients of about ±(0.21, 0.26) and a ridge near 494.62 m. The model rounds the run to 6.05 m per side, the pitch to 1 in 3 and the ridge length to 13.9 m. The shifted July 2023 USDA NAIP view confirms the teal gable orientation and white clubhouse roof. Both datasets are US public domain.
- The [club photos](https://www.ellensburggolfclub.com/) show a cart but did not confirm the exterior elevations. Wall finishes, window and door layouts, roof accessories, benches, cart bodies, colours, damage and parking angles are estimates or artistic choices. Tony marked the spot on 7. Both lot positions are approximate. All geometry and procedural textures are original under the [repo licence](../LICENSE). No photos are used as textures.
- Blender inspection only. Unity import, final ground contact, GSPro appearance, ball interaction and 4K performance remain untested.

## Rebuild or inspect

Run at the repository root with Blender 5.1.2. The build command replaces the ten FBXs, four 1024 px PNGs and CSV. Use check alone to inspect an existing export. An optional last argument renders every reimported FBX into that directory.

```sh
blender -b --factory-startup --python-exit-code 1 -P models/course_props.py -- build
blender -b --factory-startup --python-exit-code 1 -P models/course_props.py -- check /tmp/course-props-review
```

The generator uses Blender's bundled FBX exporter and NumPy. The check opens each file in an empty scene, verifies axes, units, pivot, UV and texture resolution, mesh bounds, survey corners, nonzero triangle areas and budgets. The FBX files are the handoff for Blender 4.3.2 and Unity. The studio floor for the clubhouse hides most of the foundation to illustrate the exposed course side.
