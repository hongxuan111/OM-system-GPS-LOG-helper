# -*- coding: utf-8 -*-
"""Unit test for maps/packs/*.json city add-on pack merging."""
import importlib.machinery
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "src" / "GPSStudio.pyw"


def load_app():
    loader = importlib.machinery.SourceFileLoader("gps_studio_packs_test", str(APP))
    spec = importlib.util.spec_from_loader("gps_studio_packs_test", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class TestCityAddonPacks(unittest.TestCase):
    def test_packs_merge_coverage_regions_and_tiles(self):
        gs = load_app()
        tmp = Path(tempfile.mkdtemp(prefix="gs_packs_"))
        old_man = gs.MAPS_MANIFEST
        try:
            gs.MAPS_MANIFEST = tmp / "manifest.json"
            gs.MAPS_MANIFEST.write_text(json.dumps({
                "tile_size": 256, "coverage": [{"z": 6, "x0": 0, "x1": 3, "y0": 0, "y1": 3}],
                "regions": [], "tiles": 10,
            }), encoding="utf-8")
            (tmp / "packs").mkdir()
            (tmp / "packs" / "tokyo.json").write_text(json.dumps({
                "region": {"name": "tokyo-test", "source": "osm-vector", "label": "Tokyo"},
                "tiles": 25,
                "coverage": [{"z": 15, "x0": 100, "x1": 104, "y0": 200, "y1": 205}],
            }), encoding="utf-8")
            man = gs.local_manifest(force=True)
            self.assertIsNotNone(man)
            self.assertIn("tokyo-test", [r.get("name") for r in man["regions"]])
            self.assertIn(15, man["_index"])
            self.assertEqual(man["_index"][15], [(100, 104, 200, 205)])
            self.assertEqual(man["tiles"], 35)
            # duplicate region name is not appended twice
            man2 = gs.local_manifest(force=True)
            self.assertEqual(len([r for r in man2["regions"] if r.get("name") == "tokyo-test"]), 1)
        finally:
            gs.MAPS_MANIFEST = old_man
            gs.local_manifest(force=True)
            shutil.rmtree(tmp, ignore_errors=True)


    def test_install_zip_only_writes_maps_and_supports_region_lists(self):
        import zipfile
        gs = load_app()
        tmp = Path(tempfile.mkdtemp(prefix="gs_install_"))
        old_man = gs.MAPS_MANIFEST
        try:
            dest = tmp / "app"
            dest.mkdir()
            gs.MAPS_MANIFEST = dest / "maps" / "manifest.json"
            gs.MAPS_MANIFEST.parent.mkdir()
            gs.MAPS_MANIFEST.write_text(json.dumps({
                "tile_size": 256, "coverage": [], "regions": [], "tiles": 0,
            }), encoding="utf-8")
            zp = tmp / "pack.zip"
            with zipfile.ZipFile(zp, "w") as zf:
                zf.writestr("maps/packs/AsiaPack.json", json.dumps({
                    "tiles": 1,
                    "regions": [{"name": "r1", "source": "osm-vector"}, {"name": "r2", "source": "osm-vector"}],
                    "coverage": [{"z": 15, "x0": 10, "x1": 11, "y0": 20, "y1": 21}],
                }))
                zf.writestr("maps/tiles/15/10/20.png", b"fakepng")
                zf.writestr("evil.txt", b"should not be written")
                zf.writestr("../outside.txt", b"zip slip")
            n = gs.install_map_pack_zip(zp, dest)
            self.assertEqual(n, 2)
            self.assertFalse((tmp / "outside.txt").exists())
            self.assertFalse((dest / "evil.txt").exists())
            self.assertTrue((dest / "maps" / "tiles" / "15" / "10" / "20.png").exists())
            man = gs.local_manifest(force=True)
            self.assertEqual({r["name"] for r in man["regions"]}, {"r1", "r2"})
            self.assertIn(15, man["_index"])
        finally:
            gs.MAPS_MANIFEST = old_man
            gs.local_manifest(force=True)
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
