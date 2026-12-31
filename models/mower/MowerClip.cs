// Put this in an Editor folder. Select the MowerGuy object in the scene, then Tools > Ellensburg > Mower route.
// It reads handoff/mower_route_*.csv, saves a looping legacy AnimationClip and adds an Animation component to play it.
// Nothing here has to ship with the course: the clip and the Animation component are built into Unity.
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using UnityEditor;
using UnityEngine;

public static class MowerClip
{
    [MenuItem("Tools/Ellensburg/Mower route")]
    static void Build()
    {
        GameObject mower = Selection.activeGameObject;
        if (mower == null) { Debug.LogError("Select the MowerGuy object first."); return; }
        string file = EditorUtility.OpenFilePanel("Mower route", "", "csv");
        if (file == "") return;

        string[] lines = File.ReadAllLines(file);
        var rows = new List<float[]>();
        for (int i = 1; i < lines.Length; i++)
        {
            if (lines[i].Trim() == "") continue;
            string[] s = lines[i].Split(',');
            var r = new float[s.Length];
            for (int k = 0; k < s.Length; k++) r[k] = float.Parse(s[k], CultureInfo.InvariantCulture);
            rows.Add(r);
        }

        var clip = new AnimationClip { legacy = true, frameRate = 10, wrapMode = WrapMode.Loop };
        string[] pos = { "x", "y", "z" }, rot = { "x", "y", "z", "w" };
        for (int k = 0; k < 3; k++) clip.SetCurve("", typeof(Transform), "localPosition." + pos[k], Curve(rows, k + 1));
        for (int k = 0; k < 4; k++) clip.SetCurve("", typeof(Transform), "localRotation." + rot[k], Curve(rows, k + 4));

        // Wheels turn by the distance driven. Their radius comes from the mesh.
        foreach (Transform wheel in mower.GetComponentsInChildren<Transform>(true))
        {
            MeshFilter mesh = wheel.GetComponentInChildren<MeshFilter>(true);
            if (!wheel.name.StartsWith("Wheel_") || wheel.parent.name.StartsWith("Wheel_") || mesh == null) continue;
            float radius = mesh.sharedMesh.bounds.extents.y * mesh.transform.lossyScale.y;
            var turned = new List<float[]>();
            foreach (float[] r in rows)
            {
                // Half angles run on past 180 degrees, so the four values stay continuous
                float half = r[8] / radius * 0.5f;
                turned.Add(new[] { r[0], Mathf.Sin(half), 0, 0, Mathf.Cos(half) });
            }
            string path = AnimationUtility.CalculateTransformPath(wheel, mower.transform);
            for (int k = 0; k < 4; k++) clip.SetCurve(path, typeof(Transform), "localRotation." + rot[k], Curve(turned, k + 1));
        }

        string save = AssetDatabase.GenerateUniqueAssetPath("Assets/" + Path.GetFileNameWithoutExtension(file) + ".anim");
        AssetDatabase.CreateAsset(clip, save);
        Animation player = mower.GetComponent<Animation>();
        if (player == null) player = mower.AddComponent<Animation>();
        player.clip = clip;
        player.AddClip(clip, clip.name);
        player.playAutomatically = true;
        player.cullingType = AnimationCullingType.AlwaysAnimate;
        mower.isStatic = false;
        EditorUtility.SetDirty(mower);
        Debug.Log(save + ": " + rows.Count + " steps, " + rows[rows.Count - 1][0] + " s");
    }

    // Straight lines between steps. Unity's default keys would ease in and out ten times a second.
    static AnimationCurve Curve(List<float[]> rows, int column)
    {
        var keys = new Keyframe[rows.Count];
        for (int i = 0; i < keys.Length; i++)
        {
            float before = i == 0 ? 0 : (rows[i][column] - rows[i - 1][column]) / (rows[i][0] - rows[i - 1][0]);
            float after = i == keys.Length - 1 ? 0 : (rows[i + 1][column] - rows[i][column]) / (rows[i + 1][0] - rows[i][0]);
            keys[i] = new Keyframe(rows[i][0], rows[i][column], before, after);
        }
        return new AnimationCurve(keys);
    }
}
