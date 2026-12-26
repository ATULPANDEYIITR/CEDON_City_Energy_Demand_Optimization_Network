cmake_minimum_required(VERSION 3.20)
project(CEDON VERSION 1.1.1 LANGUAGES CXX)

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

add_test(NAME cpp_bom_header_support COMMAND cedon_cpp
    --input ${CMAKE_SOURCE_DIR}/examples/city_bom_headers.csv
    --output ${CMAKE_BINARY_DIR}/cpp-bom-results.csv)
add_test(NAME cpp_rejects_equivalent_duplicate_timestamp COMMAND cedon_cpp
    --input ${CMAKE_SOURCE_DIR}/examples/invalid_duplicate_equivalent_timestamp.csv
    --output ${CMAKE_BINARY_DIR}/invalid-duplicate-results.csv)
set_tests_properties(cpp_rejects_equivalent_duplicate_timestamp PROPERTIES WILL_FAIL TRUE)
configure_file(examples/city_load.csv ${CMAKE_BINARY_DIR}/collision-input.csv COPYONLY)
add_test(NAME cpp_rejects_input_output_collision COMMAND cedon_cpp
    --input ${CMAKE_BINARY_DIR}/collision-input.csv
    --output ${CMAKE_BINARY_DIR}/./collision-input.csv)
set_tests_properties(cpp_rejects_input_output_collision PROPERTIES WILL_FAIL TRUE)

add_test(NAME cpp_rejects_arithmetic_overflow COMMAND cedon_cpp
    --input ${CMAKE_SOURCE_DIR}/examples/invalid_overflow.csv
    --output ${CMAKE_BINARY_DIR}/invalid-overflow-results.csv)
set_tests_properties(cpp_rejects_arithmetic_overflow PROPERTIES WILL_FAIL TRUE)
add_test(NAME cpp_rejects_extra_csv_fields COMMAND cedon_cpp
    --input ${CMAKE_SOURCE_DIR}/examples/invalid_extra_fields.csv
    --output ${CMAKE_BINARY_DIR}/invalid-extra-fields-results.csv)
set_tests_properties(cpp_rejects_extra_csv_fields PROPERTIES WILL_FAIL TRUE)
add_test(NAME cpp_rejects_missing_csv_fields COMMAND cedon_cpp
    --input ${CMAKE_SOURCE_DIR}/examples/invalid_missing_fields.csv
    --output ${CMAKE_BINARY_DIR}/invalid-missing-fields-results.csv)
set_tests_properties(cpp_rejects_missing_csv_fields PROPERTIES WILL_FAIL TRUE)
