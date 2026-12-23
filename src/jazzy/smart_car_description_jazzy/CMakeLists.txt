cmake_minimum_required(VERSION 3.8)
project(smart_car_description_jazzy)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# find dependencies
find_package(ament_cmake REQUIRED)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # the following line skips the linter which checks for copyrights
  set(ament_cmake_copyright_FOUND TRUE)
  # the following line skips cpplint (only works in a git repo)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

install(
  DIRECTORY launch config worlds urdf meshes
  DESTINATION share/${PROJECT_NAME}
)

install(
  FILES
    props/spec.py
    props/build_smart_car_model.py
  DESTINATION share/${PROJECT_NAME}/props
)

install(
  FILES README.md
  DESTINATION share/${PROJECT_NAME}
)

# Python 节点（Twist -> TwistStamped 转换等）
# 用 ament_cmake 装纯 Python 脚本：装到 lib/<pkg>/ 下并置可执行位，
# 这样 `ros2 run smart_car_description_jazzy twist_to_twist_stamped.py` 可用。
install(
  PROGRAMS
    scripts/twist_to_twist_stamped.py
    scripts/pedestrian_patrol_gz.py
    scripts/wait_for_clock.py
    tools/perf_probe.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
