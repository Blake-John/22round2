#!/usr/bin/env python3
"""把 geometry_msgs/Twist 转成 geometry_msgs/TwistStamped。

为什么需要这个节点
------------------
Jazzy 的 `ackermann_steering_controller`（基于 steering_controllers_library）
**只订阅 `geometry_msgs/msg/TwistStamped`**，库里根本没有 Twist 的回调
（可在 libsteering_controllers_library.so 的符号里确认，只有
 reference_callback(TwistStamped)）。而生态里大量节点仍发标准 `Twist`：

  - `teleop_twist_keyboard`  → Twist
  - Nav2 的 controller_server（Jazzy 默认）→ Twist
  - 各种示例脚本 / RViz 插件 → Twist

所以必须有这一层转换，否则遥操作和 Nav2 都无法驱动小车。

话题约定
--------
  /cmd_vel          (Twist)         ← 标准入口，遥操作 / Nav2 / 脚本往这里发
  /cmd_vel_stamped  (TwistStamped)  ← 控制器的 reference 话题（URDF 里 remap 过来）

这样 `/cmd_vel` 保持 ROS 生态的标准类型，控制器拿到它要求的 Stamped 类型，
两边都不用改。

用法
----
  # 单独跑
  ros2 run smart_car_description_jazzy twist_to_twist_stamped.py

  # 遥操作（注意直接用 /cmd_vel 即可）
  ros2 run teleop_twist_keyboard teleop_twist_keyboard

参数
----
  input_topic   默认 /cmd_vel
  output_topic  默认 /cmd_vel_stamped
  frame_id      默认 base_footprint（写进 header.frame_id）
  timeout       输入超时（秒）：超过该时长没收到 Twist 就补发一条零速度，
                避免控制器在遥控松手后继续保持上一次速度。默认 0.5，
                设为 0 可关闭该保护。
"""

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist, TwistStamped


class TwistToTwistStamped(Node):
    def __init__(self):
        super().__init__('twist_to_twist_stamped')

        self.declare_parameter('input_topic', '/cmd_vel')
        self.declare_parameter('output_topic', '/cmd_vel_stamped')
        self.declare_parameter('frame_id', 'base_footprint')
        self.declare_parameter('timeout', 0.5)

        in_topic = self.get_parameter('input_topic').value
        out_topic = self.get_parameter('output_topic').value
        self.frame_id = self.get_parameter('frame_id').value
        self.timeout = float(self.get_parameter('timeout').value)

        self.pub = self.create_publisher(TwistStamped, out_topic, 10)
        self.sub = self.create_subscription(Twist, in_topic, self.on_twist, 10)

        self.last_rx = None
        self.sent_zero = True          # 避免重复发零速

        if self.timeout > 0.0:
            # 用 1/4 超时的周期检查，兼顾及时性与开销
            period = max(self.timeout / 4.0, 0.02)
            self.create_timer(period, self.watchdog)

        self.get_logger().info(
            f'Twist -> TwistStamped relay: {in_topic} -> {out_topic} '
            f'(frame_id={self.frame_id}, timeout={self.timeout}s)'
        )

    def _stamp(self, msg, tw):
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id
        msg.twist = tw

    def on_twist(self, msg: Twist):
        self.last_rx = self.get_clock().now()
        self.sent_zero = False
        out = TwistStamped()
        self._stamp(out, msg.twist if hasattr(msg, 'twist') else msg)
        self.pub.publish(out)

    def watchdog(self):
        """输入静默超时后补一条零速度，防止车"卡在上一帧"继续跑。"""
        if self.last_rx is None or self.sent_zero:
            return
        age = (self.get_clock().now() - self.last_rx).nanoseconds / 1e9
        if age >= self.timeout:
            out = TwistStamped()
            self._stamp(out, Twist())      # 全零
            self.pub.publish(out)
            self.sent_zero = True
            self.get_logger().debug(f'no Twist for {age:.2f}s -> sent zero velocity')


def main():
    rclpy.init()
    node = TwistToTwistStamped()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
