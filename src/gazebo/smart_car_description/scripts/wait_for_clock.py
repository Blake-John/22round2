#!/usr/bin/env python3
"""Block controller spawning until the ROS /clock stream is stable.

Gazebo/ros_gz_bridge may take a short moment to publish a monotonically
increasing simulation clock at startup. Starting ros2_control before that can
stamp the first joint states with an inconsistent time, causing
robot_state_publisher to log "Moved backwards in time, re-publishing joint
transforms!" and briefly republish TF. This node waits for two consecutive
strictly increasing positive /clock samples, then exits 0; the launch file
uses that process-exit event to start the controller spawners.
"""
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rosgraph_msgs.msg import Clock


class WaitForClock(Node):
    def __init__(self):
        super().__init__("wait_for_clock")
        self.declare_parameter("min_increasing_samples", 2)
        self.declare_parameter("progress_log_period_s", 3.0)
        self._min_samples = max(
            int(self.get_parameter("min_increasing_samples").value), 2
        )
        self._progress_period = max(
            float(self.get_parameter("progress_log_period_s").value), 0.5
        )
        self._last_ns = None
        self._good_count = 0
        self._ready_sim_s = None
        self._last_log_wall = time.monotonic()
        # Gazebo Classic can publish /clock with best-effort reliability.
        clock_qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.create_subscription(Clock, "/clock", self._on_clock, clock_qos)

    @property
    def ready(self):
        return self._ready_sim_s is not None

    @property
    def ready_sim_s(self):
        return self._ready_sim_s

    def _on_clock(self, msg):
        if self.ready:
            return
        stamp_ns = int(msg.clock.sec) * 1_000_000_000 + int(msg.clock.nanosec)
        if stamp_ns <= 0:
            # Wait for a positive simulation time; a zero sample can happen
            # while the bridge/server is still initializing.
            self._good_count = 0
            self._last_ns = None
            return
        if self._last_ns is not None and stamp_ns > self._last_ns:
            self._good_count += 1
        else:
            # First sample or a backwards/reset sample: restart the streak.
            self._good_count = 1
        self._last_ns = stamp_ns
        if self._good_count >= self._min_samples:
            self._ready_sim_s = stamp_ns * 1e-9

    def maybe_log_progress(self):
        if self.ready:
            return
        now = time.monotonic()
        if now - self._last_log_wall >= self._progress_period:
            self._last_log_wall = now
            self.get_logger().info(
                "waiting for a stable positive /clock stream before spawning "
                f"controllers (got {self._good_count}/{self._min_samples} "
                "increasing samples)"
            )


def main(args=None):
    rclpy.init(args=args)
    node = WaitForClock()
    try:
        while rclpy.ok() and not node.ready:
            rclpy.spin_once(node, timeout_sec=0.05)
            node.maybe_log_progress()
        if node.ready:
            node.get_logger().info(
                f"/clock ready at simulation time {node.ready_sim_s:.3f} s; "
                "starting controller spawners"
            )
        return 0
    except (KeyboardInterrupt, ExternalShutdownException):
        return 0
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
