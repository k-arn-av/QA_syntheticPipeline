using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

public class DroneDatasetCapture : MonoBehaviour
{
    [Header("References")]
    public Camera captureCamera;
    public BoxCollider fieldBounds;
    public Transform plantsRoot;

    [Header("Flight")]
    public float altitude = 7f;     // ✅ was 12f (lower = sharper)
    public float gridStep = 5f;     // ✅ was 10f (denser sampling)
    public float moveSpeed = 8f;
    public float settleTime = 0.25f;

    [Header("Capture")]
    public int imageWidth = 2048;   // ✅ was 640
    public int imageHeight = 2048;  // ✅ was 640
    public string datasetFolderName = "ramie_dataset";
    public bool startOnPlay = false;

    [Header("YOLO Filter")]
    public float minBoxAreaNorm = 0.0005f;

    string rootPath;
    string imagePath;
    string labelPath;
    int frameIndex = 0;

    DroneMovementScript movement;

    void Start()
    {
        movement = GetComponent<DroneMovementScript>();

        rootPath = Path.Combine(Application.dataPath, "Snapshots", datasetFolderName);
        imagePath = Path.Combine(rootPath, "images");
        labelPath = Path.Combine(rootPath, "labels");

        Directory.CreateDirectory(imagePath);
        Directory.CreateDirectory(labelPath);

        Debug.Log("📂 Dataset saving to: " + rootPath);

        if (startOnPlay)
            StartCoroutine(CaptureRun());
    }

    [ContextMenu("Start Capture Run")]
    public void StartCaptureRun()
    {
        StartCoroutine(CaptureRun());
    }

    IEnumerator CaptureRun()
    {
        if (movement) movement.EnableAutopilot();

        Bounds b = fieldBounds.bounds;

        for (float x = b.min.x; x <= b.max.x; x += gridStep)
        {
            for (float z = b.min.z; z <= b.max.z; z += gridStep)
            {
                Vector3 target = new Vector3(x, altitude, z);
                yield return MoveTo(target);

                yield return new WaitForSeconds(settleTime);
                CaptureFrame();
            }
        }

        if (movement) movement.DisableAutopilot();

        Debug.Log("✅ Capture complete. Frames: " + frameIndex);
    }

    IEnumerator MoveTo(Vector3 target)
    {
        while (Vector3.Distance(transform.position, target) > 0.1f)
        {
            transform.position = Vector3.MoveTowards(
                transform.position,
                target,
                moveSpeed * Time.deltaTime
            );
            yield return null;
        }
    }

    void CaptureFrame()
    {
        RenderTexture rt = new RenderTexture(imageWidth, imageHeight, 24, RenderTextureFormat.ARGB32);
        rt.antiAliasing = 1; // keep sharp (higher can smooth/blur edges)
        rt.Create();

        captureCamera.targetTexture = rt;

        Texture2D tex = new Texture2D(imageWidth, imageHeight, TextureFormat.RGB24, false);

        captureCamera.Render();
        RenderTexture.active = rt;

        tex.ReadPixels(new Rect(0, 0, imageWidth, imageHeight), 0, 0);
        tex.Apply(false, false);

        string imgFile = Path.Combine(imagePath, $"img_{frameIndex:00000}.png");
        File.WriteAllBytes(imgFile, tex.EncodeToPNG());

        string labelFile = Path.Combine(labelPath, $"img_{frameIndex:00000}.txt");
        File.WriteAllText(labelFile, GenerateYoloLabels());

        captureCamera.targetTexture = null;
        RenderTexture.active = null;

        Destroy(tex);
        rt.Release();
        Destroy(rt);

        frameIndex++;
    }

string GenerateYoloLabels()
    {
        List<string> lines = new List<string>();

        foreach (Transform plant in plantsRoot)
        {
            Renderer r = plant.GetComponentInChildren<Renderer>();
            if (!r) continue;

            Bounds bb = r.bounds;
            Vector3 c = bb.center;
            Vector3 e = bb.extents;

            // Project all 8 corners of the 3D bounding box
            Vector3[] corners = new Vector3[8]
            {
                new Vector3(c.x - e.x, c.y - e.y, c.z - e.z),
                new Vector3(c.x + e.x, c.y - e.y, c.z - e.z),
                new Vector3(c.x - e.x, c.y + e.y, c.z - e.z),
                new Vector3(c.x + e.x, c.y + e.y, c.z - e.z),
                new Vector3(c.x - e.x, c.y - e.y, c.z + e.z),
                new Vector3(c.x + e.x, c.y - e.y, c.z + e.z),
                new Vector3(c.x - e.x, c.y + e.y, c.z + e.z),
                new Vector3(c.x + e.x, c.y + e.y, c.z + e.z),
            };

            float minX = float.PositiveInfinity, maxX = float.NegativeInfinity;
            float minY = float.PositiveInfinity, maxY = float.NegativeInfinity;
            bool anyInFront = false;

            for (int i = 0; i < 8; i++)
            {
                Vector3 vp = captureCamera.WorldToViewportPoint(corners[i]);
                if (vp.z > 0f) anyInFront = true;
                if (vp.x < minX) minX = vp.x;
                if (vp.x > maxX) maxX = vp.x;
                if (vp.y < minY) minY = vp.y;
                if (vp.y > maxY) maxY = vp.y;
            }

            // Skip if behind camera or completely outside the [0, 1] viewport
            if (!anyInFront || maxX <= 0f || minX >= 1f || maxY <= 0f || minY >= 1f)
                continue;

            // Clamp partially visible boxes to the image frame
            float clampedMinX = Mathf.Clamp01(minX);
            float clampedMaxX = Mathf.Clamp01(maxX);
            float clampedMinY = Mathf.Clamp01(minY);
            float clampedMaxY = Mathf.Clamp01(maxY);

            float w = clampedMaxX - clampedMinX;
            float h = clampedMaxY - clampedMinY;

            if (w * h < minBoxAreaNorm) continue;

            float xCenter = (clampedMinX + clampedMaxX) * 0.5f;
            // Flip Y: Unity viewport (0=bottom) -> YOLO (0=top)
            float yCenter = 1f - ((clampedMinY + clampedMaxY) * 0.5f);

            int classId = plant.name.Contains("BlackSpot") ? 1 : 0;

            lines.Add($"{classId} {xCenter:F6} {yCenter:F6} {w:F6} {h:F6}");
        }

        return string.Join("\n", lines);
    }
}
