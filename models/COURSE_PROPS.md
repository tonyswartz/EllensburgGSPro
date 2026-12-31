# Carts and first-tee buildings

**Teal is the two-story clubhouse across from the first tee.** The files named Clubhouse are the white flat-roofed **main building**, including the north wing. The original survey used the earlier name. Keep the existing filenames, positions and pivots. Replace all four FBXs in [clubhouse](clubhouse/). The shared texture is unchanged.

Use [course_props.csv](course_props.csv) for both levels of each object. Fir and Clay sit outside. Flats is the one broken cart on 7. Four more parked carts are built into Teal, so they need no additional placement or materials. Omit building 12 when assembling the other buildings.

## Unity 2018.2 built-in renderer

1. Copy the FBX and PNG files together from [carts](carts/) and [clubhouse](clubhouse/). Each FBX is one static mesh, Y up, units in metres, with a ground pivot and no animation. Use scale factor 1, file units enabled. Check that Fir is 2.36 m long.
2. Assign an opaque Standard material with a white albedo tint, Metallic 0 and Smoothness about 0.24. Use the matching EG_Fir, EG_Clay or EG_Flats PNG as Albedo for each cart. Both buildings use EG_Buildings. Keep sRGB and mipmaps on. The UVs overlap by design. Generate a separate lightmap UV set if baking.
3. For each object, use one LOD Group with colocated LOD0 and LOD1 children. Only draw one level at a time. Try switching around 10% screen height and inspect transitions on the target PC. No colliders or course physics are included.
4. The CSV gives EPSG:26910 positions and offsets from the southwest corner (679878.31 E, 5209551.51 N) in [the terrain package](../handoff/terrain_1400m.zip). For a southwest origin with Unity +X east and +Z north use the last two columns for X and Z. In [Jacob’s fitted scene](SURROUNDINGS.md), **Y = navd88_m − 457.663157545**. Use Y 30.136842 for Teal and 30.436842 for the main building. In Blender the buildings follow [the reference OBJ](../tools/terrain.py), with -X east and -Y north. The cart fronts point along local +Z in FBX. Pick their headings on site.
5. Verify that the main building's north wing points toward the cart lot and Teal's three bays face northeast toward the first tee. The clubhouse entry faces the higher southwest patio. Align the main flat roof to 493.0 m. The pivots are at the low foundation elevations, so snapping their centres to terrain would raise the buildings. The road-side lot nearly covers the rear wall. Check the bank for gaps and the tires for contact after final terrain fitting.

### Use the detailed bank around both buildings

[ground_clubhouse.asc](../handoff/ground_clubhouse.asc) is a 0.25 m height grid of 680212 to 680296 E, 5209996 to 5210068 N, with the cart bays already cut to 487.80 m. The course grid stops at 680264 E, partway through Teal, and the 1 m model west of it is up to 32 cm off the raw ground points here. This patch keeps 95% of held-out points within 2.5 cm. The ground drops 2.1 to 2.3 m from the patio to the cart lot, about 1 in 3 at its steepest. Do not smooth it, or the hill up to floor 2 and to the white building looks too gentle. The outer 3 m blend into the course grid and the 1 m model. Ground under the buildings is filled in, not measured. Rebuild with `python3 tools/clubhouse_ground.py`.

The cart lot in front of the bays is gravel, not grass. Its outline, the patio and the car park are in [clubhouse.geojson](../shapes/clubhouse.geojson) and the Concrete layer of [course.svg](../handoff/course.svg). The bank under the deck and the courtyard are grass.

### Or clear the cart bays by hand

The [course ground grid](../handoff/ground_course.zip) interpolates the bank through the building. It reaches about 488.8 m inside the parking area, enough to bury wheels. The FBX alone cannot cut the terrain. The terrain files in this repo are unchanged.

Use the four corners in [teal_bays.csv](teal_bays.csv) as a closed polygon in X/Z. Lower the ground inside it to 487.80 m NAVD88 (Unity Y 30.136842), just below the slab top at 487.885 m. Keep the front edge level and blend into the apron over roughly a metre outside. Preserve the higher patio grade behind the building. From the white tee check that the tires sit on concrete and no bank shows inside the openings. The floor and trim are estimates, so check the transition in Unity before finalizing.

