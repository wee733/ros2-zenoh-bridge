cmake_minimum_required(VERSION 3.16)
project(ros2_zenoh_bridge LANGUAGES CXX)

set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
add_subdirectory(src)
