# The man on the mower

Tony's idea: a man mowing the fairway, so now and then you have to wait for him. He is made up, and so is his route.

| Route | Where | From the white tee | Loop |
|---|---|---:|---:|
| [mower_route_2.csv](../handoff/mower_route_2.csv) | Near edge of fairway 2, just past the canal and bridge | 80 yards | 130 s |
| [mower_route_7.csv](../handoff/mower_route_7.csv) | Across fairway 7 | 223 yards | 118 s |

In each loop he mows four stripes, stops on the line of play for 8 seconds, then parks in the rough at the side for 25 seconds, at least 24 m off the line. He is within 4 m of the line for about 25 seconds in all.

## Putting him in Unity 2018.2

1. Import `MowerGuy.fbx` (this folder's `mower/`). Put [MowerClip.cs](mower/MowerClip.cs) in an `Editor` folder.
2. Drag `MowerGuy` into the scene under an object at 0, 0, 0 with no rotation or scale. Select it, then **Tools > Ellensburg > Mower route**, and pick a CSV.
3. The script saves a looping clip and adds Unity's own Animation component. No script of ours has to ship in the course.
4. Add a box collider and a kinematic Rigidbody if the ball should bounce off him. Leave him non-static.
5. In play mode, check that the wheels roll forward and touch the ground.

The columns are seconds, position in the scene (Y = 0 is 457.663157545 m), rotation as a quaternion, and metres driven for the wheels.

**Checked:** the loop closes, he faces the way he travels within 2.5 degrees, stays at least 4 m from every tree centre, and clears every bunker, green, tee and ditch. **Not tested:** the script in Unity, and whether GSPro plays an animation or lets a ball hit him. If it doesn't, park him in the rough beside fairway 2, on the first row of the CSV.

Rebuild the routes with `python3 tools/mower_route.py`.
