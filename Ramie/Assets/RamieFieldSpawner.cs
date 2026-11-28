using UnityEngine;

[ExecuteAlways]
public class RamieFieldSpawner : MonoBehaviour
{
    [Header("Prefabs")]
    public GameObject healthyPrefab;
    public GameObject diseasePrefab1;
    public GameObject diseasePrefab2;

    [Header("Where to Plant")]
    public BoxCollider fieldBounds;

    [Header("Plant Layout")]
    public float spacing = 4f;                  // start bigger to avoid overlap
    [Range(0f, 1f)] public float healthyRatio = 0.85f;

    [Header("Parent (RamieField)")]
    public Transform parent;

    [Header("Optional variation")]
    public float randomYawDegrees = 8f;
    public Vector2 randomScaleRange = new Vector2(1f, 1f); // set to 1..1 to disable size randomness

    // No Start() on purpose (Edit mode buttons)

    [ContextMenu("Generate Field")]
    public void GenerateField()
    {
        if (!healthyPrefab || !diseasePrefab1 || !diseasePrefab2)
        {
            Debug.LogError("Assign all plant prefabs.");
            return;
        }
        if (!fieldBounds)
        {
            Debug.LogError("Assign Field Bounds.");
            return;
        }
        if (!parent)
        {
            Debug.LogError("Assign Parent (RamieField).");
            return;
        }

        ClearField();

        Bounds b = fieldBounds.bounds;
        int count = 0;

        for (float x = b.min.x; x <= b.max.x; x += spacing)
        {
            for (float z = b.min.z; z <= b.max.z; z += spacing)
            {
                // Place on terrain
                float y = 0f;
                if (Terrain.activeTerrain != null)
                {
                    y = Terrain.activeTerrain.SampleHeight(new Vector3(x, 0f, z));
                }

                Vector3 pos = new Vector3(x, y, z);

                // Pick which plant to spawn
                GameObject prefab = PickPlant();

                // Spawn it
                GameObject plant = Instantiate(prefab, pos, Quaternion.identity, parent);

                // ✅ IMPORTANT: Force the instance scale to match the prefab scale
                // (prevents "clone is 1,1,1" confusion and size mismatches)
                plant.transform.localScale = prefab.transform.localScale;

                // Optional: small random rotation
                if (randomYawDegrees > 0f)
                {
                    plant.transform.Rotate(0f, Random.Range(-randomYawDegrees, randomYawDegrees), 0f);
                }

                // Optional: small random scale multiplier (keep it very small or disable)
                if (randomScaleRange.x != 1f || randomScaleRange.y != 1f)
                {
                    float s = Random.Range(randomScaleRange.x, randomScaleRange.y);
                    plant.transform.localScale *= s;
                }

                count++;
            }
        }

        Debug.Log("Generated plants: " + count);
    }

    [ContextMenu("Clear Field")]
    public void ClearField()
    {
        if (!parent) return;

        for (int i = parent.childCount - 1; i >= 0; i--)
        {
            if (Application.isPlaying)
                Destroy(parent.GetChild(i).gameObject);
            else
                DestroyImmediate(parent.GetChild(i).gameObject);
        }
    }

    private GameObject PickPlant()
    {
        if (Random.value < healthyRatio) return healthyPrefab;
        return (Random.value < 0.5f) ? diseasePrefab1 : diseasePrefab2;
    }
}
