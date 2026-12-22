cmake_minimum_required(VERSION 3.20)
project(CEDON VERSION 1.1.0 LANGUAGES CXX)

add_executable(cedon_cpp main.cpp)
target_compile_features(cedon_cpp PRIVATE cxx_std_17)
set_target_properties(cedon_cpp PROPERTIES CXX_EXTENSIONS OFF)

if(MSVC)
    target_compile_options(cedon_cpp PRIVATE /W4 /permissive-)
else()
    target_compile_options(cedon_cpp PRIVATE -Wall -Wextra -Wpedantic -Wconversion)
endif()

enable_testing()
add_test(NAME cpp_sample_dispatch COMMAND cedon_cpp
    --input ${CMAKE_SOURCE_DIR}/examples/city_load.csv
    --output ${CMAKE_BINARY_DIR}/cpp-dispatch-results.csv)
add_test(NAME cpp_version COMMAND cedon_cpp --version)
add_test(NAME cpp_rejects_negative_demand COMMAND cedon_cpp
    --input ${CMAKE_SOURCE_DIR}/examples/invalid_negative.csv
    --output ${CMAKE_BINARY_DIR}/invalid-results.csv)
set_tests_properties(cpp_rejects_negative_demand PROPERTIES WILL_FAIL TRUE)
add_test(NAME cpp_rejects_invalid_calendar_date COMMAND cedon_cpp
    --input ${CMAKE_SOURCE_DIR}/examples/invalid_timestamp.csv
    --output ${CMAKE_BINARY_DIR}/invalid-timestamp-results.csv)
set_tests_properties(cpp_rejects_invalid_calendar_date PROPERTIES WILL_FAIL TRUE)

add_test(NAME cpp_fairness_dispatch COMMAND cedon_cpp
    --input ${CMAKE_SOURCE_DIR}/examples/city_fairness.csv
    --output ${CMAKE_BINARY_DIR}/cpp-fairness-results.csv)
