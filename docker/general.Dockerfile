ARG ROS_DISTRO=jazzy
FROM ros:${ROS_DISTRO}-ros-base
ARG ROS_DISTRO
USER root
WORKDIR /workspaces

RUN rm -f /etc/apt/sources.list.d/yarn.list || true

RUN if [ "${ROS_DISTRO}" = "jazzy" ]; then \
      sed -i -E 's|http://(archive\|security)\.ubuntu\.com/ubuntu/|https://\1.ubuntu.com/ubuntu/|g' \
        /etc/apt/sources.list.d/ubuntu.sources; \
    elif [ "${ROS_DISTRO}" = "humble" ]; then \
      sed -i -E 's|http://(archive\|security)\.ubuntu\.com/ubuntu/|https://\1.ubuntu.com/ubuntu/|g' \
        /etc/apt/sources.list; \
    fi

# Minimal ROS + tooling for the quest_pose_publisher (ament_python) package.
# NOTE: this non-GPU image can build and lint the package, but CloudXR (and
# therefore the live Quest pose stream) requires an NVIDIA GPU — use the
# isaac-ros_4.1 track for actual teleoperation. The pip deps are installed at
# runtime from the package's requirements.txt (see the compose `command`).
RUN apt-get update && \
    apt-get install -y \
      ros-${ROS_DISTRO}-rmw-cyclonedds-cpp \
      ros-${ROS_DISTRO}-tf-transformations \
      ros-${ROS_DISTRO}-ament-package \
      ros-${ROS_DISTRO}-ament-index-python \
      ros-${ROS_DISTRO}-ros-testing \
      python3-colcon-common-extensions \
      python3-setuptools \
      python3-pip \
    && rm -rf /var/lib/apt/lists/*

ARG HOST_USER_UID=1000
ARG HOST_USER_GID=1000
RUN existing_user=$(getent passwd ${HOST_USER_UID} | cut -d: -f1); \
    existing_group=$(getent group ${HOST_USER_GID} | cut -d: -f1); \
    if [ -n "$existing_group" ] && [ "$existing_group" != "admin" ]; then \
      groupmod -n admin "$existing_group"; \
    elif [ -z "$existing_group" ]; then \
      groupadd -g ${HOST_USER_GID} admin; \
    fi; \
    if [ -n "$existing_user" ] && [ "$existing_user" != "admin" ]; then \
      usermod -l admin -d /home/admin -m "$existing_user"; \
    elif [ -z "$existing_user" ]; then \
      useradd -m -u ${HOST_USER_UID} -g ${HOST_USER_GID} -s /bin/bash admin; \
    fi && \
    echo "admin ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers
