# Movensys Teleoperation

ROS 2 packages and Docker compose configs for VR/XR teleoperation of Movensys
robots. The stack streams 6DoF poses from a **Meta Quest** headset/controllers
into ROS 2, over NVIDIA CloudXR + [Isaac Teleop](https://github.com/isaac-sim/IsaacTeleop),
so they can drive a manipulator ([movensys-manipulator](https://github.com/movensys/movensys-manipulator))
or other downstream consumers.

## Overview

```
Quest (WebXR) -> CloudXR runtime -> headless OpenXR session
              -> isaacteleop ControllerTracker -> quest_pose_node -> ROS 2 topics
```

## Repository layout

```
.
├── quest_pose_publisher/   # ament_python package: Quest controller pose -> PoseStamped
├── docker/                 # Compose stacks and Dockerfiles
└── doc/                    # Setup and usage walkthroughs
```

## Packages

| Package | Description |
|---------|-------------|
| `quest_pose_publisher` | Publishes 6DoF Meta Quest controller pose as ROS 2 `PoseStamped` topics via Isaac Teleop / CloudXR. |

## Requirements

- Ubuntu 22.04 or 24.04, ROS 2 Humble or Jazzy
- Docker with `docker compose` (the workspace runs inside a container)
- **NVIDIA GPU + NGC access + CloudXR** for the live Quest stream (the
  `isaac-ros_4.1` track). See [`doc/1_setup.md`](doc/1_setup.md).
- A Meta Quest connected via the Isaac Teleop Web Client

## Docker tracks

| Track | File | GPU | CloudXR / live Quest | Use |
|-------|------|-----|----------------------|-----|
| Isaac ROS 4.1 (Jazzy) | `docker/isaac-ros_4.1.yaml` | yes | ✅ | Teleoperation |
| General | `docker/general.yaml` | no | ❌ | Build / lint / CI only |

> The navigation/manipulator `isaac-ros_3.2` (Humble) track is intentionally
> omitted: it pins `numpy<2`, which conflicts with `isaacteleop`'s `numpy>=2`.

## Quick start

```bash
# 1. Configure the host (see doc/1_setup.md for the full ~/.bashrc block + NGC login)
export MOVENSYS_TELEOPERATION_PACKAGES=~/workspaces/movensys_ws/src/movensys-teleoperation
export MOVENSYS_ROS_VERSION=isaac-ros_4.1
export CPU_ARCH=amd64

# 2. Build and start the container
cd ${MOVENSYS_TELEOPERATION_PACKAGES}/docker
docker compose -f ${MOVENSYS_ROS_VERSION}.yaml -f movensys_teleoperation.${CPU_ARCH}.yaml build
docker compose -f ${MOVENSYS_ROS_VERSION}.yaml -f movensys_teleoperation.${CPU_ARCH}.yaml up -d

# 3. Enter the container and run the publisher
mtele
ros2 run quest_pose_publisher quest_pose_node --ros-args \
    -p hand:=both -p pose_source:=aim -p cloudxr_accept_eula:=true
```

Full walkthroughs: [`doc/1_setup.md`](doc/1_setup.md),
[`doc/2_docker.md`](doc/2_docker.md), [`doc/3_quest_pose.md`](doc/3_quest_pose.md).

## Related repositories

- [movensys-manipulator](https://github.com/movensys/movensys-manipulator) — manipulator planning/perception stack (teleop consumer)
- [movensys-navigation](https://github.com/movensys/movensys-navigation) — mobile-base navigation stack
- [IsaacTeleop](https://github.com/isaac-sim/IsaacTeleop) — CloudXR / OpenXR device IO used by `quest_pose_publisher`

## License

Released under the Apache 2.0 License. See [`LICENSE`](LICENSE) for details.
