from setuptools import find_packages, setup

package_name = "quest_pose_publisher"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", ["launch/quest_pose.launch.py"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="mali",
    maintainer_email="mohsinariv@gmail.com",
    description=(
        "Publish 6DoF Meta Quest controller pose as ROS 2 "
        "PoseStamped topics via Isaac Teleop."
    ),
    license="Apache-2.0",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "quest_pose_node = quest_pose_publisher.quest_pose_node:main",
        ],
    },
)
