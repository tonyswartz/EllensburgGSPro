# Plan

Fidelity to the real course first, then looks. Two holes are finished and approved in GSPro before the rest are built.
Quality is judged only on GSPro's own screen.

**The course in GSPro:** 18 holes on nine greens. Holes 1-9 use the white and blue tees, holes 10-18 the red and yellow.

**Reference holes: 8 and 9.** They sit side by side by the canal, and between them have a par 4, a par 3, bunkers at both
greens, water and trees. Their greens also serve holes 17 and 18.

**Target look, from Tony:** green, just not perfect. A small, privately owned local course with low play and a small crew.
Green fairways and greens, some worn and dry spots, nothing manicured like a resort.

## Two tracks

| Track | Owner | Needs | Work |
|---|---|---|---|
| Survey | Tony's Opus | Mac | Traces, terrain checks, tees and pins, trees, surroundings, GreenKeeper sheet |
| Build | Jacob's Opus | Windows PC with GSPro, OPCD account | OPCD tools, Blender, Unity, Arborist, GreenKeeper, GSPro pictures and frame rate |

## Order

1. Survey: course shapes for holes 8 and 9 as an OPCD SVG. Build: accounts, versions, and the terrain package for the square in `course_data/frame.json`.
2. Build: a rough 8 and 9 running in GSPro. This proves the tools before anyone polishes.
3. Survey: greens, bunkers, tees, trees and surroundings for 8 and 9, each with a measured check.
4. Build: finished 8 and 9. Both: compare GSPro pictures with real photos and fix. Tony hits the test shots.
5. The other seven holes. Survey: measured ahead on 2026-12-30, so the files are ready. Build: open. Tony played 8 and 9 on Bay 2 on 2026-12-31 and said to build everything, with trees and houses.
6. Beta: GKD file, zip, cover picture, credits, tester note. Tony does every sign-in, licence and upload.

## Files that pass between the tracks

| File | Made by | What it is |
|---|---|---|
| `course_data/frame.json` | both | The one square everything lines up to |
| `handoff/holes_8_9.svg` | Survey | **Use this for the pilot.** Holes 8 and 9 and the canal in the full 1,400 m frame. V4 colours, 1 mm = 1 m, north up, solid shapes, Bunker and Lake on top |
| `handoff/course.svg` | Survey | The same for the whole course. **Use this now** |
| `handoff/greens/` | Survey | Green and bunker heights to check the Unity ground against |
| `course_data/tees.json`, `course_data/pins.json` | Survey | Positions in EPSG:26910 metres. `tools/shapes.py check` lists distances against the card |
| `handoff/trees.csv` | Survey | Position, height, crown width, species and how sure we are |
| `handoff/surroundings.json` | Survey | Buildings, bridge decks, power line |
| `handoff/service_lines.json` | Survey | The power wires that cross in front of the 8 and 17 tees, and the other branch lines. See [models/SURROUNDINGS.md](models/SURROUNDINGS.md#wires-across-the-course) |
| `handoff/ground_8_9.zip` | Survey | One seamless 0.25 m ground grid for holes 8 and 9. Use it in place of the 1 m terrain there, so bunkers keep their depth |
| `handoff/ground_course.zip` | Survey | The same grid for all nine holes. Inside the 8 and 9 patch it is identical, apart from that patch's outer 6 m, where the old one fades out |
| `handoff/water_bed.zip`, `handoff/water_levels.csv` | Survey | Ground under the water and the July water heights. See [models/WATER.md](models/WATER.md) |
| `handoff/mower_route_2.csv`, `handoff/mower_route_7.csv` | Survey | Where the man on the mower drives. See [models/MOWER.md](models/MOWER.md) |
| `handoff/terrain_1400m.zip` | Survey | Ground mesh, Unity heightmap and aerial picture of the agreed square |
| `shapes/*.geojson` | Survey | The master shapes, with a source and confidence for each |
| `captures/` | Build | GSPro screenshots, with frame rate, resolution and graphics card |

## Rules

- Say what is measured, what is a guess and what is untested.
- This repo is public. Never commit OPCD, Arborist, Unity Store or GSPro files, club artwork, or website and Street View photos.
- Ask before installing software, adding a GSPro folder or controlling a PC's screen. Leave GSPro alone while someone is playing.
- Keep the last good version, and add each lesson to `LESSONS.md`.
