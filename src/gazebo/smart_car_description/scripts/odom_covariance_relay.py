#!/usr/bin/env python3
"""补正 /odom 的 pose/twist 协方差（ROS 2 Humble / Gazebo Classic 版）。

背景
----
ros-humble-steering-controllers-library 2.54.1 的 on_configure() 中把
pose_covariance_diagonal 和 twist_covariance_diagonal 都写到了
twist.covariance 的同一组对角元素上（第二个赋值覆盖第一个），导致
/odom 的 pose.covariance 恒为 0、twist.covariance 正常。
pose 的 x 方差为 0 会让 EKF / Nav2 把轮速里程计 x 当作绝对精确值。

做法
----
控制器 odometry 在 URDF 中重映射到 /odom_raw；本节点订阅 /odom_raw，
保持 header / pose / twist 数值不变，只把两个协方差矩阵按参数重填对角线，
再发布到标准话题 /odom。
"""

import rclpy
from rclpy.executors import ExternalShutdownException
from nav_msgs.msg import Odometry
from rclpy.node import Node


DEFAULT_POSE_COV = [0.02, 0.02, 1000000.0, 1000000.0, 1000000.0, 0.03]
DEFAULT_TWIST_COV = [0.02, 0.02, 1000000.0, 1000000.0, 1000000.0, 0.02]


def _valid_diag(values, fallback):
    try:
        out = [float(v) for v in values]
    except (TypeError, ValueError):
        return list(fallback)
    return out if len(out) == 6 else list(fallback)


class OdomCovarianceRelay(Node):
    def __init__(self):
        super().__init__("odom_covariance_relay")
        self.declare_parameter("input_topic", "/odom_raw")
        self.declare_parameter("output_topic", "/odom")
        self.declare_parameter("pose_covariance_diagonal", DEFAULT_POSE_COV)
        self.declare_parameter("twist_covariance_diagonal", DEFAULT_TWIST_COV)

        in_topic = self.get_parameter("input_topic").value
        out_topic = self.get_parameter("output_topic").value
        self._pose_cov = _valid_diag(
            self.get_parameter("pose_covariance_diagonal").value,
            DEFAULT_POSE_COV,
        )
        self._twist_cov = _valid_diag(
            self.get_parameter("twist_covariance_diagonal").value,
            DEFAULT_TWIST_COV,
        )

        self._pub = self.create_publisher(Odometry, out_topic, 10)
        self._sub = self.create_subscription(Odometry, in_topic, self._on_odom, 10)
        self.get_logger().info(
            f"odom covariance relay: {in_topic} -> {out_topic} "
            f"(pose={self._pose_cov}, twist={self._twist_cov})"
        )

    def _on_odom(self, msg: Odometry):
        for i in range(6):
            idx = i * 7  # 0, 7, 14, 21, 28, 35
            msg.pose.covariance[idx] = self._pose_cov[i]
            msg.twist.covariance[idx] = self._twist_cov[i]
        self._pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = OdomCovarianceRelay()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
