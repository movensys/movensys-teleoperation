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

> **These exports must be the last ones to write `MOVENSYS_ROS_VERSION` and
> `CPU_ARCH`.** If your `~/.bashrc` also configures sibling projects
> (movensys-manipulator, wmx-r2), those blocks export the same two variables and
> the *last* assignment wins for every shell. Inheriting `general`/`amd64` here
> silently builds the non-GPU image and CloudXR then fails with
> `OSError: libvulkan.so.1: cannot open shared object file` — see
> [2.6 Troubleshooting](2_docker.md#26-troubleshooting). Check what a fresh shell
> actually resolves to before building:
>
> ```bash
> echo $MOVENSYS_ROS_VERSION $CPU_ARCH   # want: isaac-ros_4.1 arm64  (Jetson)
> ```

> `HOST_USER_UID` / `HOST_USER_GID` are needed **at container runtime**, not just
> at build time: the Isaac ROS base image's `workspace-entrypoint.sh` uses them to
> create the in-container `admin` user. The `general` track masks a missing value
> because its Dockerfile defaults the build ARG to `1000`, so the failure only
> shows up after switching tracks.

On a Jetson (Thor / Orin) the arch is `arm64`, and `docker compose` from the
Ubuntu 24.04 archive is 2.24.x — see the Compose version note in
[2.2 Build and start the container](2_docker.md#22-build-and-start-the-container).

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

Verifying the headset is reachable, from this host:

```bash
ping -c3 192.168.0.101                 # the IP the headset reports under Settings -> Wi-Fi
ip neigh show 192.168.0.101            # want "REACHABLE"; "FAILED" = no ARP reply
ss -tlnp | grep 48322                  # the node's WSS proxy, listening on 0.0.0.0
```

Two things that look like network faults but are not:

- **A Quest that is not being worn drops off the network.** Every address on the
  subnet then answers `FAILED` to ARP, including the headset's own. Put the
  headset on (or keep the display awake) before concluding it is on the wrong
  subnet.
- **Idle Wi-Fi power-save inflates ping.** A worn-but-idle Quest 2 measured
  `min/avg/max/mdev = 1.892/52.821/175.805/46.670 ms` with 0% loss on a healthy
  link — the *minimum* is the number that describes the path. Judge jitter from a
  measurement taken **while a session is streaming**; if it stays tens of ms
  then, suspect the AP or a 2.4 GHz association.

If the headset is on the expected subnet but cannot load the client page, check
the router for **AP / client isolation** (and guest-network mode), which blocks
wireless-to-wired traffic even within one subnet.
