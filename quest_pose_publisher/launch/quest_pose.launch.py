# SPDX-License-Identifier: Apache-2.0
"""Launch the Quest controller-pose publisher."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    hand = LaunchConfiguration("hand")
    pose_source = LaunchConfiguration("pose_source")
    # A LaunchConfiguration resolves to a *string* ("true"/"false"); the node
    # applies bool() to this parameter, and bool("false") is True. Declare the
    # value_type explicitly so launch parses it into a real bool.
    accept_eula = ParameterValue(
        LaunchConfiguration("cloudxr_accept_eula"), value_type=bool
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument("hand", default_value="right"),
            DeclareLaunchArgument("pose_source", default_value="grip"),
            DeclareLaunchArgument("cloudxr_accept_eula", default_value="false"),
            Node(
                package="quest_pose_publisher",
                executable="quest_pose_node",
                name="quest_pose_publisher",
                output="screen",
                parameters=[
                    {
                        "hand": hand,
                        "pose_source": pose_source,
                        "cloudxr_accept_eula": accept_eula,
                    }
                ],
            ),
        ]
    )
