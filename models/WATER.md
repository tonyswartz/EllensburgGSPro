# Water, and the roll-off on hole 4

## Why the canal can look empty

The November 2019 lidar can't see through water, so every ground file here stops at the water's surface. Water laid at that height is buried in the ground. Two files fix that:

- [Water.fbx](water/Water.fbx): surfaces for the canal, the Yakima River and two ponds, at the July level, already in position. 6,704 triangles in seven pieces.
- [water_bed.zip](../handoff/water_bed.zip): a 1 m grid of the ground under the water, empty (-9999) everywhere else. NAVD88 metres, same 1,400 m square.

## Putting it in Unity 2018.2

1. Lower the ground first: wherever `water_bed.asc` has a value, use the lower of that and your ground. Blend between cells, or the shore gets 1 m teeth.
2. Drop `Water.fbx` in at position 0, 0, 0, no rotation, like the [surroundings](SURROUNDINGS.md). It replaces the water surfaces from your conversion. It reaches 1.5 to 4 m under the banks on purpose, so the ground cuts the shoreline.
3. Check three spots (metres from the south-west corner):

   | Water | X | Y | Z |
   |---|---:|---:|---:|
   | Canal at the bridge by green 1 | 671.5 | 28.03 | 276.5 |
   | Canal beside green 9 | 476.5 | 28.23 | 485.5 |
   | River behind green 4 | 881.5 | 18.48 | 1008.5 |

   More are in [water_levels.csv](../handoff/water_levels.csv).
4. Give it your own water material, keeping the Lake hazard. The July photos show the canal dark green-teal, about RGB 46, 62, 61 to 75, 91, 85. It needs sky reflection, or it reads as mud. UVs are in tens of metres.

The canal is now about 0.45 m higher than before, so bridge clearance drops by about that much.

## The spot to roll off into the river on 4

The green sits about 3 m above the river, and the bank starts 5 to 10 m past the back edge. `ground_course.zip` already has that bank, within 2.3 cm for 95% of the raw points. What was missing is short grass to roll on. [course.svg](../handoff/course.svg) has a new `semi_rough` layer (#36B74D) with two pieces, the only change in that file:

- **Behind the green:** 8 to 9 m wide, down to the water. This is the main one.
- **Right of the green:** a worn gap about 5 m wide between the trees.

Keep both clear of shrubs, tall grass and invisible colliders, and keep the bank's real slope. A ball needs some pace: the ground is nearly level until the edge, then drops at about 25 degrees. If Semi Rough holds the ball on the bank, switch these two to Fairway.

## Measured and guessed

- **Measured:** the November 2019 water height, the banks, and the gaps between tree crowns.
- **Estimated:** the July level, from where water meets open bank in the 2021 and 2023 photos. The canal beside the course reads about 0.5 m above November in both years (used: 0.45 m), farther upstream 0.1 to 0.25 m (used: 0.3 m, so the water never runs uphill), and the river about 0.2 m. Call it good to 0.2 m.
- **Guessed:** all depths, 1.2 to 1.5 m at the deepest.
- **Chosen for play (Tony's request):** the outline of the two roll-offs and the short grass down the bank.
- **Not tested:** Unity, GSPro, and how a ball rolls there.

Rebuild with `python3 tools/water.py`. `--check` prints the July readings.
