# Data sources, licences and quality

Checked 2026-12-30. Download the survey files with `python3 tools/fetch_survey.py`.

| Data | Source | Date | Licence | Use |
|---|---|---|---|---|
| Lidar, main | USGS 3DEP `WA_EasternCascades_1_2019` | flown 2019-11-07 | US public domain | Ground, greens, bunkers, trees, buildings |
| Lidar, older | USGS 3DEP `WA_KittitasCounty_2011` | 2011 dataset | US public domain | Cross-check only |
| Ground model for the whole square | USGS 1 m DEM, project `WA_EasternCascades_2019_B19`, made from the same flight | 2019-11 | US public domain | `tools/terrain.py`, river and ponds |
| Aerial photos | USDA NAIP, 0.6 m, four bands | 2023-07-11 (also 2021, 2019, 2017) | US public domain | Tracing, ground colour |
| First outlines | OpenStreetMap | read 2026-12-30 | ODbL, credit "© OpenStreetMap contributors" | Checking only. We trace our own from the photos |
| Scorecard | [Club website](https://www.ellensburggolfclub.com/) | printed 06/2025 | Facts only. The card's artwork is not ours | Pars, tees, handicaps, ratings, local rules |

## Measured

- Ground points on the greens: median 13 to 17 per square metre on all nine, with no empty 1 m cells. Fairways: 15.
- Point-to-point roughness of a 0.5 m grid on the greens: about half a centimetre.
- Tilt across whole greens: 1.4% (hole 6) to 3.6% (holes 2 and 4). Height range within a green: 0.30 m to 0.77 m.
- The 2019 and 2011 surveys differ by 2 cm on the fairways (median).
- Height at 47.0190, -120.6250: 1,589.91 ft here, 1,589.94 ft from the USGS elevation service.
- The photos sit slightly off the lidar, so they are moved to meet it: 2023 by 0.65 m east and 0.45 m south, 2021 by 0.85 m east and 0.75 m south, 2019 by 0.65 m east. Measured in six areas. The lidar position is the master.
- Median height inside the course outline: 1,576 ft.

The tilt and height-range figures above use OpenStreetMap's rough green outlines. `tools/ground.py` prints the figures for our own traces.

## Holes 8 and 9

- Green 8 is 298 m2 and green 9 is 215 m2. Green 8 was traced separately on the 2021 and 2023 photos, and the outlines differ by 0.4 m.
- The fitted green and bunker heights were tested on about 12,000 survey points kept out of the fit: 68% within 1 cm, 95% within about 2 cm.
- Bunker floors are 0.22 m to 0.41 m below the turf around them.
- The lidar shows raised tee pads at the card distances for every tee on 8, 9, 17 and 18 except the hole 18 yellow. That one has no pad and is 2 yards short of the card. It was placed by distance, and Tony thinks it is right.
- Which tee set uses which pad is worked out from distance. Nobody has confirmed it on site.
- Fairway 8 has a clear mown edge near the green. Further back its edge is estimated from where green turf turns dry. Fairway 9 is estimated.
- Pins are estimates at the flattest spots.

## Holes 1 to 7, which are also 10 to 16

- Every green, bunker and tee was drawn from the photos and lidar, then laid over the 2019 and 2023 photos and looked at. Greens 3, 4 and 6 have tree shade in some photos, so they were traced by eye from the clear ones.
- The bunker pits in the lidar match the sand in the photos. Floors are 0.06 m to 0.45 m below the turf around them. The shallowest are the small pots on holes 1 and 2.
- All green and bunker heights, on every hole, were tested on survey points kept out of the fit: 68% within about 1 cm, 95% within about 2 cm (3 cm at the practice green).
- Fairway edges you can see in the photos: hole 1 left, hole 3 apart from its west end, hole 4 left. The rest are estimated from colour and mowing stripes. Holes 2, 5 and 7 are the weakest.
- Path lines on every hole were redone on 2026-12-30. The first ones were traced by eye and sat 0.5 to 2 m off in places, up to about 2.5 m at the hole 9 bridge. They are now snapped to the dark strip each path leaves in the 2019 lidar brightness, and were looked at on the 2023 photo. In the open most sit within about 0.2 m of its middle, the gravel lane within about 1 m. Under trees they are less sure. Six lines have no clear strip and are traced from the photo: the confidence field on each shape says which.
- Both canal bridges were redrawn from the lidar heights of the deck. The one by hole 9 had been about 2 m too far north. Its deck height is now 487.00 m, from 378 points.
- The paths are gravel (Tony, on issue 2, 2026-12-30). They keep OPCD's Concrete colour and `concrete_*` names in the SVG, and get a gravel material in the build. The cart tracks are worn grass and are not in the SVG.
- The ground around the clubhouse was traced on 2026-12-31 after Tony said most of it is gravel (`shapes/clubhouse.geojson`): cart lot, patio, car park and a dark strip that is only in the 2023 photo. Edges were drawn by eye on the 2021 and 2023 photos and are good to about a metre. The photos can't tell gravel from worn asphalt in the car park. The patio is paler and is probably concrete.
- The rough in the SVG is a 25 m band around everything in play, carried up to the water. That is a choice, not a survey: no rough line shows in the photos.

### Tees

Distances are straight lines from the tee to the middle of the green. 29 of the 36 are within 1.5 yards of the card. That alone proves little, because each tee was placed on its pad at the best-fitting spot. The evidence is that a raised pad or level ground lies at the right distance.

| Tee | Straight line | Card | Why |
|---|---|---|---|
| 3 white | 427 | 436 | Hole bends. The card may follow the bend |
| 15 red | 535 | 545 | Hole bends. Measured around the bend it is about 547 |
| 6 white | 455 | 459 | Same bend |
| 7 white | 492 | 486 | Front of the only pad there. It was being dug up in July 2023 |
| 13 yellow | 311 | 307 | Pad was bare soil in July 2023 |
| 18 yellow | 114 | 116 | No pad. Tony thinks it is right |
| 11 yellow | 333 | 335 | Back edge of the level ground |

**Guesses that need someone who knows the course:** 12 red (no pad found, in the open beside fairway 2), 11 red (level ground under trees by the road), 5 blue (no pad) and 3 blue (no pad, a worn spot in the 2021 photo). 13 red and the 7 blue and 16 red pad are clear in the lidar but hidden by trees in every photo.

The hole 4 back tees and the 7 white tee were cleared or rebuilt after the 2019 lidar, so their heights there may be out of date.

## Water

- The canal, the Yakima River and two ponds come from the lidar and match the photos. Outlines are for the November 2019 water level. Summer may be higher.
- July levels are estimated from the 2021 and 2023 photos: about 0.45 m higher in the canal beside the course and 0.2 m in the river. See [models/WATER.md](../models/WATER.md).
- Canal water falls from about 485.8 m to 485.1 m beside the course. Its outline is broken where the lidar shows a structure, such as the gate below the hole 1 bridge.
- Five ditches are drawn as lines with a made-up 1.5 m width. Whether they hold water in summer is not known, so they are left out of the SVG.

## Trees and surroundings

- `handoff/trees.csv` covers the whole course and the woods around it: 1,930 trees and shrubs. `to_play_m` is the distance to the nearest tee, fairway, bunker or green. Position, height and crown width are measured. In the woods, crowns that touch may be split or joined wrongly.
- Evergreen or broadleaf is worked out from how much lidar passed through the crown in November. The species is a guess for Ellensburg, except the blue spruce by hole 8.
- **The first list for holes 8 and 9 had six trees that don't exist.** The program wrapped around the edge of its window and made ghosts. That is fixed. Use the current file.
- 19 rows are marked GONE: trees and brush in the lidar that a later photo shows removed. Most are by hole 9, by the 7 white and 13 red and yellow tees, right of hole 4, and beside the highway on hole 1.
- Seven rows are marked PART OF: limbs, or bits of a crown under the power wires, that belong to the tree named there. 22 are marked NOT A TREE: power poles, highway wires, parked golf carts and small objects. Leave out all rows starting with these three marks, which are in the `species_guess` column. That leaves 1,882 of 1,930, and 516 of them are within 30 m of play.
- On 2026-12-31 every row within 30 m of play was looked at on the 2021 and 2023 photos. Farther out, only rows that are sparse like a wire or pole, or that lost their green since 2019, were looked at. Tree ids stay the same from now on.
- A dense broadleaf that still had its leaves in November 2019 looks like an evergreen to the lidar. Evergreens wider than 0.8 of their height are now marked `unsure`. Five by the 8 rear tee and the 9 tees are marked broadleaf because they are round and leafy in the photos.
- A few rows say "may be a pole or post".
- `handoff/surroundings.json` has 76 measured buildings with roof outlines, and the clubhouse drawn by hand from the lidar roof and the photo. The first file had the clubhouse at a wrong angle. It is dug in: the flat roof is at 493.0 m, about 0.5 m above the car park and 3 m above the ground on the course side. Outlines have rounded corners because they come from a 0.5 m grid. Seven more buildings are traced from the photo, six of them built after the lidar.
- It also has the wires beside Thorp Highway, 12 single power poles, both bridge decks, one rail fence traced by eye from the photo, and the spots for the old golf carts Tony asked for. Carts are parked in the clubhouse lot in every photo from 2017 to 2023. Tony marked the hole 7 cart spot on the photo.
- `handoff/service_lines.json` has the branch power lines inside the course, measured from the raw 2019 lidar (`tools/service_lines.py`): 11 poles, 26 wires with sag, and how many points each wire was fitted to. Two wires had no points of their own and were carried on from the next span; they are marked 0. OpenStreetMap has no power lines here. Google Earth and Street View were only looked at, to see that the line still stands. Nothing was traced from them.
- Not done: other fences, nets, tee signs, the out-of-bounds line, and the hills beyond the square. No nets show in the lidar or photos.

## Terrain package

- `handoff/ground_8_9.zip` is a 0.25 m ground grid for holes 8 and 9, fitted to the raw 2019 lidar points (`tools/detail.py`). In the bunkers 95% of raw points lie within 2.8 to 3.8 cm of it, against 9.5 to 17 cm for the 1 m model. On the greens it is 1.5 cm against 2.1 to 2.5 cm. Those points were also used in the fit; the held-out test on the same method is above. It uses the 1 m model on the water and its banks, and joins it at the edge within 1.5 cm.
- `handoff/ground_course.zip` is the same for all nine holes. Compared with 8.75 million raw points, 95% lie within 2.2 cm. Worst bunker 4.3 cm (3 front right), worst green 1.6 cm, worst tee 2.7 cm (15 red). Those points were also used in the fit.
- The 7 white, 13 yellow and hole 4 back tees show fresh bare ground in 2023, so their real heights may differ from this 2019 ground.
- `handoff/terrain_1400m.zip` has a ground mesh for Blender, a Unity heightmap and an aerial picture of the 1,400 m square agreed with the build track.
- The ground was checked against about 200,000 raw survey points on the course: 68% within 2 cm, 95% within 7 cm. The larger misses are on banks and bunker lips, so use `handoff/greens/` there.
- Nobody has opened it in Blender or Unity yet. OPCD supplies the real terrain. This is for lining shapes up, and as a fallback.

## Not good enough, or missing

- OpenStreetMap has the nine hole lines, fairways and greens. It has no tees, bunkers, water, paths or power lines.
- OpenStreetMap's hole lines are 12 to 27 yards shorter than the white tees on holes 2, 5, 6 and 8, so they don't start at those tees.
- The 2022 USGS wildfire lidar has no points over the course.
- The survey is from 2019. Anything rebuilt or cut down since then shows only in the newer photos.
- No newer public photo than July 2023 was found. A 2025 flight was not ruled out.
- Not published anywhere we found: green speed, firmness, mowing widths, tree species.
- 0.6 m photos show bunkers and mowing lines, but not tee markers or stakes.

## Far hills

- Heights: USGS 3DEP 1/3 arc-second elevation, tiles n47 and n48, w120 to w122, read on 2026-12-31. US public domain.
- Colours: USDA NAIP aerial photos through the USGS National Map image service (`USGSNAIPImagery`), read on 2026-12-31. US public domain. Credit: USGS and USDA.
- `tools/far_hills.py` turns both into `models/far_hills/`. See [models/FAR_HILLS.md](../models/FAR_HILLS.md).
