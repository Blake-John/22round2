#!/usr/bin/env python3
"""Gazebo Classic 11 动态行人巡逻驱动节点（ROS 2 Humble）。

读取同包 props/spec.py 中的 PEDESTRIANS（10 条沿道路边缘与斑马线闭环路点），
通过 /set_entity_state (gazebo_msgs/srv/SetEntityState，由 libgazebo_ros_state.so 提供)
以恒定步行速度 (默认 0.42 m/s) 在仿真时间下平滑更新 pedestrian_00..09 的位姿。
"""
import math
import os
import sys
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from gazebo_msgs.srv import SetEntityState
from rclpy.node import Node

try:
    from ament_index_python.packages import get_package_share_directory
    _PROPS_DIR = os.path.join(get_package_share_directory("smart_car_description"), "props")
except Exception:
    _PROPS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "props")

sys.path.insert(0, _PROPS_DIR)
import spec as S  # noqa: E402


class PedestrianPatrolNode(Node):
    def __init__(self):
        super().__init__("pedestrian_patrol")
        self.declare_parameter("speed_mps", 0.42)
        self.declare_parameter("rate_hz", 10.0)
        self._speed = float(self.get_parameter("speed_mps").value)
        rate = float(self.get_parameter("rate_hz").value)

        self._client = self.create_client(SetEntityState, "/set_entity_state")
        self._inflight = {}
        self._pending_since = {}
        self._last_wait_warn = None
        self._routes = []
        for name, _desc, _cidx, wps in S.PEDESTRIANS:
            pts = [(float(x), float(y)) for x, y in wps]
            segs = []
            total = 0.0
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                length = math.hypot(x1 - x0, y1 - y0)
                yaw = math.atan2(y1 - y0, x1 - x0)
                segs.append((x0, y0, x1, y1, length, yaw))
                total += length
            self._routes.append((name, segs, max(total, 1e-6)))

        self._t0_ns = None
        self._timer = self.create_timer(1.0 / max(rate, 1.0), self._step)
        self.get_logger().info(
            f"动态行人巡逻节点就绪：{len(self._routes)} 名行人，速度={self._speed:.2f} m/s"
        )

    def _pose_at(self, segs, total: float, s: float):
        rem = s % total
        for x0, y0, x1, y1, length, yaw in segs:
            if rem <= length or length <= 1e-9:
                u = (rem / length) if length > 1e-9 else 0.0
                return x0 + u * (x1 - x0), y0 + u * (y1 - y0), yaw
            rem -= length
        return segs[0][0], segs[0][1], segs[0][5]

    def _step(self):
        if not self._client.service_is_ready():
            now = time.monotonic()
            if (self._last_wait_warn is None
                    or now - self._last_wait_warn > 5.0):
                self._last_wait_warn = now
                self.get_logger().warning(
                    "等待 /set_entity_state 服务就绪（请使用 spawn_car.launch.py 启动含 libgazebo_ros_state.so 的 map.world）")
            return
        now_ns = self.get_clock().now().nanoseconds
        if now_ns <= 0:
            return
        if self._t0_ns is None:
            self._t0_ns = now_ns
        elapsed = (now_ns - self._t0_ns) * 1e-9
        dist = elapsed * self._speed

        for name, segs, total in self._routes:
            pending = self._inflight.get(name)
            if pending is not None:
                if not pending.done():
                    sent = self._pending_since.get(name, time.monotonic())
                    # 服务响应丢失时不能让单个行人永久冻结在门口
                    if time.monotonic() - sent < 1.5:
                        continue
                    self.get_logger().warning(
                        f"{name} 的 /set_entity_state 请求超时，重新发送")
                    self._inflight.pop(name, None)
                else:
                    self._inflight.pop(name, None)
            x, y, yaw = self._pose_at(segs, total, dist)
            req = SetEntityState.Request()
            req.state.name = name
            req.state.reference_frame = "world"
            req.state.pose.position.x = x
            req.state.pose.position.y = y
            req.state.pose.position.z = 0.0
            req.state.pose.orientation.z = math.sin(yaw * 0.5)
            req.state.pose.orientation.w = math.cos(yaw * 0.5)
            future = self._client.call_async(req)
            self._inflight[name] = future
            self._pending_since[name] = time.monotonic()

            def _clear_done(_fut, n=name, sent=future):
                if self._inflight.get(n) is sent:
                    self._inflight.pop(n, None)
                    self._pending_since.pop(n, None)

            future.add_done_callback(_clear_done)


def main(args=None):
    rclpy.init(args=args)
    node = PedestrianPatrolNode()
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
