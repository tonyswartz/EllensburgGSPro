# Far hills

[FarHills.fbx](far_hills/FarHills.fbx) is the real land around the valley, from the edge of the Unity terrain out to 95 km. It puts the ridges on the skyline: Manastash Ridge to the south-west, the valley's north rim, and the snowy Stuart Range to the north-west.

It is pulled in so its farthest point is 9.5 km away. From the middle of the course every ridge keeps its real direction and height in the sky. 174,686 triangles in four parts, one per quarter of the compass. Parts of the land that can't be seen from the course are left out.

## Putting it in Unity 2018.2

1. Copy the whole `far_hills` folder in, JPG files included. Scale factor 1, file units on.
2. Position 0, 0, 0 in the build track's scene, no rotation, like the [surroundings](SURROUNDINGS.md).
3. Set each JPG to Max Size 4096 and Wrap Mode Clamp. Use the Standard shader with Metallic 0 and Smoothness 0. Turn off cast and receive shadows. No collider.
4. The camera must draw to at least 10 km. If GSPro stops sooner, tell us the distance and we will pull the hills in closer.
5. Distance haze is already painted into the pictures, so scene fog should skip this object or be light at 2 to 9 km.

The inner edge starts 1.5 km out, 25 m under the ground. It comes up to 5 m below the real ground where the 3,332 m terrain square ends, then meets the real ground by 2.4 km. Check that seam from high camera views.

## The mountains on hole 4

Looking from the tees to the fairway, the far mountains run from about 312 to 346 degrees and stand 1 to 2 degrees high. Mount Stuart is right of the green's line, at about 335 degrees.

They only show where the trees let them. From the 4 tees the lidar trees along that line stand about 5 to 6 degrees high, and higher to the right. The surest view is a narrow gap left of the fairway, near 288 to 290 degrees, where Manastash Ridge shows. So keep real gaps between crowns there, and don't let scene fog wash the ridges out.

## Measured and guessed

- **Measured:** the shape, from USGS heights. From the 2, 3, 4, 8 and 9 white tees, the model's skyline is within 0.35 degrees of the USGS one in 95% of directions. The real ridges stand up to about 4 degrees high.
- **From photos:** colours, from USDA NAIP summer aerial photos. Patches of snow on the high peaks are whatever was there on the day.
- **Chosen by eye:** the amount of haze, set for a clear day so the Stuart Range, 53 km off, keeps its shape and snow.
- **Not tested:** Unity, GSPro and frame rate.

Rebuild with `python3 tools/far_hills.py`. Sources: [data/SOURCES.md](../data/SOURCES.md).
