cmake_minimum_required(VERSION 3.5)
project(pilsbot_gnss_receiver)

# Default to C99
if(NOT CMAKE_C_STANDARD)
  set(CMAKE_C_STANDARD 99)
endif()

# Default to C++14
if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 14)
endif()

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
  # No license is chosen for this package yet (package.xml says TODO), and the
  # test has no copyright header. The launch file keeps the Apache-2.0 header
  # of the OSRF example it came from. Skip the copyright check until the
  # package has a license, as pilsbot_navigation does.
  set(ament_cmake_copyright_FOUND TRUE)
  # the following line skips cpplint (only works in a git repo)
  # uncomment the line when this package is not in a git repo
  #set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  # config/u-blox.yaml, and the installed nmea_serial_driver run with it on a
  # pty (skips itself where nmea_navsat_driver is missing). The runner picks a
  # free ROS_DOMAIN_ID.
  find_package(ament_cmake_ros REQUIRED)
  ament_add_ros_isolated_pytest_test(test_u_blox_config test/test_u_blox_config.py
    TIMEOUT 120)
endif()

ament_package()

install(DIRECTORY
  launch
  DESTINATION share/${PROJECT_NAME}/
)

install(DIRECTORY
  config
  DESTINATION share/${PROJECT_NAME}/
)
