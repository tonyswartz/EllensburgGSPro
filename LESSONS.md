# Lessons

- 2026-12-30: The first version of this repo called sample GPS tracks "confirmed" course data. Check a number against its source before labelling it.
- 2026-12-30: The USGS tile server was very slow. The public cloud copy gives just the course area in under a minute.
- 2026-12-30: Aerial photos and lidar can disagree by a metre in one place even when they look aligned overall. Measure the shift locally before tracing.
- 2026-12-30: Compare every tree and building with the newest photo. Since the 2019 lidar, two big crowns by hole 9 have gone and five buildings have gone up.
- 2026-12-30: Shifting an image grid with `np.roll` wraps round to the far edge and invented trees there. Keep the border empty, and check results against a second picture of the same data.
- 2026-12-30: An automatic green outline followed a tree's shadow. Look at every outline close up on at least two photos.
- 2026-12-30: Paths were labelled "measured" but had only been traced by eye, and were up to 2.5 m off. Lay every traced line over the lidar brightness before calling it measured.
- 2026-12-30: When two photo tiles overlap, the blank edge of one can paint over the other. Tell gdal that 0 means no data, and look at the finished picture.
- 2026-12-30: V4 gives Bunker and Lake an 18 cm inset that fails on sharp corners. `tools/shapes.py svg` rounds them and checks that the inset survives.
- 2026-12-31: A 1 m ground model fits the greens but makes bunkers up to 20 cm too shallow. A terrain needs samples about every 0.35 m to keep them: 0.7 m is passable, 1.4 m is no better than the 1 m model.
- 2026-12-31: OPCD's converter ignores a colour set on an SVG layer and turns those shapes into Rough. Put the colour on every path, and check the surface types after converting, not just the outlines.
- 2026-12-31: Look at each tree on the newest photo before planting it. The tree picked to go first on hole 9 had been cut down, and the first look missed it.
- 2026-12-31: Power poles and wires pass a "tall and slim" tree test. Check how much of the height is filled: a wire has returns only at the top.
- 2026-12-31: Heights measured from filled-in ground go wrong on a building dug into a bank. Half the clubhouse was missed that way. Lay every building outline over the photo.
- 2026-12-31: The automatic rectangle for the teal building stops short of the actual eaves on the bank. Fit both raw roof planes and use absolute elevations for placement. See [the model measurements](models/COURSE_PROPS.md).
- 2026-12-31: Look at the raw points before guessing. The highway wires were first noted as "wires at about 13 m", but the lidar holds all 13 poles, 5 wires and their sag.
- 2026-12-31: Export every FBX with Blender's usual axis header (`-Z` forward, `Y` up) and turn the mesh instead. Blender's importer hides a wrong turn, so check the numbers in the file, then stand all the models together over the aerial photo.
- 2026-12-31: Tony identified the teal-roofed building as the two-story clubhouse with carts below. The terrain grid interpolates through that space. Check a bank against both floor elevations and leave room for open bays. See [placement and bay clearance](models/COURSE_PROPS.md#clear-the-cart-bays-in-the-terrain).
