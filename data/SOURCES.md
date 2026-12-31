# Data sources, licences and quality

Checked 2026-12-30. Download the survey files with `python3 tools/fetch_survey.py`.

| Data | Source | Date | Licence | Use |
|---|---|---|---|---|
| Lidar, main | USGS 3DEP `WA_EasternCascades_1_2019` | flown 2019-11-07 | US public domain | Ground, greens, bunkers, trees, buildings |
| Lidar, older | USGS 3DEP `WA_KittitasCounty_2011` | 2011 dataset | US public domain | Cross-check only |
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

The green figures use OpenStreetMap's green outlines, which are rough. Re-measure with our own traces.

## Holes 8 and 9

- Green 8 is 298 m2 and green 9 is 215 m2. Green 8 was traced separately on the 2021 and 2023 photos, and the outlines differ by 0.4 m.
- The fitted green and bunker heights were tested on about 12,000 survey points kept out of the fit: 68% within 1 cm, 95% within about 2 cm.
- Bunker floors are 0.22 m to 0.41 m below the turf around them.
- The lidar shows raised tee pads at the card distances for every tee on 8, 9, 17 and 18 except the hole 18 yellow. That one has no pad, is a guess, and is 2 yards short of the card.
- Which tee set uses which pad is worked out from distance. Nobody has confirmed it on site.
- Fairway 8 has a clear mown edge near the green. Further back its edge is estimated from where green turf turns dry. Fairway 9 is estimated.
- Pins are estimates at the flattest spots.

## Trees and surroundings near holes 8 and 9

- `handoff/trees.csv` has 130 trees and shrubs. Position, height and crown width are measured. Evergreen or broadleaf is worked out from how much lidar passed through the crown in November. The species is a guess for Ellensburg, except the blue spruce, which shows in the photo.
- Two rows are marked GONE: large crowns by the bridge were there in July 2021 and cleared by July 2023. Leave them out.
- The two very tall, thin objects (24 m and 20 m) are kept as trees. They narrow towards the top and have branches from the ground up, so they aren't poles. No power poles were found near holes 8 and 9.
- `handoff/surroundings.json` has 32 buildings within about 300 m, and the wires beside Thorp Highway, about 12 to 13 m up, next to hole 1.
- Five buildings went up after the 2019 survey. They are traced from the 2023 photo and have no measured height.
- Not done: fences, nets, the bridge deck height, tee signs, and the hills beyond the lidar we downloaded.

## Not good enough, or missing

- OpenStreetMap has the nine hole lines, fairways and greens. It has no tees, bunkers, water, paths or power lines.
- OpenStreetMap's hole lines are 12 to 27 yards shorter than the white tees on holes 2, 5, 6 and 8, so they don't start at those tees.
- The 2022 USGS wildfire lidar has no points over the course.
- The survey is from 2019. Anything rebuilt or cut down since then shows only in the newer photos.
- No newer public photo than July 2023 was found. A 2025 flight was not ruled out.
- Not published anywhere we found: green speed, firmness, mowing widths, tree species.
- 0.6 m photos show bunkers and mowing lines, but not tee markers or stakes.
