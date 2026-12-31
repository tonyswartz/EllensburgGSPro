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
- The 2023 photo and the lidar line up to about one photo pixel (0.6 m). The 2019 and 2023 photos match each other.
- Median height inside the course outline: 1,576 ft.

The green figures use OpenStreetMap's green outlines, which are rough. Re-measure with our own traces.

## Not good enough, or missing

- OpenStreetMap has the nine hole lines, fairways and greens. It has no tees, bunkers, water, paths or power lines.
- OpenStreetMap's hole lines are 12 to 27 yards shorter than the white tees on holes 2, 5, 6 and 8, so they don't start at those tees.
- The 2022 USGS wildfire lidar has no points over the course.
- The survey is from 2019. Anything rebuilt or cut down since then shows only in the newer photos.
- No newer public photo than July 2023 was found. A 2025 flight was not ruled out.
- Not published anywhere we found: green speed, firmness, mowing widths, tree species.
- 0.6 m photos show bunkers and mowing lines, but not tee markers or stakes.
