# Houses, power line, bridges and fence

Four FBX files in [surroundings](surroundings/), **already in position**. Nothing needs placing by hand.

| File | What | Triangles |
|---|---|---:|
| `buildings_near.fbx` | 46 buildings within 250 m of a tee, fairway or green | 40,472 |
| `buildings_far.fbx` | 36 more, out to the edge of the square | 8,968 |
| `power_line.fbx` | 13 poles and 5 wires beside Thorp Highway, 9 other poles | 7,932 |
| `bridges_and_fence.fbx` | Both canal bridges and the white rail fence | 3,524 |

## Putting them in Unity 2018.2

1. Copy the whole `surroundings` folder into the project, PNG files included. Scale factor 1, file units on.
2. Drag all four into the scene. Position X and Z are those of the south-west corner of the 1,400 m square (679878.31 E, 5209551.51 N). If that corner is 0, 0 in your scene, both are 0. No rotation, scale 1.
3. **Position Y = 0** in the build track's fitted scene, where Y = 0 is 457.663157545 m NAVD88. For any other zero, use 457.663157545 minus that height.
4. Check three spots (metres from the south-west corner):

   | Object | X | Y | Z |
   |---|---:|---:|---:|
   | `highway_pole_04` | 344.21 | 37.09 | 427.42 |
   | `canal_bridge_by_green_1_deck` | 661.74 | 29.12 | 276.94 |
   | `building_04` | 417.27 | 28.23 | 850.52 |

   All the others are in [positions.json](surroundings/positions.json). If the spots come out turned half way round or mirrored, tell us and we will export again.
5. Mark them static so the shared materials batch together.

Each building, pole, wire span and bridge deck is its own object, so one can be moved, hidden or swapped. The clubhouse and teal building are separate: see [COURSE_PROPS.md](COURSE_PROPS.md). Building 12, the real two-storey clubhouse, is left out here for that reason. Buildings farther than 250 m from play have simpler trim.

## Measured and guessed

- **Measured, 2019 lidar:** where each building stands, its outline, roof shape and heights (on a typical roof the raw points lie within 0.09 m of the model). The 13 highway poles, five wires and their sag. Bridge decks and the low side rails, about 0.4 m. Roof colours come from the aerial photos.
- **Rough:** big houses with many small gables are simplified. Buildings 13, 23, 65 and 75 miss by 0.4 to 0.7 m in the middle.
- **Partly measured:** chimneys. They stand where the lidar shows something small sticking up at least 0.6 m from a roof.
- **Guessed:** wall colours and boards, windows, doors, porches, shutters, garages, roof vents, crossarms on the 9 other poles, bridge timber, and the fence height (1.2 m). Which side a front door or garage is on is a guess too.
- **Guessed height:** names ending `_height_guessed` were built after the 2019 survey.
- **Left out:** wires between the 9 other poles. The lidar shows none, and we did not want to draw wires across a hole on a guess.
- **Not tested:** Unity, GSPro, frame rate. There are no colliders.

All shapes and textures are made by our own scripts under the [repo licence](../LICENSE). No photo is used as a texture. Sources: [data/SOURCES.md](../data/SOURCES.md).

## Rebuilding

```sh
python3 tools/model_data.py --survey survey     # measures roofs and wires, needs the survey files
blender -b --factory-startup --python-exit-code 1 --python tools/models.py -- --zero 457.663157545
blender -b --factory-startup --python-exit-code 1 --python tools/check_models.py
```