| Asset | Blender reimport bounds in metres, E × N × height | LOD0 triangles | LOD1 triangles |
|---|---|---:|---:|
| Fir | 1.23 × 2.36 × 1.85 | 7,156 | 1,460 |
| Clay | 1.23 × 2.36 × 1.85 | 7,064 | 1,448 |
| Flats | 1.32 × 2.36 × 1.85 | 7,108 | 1,460 |
| Clubhouse | 38.74 × 44.87 × 5.37 | 7,164 | 1,836 |
| Teal | 18.47 × 18.20 × 6.86 | 11,512 | 2,580 |

## Evidence and estimates

- [Survey and licences](../data/SOURCES.md) and [surroundings](../handoff/surroundings.json) supply the two main building roof outlines and 493.0 and 492.7 m roof levels, the cart spots and the initial clubhouse location. Ground returns near the wing drop to about 488.2 m. The main course-side wall meets grade near 490.1 m and the road-side lot is about 492.5 m. Skirts extend down to meet the slope.
- The 2019 USGS 3DEP roof points on building 12 extend past its automatic 9.5 × 11.1 m rectangle. Fitting the two slopes near 680263.45 E, 5210023.65 N gave gradients of about ±(0.21, 0.26) and a ridge near 494.62 m. The model rounds the run to 6.05 m per side, the pitch to 1 in 3 and the ridge length to 13.9 m. The shifted July 2023 USDA NAIP view confirms the teal gable orientation and white main building roof. Both datasets are US public domain.
- Tony confirmed the two stories and carts underneath. The tee-side ground is about 487.8 m and the patio about 490.1 m. The upper floor at 490.2 m is inferred. The three openings, timber posts, four parked carts, window banks and patio entrance are an interpretation. No signs or logos were added. Returns at 487.8 m and at cart-roof height inside the bays agree with open parking.
- Tony also described the upstairs deck with a door. The lidar shows it on the north-west end: a level floor at 490.33 m, 8.9 m long, ending 7.83 m from the pivot, with rail returns 0.7 to 0.85 m above it. The ground falls from 490.0 m at its hill end to 488.3 m at the first-tee end, so that end hangs about 2 m above the slope. Returns under the eaves put the end walls about 6.05 m from the pivot, so the walls and `teal_bays.csv` moved in by 0.37 m. The double door's place in the wall, the posts, boards, pickets and two steps are guesses.
- The [club photos](https://www.ellensburggolfclub.com/) show a cart but did not confirm the exterior elevations. Wall finishes, window and door layouts, roof accessories, benches, cart bodies, colours, damage and parking angles are estimates or artistic choices. Tony marked the spot on 7. Both lot positions are approximate. All geometry and procedural textures are original under the [repo licence](../LICENSE). No photos are used as textures.
- Blender inspection only. Unity import, final ground contact, GSPro appearance, ball interaction and 4K performance remain untested.

## Rebuild or inspect

Run at the repository root with Blender 5.1.2. The build command replaces the ten FBXs, four 1024 px PNGs and both CSVs. Use build-buildings to replace just the four building FBXs and bay footprint. Use check to inspect an existing export. An optional last argument renders every reimported FBX into that directory.

```sh
blender -b --factory-startup --python-exit-code 1 -P models/course_props.py -- build-buildings
blender -b --factory-startup --python-exit-code 1 -P models/course_props.py -- check /tmp/course-props-review
```

The generator uses Blender's bundled FBX exporter and NumPy. The check opens each file in an empty scene, verifies axes, units, pivot, UV and texture resolution, mesh bounds, survey corners, nonzero triangle areas and budgets. The FBX files are the handoff for Blender 4.3.2 and Unity. The reimport check casts rays through each opening and against all four parked carts and the slab. The studio floor for the main building hides most of the foundation to illustrate the exposed course side.
