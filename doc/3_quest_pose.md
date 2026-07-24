# 3. Quest controller-pose publisher

Publishes 6DoF Meta Quest **controller** poses as ROS 2 `PoseStamped` topics:

```
Quest (WebXR) -> CloudXR runtime -> headless OpenXR session
              -> isaacteleop ControllerTracker -> quest_pose_node -> ROS 2 topics
```

## 3.1 Run the node

Inside the container (`mtele`):

```bash
ros2 run quest_pose_publisher quest_pose_node --ros-args \
    -p hand:=both -p pose_source:=aim -p cloudxr_accept_eula:=true
```

Or via the launch file:

```bash
ros2 launch quest_pose_publisher quest_pose.launch.py \
    hand:=both pose_source:=aim cloudxr_accept_eula:=true
```

Then connect the Quest through the **Isaac Teleop Web Client** in the headset's
browser (point it at this host's IP).

## 3.2 Inspect the output

```bash
ros2 topic echo /quest_pose_publisher/controller_pose_right
ros2 topic hz   /quest_pose_publisher/controller_pose_right
```

## 3.3 Parameters

| Parameter | Default | Meaning |
|-----------|---------|---------|
| `hand` | `right` | `left` \| `right` \| `both` |
| `pose_source` | `grip` | `grip` (hand-grip frame) \| `aim` (pointing ray) |
| `frame_id` | `quest_world` | `header.frame_id` on published poses |
| `publish_rate_hz` | `60.0` | XR/publish loop rate |
| `cloudxr_accept_eula` | `false` | Must be `true` to launch the CloudXR runtime |
| `cloudxr_install_dir` | `~/.cloudxr` | CloudXR runtime install dir (mounted from host) |
| `cloudxr_setup_oob` | `false` | Out-of-band (USB) headset setup |
| `cloudxr_usb_local` | `false` | USB-local mode (requires `cloudxr_setup_oob`) |

## 3.4 Coordinate frames

Poses are converted from OpenXR (Y-up: +X right, +Y up, -Z forward) to ROS
REP-103 (Z-up: +X forward, +Y left, +Z up) in `frame_convert.py`. This aligns
axes, not the world origin — verify in RViz and add a yaw offset if the
operator's "forward" is rotated (see `apply_yaw_offset`).

For full package details see
[`quest_pose_publisher/README.md`](../quest_pose_publisher/README.md).
