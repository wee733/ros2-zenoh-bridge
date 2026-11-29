# Developing the bridge

Source ROS 2, build the executable from the repository root, and install the test dependencies. The Python tests use rclpy, std_msgs, sensor_msgs and foxglove_msgs. UI tests require Node.js 18 or newer. The firewall tests use private mock helpers.

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 2
python3 -m unittest discover -s tests
node --test tests/shield_ui.cjs
c++ -std=c++17 -Isrc/include tests/atomic_write.cpp -Wl,--wrap=fsync -o build/test-atomic
build/test-atomic
c++ -std=c++17 -Isrc/include tests/binding_retry.cpp -o build/test-binding
build/test-binding
for test in dds_shield_startup shield_api config_roundtrip presence_stream video_demand standalone; do
  python3 "tests/$test.py" build/zenoh_bridge_node || exit 1
done
python3 tests/bridge_smoke.py build/zenoh_bridge_node --concurrency
```

The [video routing guide](video-routing.md) describes the data-plane assertions for H.264. To check a rolling upgrade against a separately built original 2.1.0 binary, run `python3 tests/mixed_version.py build/zenoh_bridge_node /path/to/2.1/build/zenoh_bridge_node`.
