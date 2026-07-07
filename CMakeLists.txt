cmake_minimum_required(VERSION 3.10)
project(umi_$(echo $repo | sed 's/-/_/g'))

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Find packages
find_package(catkin REQUIRED COMPONENTS
  roscpp
  rospy
  std_msgs
)

catkin_package(
  INCLUDE_DIRS include
  LIBRARIES umi_lib
  CATKIN_DEPENDS roscpp rospy std_msgs
)

include_directories(include ${catkin_INCLUDE_DIRS})

# Add source files
add_library(umi_lib
  src/placeholder.cpp
)

# Link libraries
target_link_libraries(umi_lib ${catkin_LIBRARIES})
