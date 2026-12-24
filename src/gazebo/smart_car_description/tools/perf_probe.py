#!/usr/bin/env python3
"""Read-only real-time performance probe for smart_car_description.

Launches one simulation in an isolated ROS_DOMAIN_ID / GZ_PARTITION, waits for
the Ackermann controller, then measures steady-state:
  * RTF = delta(/clock sim time) / delta(monotonic wall time)
  * actual /scan and /camera/image_raw message rates
  * optional nvidia-smi GPU utilization/process visibility

It never edits the world, URDF, controller config or simulation clock.
"""
import argparse
import json
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image, Imu, LaserScan
from rosgraph_msgs.msg import Clock


def nvidia_snapshot():
    out = {"available": False}
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3,
        )
        out["rc"] = r.returncode
        out["gpu"] = r.stdout.strip()
        out["stderr"] = r.stderr.strip()[:200]
        out["available"] = (r.returncode == 0 and bool(out["gpu"]))
        p = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory",
             "--format=csv,noheader"],
            capture_output=True, text=True, timeout=3,
        )
        out["apps"] = p.stdout.strip()
        # graphics-only clients (e.g. gz sim) can be absent from compute-apps;
        # full list is best-effort and may be truncated by driver permissions.
        f = subprocess.run(["nvidia-smi"], capture_output=True, text=True, timeout=3)
        lines = [
            ln.rstrip() for ln in f.stdout.splitlines()
            if any(k in ln.lower() for k in ("gz", "ogre", "map.sdf", "map.world"))
        ]
        out["gazebo_process_lines"] = lines[:5]
    except Exception as e:  # pragma: no cover - host dependent
        out["error"] = str(e)
    return out


