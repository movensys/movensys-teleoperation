# SPDX-License-Identifier: Apache-2.0
"""
OpenXR -> ROS coordinate-frame conversion (pure numpy, no scipy).

OpenXR uses a right-handed, Y-up frame:  +X right, +Y up, -Z forward.
ROS (REP-103) uses a right-handed, Z-up frame: +X forward, +Y left, +Z up.

Both are right-handed, so the change of basis is a proper rotation R:

    p_ros = R @ p_xr
    M_ros = R @ M_xr @ R^T        (M = rotation matrix of the orientation)

axis mapping:
    ros_x (forward) = -xr_z
    ros_y (left)    = -xr_x
    ros_z (up)      =  xr_y

NOTE: This aligns *axes*, not the world origin. Which real-world direction ends
up as +X depends on the OpenXR reference-space origin (where/which way the
headset was when the space was created). Verify in RViz and, if the operator's
"forward" is off, apply an extra yaw offset (see apply_yaw_offset()).

scipy is intentionally avoided: the reference Isaac Teleop example uses it, but
mixing numpy 2.x (pulled in by isaacteleop) with a system scipy built for
numpy 1.x raises a binary-incompatibility ValueError on import.
"""

import numpy as np

# Change-of-basis matrix (det = +1, proper rotation).
_R = np.array(
    [
        [0.0, 0.0, -1.0],
        [-1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
    ]
)


def _quat_to_mat(q) -> np.ndarray:
    """Convert quaternion [x, y, z, w] (assumed normalized) to a 3x3 rotation matrix."""
    x, y, z, w = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def _mat_to_quat(m) -> np.ndarray:
    """3x3 rotation matrix -> quaternion [x, y, z, w] (Shepperd's method)."""
    tr = m[0, 0] + m[1, 1] + m[2, 2]
    if tr > 0.0:
        s = np.sqrt(tr + 1.0) * 2.0
        w = 0.25 * s
        x = (m[2, 1] - m[1, 2]) / s
        y = (m[0, 2] - m[2, 0]) / s
        z = (m[1, 0] - m[0, 1]) / s
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = np.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2.0
        w = (m[2, 1] - m[1, 2]) / s
        x = 0.25 * s
        y = (m[0, 1] + m[1, 0]) / s
        z = (m[0, 2] + m[2, 0]) / s
    elif m[1, 1] > m[2, 2]:
        s = np.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2.0
        w = (m[0, 2] - m[2, 0]) / s
        x = (m[0, 1] + m[1, 0]) / s
        y = 0.25 * s
        z = (m[1, 2] + m[2, 1]) / s
    else:
        s = np.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2.0
        w = (m[1, 0] - m[0, 1]) / s
        x = (m[0, 2] + m[2, 0]) / s
        y = (m[1, 2] + m[2, 1]) / s
        z = 0.25 * s
    q = np.array([x, y, z, w])
    return q / np.linalg.norm(q)


def xr_position_to_ros(position) -> np.ndarray:
    """position: schema Point with .x/.y/.z -> np.array([x, y, z]) in ROS frame."""
    p_xr = np.array([position.x, position.y, position.z])
    return _R @ p_xr


def xr_orientation_to_ros(orientation) -> np.ndarray:
    """orientation: schema Quaternion .x/.y/.z/.w -> np.array([x, y, z, w]) in ROS frame."""
    m_xr = _quat_to_mat([orientation.x, orientation.y, orientation.z, orientation.w])
    m_ros = _R @ m_xr @ _R.T
    return _mat_to_quat(m_ros)


def apply_yaw_offset(quat_xyzw: np.ndarray, position: np.ndarray, yaw_rad: float):
    """
    Rotate the whole pose about the ROS +Z (up) axis by yaw_rad.

    Use this to align the operator's facing direction with world +X if the
    default reference-space origin points the wrong way. Returns (pos, quat).
    """
    c, s = np.cos(yaw_rad), np.sin(yaw_rad)
    rz = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    pos = rz @ np.asarray(position)
    quat = _mat_to_quat(rz @ _quat_to_mat(quat_xyzw))
    return pos, quat
