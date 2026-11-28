using UnityEngine;

[ExecuteInEditMode]   // <- important: also runs in the editor
public class RamieFarmGenerator : MonoBehaviour
{
    public GameObject plantPrefab;
    public int rows = 10;
    public int columns = 20;
    public float spacingX = 0.4f;
    public float spacingZ = 0.4f;

    void OnValidate()
    {
        // When you change values in the Inspector, regenerate in editor
        if (!Application.isPlaying)
        {
            RegenerateFarm();
        }
    }

    void OnEnable()
    {
        // Also regenerate when the object/script is enabled
        if (!Application.isPlaying)
        {
            RegenerateFarm();
        }
    }

    void Start()
    {
        // Optional: regenerate once when game starts too
        if (Application.isPlaying)
        {
            RegenerateFarm();
        }
    }

    void RegenerateFarm()
    {
        if (plantPrefab == null) return;

        // delete previous children so we don’t double-spawn
        for (int i = transform.childCount - 1; i >= 0; i--)
        {
            var child = transform.GetChild(i);
#if UNITY_EDITOR
            if (!Application.isPlaying)
                DestroyImmediate(child.gameObject);
            else
                Destroy(child.gameObject);
#else
            Destroy(child.gameObject);
#endif
        }

        // create grid
        for (int r = 0; r < rows; r++)
        {
            for (int c = 0; c < columns; c++)
            {
                Vector3 pos = new Vector3(
                    transform.position.x + c * spacingX,
                    transform.position.y,
                    transform.position.z + r * spacingZ
                );

                Quaternion rot = Quaternion.Euler(0, Random.Range(0f, 360f), 0);
                Instantiate(plantPrefab, pos, rot, transform);
            }
        }
    }
}