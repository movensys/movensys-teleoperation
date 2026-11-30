ARG ARCH=amd64
FROM nvcr.io/nvidia/isaac/ros:isaac_ros_6a0af6f39da3232fdca6b60f4b174e8a-${ARCH}

USER root
WORKDIR /workspaces

RUN rm -f /etc/apt/sources.list.d/yarn.list || true

RUN sed -i -E 's|http://(archive\|security)\.ubuntu\.com/ubuntu/|https://\1.ubuntu.com/ubuntu/|g' \
      /etc/apt/sources.list.d/ubuntu.sources

# Minimal ROS + tooling for the quest_pose_publisher (ament_python) package.
# rclpy / geometry_msgs / tf2_ros ship with the ROS base layer of this image.
# The pip deps (isaacteleop + numpy>=2) are installed at runtime from the
# package's own requirements.txt (see the compose `command`) so the package
# stays the single source of truth for them.
RUN apt-get update && \
    apt-get install -y \
      ros-jazzy-ament-package \
      ros-jazzy-ament-index-python \
      ros-jazzy-rmw-cyclonedds-cpp \
      ros-jazzy-tf-transformations \
      python3-colcon-common-extensions \
      python3-setuptools \
      python3-pip \
    && rm -rf /var/lib/apt/lists/*

# CloudXR renders through Vulkan/EGL. isaacteleop's CloudXRLauncher spawns the
# runtime as a subprocess *inside this container*, so the Vulkan loader + GL/X
# libs it dlopen()s must be present (the NVIDIA container runtime injects the
# driver .so files and the Vulkan/EGL ICD JSONs at runtime via
# NVIDIA_DRIVER_CAPABILITIES=all, but not the loader itself).
# Package set mirrors IsaacTeleop deps/cloudxr/Dockerfile.runtime-ngc.
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      libatomic1 \
      libbsd0 \
      libegl1 \
      libgl1 \
      libglx0 \
      libvulkan1 \
      libx11-6 \
      libxext6 \
      vulkan-tools \
    && rm -rf /var/lib/apt/lists/*
