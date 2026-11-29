# AivudaOS app packaging

Build the bridge from the repository root using the [native build instructions](../../README.md). From this branch of the Git checkout:

```bash
./packaging/aivuda/pack.sh
python3 -m unittest discover -s packaging/aivuda/tests
```

Packaging requires Bash, GNU tar, Git, Python 3, PyYAML and jsonschema. The launcher integration test also uses the native binary in `build/`, a C compiler and a sourced ROS 2 installation. It exercises the entrypoint from the generated archive with a mock DDS Shield helper.

The archive is written to `dist/app_zenoh_2026042116_ba01-<version>.tar.gz`. It keeps the store manifest at the root, the gateway prefix at `/zenoh/api`, and the role-ID namespace convention. Only staged project sources, UI assets and platform runtime files are included.
