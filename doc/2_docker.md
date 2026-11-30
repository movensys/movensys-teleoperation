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

Confirm both variables before building — sibling projects' `~/.bashrc` blocks
overwrite them (see [1.1](1_setup.md#11-environment-variables)):

```bash
echo $MOVENSYS_ROS_VERSION $CPU_ARCH $HOST_USER_UID $HOST_USER_GID
```

**Compose version.** The GPU reservation in the arch overlays is written as a
`deploy.resources.reservations.devices` block, not `gpus: all`: `gpus` is only
accepted by Compose >= 2.30, while Ubuntu 24.04 ships 2.24.x
(`docker compose version` to check). The `deploy` form works on both.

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

## 2.6 Troubleshooting

### `OSError: libvulkan.so.1: cannot open shared object file`

Raised from `isaacteleop/cloudxr/runtime.py` and surfaced by the node as
`RuntimeError: CloudXR runtime failed to start within 30s`. **You are in the
`general` container.** Only
[`isaac-ros_4.1.Dockerfile`](../docker/isaac-ros_4.1.Dockerfile) installs the
Vulkan/GL loader, and only `isaac-ros_4.1.yaml` sets `runtime: nvidia` +
`NVIDIA_DRIVER_CAPABILITIES=all`, which is what injects the driver `.so`s and the
Vulkan ICD. Installing `libvulkan1` into the `general` container does **not**
help — it has no GPU either.

Confirm which files built the running container, then rebuild on the right track:

```bash
docker inspect movensys_teleoperation_container \
  --format '{{index .Config.Labels "com.docker.compose.project.config_files"}}'
docker inspect movensys_teleoperation_container \
  --format 'runtime={{.HostConfig.Runtime}}'      # want: runtime=nvidia
```

Verify the GPU is actually visible from inside the container:

```bash
docker exec movensys_teleoperation_container vulkaninfo --summary
# Devices: GPU0: deviceName = NVIDIA Tegra NVIDIA Thor, driverID = DRIVER_ID_NVIDIA_PROPRIETARY
```

On Jetson the ICD is injected at `/etc/vulkan/icd.d/nvidia_icd.json` —
`/usr/share/vulkan/icd.d/` does not exist on either host or container, so its
absence is not the fault.

### `failed switching to "admin": unable to find user admin`

Preceded by `groupmod: invalid group ID '-n'`, `chown: invalid user:
'admin:admin'` and a container that keeps restarting. `HOST_USER_UID` /
`HOST_USER_GID` were empty — compose warns
`The "HOST_USER_UID" variable is not set` just above. Export them
([1.1](1_setup.md#11-environment-variables)) and recreate the container.

### `services.movensys_teleoperation Additional property gpus is not allowed`

Compose < 2.30 rejecting `gpus: all`. Use the
`deploy.resources.reservations.devices` block instead — see the Compose version
note in [2.2](#22-build-and-start-the-container). Note that `build` and `up`
both abort on this validation error, so a preceding `down` leaves you with **no
container at all**.

### `Found orphan containers (...)` and a `wros.bash: No such file` on shell start

Both are harmless here. The orphan warning is other stacks sharing the compose
project name; the missing `wros.bash` is a sibling project's `~/.bashrc` line,
unrelated to this container (its image and container names come from
[`docker/.env`](../docker/.env)).