class Probe(Node):
    def __init__(self):
        super().__init__("perf_probe")
        self.clock_count = 0
        self.first_clock = None  # (sim_sec, wall_monotonic)
        self.last_clock = None
        self.scan_count = 0
        self.image_count = 0
        self.imu_count = 0
        # Gazebo Classic can publish /clock with best-effort reliability.
        clock_qos = QoSProfile(depth=50, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.create_subscription(Clock, "/clock", self.on_clock, clock_qos)
        self.create_subscription(LaserScan, "/scan", self.on_scan, 10)
        self.create_subscription(Image, "/camera/image_raw", self.on_image, 10)
        self.create_subscription(Imu, "/imu/data", self.on_imu, 10)

    def on_clock(self, msg):
        sim = float(msg.clock.sec) + float(msg.clock.nanosec) * 1e-9
        now = time.monotonic()
        if self.first_clock is None:
            self.first_clock = (sim, now)
        self.last_clock = (sim, now)
        self.clock_count += 1

    def on_scan(self, _msg):
        self.scan_count += 1

    def on_image(self, _msg):
        self.image_count += 1

    def on_imu(self, _msg):
        self.imu_count += 1


def wait_for_log_text(path, needle, proc, timeout):
    # The Humble spawner may wrap the controller name in ANSI styling.
    ansi_sgr = re.compile(r"\x1b\[[0-9;]*m")
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if proc.poll() is not None:
            return False
        try:
            with open(path, "r", errors="ignore") as f:
                if needle in ansi_sgr.sub("", f.read()):
                    return True
        except FileNotFoundError:
            pass
        time.sleep(0.2)
    return False


def stop_process_group(proc):
    if proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGINT)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=6)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--role", choices=("jazzy", "classic"), default="jazzy")
    ap.add_argument("--gui", action="store_true", help="run gui:=true (default headless)")
    ap.add_argument("--duration", type=float, default=30.0)
    ap.add_argument("--warmup", type=float, default=5.0)
    ap.add_argument("--extra-arg", action="append", default=[],
                    help="extra ros2 launch arg, e.g. gpu:=force")
    ap.add_argument("--domain-id", type=int, default=None)
    ap.add_argument("--gz-partition", default=None)
    ap.add_argument("--log", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    default_log_dir = os.environ.get(
        "SMART_CAR_PERF_DIR", os.path.join(tempfile.gettempdir(), "smart_car_perf")
    )
    log_path = args.log or os.path.join(default_log_dir, f"perf_{args.role}_{int(time.time())}.log")
    os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)

    # Isolated DDS / Gazebo transport by default so another running simulation
    # cannot contaminate measurements.
    env = os.environ.copy()
    # Fast DDS multicast port calculation requires ROS_DOMAIN_ID <= 232.
    domain = args.domain_id if args.domain_id is not None else (100 + (os.getpid() % 100))
    if not 0 <= domain <= 232:
        ap.error("--domain-id must be in 0..232 (Fast DDS multicast port limit)")
    env["ROS_DOMAIN_ID"] = str(domain)
    env.setdefault("GZ_PARTITION", args.gz_partition or f"perf_probe_{os.getpid()}")
    if args.gz_partition:
        env["GZ_PARTITION"] = args.gz_partition
    env.setdefault("ROS_LOG_DIR", os.path.join(os.path.dirname(os.path.abspath(log_path)), "roslog"))
    env.setdefault("ROS_HOME", os.path.join(os.path.dirname(os.path.abspath(log_path)), "roshome"))
    os.makedirs(env["ROS_LOG_DIR"], exist_ok=True)
    os.makedirs(env["ROS_HOME"], exist_ok=True)

    pkg = "smart_car_description_jazzy" if args.role == "jazzy" else "smart_car_description"
    cmd = ["ros2", "launch", pkg, "spawn_car.launch.py",
           f"gui:={'true' if args.gui else 'false'}",
           f"z:=0.0"]
    cmd.extend(args.extra_arg)

    gpu_before = nvidia_snapshot()
    logf = open(log_path, "w")
    proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT,
                            env=env, start_new_session=True)
    result = {
        "role": args.role, "gui": bool(args.gui), "cmd": cmd,
        "ros_domain_id": domain, "gz_partition": env["GZ_PARTITION"],
        "env_gl": {k: env.get(k) for k in (
            "LIBGL_ALWAYS_SOFTWARE", "__NV_PRIME_RENDER_OFFLOAD",
            "__GLX_VENDOR_LIBRARY_NAME", "__EGL_VENDOR_LIBRARY_FILENAMES",
            "GALLIUM_DRIVER") if env.get(k) is not None},
        "gpu_before": gpu_before, "log": log_path,
    }
    exit_code = 1
    try:
        ok = wait_for_log_text(
            log_path, "Configured and activated ackermann_steering_controller",
            proc, timeout=90.0,
        )
        if not ok:
            result["failure"] = "controller did not activate within 90 s"
            raise RuntimeError(result["failure"])

        # rclpy uses the same isolated ROS domain as the launch child.
        os.environ["ROS_DOMAIN_ID"] = str(domain)
        rclpy.init()
        node = Probe()
        t_warm_end = time.monotonic() + args.warmup
        while time.monotonic() < t_warm_end:
            rclpy.spin_once(node, timeout_sec=0.05)
        # Reset counters at the start of the measurement window.
        node.clock_count = 0
        node.scan_count = 0
        node.image_count = 0
        node.imu_count = 0
        node.first_clock = None
        node.last_clock = None
        t_start = time.monotonic()
        t_end = t_start + args.duration
        while time.monotonic() < t_end:
            rclpy.spin_once(node, timeout_sec=0.02)
        t_finish = time.monotonic()
        wall_span = t_finish - t_start
        rtf = None
        sim_span = None
        if node.first_clock and node.last_clock:
            sim_span = node.last_clock[0] - node.first_clock[0]
            clock_wall = node.last_clock[1] - node.first_clock[1]
            if clock_wall > 0:
                rtf = sim_span / clock_wall
        result.update({
            "wall_duration_s": round(wall_span, 4),
            "sim_delta_s": None if sim_span is None else round(sim_span, 4),
            "rtf": None if rtf is None else round(rtf, 4),
            "rtf_percent": None if rtf is None else round(rtf * 100.0, 2),
            "clock_msgs": node.clock_count,
            "scan_msgs": node.scan_count,
            "camera_msgs": node.image_count,
            "imu_msgs": node.imu_count,
            "scan_hz": round(node.scan_count / wall_span, 2),
            "camera_hz": round(node.image_count / wall_span, 2),
            "imu_hz": round(node.imu_count / wall_span, 2),
            "target_rtf": 0.90 if args.gui else 0.95,
            "target_met": bool(rtf is not None and rtf >= (0.90 if args.gui else 0.95)),
            "gpu_after": nvidia_snapshot(),
        })
        node.destroy_node()
        rclpy.shutdown()
        exit_code = 0 if result["target_met"] else 2
    except Exception as e:
        result["error"] = repr(e)
    finally:
        try:
            rclpy.shutdown()
        except Exception:
            pass
        stop_process_group(proc)
        logf.close()

    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.json:
        with open(args.json, "w") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
