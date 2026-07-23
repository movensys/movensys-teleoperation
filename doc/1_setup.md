# 1. Host setup

## 1.1 Environment variables

Add the following to your `~/.bashrc` (adjust for your machine):

```bash
export ROS_DOMAIN_ID=73                              # any free domain id
export ROS_DISTRO=jazzy                              # {jazzy, humble}
export MOVENSYS_ROS_VERSION=isaac-ros_4.1            # {isaac-ros_4.1, general}
export CPU_ARCH=amd64                                # {amd64, arm64}

export HOST_USER_UID=$(id -u)
export HOST_USER_GID=$(id -g)
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp

export MOVENSYS_TELEOPERATION_PACKAGES=~/workspaces/movensys_ws/src/movensys-teleoperation
export ISAAC_ROS_WS=~/workspaces/isaac_ros-dev

mtele() {
  if [ $# -eq 0 ]; then
    docker exec -it -u admin movensys_teleoperation_container \
      bash -lc 'source /opt/ros/${ROS_DISTRO}/setup.bash && source /home/admin/workspaces/movensys_ws/install/setup.bash && exec bash -i'
  else
    docker exec -it -u admin movensys_teleoperation_container \
      bash -lc "source /opt/ros/\${ROS_DISTRO}/setup.bash && source /home/admin/workspaces/movensys_ws/install/setup.bash && $*"
  fi
}
```

```bash
xhost +local:docker
source ~/.bashrc
```

## 1.2 Raise CycloneDDS socket buffers

```bash
sudo tee /etc/sysctl.d/99-network-buffers.conf << 'EOF'
net.core.rmem_max=67108864
net.core.rmem_default=67108864
net.core.wmem_max=67108864
net.core.wmem_default=67108864
EOF

sudo sysctl -p /etc/sysctl.d/99-network-buffers.conf
```

## 1.3 NVIDIA / NGC prerequisites (isaac-ros_4.1 track)

The live Quest pose stream needs an **NVIDIA GPU** and the **CloudXR runtime**,
which `isaacteleop` downloads on first launch from NGC.

- Install the NVIDIA driver + [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
- Follow the Isaac ROS getting-started guide for the base image:
  https://nvidia-isaac-ros.github.io/getting_started/index.html
- Log in to NGC so the base image and CloudXR runtime can be pulled:
  ```bash
  docker login nvcr.io          # username: $oauthtoken, password: <NGC API key>
  ```
  The compose file mounts `~/.ngc` and `~/.cloudxr` into the container so the
  runtime is fetched once and cached across container recreates.

> The `general` (non-GPU) track can build and lint the package but **cannot**
> run CloudXR — use it only for development/CI, not for teleoperation.

## 1.4 CloudXR networking

The node runs `network_mode: host`, so the CloudXR server binds host ports
directly. The Meta Quest connects from its browser via the **Isaac Teleop Web
Client** to this host's IP. Make sure the host firewall allows the CloudXR /
WebXR signalling ports and that the Quest is on the same network.
