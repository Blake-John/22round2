cmake_minimum_required(VERSION 3.8)
project(smart_car_description)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# find dependencies
find_package(ament_cmake REQUIRED)
# uncomment the following section in order to fill in
# further dependencies manually.
# find_package(<dependency> REQUIRED)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # the following line skips the linter which checks for copyrights
  # comment the line when a copyright and license is added to all source files
  set(ament_cmake_copyright_FOUND TRUE)
  # the following line skips cpplint (only works in a git repo)
  # comment the line when this package is in a git repo and when
  # a copyright and license is added to all source files
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

install(
  DIRECTORY launch config worlds urdf props tools docs meshes
  DESTINATION share/${PROJECT_NAME}
)

install(
  PROGRAMS
    scripts/pedestrian_patrol.py
    scripts/odom_covariance_relay.py
    scripts/wait_for_clock.py
    tools/perf_probe.py
  DESTINATION lib/${PROJECT_NAME}
)

# README（Humble / Classic 版说明：道具移植、SDF 1.7 适配、纯人工判分）
install(
  FILES README.md
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
