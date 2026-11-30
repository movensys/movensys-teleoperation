#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""
Publish 6DoF Meta Quest controller pose as ROS 2 PoseStamped topics.

Pipeline: Quest (WebXR) -> CloudXR runtime -> headless OpenXR session ->
Isaac Teleop ControllerTracker -> this node -> ROS 2 topics.

Topics (remappable):
    ~/controller_pose_left   (geometry_msgs/PoseStamped)
    ~/controller_pose_right  (geometry_msgs/PoseStamped)
    ~/joy_left               (sensor_msgs/Joy)   -- buttons/triggers, if publish_joy
    ~/joy_right              (sensor_msgs/Joy)   -- buttons/triggers, if publish_joy

Joy layout (Meta Quest controller):
    axes    = [thumbstick_x, thumbstick_y, trigger_value, squeeze_value]
    buttons = [primary_click, secondary_click, thumbstick_click, menu_click]
    The analog grip is axes[3] (squeeze_value, 0..1); downstream teleop uses it
    as the clutch/deadman.

Run (with CloudXR runtime + a connected Quest):
    ros2 run quest_pose_publisher quest_pose_node --ros-args \
        -p hand:=right -p pose_source:=aim -p cloudxr_accept_eula:=true
"""

import time

import rclpy
from geometry_msgs.msg import PoseStamped
from rclpy.node import Node
from sensor_msgs.msg import Joy

import isaacteleop.deviceio as deviceio
import isaacteleop.oxr as oxr
from isaacteleop.cloudxr import CloudXRLauncher

from quest_pose_publisher.frame_convert import (
    xr_orientation_to_ros,
    xr_position_to_ros,
)

# Substring of the RuntimeError raised when the CloudXR runtime is up but no
# headset/WebXR client has connected yet (xrGetSystem reports no HMD).
_NO_CLIENT_MARKER = "Failed to get OpenXR system"


class QuestPoseNode(Node):
    def __init__(self) -> None:
        super().__init__("quest_pose_publisher")

        # --- parameters ---------------------------------------------------
        self.hand = self.declare_parameter("hand", "right").value  # left|right|both
        self.pose_source = self.declare_parameter("pose_source", "grip").value  # grip|aim
        self.frame_id = self.declare_parameter("frame_id", "quest_world").value
        self.rate_hz = float(self.declare_parameter("publish_rate_hz", 60.0).value)
        # Also publish controller buttons/triggers as sensor_msgs/Joy (clutch source).
        self.publish_joy = bool(self.declare_parameter("publish_joy", True).value)

        # CloudXR launcher parameters (mirror isaacteleop's CloudXRLauncher args).
        self.cxr_install_dir = self.declare_parameter("cloudxr_install_dir", "~/.cloudxr").value
        self.cxr_accept_eula = bool(self.declare_parameter("cloudxr_accept_eula", False).value)
        self.cxr_setup_oob = bool(self.declare_parameter("cloudxr_setup_oob", False).value)
        self.cxr_usb_local = bool(self.declare_parameter("cloudxr_usb_local", False).value)

        if self.hand not in ("left", "right", "both"):
            raise ValueError(f"hand must be left|right|both, got {self.hand!r}")
        if self.pose_source not in ("grip", "aim"):
            raise ValueError(f"pose_source must be grip|aim, got {self.pose_source!r}")

        # --- publishers ---------------------------------------------------
        self.pub_left = None
        self.pub_right = None
        self.pub_joy_left = None
        self.pub_joy_right = None
        if self.hand in ("left", "both"):
            self.pub_left = self.create_publisher(PoseStamped, "~/controller_pose_left", 10)
            if self.publish_joy:
                self.pub_joy_left = self.create_publisher(Joy, "~/joy_left", 10)
        if self.hand in ("right", "both"):
            self.pub_right = self.create_publisher(PoseStamped, "~/controller_pose_right", 10)
            if self.publish_joy:
                self.pub_joy_right = self.create_publisher(Joy, "~/joy_right", 10)

        self._sleep_s = 1.0 / self.rate_hz if self.rate_hz > 0 else 0.0
        self.get_logger().info(
            f"quest_pose_publisher: hand={self.hand} source={self.pose_source} "
            f"frame_id={self.frame_id} rate={self.rate_hz}Hz joy={self.publish_joy}"
        )

    # ---------------------------------------------------------------------
    def _controller_to_msg(self, data, now) -> PoseStamped | None:
        """Convert an Isaac Teleop controller snapshot to a ROS PoseStamped."""
        cpose = data.aim_pose if self.pose_source == "aim" else data.grip_pose
        if not cpose.is_valid:
            return None

        pos = xr_position_to_ros(cpose.pose.position)
        quat = xr_orientation_to_ros(cpose.pose.orientation)

        msg = PoseStamped()
        msg.header.stamp = now
        msg.header.frame_id = self.frame_id
        msg.pose.position.x = float(pos[0])
        msg.pose.position.y = float(pos[1])
        msg.pose.position.z = float(pos[2])
        msg.pose.orientation.x = float(quat[0])
        msg.pose.orientation.y = float(quat[1])
        msg.pose.orientation.z = float(quat[2])
        msg.pose.orientation.w = float(quat[3])
        return msg

    def _inputs_to_joy(self, inputs, now) -> Joy:
        """
        Map an Isaac Teleop ControllerInputState to a sensor_msgs/Joy.

        axes    = [thumbstick_x, thumbstick_y, trigger_value, squeeze_value]
        buttons = [primary_click, secondary_click, thumbstick_click, menu_click]
        """
        joy = Joy()
        joy.header.stamp = now
        joy.header.frame_id = self.frame_id
        joy.axes = [
            float(inputs.thumbstick_x),
            float(inputs.thumbstick_y),
            float(inputs.trigger_value),
            float(inputs.squeeze_value),
        ]
        joy.buttons = [
            int(bool(inputs.primary_click)),
            int(bool(inputs.secondary_click)),
            int(bool(inputs.thumbstick_click)),
            int(bool(inputs.menu_click)),
        ]
        return joy

    def _publish_controller(self, tracked, now, pose_pub, joy_pub) -> None:
        """Publish pose + joy for one controller from a single tracked snapshot."""
        if tracked is None:
            return  # controller inactive / not tracked this frame
        # isaacteleop <1.5 wrapped the snapshot in an object with a ``.data``
        # attribute; >=1.5 returns the ControllerSnapshot directly.
        data = getattr(tracked, "data", tracked)
        if data is None:
            return
        msg = self._controller_to_msg(data, now)
        if msg is not None:
            pose_pub.publish(msg)
        if joy_pub is not None:
            joy_pub.publish(self._inputs_to_joy(data.inputs, now))

    def _publish_frame(self, tracker, session) -> None:
        now = self.get_clock().now().to_msg()
        if self.pub_left is not None:
            self._publish_controller(
                tracker.get_left_controller(session), now, self.pub_left, self.pub_joy_left)
        if self.pub_right is not None:
            self._publish_controller(
                tracker.get_right_controller(session), now, self.pub_right, self.pub_joy_right)

    # ---------------------------------------------------------------------
    def _session_loop(self, launcher: CloudXRLauncher) -> None:
        """
        Open XR + DeviceIO sessions and stream poses until shutdown.

        Retries the whole session while the runtime is alive but no client has
        connected yet, mirroring isaacteleop's reference ROS 2 node.
        """
        tracker = deviceio.ControllerTracker()
        exts = deviceio.DeviceIOSession.get_required_extensions([tracker])

        while rclpy.ok():
            launcher.health_check()
            try:
                with oxr.OpenXRSession("QuestPosePublisher", exts) as oxr_session:
                    handles = oxr_session.get_handles()
                    with deviceio.DeviceIOSession.run([tracker], handles) as session:
                        self.get_logger().info("DeviceIO session started; streaming poses.")
                        while rclpy.ok():
                            launcher.health_check()
                            session.update()
                            self._publish_frame(tracker, session)
                            rclpy.spin_once(self, timeout_sec=0.0)
                            if self._sleep_s:
                                time.sleep(self._sleep_s)
            except RuntimeError as e:
                if _NO_CLIENT_MARKER not in str(e):
                    raise
                self.get_logger().warn(f"No XR client connected yet ({e}); retrying in 2s...")
                time.sleep(2.0)

    def run(self) -> int:
        with CloudXRLauncher(
            install_dir=self.cxr_install_dir,
            accept_eula=self.cxr_accept_eula,
            setup_oob=self.cxr_setup_oob,
            usb_local=self.cxr_usb_local,
            host_client=True,
        ) as launcher:
            self.get_logger().info(
                f"CloudXR runtime started (WSS log: {launcher.wss_log_path}). "
                "Connect the Quest via the Isaac Teleop Web Client."
            )
            self._session_loop(launcher)
        return 0


def main() -> int:
    rclpy.init()
    node = None
    try:
        node = QuestPoseNode()
        return node.run()
    except KeyboardInterrupt:
        return 0
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
