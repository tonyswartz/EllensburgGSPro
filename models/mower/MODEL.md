# Riding mower and groundskeeper

Import [MowerGuy.fbx](MowerGuy.fbx) with [EG_Mower.png](EG_Mower.png) alongside it. Use file units, scale 1 and imported normals. Use one opaque Standard material shared across all ten meshes, with a white tint, the 1024 × 1024 sRGB atlas in Albedo, metallic 0 and smoothness about 0.24. The atlas reuses swatches, so keep the model out of lightmap baking.

The single MowerGuy root is at ground height halfway between the axles. It faces Unity +Z. At full detail the model measures 1.899 m long, 1.290 m wide across the deck and chute, and 1.695 m to the cap. The proportions, wear and rider are invented. The geometry and procedural texture are original work under the [repository licence](../../LICENSE).

## Wheel transforms in Unity metres

| Direct child | X | Y | Z | Radius |
|---|---:|---:|---:|---:|
| Wheel_FL | −0.352 | 0.190 | +0.575 | 0.190 |
| Wheel_FR | +0.352 | 0.190 | +0.575 | 0.190 |
| Wheel_RL | −0.371 | 0.270 | −0.575 | 0.270 |
| Wheel_RR | +0.371 | 0.270 | −0.575 | 0.270 |

Left and right are from the seat. Rotate these four transforms about local X. Each pivot owns both versions of its wheel at zero offset. The [route tool](MowerClip.cs) reads the wheel mesh's Y half-extent for the radius. The FBX contains no animation or colliders.

Verify there is one LOD Group on the root. Assign Tractor_LOD0 and all four wheel renderers ending in _LOD0 to the near level (21,432 triangles). Assign the five _LOD1 renderers to the far level (3,632 triangles). Only one set should be visible at a time. Start with a 10% screen-height transition and keep the far level visible from the tee. Retain the pivot hierarchy. Follow [the route instructions](../MOWER.md) separately.

## Blender 5.1.2 checks

Run from the repository root. The build command rewrites the FBX and PNG. Check reads the existing export. An optional output directory produces front, side, angled, low-detail and 60 m renders. The small green ground plane in previews is outside the FBX.

```sh
blender -b --factory-startup --python-exit-code 1 -P models/mower/build.py -- build
blender -b --factory-startup --python-exit-code 1 -P models/mower/build.py -- check /tmp/mower-review
```

The script inspects raw FBX axes, units, transforms and mesh radii before Blender reimport. It checks names, parents, triangle counts, material lookup, dimensions and rolling contact over a full turn in 48 steps. The allowed ground deviation is 2 mm near and 10 mm far for the polygonal tires. Unity import, GSPro motion and frame rate still need verification on the Windows build.
