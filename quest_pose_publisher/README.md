# quest_pose_publisher

Publishes 6DoF Meta Quest **controller** pose as ROS 2 `PoseStamped` topics,
using the Isaac Teleop Python API.

```
Quest (WebXR) -> CloudXR runtime -> headless OpenXR session
              -> isaacteleop ControllerTracker -> this node -> ROS 2 topics
```

## Demo

Isaac Teleop Web Client (browser) used to connect the Quest:


<img src="doc/video.gif" alt="Demo — poses streaming into ROS 2" width="720">


## Prerequisites

1. **Python dependencies** (`isaacteleop` + `numpy`) in a virtual environment.
   Create the venv with `--system-site-packages` so ROS 2's `rclpy`/`geometry_msgs`
   (which ship with your ROS distro, not pip) stay importable inside it:
   ```bash
   source /opt/ros/humble/setup.bash          # ROS 2 first — use jazzy on 24.04
   python3 -m venv --system-site-packages .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python3 -c "import isaacteleop.deviceio, rclpy; print('OK')"
   ```
   Tested on ROS 2 **Humble** (Ubuntu 22.04, Python 3.10) and **Jazzy**
   (Ubuntu 24.04, Python 3.12). `python3 -m venv` matches your distro's Python
   automatically, so `--system-site-packages` exposes the right `rclpy`.
   Re-activate the venv (`source .venv/bin/activate`) in every shell that builds
   or runs the node.
2. **CloudXR runtime** available (downloaded to `~/.cloudxr` on first launch;
   needs an NVIDIA GPU + NGC access). The node launches it in-process.
3. A **Meta Quest** connected via the **Isaac Teleop Web Client** (browser).

## Build

Build only this package (do NOT run colcon inside the IsaacTeleop repo):

```bash
cd ~/ros2_ws
colcon build --packages-select quest_pose_publisher
source install/setup.bash
```

## Run

```bash
ros2 run quest_pose_publisher quest_pose_node --ros-args \
    -p hand:=both -p pose_source:=aim -p cloudxr_accept_eula:=true
```

Then connect the Quest via the web client. Inspect the output:

```bash
ros2 topic echo /quest_pose_publisher/controller_pose_right
ros2 topic hz   /quest_pose_publisher/controller_pose_right
```

## Parameters

| Parameter | Default | Meaning |
|-----------|---------|---------|
| `hand` | `right` | `left` \| `right` \| `both` |
| `pose_source` | `grip` | `grip` (hand-grip frame) \| `aim` (pointing ray) |
| `frame_id` | `quest_world` | `header.frame_id` on published poses |
| `publish_rate_hz` | `60.0` | XR/publish loop rate |
| `cloudxr_accept_eula` | `false` | Must be `true` to launch the CloudXR runtime |
| `cloudxr_install_dir` | `~/.cloudxr` | CloudXR runtime install dir |
| `cloudxr_setup_oob` | `false` | Out-of-band (USB) headset setup |
| `cloudxr_usb_local` | `false` | USB-local mode (requires `cloudxr_setup_oob`) |

## Coordinate frames

Poses are converted from OpenXR (Y-up: +X right, +Y up, -Z forward) to ROS
REP-103 (Z-up: +X forward, +Y left, +Z up) in `frame_convert.py`. This aligns
axes, not the world origin — verify in RViz and add a yaw offset if the
operator's "forward" is rotated (see `apply_yaw_offset`).
