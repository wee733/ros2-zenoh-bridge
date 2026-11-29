"""Exercise the archive's declared launcher up to the pre-DDS firewall boundary."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest

import yaml


class PackagedStartupTest(unittest.TestCase):
    def test_archive_and_shield_before_ros_init(self):
        adapter = Path(__file__).resolve().parents[1]
        binary = adapter.parents[1] / 'build/zenoh_bridge_node'
        archive = subprocess.check_output([adapter / 'pack.sh'], text=True).strip()

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with tarfile.open(archive) as payload:
                paths = {Path(item.name) for item in payload}
                self.assertFalse(any('tests' in path.parts for path in paths))
                payload.extractall(root, filter='data')
            manifest = yaml.safe_load((root / 'manifest.yaml').read_text())
            self.assertEqual(manifest['app_id'], 'app_zenoh_2026042116_ba01')
            self.assertEqual(Path(archive).name, f"{manifest['app_id']}-{manifest['version']}.tar.gz")
            for key in ('icon', 'pre_install', 'ui_index_path', 'caddyfile_config_path',
                        'default_config_path', 'config_schema_path'):
                self.assertTrue((root / manifest[key]).is_file(), key)

            (root / 'build').mkdir()
            shutil.copy2(binary, root / 'build/zenoh_bridge_node')
            data = root / 'state'
            data.mkdir()
            settings = data / 'bridge_settings.json'
            settings.write_text(json.dumps({'dds_shield_enabled': True}))
            calls = root / 'calls'
            (root / 'scripts/dds_shield.sh').write_text(
                '#!/bin/sh\nprintf "%s\\n" "$@" >> "$CALLS"\n'
                """echo '{"ok":true,"active":true}'\n""")
            shim = root / 'observe.so'
            subprocess.run(['cc', '-shared', '-fPIC', '-x', 'c', '-', '-o', shim], check=True,
                           input='#include <unistd.h>\nvoid rcl_init(void) { _exit(73); }', text=True)
            config = yaml.safe_load((root / manifest['default_config_path']).read_text())
            config['zenoh']['ros_domain_id'] = 7
            cfg = root / 'test.yaml'
            cfg.write_text(yaml.safe_dump(config))
            env = dict(os.environ, AIVUDA_APP_CONFIG_PATH=str(cfg), AIVUDA_APP_RUNTIME_DATA_PATH=str(data),
                       CALLS=str(calls), LD_PRELOAD=str(shim), HOME=str(root), ROS_HOME=str(root))
            proc = subprocess.run([root / manifest['run']['entrypoint']], env=env, capture_output=True,
                                  text=True, timeout=10)
            self.assertEqual(proc.returncode, 73, proc.stdout + proc.stderr)
            self.assertEqual(calls.read_text().splitlines(), ['enable', 'domain', '7', str(settings)])


if __name__ == '__main__':
    unittest.main()
