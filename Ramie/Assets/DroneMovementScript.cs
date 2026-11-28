////////////////////////////////////////////////////
//
//  Based on referenced code: Mario Haberle Youtube Ch
//  Fixed: removed coroutine spam + added autopilot mode
//
////////////////////////////////////////////////////

using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public class DroneMovementScript : MonoBehaviour
{
    private Rigidbody ourDrone;

    [Header("Mode")]
    public bool autopilotMode = false; // when true, this script won't apply manual forces

    void Awake()
    {
        ourDrone = GetComponent<Rigidbody>();
    }

    void FixedUpdate()
    {
        // If autopilot is running (dataset capture / waypoint flight),
        // do not apply manual physics forces.
        if (autopilotMode)
        {
            // Keep the drone stable during transform-based movement
            ourDrone.useGravity = false;
            ourDrone.velocity = Vector3.zero;
            ourDrone.angularVelocity = Vector3.zero;
            return;
        }
        else
        {
            ourDrone.useGravity = true;
        }

        // If P is held, do your special "up force" behavior.
        if (Input.GetKey(KeyCode.P))
        {
            ourDrone.AddRelativeForce(Vector3.up * 90f);
            return;
        }

        FlyingDrone();
    }

    // ✅ Normal method (NOT a coroutine)
    private void FlyingDrone()
    {
        MovementUpDown();
        MovementForward();
        Rotation();
        SlowingSpeed();
        Swerve();

        ourDrone.AddRelativeForce(Vector3.up * upForce);

        ourDrone.rotation = Quaternion.Euler(
            new Vector3(tiltAmountForward, currentYRotation, tiltAmountSideways)
        );
    }

    // Going up and down
    public float upForce;

    private void MovementUpDown()
    {
        if ((Mathf.Abs(Input.GetAxis("Vertical")) > 0.2f || Mathf.Abs(Input.GetAxis("Horizontal")) > 0.2f))
        {
            // Going up or down
            if (Input.GetKey(KeyCode.Space) || Input.GetKey(KeyCode.LeftShift))
            {
                ourDrone.velocity = ourDrone.velocity;
            }

            // Not clicking anything
            if (!Input.GetKey(KeyCode.Space) && !Input.GetKey(KeyCode.LeftShift) &&
                !Input.GetKey(KeyCode.A) && !Input.GetKey(KeyCode.D))
            {
                ourDrone.velocity = new Vector3(
                    ourDrone.velocity.x,
                    Mathf.Lerp(ourDrone.velocity.y, 0, Time.deltaTime * 5),
                    ourDrone.velocity.z
                );
                upForce = 281f;
            }

            // If we are rotating and not going up or down
            if (!Input.GetKey(KeyCode.Space) && !Input.GetKey(KeyCode.LeftShift) &&
                (Input.GetKey(KeyCode.A) || Input.GetKey(KeyCode.D)))
            {
                ourDrone.velocity = new Vector3(
                    ourDrone.velocity.x,
                    Mathf.Lerp(ourDrone.velocity.y, 0, Time.deltaTime * 5),
                    ourDrone.velocity.z
                );
                upForce = 110f;
            }

            // If we are only rotating
            if (Input.GetKey(KeyCode.A) || Input.GetKey(KeyCode.D))
            {
                upForce = 410f;
            }
        }

        if (Mathf.Abs(Input.GetAxis("Vertical")) < 0.2f && Mathf.Abs(Input.GetAxis("Horizontal")) > 0.2f)
        {
            upForce = 135f;
        }

        // Ascending amount
        if (Input.GetKey(KeyCode.Space))
        {
            upForce = 450f;
            if (Mathf.Abs(Input.GetAxis("Horizontal")) > 0.2f)
            {
                upForce = 500f;
            }
        }
        // Descending amount
        else if (Input.GetKey(KeyCode.LeftShift))
        {
            upForce = -80f;
        }
        // If we are not going up or down, the gradual fall is gravity times mass
        else if (!Input.GetKey(KeyCode.Space) && !Input.GetKey(KeyCode.LeftShift) &&
                 (Mathf.Abs(Input.GetAxis("Vertical")) < 0.2f && Mathf.Abs(Input.GetAxis("Horizontal")) < 0.2f))
        {
            upForce = 98.1f;
        }
    }

    // Going forward and backwards
    private float movementForwardSpeed = 100.0f;
    private float tiltAmountForward = 0f;
    private float tiltVelocityForward;

    private void MovementForward()
    {
        float v = Input.GetAxis("Vertical");
        if (v != 0f)
        {
            ourDrone.AddRelativeForce(Vector3.forward * v * movementForwardSpeed);
            tiltAmountForward = Mathf.SmoothDamp(tiltAmountForward, 20f * v, ref tiltVelocityForward, 0.1f);
        }
        else
        {
            // Smoothly return tilt to 0 when no forward/back input
            tiltAmountForward = Mathf.SmoothDamp(tiltAmountForward, 0f, ref tiltVelocityForward, 0.1f);
        }
    }

    // Rotation
    private float wantedYRotation;
    [HideInInspector] public float currentYRotation;
    private float rotateAmountByKeys = 1.0f;
    private float rotationYVelocity;

    private void Rotation()
    {
        if (Input.GetKey(KeyCode.A))
        {
            wantedYRotation -= rotateAmountByKeys;
        }

        if (Input.GetKey(KeyCode.D))
        {
            wantedYRotation += rotateAmountByKeys;
        }

        currentYRotation = Mathf.SmoothDamp(currentYRotation, wantedYRotation, ref rotationYVelocity, 0.25f);
    }

    // Limiting movement speed
    private Vector3 velocityToSmoothDampToZero;

    private void SlowingSpeed()
    {
        float v = Mathf.Abs(Input.GetAxis("Vertical"));
        float h = Mathf.Abs(Input.GetAxis("Horizontal"));

        if (v > 0.2f && h > 0.2f)
        {
            ourDrone.velocity = Vector3.ClampMagnitude(
                ourDrone.velocity,
                Mathf.Lerp(ourDrone.velocity.magnitude, 10.0f, Time.deltaTime * 5f)
            );
        }
        else if (v > 0.2f && h < 0.2f)
        {
            ourDrone.velocity = Vector3.ClampMagnitude(
                ourDrone.velocity,
                Mathf.Lerp(ourDrone.velocity.magnitude, 10.0f, Time.deltaTime * 5f)
            );
        }

        // Optional stronger damping when moving forward only
        if (v > 0.2f && h < 0.2f)
        {
            ourDrone.velocity = Vector3.SmoothDamp(ourDrone.velocity, Vector3.zero, ref velocityToSmoothDampToZero, 0.95f);
        }
    }

    // Natural swerve
    private float sideMovementAmount = 100.0f;
    private float tiltAmountSideways;
    private float tiltAmountVelocity;

    private void Swerve()
    {
        float h = Input.GetAxis("Horizontal");
        if (Mathf.Abs(h) > 0.2f)
        {
            ourDrone.AddRelativeForce(Vector3.right * h * sideMovementAmount);
            tiltAmountSideways = Mathf.SmoothDamp(tiltAmountSideways, -20f * h, ref tiltAmountVelocity, 0.1f);
        }
        else
        {
            tiltAmountSideways = Mathf.SmoothDamp(tiltAmountSideways, 0f, ref tiltAmountVelocity, 0.1f);
        }
    }

    // ✅ Called by DroneDatasetCapture before/after capture
    public void EnableAutopilot()
    {
        autopilotMode = true;
        ourDrone.useGravity = false;
        ourDrone.velocity = Vector3.zero;
        ourDrone.angularVelocity = Vector3.zero;
    }

    public void DisableAutopilot()
    {
        autopilotMode = false;
        ourDrone.useGravity = true;
    }
}
