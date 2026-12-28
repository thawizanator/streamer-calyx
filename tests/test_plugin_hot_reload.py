import json
import os
import sys
import tempfile
import unittest

from plugin_engine import PluginManager


def _write_multifile_plugin(root_dir: str, folder_name: str, plugin_id: str, pkg_name: str, value: str) -> str:
    p_dir = os.path.join(root_dir, folder_name)
    pkg_dir = os.path.join(p_dir, pkg_name)
    os.makedirs(pkg_dir, exist_ok=True)
    with open(os.path.join(p_dir, "plugin.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "id": plugin_id,
                "name": plugin_id,
                "version": "1.0.0",
                "author": "Tester",
                "description": "Mock multi-file plugin",
                "category": "PLUGINS",
            },
            f,
            indent=2,
        )
    with open(os.path.join(pkg_dir, "__init__.py"), "w", encoding="utf-8") as f:
        f.write("")
    with open(os.path.join(pkg_dir, "state.py"), "w", encoding="utf-8") as f:
        f.write(f"VALUE = {value!r}\n")
    with open(os.path.join(p_dir, "main.py"), "w", encoding="utf-8") as f:
        f.write(
            f"from plugin_engine import CalyxPluginBase\n"
            f"from {pkg_name}.state import VALUE\n"
            f"class MockPlugin(CalyxPluginBase):\n"
            f"    def on_load(self, api):\n"
            f"        super().on_load(api)\n"
            f"        self.value = VALUE\n"
            f"    def on_unload(self):\n"
            f"        import {pkg_name}.state as _s\n"
            f"        self.unloaded_value = _s.VALUE\n"
            f"        super().on_unload()\n"
            f"    def create_widget(self, parent=None):\n"
            f"        return None\n"
        )
    return p_dir


class TestPluginHotReload(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.plugins_dir = self._tmp.name
        self.orig_sys_path = list(sys.path)
        self.orig_modules = set(sys.modules.keys())

    def tearDown(self):
        # Clean up any test-created modules/paths even if an assertion fails
        for k in list(sys.modules.keys()):
            if k not in self.orig_modules and (
                k.startswith("calyx_ext_plugin_test_")
                or k.startswith("mockpkg_")
            ):
                sys.modules.pop(k, None)
        sys.path[:] = self.orig_sys_path
        self._tmp.cleanup()

    def test_scoped_eviction_and_hot_reload_preserves_other_plugin(self):
        # Use prefix-overlapping folder names (plugin_a vs plugin_a_extra) to verify commonpath safety
        dir_a = _write_multifile_plugin(self.plugins_dir, "plugin_a", "test.plugin_a", "mockpkg_a", "v1")
        dir_b = _write_multifile_plugin(self.plugins_dir, "plugin_a_extra", "test.plugin_b", "mockpkg_b", "b_orig")

        pm = PluginManager(plugins_dir=self.plugins_dir)
        self.assertTrue(pm.load_plugin("test.plugin_a"))
        self.assertTrue(pm.load_plugin("test.plugin_b"))

        inst_a_v1 = pm._registry["test.plugin_a"]["instance"]
        inst_b_before = pm._registry["test.plugin_b"]["instance"]
        self.assertEqual(inst_a_v1.value, "v1")
        self.assertEqual(inst_b_before.value, "b_orig")

        entry_a = "calyx_ext_plugin_test_plugin_a"
        entry_b = "calyx_ext_plugin_test_plugin_b"
        self.assertIn(entry_a, sys.modules)
        self.assertIn("mockpkg_a", sys.modules)
        self.assertIn("mockpkg_a.state", sys.modules)
        self.assertIn(entry_b, sys.modules)
        self.assertIn("mockpkg_b.state", sys.modules)
        self.assertIn(dir_a, sys.path)
        self.assertIn(dir_b, sys.path)

        # Unload plugin A -> evicts ONLY A's modules & sys.path, after on_unload() finishes
        pm.unload_plugin("test.plugin_a")
        self.assertEqual(inst_a_v1.unloaded_value, "v1")
        self.assertNotIn(entry_a, sys.modules)
        self.assertNotIn("mockpkg_a", sys.modules)
        self.assertNotIn("mockpkg_a.state", sys.modules)
        self.assertNotIn(dir_a, sys.path)

        # Plugin B (in prefix-overlapping plugin_a_extra) MUST remain untouched
        self.assertIn(entry_b, sys.modules)
        self.assertIn("mockpkg_b", sys.modules)
        self.assertIn("mockpkg_b.state", sys.modules)
        self.assertIn(dir_b, sys.path)
        self.assertIs(pm._registry["test.plugin_b"]["instance"], inst_b_before)

        # Update plugin A's submodule on disk and re-load without restart
        with open(os.path.join(dir_a, "mockpkg_a", "state.py"), "w", encoding="utf-8") as f:
            f.write("VALUE = 'v2_updated'\n")
        self.assertTrue(pm.load_plugin("test.plugin_a"))
        self.assertEqual(pm._registry["test.plugin_a"]["instance"].value, "v2_updated")
        self.assertEqual(sys.modules["mockpkg_a.state"].VALUE, "v2_updated")
        # Plugin B still completely intact
        self.assertEqual(sys.modules["mockpkg_b.state"].VALUE, "b_orig")


if __name__ == "__main__":
    unittest.main()
