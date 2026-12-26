# -*- coding: utf-8 -*-
"""Lightweight smoke tests for GPS Studio.

Run with:
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import math
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "src" / "GPSStudio.pyw"
DEMO_LOG = ROOT / "examples" / "demo-kl.LOG"


def load_app():
    loader = importlib.machinery.SourceFileLoader("gps_studio_app", str(APP))
    spec = importlib.util.spec_from_loader("gps_studio_app", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


gs = load_app()


class TestNmeaAndGeo(unittest.TestCase):
    def test_demo_log_parses_cleanly(self):
        t = gs.parse_log(str(DEMO_LOG), 0)
        self.assertEqual(t["points"], 375)
        self.assertEqual(t["badChecksum"], 0)
        self.assertEqual(t["regionKey"], "malaysia")
        self.assertAlmostEqual(t["distKm"], 73.52, delta=0.05)
        # synthetic loop stays inside the offline Kuala Lumpur region
        la0, lo0, la1, lo1 = t["bounds"]
        self.assertTrue(2.45 <= la0 < la1 <= 3.8)
        self.assertTrue(100.7 <= lo0 < lo1 <= 102.55)

    def test_china_guard(self):
        # Chinese territory (AMap official boundary bitmap): mainland, HKSAR, Macao SAR,
        # Taiwan, Hainan and South China Sea islands stay on the licensed AMap basemap.
        for lat, lon in ((30.67, 104.06), (22.54, 114.06), (39.90, 116.40), (31.23, 121.47),
                         (22.30, 114.17), (22.19, 113.54), (25.04, 121.51), (18.25, 109.51),
                         (16.83, 112.34), (43.82, 87.62), (29.65, 91.11), (45.80, 126.53)):
            self.assertTrue(gs.is_china(lat, lon), (lat, lon))
        # Overseas cities are outside the guard, including ones the old crude rectangle
        # (18-54N / 73-135E) wrongly treated as China.
        for lat, lon in ((3.12, 101.70), (37.57, 126.98), (35.18, 129.07), (21.03, 105.85),
                         (28.61, 77.21), (27.72, 85.32), (33.59, 130.40), (35.68, 139.76),
                         (34.69, 135.50), (55.75, 37.62)):
            self.assertFalse(gs.is_china(lat, lon), (lat, lon))

    def test_mercator_roundtrip(self):
        for z in (2, 5, 8, 12, 15):
            for lat, lon in ((3.12, 101.70), (30.67, 104.06), (-33.9, 151.2)):
                x, y = gs.world_px(lat, lon, z)
                la, lo = gs.latlon_from_world(x, y, z)
                self.assertAlmostEqual(lat, la, places=7)
                self.assertAlmostEqual(lon, lo, places=7)

    def test_region_classification_and_gcj02_helper(self):
        # GCJ-02 conversion is applied by the UI only to China tracks (regionKey == "sichuan");
        # overseas tracks (e.g. Malaysia) stay in WGS-84.
        self.assertEqual(gs.classify(3.12, 101.70)[0], "malaysia")
        self.assertEqual(gs.classify(30.67, 104.06)[0], "sichuan")
        la2, lo2 = gs.wgs84_to_gcj02(30.67, 104.06)
        self.assertGreater(abs(la2 - 30.67) + abs(lo2 - 104.06), 1e-4)


class TestOfflinePack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        home = Path(os.environ.get("GPSSTUDIO_HOME") or ROOT)
        manifest = home / "maps" / "manifest.json"
        if not manifest.exists():
            raise unittest.SkipTest("offline pack not built (run tools/build_offline_maps.py)")
        gs.MAPS_DIR = home / "maps"
        gs.MAPS_MANIFEST = manifest
        gs._LOCAL_MAN = None
        gs._LOCAL_MAN_LOADED = False

    def test_world_frame_covered(self):
        self.assertTrue(gs.local_covers(2, 0, 0, 1024, 1024))
        img = gs.fetch_local_frame(2, 0, 0, 1024, 1024, 2.0)
        self.assertEqual(img.size, (2048, 2048))
        self.assertIsNone(img.getcolors(maxcolors=8192))  # lots of colours = real content

    def test_kl_detailed_frame_is_local(self):
        key = (10, 204544, 128384, 1152, 832, 1.0)
        self.assertTrue(gs.local_covers(*key[:5]))
        self.assertTrue(gs.frame_prefers_local(*key[:5]))
        info = {}
        img = gs.fetch_map_frame(key[0], key[1], key[2], key[3], key[4], "", 0.34, key[5], info=info)
        self.assertEqual(info.get("src"), "local")
        self.assertEqual(img.size, (1152, 832))

    def test_china_frames_never_prefer_offline(self):
        x, y = gs.world_px(30.67, 104.06, 8)
        self.assertFalse(gs.frame_prefers_local(8, int(x) - 512, int(y) - 384, 1024, 768))
        self.assertIsNone(gs.local_best_zoom(8, int(x) - 512, int(y) - 384, 1024, 768))
        x, y = gs.world_px(22.54, 114.06, 5)
        self.assertFalse(gs.frame_prefers_local(5, int(x) - 256, int(y) - 256, 512, 512))
        self.assertIsNone(gs.local_best_zoom(5, int(x) - 256, int(y) - 256, 512, 512))

    def test_global_overview_complete_to_z6(self):
        for z in range(0, 7):
            n = 1 << z
            self.assertTrue(gs.local_covers(z, 0, 0, n * 256, n * 256), "z%d" % z)

    def test_overseas_any_zoom_served_offline(self):
        # Casablanca has no regional detail pack: z16 falls back to the global z6 tiles and is upscaled
        x, y = gs.world_px(33.57, -7.59, 16)
        zi = 16
        key = (zi, int(x) - 1024, int(y) - 768, 2048, 1536, 1.0)
        self.assertEqual(gs.local_best_zoom(*key[:5]), 6)
        info = {}
        img = gs.fetch_map_frame(*key[:5], "", 0.34, key[5], info=info)
        self.assertEqual(info.get("src"), "local")
        self.assertEqual(img.size, (2048, 1536))

    def test_z15_detail_tiles_present(self):
        """High-detail OSM layer: z15 tiles exist for global cities, real 256px palette PNGs."""
        from PIL import Image
        man = gs.local_manifest()
        self.assertGreaterEqual(int(man.get("maxzoom", 0)), 15)
        cities = [("Seoul", 37.57, 126.98), ("Tokyo", 35.68, 139.76), ("Osaka", 34.69, 135.50),
                  ("Rome", 41.90, 12.50), ("New York", 40.75, -73.98), ("Sydney", -33.87, 151.21),
                  ("Dubai", 25.20, 55.27), ("Washington DC", 38.90, -77.04)]
        for label, lat, lon in cities:
            x, y = gs.world_px(lat, lon, 15)
            tx, ty = int(x) // 256, int(y) // 256
            p = gs.MAPS_DIR / "tiles" / "15" / str(tx) / ("%d.png" % ty)
            self.assertTrue(p.exists(), "missing z15 tile for %s: %s" % (label, p))
            im = Image.open(p)
            self.assertEqual(im.size, (256, 256), label)
            self.assertEqual(im.mode, "P", label)
            cols = im.convert("RGB").getcolors(maxcolors=65536)
            self.assertGreater(len(cols), 24, "tile for %s looks blank" % label)

    def test_seoul_z15_frame_is_local_detail(self):
        # previously blocked by the crude China rectangle; now outside the AMap-boundary guard
        self.assertFalse(gs.is_china(37.57, 126.98))
        x, y = gs.world_px(37.57, 126.98, 15)
        key = (15, int(x) - 256, int(y) - 192, 512, 384, 1.0)
        self.assertTrue(gs.local_covers(*key[:5]))
        self.assertEqual(gs.local_best_zoom(*key[:5]), 15)
        info = {}
        img = gs.fetch_map_frame(*key[:5], "", 0.34, 1.0, info=info)
        self.assertEqual(info.get("src"), "local")
        self.assertEqual(img.size, (512, 384))
        cols = img.getcolors(maxcolors=65536)
        self.assertIsNotNone(cols)
        self.assertGreater(len(cols), 80)

    def test_kl_lowres_frame_uses_local_z11(self):
        # Kuala Lumpur keeps the full metro extent at reduced resolution (z7-z11).
        x, y = gs.world_px(3.14, 101.70, 15)
        key = (15, int(x) - 256, int(y) - 192, 512, 384, 1.0)
        self.assertFalse(gs.local_covers(*key[:5]))
        self.assertEqual(gs.local_best_zoom(*key[:5]), 11)
        info = {}
        img = gs.fetch_map_frame(*key[:5], "", 0.34, 1.0, info=info)
        self.assertEqual(info.get("src"), "local")
        self.assertEqual(img.size, (512, 384))
        cols = img.getcolors(maxcolors=65536)
        self.assertIsNotNone(cols)
        self.assertGreater(len(cols), 80)  # rich colours => streets/buildings, not a blank fill

    def test_detail_regions_exclude_china(self):
        import json
        cfg = json.loads((ROOT / "tools" / "osm_regions.json").read_text(encoding="utf-8"))
        regions = cfg["regions"]
        self.assertGreaterEqual(len(regions), 80)
        z15_regions = [r for r in regions if int(r["maxzoom"]) >= 15]
        self.assertGreaterEqual(len(z15_regions), 80)
        names = {r["name"] for r in regions}
        for must in ("seoul", "osaka", "hanoi", "delhi", "dubai", "rome", "los-angeles",
                     "sydney", "rio-de-janeiro", "cape-town", "marrakech", "auckland"):
            self.assertIn(must, names)
        for r in regions:
            w, s, e, n = r["bbox"]
            self.assertFalse(gs.is_china((s + n) / 2.0, (w + e) / 2.0), r["name"])
            for lat, lon in ((s, w), (s, e), (n, w), (n, e)):
                self.assertFalse(gs.is_china(lat, lon), (r["name"], lat, lon))
            self.assertLessEqual(r["maxzoom"], 15)


class TestRenderModes(unittest.TestCase):
    def test_fast_and_hq_frames_render_tracks(self):
        from PIL import Image
        t = gs.parse_log(str(DEMO_LOG), 0)
        wpx0 = [[gs.world_px(p[0], p[1], 0) for p in t["pts"]]]
        w, h = 360, 240
        bg = Image.new("RGB", (w, h), "#cfe7e6")
        c = ((t["bounds"][0] + t["bounds"][2]) / 2.0, (t["bounds"][1] + t["bounds"][3]) / 2.0)
        for hq in (False, True):
            img = gs.render_map_scene(w, h, 12.0, c, None, None, [t], wpx0, 0, False,
                                      ss=2, hq=hq, bg=bg)
            self.assertEqual((img.size, img.mode), ((w, h), "RGB"))
            # 画面上应出现轨迹颜色之外的覆盖层像素（图例 / 比例尺 / 轨迹）
            cols = img.getcolors(maxcolors=100000)
            self.assertTrue(cols is None or len(cols) > 8)

    def test_decorless_frame_and_decor_overlay(self):
        # 拖拽插帧会把「地图+轨迹」超采样画面与固定装饰分开合成
        from PIL import Image, ImageDraw
        t = gs.parse_log(str(DEMO_LOG), 0)
        wpx0 = [[gs.world_px(p[0], p[1], 0) for p in t["pts"]]]
        w, h = 360, 240
        bg = Image.new("RGB", (w, h), "#cfe7e6")
        c = (3.12, 101.70)
        full = gs.render_map_scene(w, h, 12.0, c, None, None, [t], wpx0, 0, False,
                                   ss=1, hq=False, bg=bg, decor=True)
        bare = gs.render_map_scene(w, h, 12.0, c, None, None, [t], wpx0, 0, False,
                                   ss=1, hq=False, bg=bg, decor=False)
        self.assertNotEqual(full.tobytes(), bare.tobytes())
        out = bare.copy()
        gs.draw_scene_decor(ImageDraw.Draw(out, "RGBA"), w, h, 1, 12.0, c, [t], False, None)
        self.assertEqual((out.size, out.mode), ((w, h), "RGB"))

    def test_profile_chart_handles_long_track(self):
        from PIL import Image
        t = gs.parse_log(str(DEMO_LOG), 0)
        pts = []
        for i in range(6000):
            pts.append([3.1 + 0.01 * math.sin(i * 0.01), 101.7 + 0.01 * math.cos(i * 0.01),
                        30 + (i % 40), 10 + (i % 25), "12-26 %02d:%02d:%02d" % (i // 3600, i // 60 % 60, i % 60)])
        t2 = dict(t)
        t2["pts"] = pts
        t2["points"] = len(pts)
        img = gs.render_profile_chart(520, 120, t2, ss=2)
        self.assertEqual((img.size, img.mode), ((520, 120), "RGB"))


class TestWebEdition(unittest.TestCase):
    WEB = ROOT / "web"

    def test_static_files_present(self):
        for rel in ("index.html", "css/style.css", "js/parser.js", "js/app.js", "js/demo.js",
                    "js/config.example.js", "assets/logo.png"):
            self.assertTrue((self.WEB / rel).is_file(), rel)

    def test_example_config_has_no_real_key(self):
        text = (self.WEB / "js" / "config.example.js").read_text(encoding="utf-8")
        code = "\n".join(l for l in text.splitlines() if not l.strip().startswith("*"))
        self.assertNotRegex(code, r"[0-9a-f]{32}")

    def test_js_parser_matches_desktop(self):
        node = shutil.which("node")
        if not node:
            raise unittest.SkipTest("node not installed")
        script = ("const P=require('./web/js/parser.js');const fs=require('fs');"
                  "const t=P.parseLog(fs.readFileSync('examples/demo-kl.LOG','utf8'),'demo-kl.LOG',0);"
                  "console.log(JSON.stringify(t));")
        out = subprocess.run([node, "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        import json
        js = json.loads(out.stdout)
        py = gs.parse_log(str(DEMO_LOG), 0)
        for key in ("points", "badChecksum", "regionKey", "regionName", "distKm", "contKm", "walkKm",
                    "slowKm", "vehKm", "altMin", "altMax", "altAvg", "gainM", "lossM", "avgSpd", "maxSpd",
                    "durationH", "maxGapMin", "localStart", "localEnd", "bounds", "label", "color"):
            self.assertEqual(js[key], py[key], key)
        self.assertEqual(len(js["pts"]), py["points"])
        self.assertEqual(len(js["gaps"]), len(py["gaps"]))
        # spot-check point tuples (lat, lon, alt, speed, "MM-DD HH:MM:SS")
        for i in (0, py["points"] // 2, py["points"] - 1):
            self.assertEqual(js["pts"][i][:4], py["pts"][i][:4], i)
            self.assertEqual(js["pts"][i][4], py["pts"][i][4], i)



class TestPackIndex(unittest.TestCase):
    def test_pack_index_matches_manifest(self):
        import json
        idx_path = ROOT / "packs" / "index.json"
        if not idx_path.exists():
            self.skipTest("packs/index.json not generated (run tools/pack_offline.py)")
        idx = json.loads(idx_path.read_text(encoding="utf-8"))
        man_path = Path(os.environ.get("GPSSTUDIO_HOME") or ROOT) / "maps" / "manifest.json"
        if not man_path.exists():
            self.skipTest("offline pack not built")
        man = json.loads(man_path.read_text(encoding="utf-8"))
        osm = [r for r in man["regions"] if isinstance(r, dict) and r.get("source") == "osm-vector"]
        self.assertEqual(idx["pack_count"], len(osm))
        self.assertEqual({p["name"] for p in idx["packs"]}, {r["name"] for r in osm})
        for p in idx["packs"]:
            self.assertRegex(p["sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(int(p["tiles"]), 0)
            self.assertGreater(int(p["bytes"]), 0)

    def test_pack_url_github_release(self):
        spec = importlib.util.spec_from_file_location("fetch_packs_tool", str(ROOT / "tools" / "fetch_packs.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        idx = {"base_url": "https://github.com/OWNER/REPO/releases/latest/download/"}
        url = mod.pack_url(idx, "file:///G:/GPSStudio/packs/", "gpsstudio-pack-seoul.zip", "me/gps")
        self.assertEqual(url, "https://github.com/me/gps/releases/latest/download/gpsstudio-pack-seoul.zip")
        local = mod.pack_url(idx, "file:///G:/GPSStudio/packs/", "gpsstudio-pack-seoul.zip", "")
        self.assertEqual(local, "file:///G:/GPSStudio/packs/gpsstudio-pack-seoul.zip")


class TestSecretStore(unittest.TestCase):
    """高德密钥 DPAPI 加密存储：明文文件不含密钥、加解密往返一致。"""

    def test_keys_encrypted_and_roundtrip(self):
        import json
        cfg_file, sec_file = gs.CFG_FILE, gs.SECRET_FILE
        bak_cfg = cfg_file.read_bytes() if cfg_file.exists() else None
        bak_sec = sec_file.read_bytes() if sec_file.exists() else None
        try:
            cfg = dict(gs.DEFAULT_CFG)
            cfg.update({"amap_rest_key": "UT_rest_key", "amap_key": "UT_js_key",
                        "amap_security_code": "UT_jscode", "auto_open": True})
            self.assertTrue(gs.save_cfg(cfg))
            self.assertTrue(sec_file.exists())
            # 明文配置文件不再包含密钥
            plain = json.loads(cfg_file.read_text(encoding="utf-8"))
            for k in gs._SECRET_KEYS:
                self.assertNotIn(k, plain)
            # 加密存储文件里也搜不到明文密钥
            raw = sec_file.read_text(encoding="utf-8")
            for v in ("UT_rest_key", "UT_js_key", "UT_jscode"):
                self.assertNotIn(v, raw)
            # 解密往返一致
            loaded = gs.load_cfg()
            self.assertEqual(loaded["amap_rest_key"], "UT_rest_key")
            self.assertEqual(loaded["amap_key"], "UT_js_key")
            self.assertEqual(loaded["amap_security_code"], "UT_jscode")
            self.assertEqual(loaded["auto_open"], True)
        finally:
            if bak_cfg is None:
                cfg_file.unlink(missing_ok=True)
            else:
                cfg_file.write_bytes(bak_cfg)
            if bak_sec is None:
                sec_file.unlink(missing_ok=True)
            else:
                sec_file.write_bytes(bak_sec)

if __name__ == "__main__":
    unittest.main()
