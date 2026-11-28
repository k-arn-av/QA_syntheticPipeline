# Agricultural Drone Simulation

Unity-based agricultural drone simulation for capturing images (and optional labels) for analysis.

## Requirements
- **Unity 2021.3.8f1** (required)
- **Unity Hub** (recommended)
- **Git** installed

## Repository

Clone this repository:

```bash
git clone https://github.com/Mimansh707/Drone-unity-ramie.git
```
## Open the Project in Unity
1. Open Unity Hub
2. Click Open
3. Select the project folder you just cloned
4. Unity may take some time on first open (it rebuilds generated folders)

## Open the Main Scene
In the Unity Project window, open:

```bash
Assets/LowPolyFarmLite/Scenes/LowPolyFarmLite_Demo.unity
```

## Controls (Manual Flight)
Forward:	W,
Backward:	S,
Rotate Left:	A,
Rotate Right:	D,
Fly Up:	Space,
Fly Down:	Left Shift

Controls are implemented in DroneMovementScript.

## Dataset Capture (Images + Labels)
This project includes an automated capture pipeline that flies the drone over the field and saves images.

## Where images are saved
```bash

Assets/Snapshots/<datasetFolderName>/images/
Assets/Snapshots/<datasetFolderName>/labels/
```
Example:
```bash
Assets/Snapshots/ramie_dataset/images/img_00000.png
Assets/Snapshots/ramie_dataset/labels/img_00000.txt
```
## How to run capture
1. In Hierarchy, select the drone GameObject (with DroneDatasetCapture)
2. In Inspector → DroneDatasetCapture, assign:
     - Capture Camera → SnapshotCamera
     - Field Bounds → RamieFieldBounds (BoxCollider)
     - Plants Root → RamieField/Plants
3. Start capture using one option:
    - Enable Start On Play and press Play
    - OR click Start Capture Run from the component menu

## Recommended capture settings (sharp images)
   - Camera FOV (SnapshotCamera): 35–45
   - Post-processing: Disabled
   - Altitude: 6–8
   - Image Resolution: 1024 or 2048
   - Grid Step: 4–6

High-resolution captures save slower — this is normal.

## Notes / Troubleshooting
1. First open is slow
   - Unity rebuilds generated folders on first open. This is expected.
2. Camera looks blurry
   - Disable post-processing
   - Lower altitude
   - Reduce camera FOV
   - Increase capture resolution

Capture seems stuck
Large images (e.g., 2048×2048) may take time to render and write to dis
