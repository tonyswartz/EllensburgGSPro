# Lessons

- 2026-12-30: The first version of this repo called sample GPS tracks "confirmed" course data. Check a number against its source before labelling it.
- 2026-12-30: The USGS tile server was very slow. The public cloud copy gives just the course area in under a minute.
- 2026-12-30: Aerial photos and lidar can disagree by a metre in one place even when they look aligned overall. Measure the shift locally before tracing.
- 2026-12-30: Compare every tree and building with the newest photo. Since the 2019 lidar, two big crowns by hole 9 have gone and five buildings have gone up.
- 2026-12-30: Shifting an image grid with `np.roll` wraps round to the far edge and invented trees there. Keep the border empty, and check results against a second picture of the same data.
- 2026-12-30: An automatic green outline followed a tree's shadow. Look at every outline close up on at least two photos.
