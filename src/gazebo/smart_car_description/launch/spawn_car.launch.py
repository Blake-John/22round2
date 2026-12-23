import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    RegisterEventHandler,
)
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro


def generate_launch_description():
    pkg_path = get_package_share_directory('smart_car_description')
    xacro_file = os.path.join(pkg_path, 'urdf', 'smart_car.urdf.xacro')
    controller_config = os.path.join(pkg_path, 'config', 'ackermann_controllers.yaml')

    # 可配置参数（默认值保持原有行为）
    world = LaunchConfiguration('world')
    spawn_x = LaunchConfiguration('x')
    spawn_y = LaunchConfiguration('y')
    spawn_z = LaunchConfiguration('z')
    spawn_yaw = LaunchConfiguration('yaw')
    gui = LaunchConfiguration('gui')

    declare_world = DeclareLaunchArgument(
        'world',
        default_value=os.path.join(pkg_path, 'worlds', 'map.world'),
        description='Full path to the world file to load'
    )
    declare_x = DeclareLaunchArgument(
        'x', default_value='-6.57',
        description='Initial x position. Default is the center of the base road '
                    'connector around (-6.57, -13.5)'
    )
    declare_y = DeclareLaunchArgument(
        'y', default_value='-13.5',
        description='Initial y position (inside the 1.0 m base circle around -6,-13.5)'
    )
    declare_z = DeclareLaunchArgument(
        'z', default_value='0.0',
        description='Initial z position of the car (0.0: tyre bottoms already rest on ground z=0; '
                    'base_footprint is defined at the tyre contact plane)'
    )
    declare_yaw = DeclareLaunchArgument(
        'yaw', default_value='1.5708',
        description='Initial yaw in radians (default +90 deg: along the N-S road, northbound)'
    )
    declare_gui = DeclareLaunchArgument(
        'gui', default_value='true',
        description='Start Gazebo Classic GUI (false = gzserver headless)'
    )

    doc = xacro.process_file(xacro_file)
    robot_desc = doc.toxml()

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{'robot_description': robot_desc, 'use_sim_time': True}]
    )

    # 控制器 odometry 先发 /odom_raw；本节点补正 pose/twist 协方差后发 /odom。
    # 兼容 ros-humble-steering-controllers-library 2.54.1 的 pose 协方差为 0 的上游 bug。
    odom_covariance_relay = Node(
        package='smart_car_description',
        executable='odom_covariance_relay.py',
        parameters=[controller_config, {'use_sim_time': True}],
        output='screen'
    )

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            os.path.join(get_package_share_directory('gazebo_ros'),
                         'launch', 'gazebo.launch.py')
        ]),
        launch_arguments={
            'world': world,
            'gui': gui,
            'verbose': 'true'
        }.items()
    )

    pedestrian_patrol = Node(
        package='smart_car_description',
        executable='pedestrian_patrol.py',
        parameters=[{'use_sim_time': True}],
        output='screen'
    )

    # 在 Gazebo 中生成机器人
    spawn_entity = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=['-topic', 'robot_description',
                   '-entity', 'smart_car',
                   '-x', spawn_x, '-y', spawn_y, '-z', spawn_z,
                   '-Y', spawn_yaw],
        output='screen'
    )
    # 使用 spawner 加载 joint_state_broadcaster
    load_joint_state_broadcaster = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster'],
        output='screen'
    )

    # 使用 spawner 加载 ackermann_steering_controller，并传入参数文件
    load_ackermann_controller = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['ackermann_steering_controller',
                   '--param-file', controller_config],
        output='screen'
    )

    # 在生成机器人后，依次加载控制器
    load_controllers = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=spawn_entity,
            on_exit=[load_joint_state_broadcaster,
                     load_ackermann_controller]
        )
    )

    return LaunchDescription([
        declare_world,
        declare_x,
        declare_y,
        declare_z,
        declare_yaw,
        declare_gui,
        gazebo,
        robot_state_publisher,
        odom_covariance_relay,
        spawn_entity,
        load_controllers,
        pedestrian_patrol,
    ])
