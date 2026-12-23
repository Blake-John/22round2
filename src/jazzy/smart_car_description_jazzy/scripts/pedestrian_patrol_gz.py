#!/usr/bin/env python3
"""Gazebo Sim (Jazzy) 动态行人确定性闭环巡逻驱动节点。

与 Gazebo Classic 的 ``pedestrian_patrol.py`` 同一套 PEDESTRIANS 路径：
按仿真时间以恒定速度（默认 0.42 m/s）沿闭合路点循环，定时调用
``/world/<world>/set_pose`` 更新 pedestrian_00..09 的位姿。

为什么不用 gz-sim-trajectory-follower-system：
该插件通过物理力/力矩推动动态刚体；行人质量/惯性与摩擦设置下，遇到门框、
墙角、盆栽或相互接触时会卡死并永久停在楼栋/仓库门口。这里改为与 Classic
一致的确定性运动学驱动，行人永远按固定相位和速度循环，不会被撞停。
"""
import math
import os
import sys

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

try:
    from ament_index_python.packages import get_package_share_directory
    _PROPS_DIR = os.path.join(
        get_package_share_directory("smart_car_description_jazzy"), "props")
except Exception:
    _PROPS_DIR = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "props")

sys.path.insert(0, _PROPS_DIR)
import spec as S  # noqa: E402

try:
    import gz.transport13 as gz_transport
    import gz.msgs10.pose_pb2 as pose_pb2
    import gz.msgs10.pose_v_pb2 as pose_v_pb2
    import gz.msgs10.boolean_pb2 as bool_pb2
except Exception as exc:  # pragma: no cover - 仅在缺 gz vendor 时提示
    raise SystemExit(
        "pedestrian_patrol_gz 需要 ROS Jazzy 的 gz.transport13 / gz.msgs10："
        f"{exc}")


class PedestrianPatrolGzNode(Node):
    def __init__(self):
        super().__init__("pedestrian_patrol_gz")
        self.declare_parameter("speed_mps", 0.42)
        self.declare_parameter("rate_hz", 10.0)
        self.declare_parameter("world_name", "map")
        self.declare_parameter("service_timeout_ms", 1000)
        self._speed = float(self.get_parameter("speed_mps").value)
        rate = max(float(self.get_parameter("rate_hz").value), 1.0)
        self._service = (
            f"/world/{self.get_parameter('world_name').value}/set_pose"
        )
        self._service_vector = (
            f"/world/{self.get_parameter('world_name').value}/set_pose_vector"
        )
        self._timeout_ms = int(
            self.get_parameter("service_timeout_ms").value
        )

        self._gz = gz_transport.Node()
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
        self._last_sim_ns = None
        self._last_pose_done = False
        self._last_warn_ns = 0
        self._service_mode = None  # "vector" | "single", cached after discovery
        self._timer = self.create_timer(1.0 / rate, self._step)
        self.get_logger().info(
            f"动态行人确定性巡逻节点就绪：{len(self._routes)} 名行人，"
            f"速度={self._speed:.2f} m/s，service={self._service}"
        )

    def _pose_at(self, segs, total, s):
        rem = s % total
        for x0, y0, x1, y1, length, yaw in segs:
            if rem <= length or length <= 1e-9:
                u = (rem / length) if length > 1e-9 else 0.0
                return x0 + u * (x1 - x0), y0 + u * (y1 - y0), yaw
            rem -= length
        return segs[0][0], segs[0][1], segs[0][5]

    def _discover_service(self):
        try:
            services = self._gz.service_list()
        except Exception:
            return False
        if self._service_vector in services:
            self._service_mode = "vector"
            return True
        if self._service in services:
            self._service_mode = "single"
            return True
        return False

    def _send_pose(self, name, x, y, yaw):
        req = pose_pb2.Pose()
        req.name = name
        req.position.x = x
        req.position.y = y
        req.position.z = 0.0
        req.orientation.z = math.sin(yaw * 0.5)
        req.orientation.w = math.cos(yaw * 0.5)
        try:
            ok, resp = self._gz.request(
                self._service, req, pose_pb2.Pose,
                bool_pb2.Boolean, self._timeout_ms)
            return bool(ok and resp.data)
        except Exception:
            return False

    def _send_pose_vector(self, targets):
        """Update all pedestrians with one transport request instead of N."""
        req = pose_v_pb2.Pose_V()
        for name, x, y, yaw in targets:
            p = req.pose.add()
            p.name = name
            p.position.x = x
            p.position.y = y
            p.position.z = 0.0
            p.orientation.z = math.sin(yaw * 0.5)
            p.orientation.w = math.cos(yaw * 0.5)
        try:
            ok, resp = self._gz.request(
                self._service_vector, req, pose_v_pb2.Pose_V,
                bool_pb2.Boolean, self._timeout_ms)
            return bool(ok and resp.data)
        except Exception:
            return False

    def _warn_throttled(self, msg):
        now_ns = self.get_clock().now().nanoseconds
        if now_ns - self._last_warn_ns > 5_000_000_000:
            self._last_warn_ns = now_ns
            self.get_logger().warning(msg)

    def _step(self):
        if self._service_mode is None and not self._discover_service():
            self._warn_throttled(
                f"等待 Gazebo 服务 {self._service_vector} / {self._service} 就绪"
                "（请使用官方 launch 启动 map world）")
            return
        now_ns = self.get_clock().now().nanoseconds
        if now_ns <= 0:
            return
        if self._t0_ns is None or now_ns < self._last_sim_ns:
            self._t0_ns = now_ns
        self._last_sim_ns = now_ns
        elapsed = (now_ns - self._t0_ns) * 1e-9
        dist = elapsed * self._speed

        targets = []
        for name, segs, total in self._routes:
            x, y, yaw = self._pose_at(segs, total, dist)
            targets.append((name, x, y, yaw))

        ok_count = 0
        if self._service_mode == "vector":
            if self._send_pose_vector(targets):
                ok_count = len(targets)
            else:
                # Fallback keeps patrol behavior if the vector service rejects.
                for name, x, y, yaw in targets:
                    if self._send_pose(name, x, y, yaw):
                        ok_count += 1
        else:
            for name, x, y, yaw in targets:
                if self._send_pose(name, x, y, yaw):
                    ok_count += 1
        if ok_count == len(self._routes):
            if not self._last_pose_done:
                self.get_logger().info("动态行人巡逻服务调用正常，开始闭环行进")
            self._last_pose_done = True
        elif ok_count == 0:
            self._warn_throttled(
                f"调用 {self._service} 更新行人位姿超时，下个周期重试")


def main(args=None):
    rclpy.init(args=args)
    node = PedestrianPatrolGzNode()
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
