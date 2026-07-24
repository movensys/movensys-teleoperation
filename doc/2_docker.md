# 2. Docker

## 2.1 Note for the Isaac-ROS track

Follow the Isaac ROS setup first:
- https://nvidia-isaac-ros.github.io/v/release-4.1/getting_started/index.html

## 2.2 Build and start the container

```bash
cd ${MOVENSYS_TELEOPERATION_PACKAGES}/docker
docker compose -f ${MOVENSYS_ROS_VERSION}.yaml -f movensys_teleoperation.${CPU_ARCH}.yaml down
docker compose -f ${MOVENSYS_ROS_VERSION}.yaml -f movensys_teleoperation.${CPU_ARCH}.yaml build
docker compose -f ${MOVENSYS_ROS_VERSION}.yaml -f movensys_teleoperation.${CPU_ARCH}.yaml up -d
```

`${MOVENSYS_ROS_VERSION}` is `isaac-ros_4.1` (GPU / CloudXR) or `general`
(non-GPU, build only). On first `up`, the container installs the package's pip
deps (`isaacteleop`, `numpy>=2`) and runs `colcon build`.

## 2.3 Check the container

```bash
docker logs movensys_teleoperation_container -f
```

Wait for `====== Build Terminated =======`.

## 2.4 Get a shell inside the container

```bash
mtele
```

## 2.5 Next

Continue with [`doc/3_quest_pose.md`](3_quest_pose.md) to run the publisher.
