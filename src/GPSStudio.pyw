# -*- coding: utf-8 -*-
"""GPS Studio — 拖入 .LOG 即生成高德轨迹图的桌面应用（仿 Photoshop 菜单栏 + 画布布局）"""
import sys, os, json, math, re, zlib, base64, time, webbrowser, traceback, shutil, hashlib
import threading
from collections import OrderedDict
from datetime import datetime, timedelta
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))
try:
    # China territory guard: bitmap generated from AMap's official country boundary
    # (tools/build_china_guard.py).  Inside -> licensed AMap online basemap only.
    from china_guard import is_china
except Exception:  # pragma: no cover - fallback if the guard module is missing
    def is_china(lat, lon):
        """粗略判断是否在中国境内（兜底矩形；正常使用 src/china_guard.py 的国界位图）。"""
        return 18.0 <= lat <= 54.0 and 73.0 <= lon <= 135.0

APP_NAME = "GPS Studio"
VERSION = "2.9"
COLORS = ["#e0603a", "#0f8a80", "#e39a2d", "#3f6f9e", "#7d6a9c", "#2d9bb5", "#7fa650", "#f08a4b"]
TEMPLATE_B64 = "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"
DEFAULT_CFG = {"amap_rest_key": "", "amap_key": "", "amap_security_code": "", "auto_open": False}


# ---------------------------------------------------------------- 基础工具
def base_dir():
    """软件数据目录：打包后为 exe 所在目录；开发时可用 GPSSTUDIO_HOME 指向部署目录。"""
    env = os.environ.get("GPSSTUDIO_HOME")
    if env:
        return Path(env).resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def out_dir():
    for cand in (base_dir() / "output", Path.home() / "GPSStudio_output"):
        try:
            cand.mkdir(parents=True, exist_ok=True)
            return cand
        except Exception:
            continue
    return Path.home()


def asset_path(name):
    """查找随程序打包/部署的资源（assets/logo_256.png、icon.ico 等）。"""
    roots = []
    mp = getattr(sys, "_MEIPASS", None)
    if mp:
        roots.append(Path(mp))
    roots.append(base_dir())
    for r in roots:
        p = r / "assets" / name
        if p.exists():
            return p
    return None


CFG_FILE = base_dir() / "config.json"
SECRET_FILE = base_dir() / "config.secret"   # 高德密钥加密存储（Windows DPAPI，仅本机当前用户可解密）
_SECRET_KEYS = ("amap_rest_key", "amap_key", "amap_security_code")
_SECRET_ENTROPY = b"GPSStudio.SecretStore.v1"


def _dpapi_available():
    if os.name != "nt":
        return False
    try:
        import ctypes
        return hasattr(ctypes, "windll") and ctypes.windll.crypt32 is not None
    except Exception:
        return False


def _local_free(pb):
    """释放 DPAPI 输出缓冲（LocalFree），兼容 64 位句柄。"""
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.LocalFree.argtypes = [ctypes.c_void_p]
        k32.LocalFree.restype = ctypes.c_void_p
        h = ctypes.cast(pb, ctypes.c_void_p)
        if h.value:
            k32.LocalFree(h)
    except Exception:
        pass


def _dpapi_protect(data):
    """Windows DPAPI 加密：绑定当前用户 + 软件熵，拷到其它机器/用户无法解密。"""
    import ctypes
    from ctypes import wintypes

    class _BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def _blob(b):
        return _BLOB(len(b), ctypes.cast(ctypes.create_string_buffer(b, len(b)),
                                         ctypes.POINTER(ctypes.c_char)))

    cin, cout, ent = _blob(data), _BLOB(), _blob(_SECRET_ENTROPY)
    if not ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(cin), None, ctypes.byref(ent), None, None, 0x1, ctypes.byref(cout)):
        raise OSError("CryptProtectData failed")
    try:
        return ctypes.string_at(cout.pbData, cout.cbData)
    finally:
        _local_free(cout.pbData)


def _dpapi_unprotect(blob):
    import ctypes
    from ctypes import wintypes

    class _BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def _blob(b):
        return _BLOB(len(b), ctypes.cast(ctypes.create_string_buffer(b, len(b)),
                                         ctypes.POINTER(ctypes.c_char)))

    cin, cout, ent = _blob(blob), _BLOB(), _blob(_SECRET_ENTROPY)
    if not ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(cin), None, ctypes.byref(ent), None, None, 0x1, ctypes.byref(cout)):
        raise OSError("CryptUnprotectData failed")
    try:
        return ctypes.string_at(cout.pbData, cout.cbData)
    finally:
        _local_free(cout.pbData)


def load_secrets():
    """读取 DPAPI 加密密钥存储；返回 {} 表示没有或解不开。"""
    try:
        if _dpapi_available() and SECRET_FILE.exists():
            raw = json.loads(SECRET_FILE.read_text(encoding="utf-8"))
            data = _dpapi_unprotect(base64.b64decode(raw.get("blob", "")))
            d = json.loads(data.decode("utf-8"))
            return {k: d[k] for k in _SECRET_KEYS if k in d}
    except Exception:
        traceback.print_exc()
    return {}


def save_secrets(sec):
    """写入 DPAPI 加密密钥存储；成功返回 True。"""
    try:
        if not _dpapi_available():
            return False
        blob = _dpapi_protect(json.dumps({k: sec.get(k, "") for k in _SECRET_KEYS},
                                         ensure_ascii=False).encode("utf-8"))
        SECRET_FILE.write_text(json.dumps({
            "v": 1, "alg": "dpapi-user", "note": "AMap keys, encrypted per-user; do not commit",
            "blob": base64.b64encode(blob).decode("ascii")}, indent=2), encoding="utf-8")
        return True
    except Exception:
        traceback.print_exc()
        return False
LIB_DIR = base_dir() / "library"          # 素材库：拖入的 .LOG 原件副本保存在这里
LIB_INDEX = LIB_DIR / "library.json"
MAPS_DIR = base_dir() / "maps"            # 离线底图包：Natural Earth（全球 z0–z6）+ OpenStreetMap 高细节瓦片（区域 z7–z15）
MAPS_MANIFEST = MAPS_DIR / "manifest.json"


def lib_load():
    """读取素材库索引（条目：id/name/src/saved/size/added）。"""
    try:
        if LIB_INDEX.exists():
            data = json.loads(LIB_INDEX.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [e for e in data if isinstance(e, dict) and e.get("saved")]
    except Exception:
        pass
    return []


def lib_save(entries):
    try:
        LIB_DIR.mkdir(parents=True, exist_ok=True)
        tmp = LIB_INDEX.with_suffix(".tmp")
        tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, LIB_INDEX)
        return True
    except Exception:
        return False


def lib_add_file(src_path, entries):
    """把原始 .LOG 复制到素材库；同一原路径只保留一份，返回条目。"""
    src = Path(src_path)
    rp = str(src.resolve())
    for e in entries:
        if e.get("src") == rp and (LIB_DIR / e.get("saved", "")).exists():
            return e
    LIB_DIR.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1(rp.encode("utf-8", "ignore")).hexdigest()[:8]
    suffix = src.suffix or ".LOG"
    saved = f"{src.stem}_{h}{suffix}"
    dst = LIB_DIR / saved
    if not dst.exists():
        shutil.copy2(str(src), str(dst))
    entry = {"id": h, "name": src.name, "src": rp, "saved": saved,
             "size": dst.stat().st_size, "added": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    entries[:] = [e for e in entries if e.get("id") != h]
    entries.append(entry)
    lib_save(entries)
    return entry


def load_cfg():
    cfg = dict(DEFAULT_CFG)
    # 1) 优先读 DPAPI 加密密钥存储
    for k, v in load_secrets().items():
        cfg[k] = v
    # 2) 明文配置文件（只应含非敏感设置；旧版本遗留的明文密钥会被自动迁移）
    src_file = None
    for p in (CFG_FILE, Path.home() / ".gps_studio_config.json"):
        try:
            if p.exists():
                cfg.update(json.loads(p.read_text(encoding="utf-8")))
                src_file = p
                break
        except Exception:
            pass
    # 3) 迁移：把明文文件里的密钥移入加密存储，并从明文文件中删除
    plain = {k: str(cfg.get(k, "")) for k in _SECRET_KEYS if cfg.get(k)}
    if plain:
        merged = {**load_secrets(), **plain}
        if save_secrets(merged):
            cfg.update(merged)
            if src_file is not None:
                try:
                    cleaned = {k: v for k, v in json.loads(
                        src_file.read_text(encoding="utf-8")).items() if k not in _SECRET_KEYS}
                    src_file.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
                except Exception:
                    pass
    return cfg


def save_cfg(cfg):
    sec = {k: cfg.get(k, "") for k in _SECRET_KEYS}
    rest = {k: v for k, v in cfg.items() if k not in _SECRET_KEYS}
    if save_secrets(sec):
        # 密钥已入加密存储；明文文件只写非敏感设置，并清除历史遗留密钥
        for p in (CFG_FILE, Path.home() / ".gps_studio_config.json"):
            try:
                if p.exists():
                    old = json.loads(p.read_text(encoding="utf-8"))
                    rest = {**old, **rest}
                    rest = {k: v for k, v in rest.items() if k not in _SECRET_KEYS}
                p.write_text(json.dumps(rest, ensure_ascii=False, indent=2), encoding="utf-8")
                return True
            except Exception:
                continue
        return False
    # 回退：DPAPI 不可用（非 Windows）时维持明文行为
    for p in (CFG_FILE, Path.home() / ".gps_studio_config.json"):
        try:
            p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            return True
        except Exception:
            continue
    return False


def haversine(a, b):
    R = 6371008.8
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = p2 - p1
    dl = math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def sec_of(s):
    """'MM-DD HH:MM:SS' -> 可比较的秒数，用于识别 >180s 的时间断档"""
    d, t = s.split(" ")
    mo, da = (int(x) for x in d.split("-"))
    hh, mi, ss = (int(x) for x in t.split(":"))
    return ((mo * 31 + da) * 24 + hh) * 3600 + mi * 60 + ss


# ---------------------------------------------------------------- NMEA 解析
def nmea_cs(line):
    if "*" not in line:
        return None, None
    body, cs = line.split("*", 1)
    if not body.startswith("$"):
        return None, None
    x = 0
    for c in body[1:]:
        x ^= ord(c)
    return "%02X" % x, cs.strip().upper()


def dmd(v, hemi):
    whole, frac = v.split(".")
    dm = int(whole)
    d, m = dm // 100, dm % 100 + float("0." + frac)
    deg = d + m / 60.0
    return -deg if hemi in ("S", "W") else deg


def classify(lat, lon):
    if is_china(lat, lon):
        return ("sichuan", "中国境内")
    if 0.5 <= lat <= 7.5 and 99 <= lon <= 120:
        return ("malaysia", "马来西亚")
    return ("malaysia", "境外")


def parse_log(path, idx=0):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    raw, bad = [], 0
    pending = None
    for line in lines:
        if not line.startswith("$"):
            continue
        calc, given = nmea_cs(line)
        if calc != given:
            bad += 1
        parts = line.split("*")[0].split(",")
        kind = parts[0]
        if kind == "$GPGGA" and len(parts) >= 11:
            t, lat, ns, lon, ew = parts[1:6]
            try:
                pending = (t, dmd(lat, ns), dmd(lon, ew), float(parts[9]) if parts[9] else None)
            except Exception:
                pending = None
        elif kind == "$GPRMC" and len(parts) >= 10 and pending and pending[0] == parts[1]:
            t, status, lat, ns, lon, ew, spd, cog, date = parts[1:10]
            try:
                hh, mm, ss = int(t[0:2]), int(t[2:4]), float(t[4:])
                base = datetime(2000 + int(date[4:6]), int(date[2:4]), int(date[0:2]))
                dt = base + timedelta(hours=hh, minutes=mm, seconds=ss)
            except Exception:
                pending = None
                continue
            raw.append({"epoch": dt.timestamp(), "lat": pending[1], "lon": pending[2],
                        "alt": pending[3], "local": (dt + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S")})
            pending = None
    if not raw:
        raise ValueError("未解析到有效的 GGA/RMC 定位点")

    comp, dists = [], [0.0]
    for i, p in enumerate(raw):
        spd = 0.0
        if i > 0:
            dt = p["epoch"] - raw[i - 1]["epoch"]
            if 0 < dt <= 180:
                spd = round(haversine((raw[i - 1]["lat"], raw[i - 1]["lon"]), (p["lat"], p["lon"])) / dt * 3.6, 1)
        comp.append([round(p["lat"], 6), round(p["lon"], 6),
                     round(p["alt"], 1) if p["alt"] is not None else None, spd, p["local"][5:]])

    tot = cont = walk = slow = veh = gain = loss = 0.0
    gaps = []
    for i in range(1, len(raw)):
        dt = raw[i]["epoch"] - raw[i - 1]["epoch"]
        dd = haversine((raw[i - 1]["lat"], raw[i - 1]["lon"]), (raw[i]["lat"], raw[i]["lon"]))
        tot += dd
        dists.append(dists[-1] + dd)
        if 0 < dt <= 180:
            cont += dd
            v = dd / dt * 3.6
            if v <= 2:
                slow += dd
            elif v <= 15:
                walk += dd
            else:
                veh += dd
        if dt > 180:
            gaps.append([raw[i - 1]["local"], raw[i]["local"], round(dt / 60, 1)])
        if raw[i]["alt"] is not None and raw[i - 1]["alt"] is not None:
            da = raw[i]["alt"] - raw[i - 1]["alt"]
            gain += da if da > 0 else 0
            loss += -da if da < 0 else 0
    duration = raw[-1]["epoch"] - raw[0]["epoch"]
    alts = [p["alt"] for p in raw if p["alt"] is not None] or [0]
    rk, rn = classify(raw[0]["lat"], raw[0]["lon"])
    max_gap = max([g[2] for g in gaps], default=0)
    return {
        "id": idx, "file": Path(path).name, "path": str(path),
        "label": f"{raw[0]['local'][5:10]} {raw[0]['local'][11:16]}–{raw[-1]['local'][11:16]}",
        "color": COLORS[idx % len(COLORS)],
        "region": rn, "regionKey": rk, "regionName": rn,
        "points": len(raw), "lines": len(lines), "badChecksum": bad,
        "localStart": raw[0]["local"], "localEnd": raw[-1]["local"],
        "durationH": round(duration / 3600, 2), "maxGapMin": max_gap, "gaps": gaps,
        "start": [round(raw[0]["lat"], 6), round(raw[0]["lon"], 6), comp[0][2]],
        "end": [round(raw[-1]["lat"], 6), round(raw[-1]["lon"], 6), comp[-1][2]],
        "bounds": [round(min(p["lat"] for p in raw), 5), round(min(p["lon"] for p in raw), 5),
                   round(max(p["lat"] for p in raw), 5), round(max(p["lon"] for p in raw), 5)],
        "distKm": round(tot / 1000, 2), "contKm": round(cont / 1000, 2),
        "walkKm": round(walk / 1000, 2), "slowKm": round(slow / 1000, 2), "vehKm": round(veh / 1000, 2),
        "altMin": round(min(alts), 1), "altMax": round(max(alts), 1), "altAvg": round(sum(alts) / len(alts), 1),
        "gainM": round(gain), "lossM": round(loss),
        "avgSpd": round(tot / 1000 / (duration / 3600), 2) if duration > 0 else 0,
        "maxSpd": round(max([p[3] for p in comp] or [0]), 1),
        "pts": comp, "_raw": raw,
    }


# ---------------------------------------------------------------- 生成 HTML
TPL_CACHE = None


def template():
    global TPL_CACHE
    if TPL_CACHE is None:
        TPL_CACHE = zlib.decompress(base64.b64decode(TEMPLATE_B64)).decode("utf-8")
    return TPL_CACHE


def generate_html(tracks, cfg):
    tracks = [{k: v for k, v in t.items() if not k.startswith("_") and k != "path"} for t in tracks]
    regions = []
    if any(t["regionKey"] == "sichuan" for t in tracks):
        regions.append({"key": "sichuan", "title": "中国境内轨迹",
                        "sub": "WGS-84 坐标平面示意（非地图底图），灰色虚线为时间断档 >3 分钟的连接段"})
    if any(t["regionKey"] == "malaysia" for t in tracks):
        regions.append({"key": "malaysia", "title": "境外轨迹",
                        "sub": "WGS-84 坐标平面示意（非地图底图），不做 GCJ-02 偏移转换"})
    data = json.dumps({"tracks": tracks, "regions": regions}, ensure_ascii=False, separators=(",", ":"))
    html = template().replace("__GPS_DATA__", data)
    html = re.sub(r'const AMAP_KEY = "[^"]*";',
                  'const AMAP_KEY = "%s";' % (cfg.get("amap_key") or ""), html, count=1)
    html = re.sub(r'const AMAP_SECURITY_CODE = "[^"]*";',
                  'const AMAP_SECURITY_CODE = "%s";' % (cfg.get("amap_security_code") or ""), html, count=1)
    out = out_dir() / "gps_tracks_amap.html"
    out.write_text(html, encoding="utf-8")
    return out


# ---------------------------------------------------------------- 地图坐标 / 高德静态地图
def _tlat(x, y):
    ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320.0 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
    return ret


def _tlng(x, y):
    ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
    return ret


def wgs84_to_gcj02(lat, lon):
    """WGS-84 -> GCJ-02（仅中国境内使用）"""
    a, ee = 6378245.0, 0.00669342162296594323
    dlat = _tlat(lon - 105.0, lat - 35.0)
    dlon = _tlng(lon - 105.0, lat - 35.0)
    rad = lat / 180.0 * math.pi
    magic = 1 - ee * math.sin(rad) ** 2
    sqrt_magic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((a * (1 - ee)) / (magic * sqrt_magic) * math.pi)
    dlon = (dlon * 180.0) / (a / sqrt_magic * math.cos(rad) * math.pi)
    return lat + dlat, lon + dlon


def world_px(lat, lon, zoom):
    n = 256.0 * (2 ** zoom)
    x = (lon + 180.0) / 360.0 * n
    s = min(max(math.sin(math.radians(lat)), -0.9999), 0.9999)
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


def latlon_from_world(x, y, zoom):
    n = 256.0 * (2 ** zoom)
    lon = x / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lat, lon


def speed_color(v):
    if v <= 5:
        return "#16a34a"
    if v <= 15:
        return "#2563eb"
    if v <= 30:
        return "#f59e0b"
    return "#dc2626"


def fetch_static_map(lat, lon, zoom, w, h, key, scale=2):
    import io
    import requests
    from PIL import Image
    if not key or key.startswith("Please apply"):
        raise RuntimeError("未配置高德 Web 服务 Key")
    w = int(min(max(w, 100), 1024))
    h = int(min(max(h, 100), 1024))
    url = "https://restapi.amap.com/v3/staticmap"
    params = {"location": "%.6f,%.6f" % (lon, lat), "zoom": int(zoom),
              "size": "%d*%d" % (w, h), "scale": scale, "key": key}
    r = requests.get(url, params=params, timeout=15)
    ctype = r.headers.get("content-type", "")
    if r.status_code != 200 or not ctype.startswith("image"):
        try:
            msg = r.json().get("info", r.text[:120])
        except Exception:
            msg = "HTTP %s" % r.status_code
        raise RuntimeError("高德静态地图返回异常：%s" % msg)
    return Image.open(io.BytesIO(r.content)).convert("RGB")


def _amap_err(r):
    try:
        return r.json().get("info", r.text[:100])
    except Exception:
        return "HTTP %s" % r.status_code


_MAP_QPS_LOCK = threading.Lock()   # 全局串行化静态地图请求，避免多线程并发触发 QPS 限制
_MAP_LAST_REQ = [0.0]


def frame_center_latlon(zi, x0, y0, bw, bh):
    return latlon_from_world(x0 + bw / 2.0, y0 + bh / 2.0, zi)


ESRI_EXPORT = ("https://server.arcgisonline.com/ArcGIS/rest/services/"
               "World_Street_Map/MapServer/export")
ESRI_MAX_SIDE = 2048


def fetch_esri_frame(zi, x0, y0, bw, bh, scale=2.0):
    """境外底图：Esri World Street Map 导出接口（单次请求返回整个矩形，WGS-84 / Web Mercator）。

    高德静态地图在境外只有 z<=7 的粗略底图（z8~9 空白、z10+ 直接返回 RETURN_TIMEOUT），
    放大后没有街道细节，所以境外细节视图由 Esri 提供，坐标同样是 Web Mercator，与本地投影严格一致。
    scale 为底图像素 / 世界像素 的倍率（按屏幕缩放级别自适应，够清晰又不至于让导出图过大变慢）。
    """
    import io
    import requests
    from PIL import Image
    zi, x0, y0, bw, bh = int(zi), int(x0), int(y0), int(bw), int(bh)
    scale = max(0.5, min(2.0, float(scale or 2.0)))
    lat_n, lon_w = latlon_from_world(x0, y0, zi)
    lat_s, lon_e = latlon_from_world(x0 + bw, y0 + bh, zi)
    ow, oh = max(1, int(round(bw * scale))), max(1, int(round(bh * scale)))
    f = min(1.0, float(ESRI_MAX_SIDE) / max(ow, oh, 1))
    w, h = max(1, int(round(ow * f))), max(1, int(round(oh * f)))
    params = {
        "bbox": "%.8f,%.8f,%.8f,%.8f" % (lon_w, lat_s, lon_e, lat_n),
        "bboxSR": "4326", "imageSR": "3857",
        "size": "%d,%d" % (w, h), "format": "jpg", "f": "image",
    }
    err = "网络异常"
    for attempt in range(3):
        try:
            r = requests.get(ESRI_EXPORT, params=params, timeout=30,
                             headers={"User-Agent": "GPSStudio/%s" % VERSION})
        except requests.RequestException as ex:
            err = "网络异常：%s" % ex
            time.sleep(0.4 + attempt * 0.4)
            continue
        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
            try:
                im = Image.open(io.BytesIO(r.content)).convert("RGB")
            except Exception as ex:
                err = "图像解码失败：%s" % ex
                continue
            if im.size != (ow, oh):
                im = im.resize((ow, oh), Image.LANCZOS)
            return im
        err = "HTTP %s" % r.status_code
        time.sleep(0.4 + attempt * 0.4)
    raise RuntimeError("海外底图请求失败：%s" % err)


def _map_is_blank(im):
    """判断底图是否为「空白占位」：高德静态图境外 z8~9 会返回整张米色底 + 水印的图。"""
    try:
        from PIL import ImageStat
        st = ImageStat.Stat(im.convert("L"))
        return (st.stddev[0] if st.stddev else 0.0) < 10.0
    except Exception:
        return False


# ---------------------------------------------------------------- 离线底图包（Natural Earth + OpenStreetMap）
# 软件目录下的 maps/ 存放 XYZ PNG 瓦片（z0–z6 全球总览 + 区域放大，如吉隆坡 z6–z12），
# 全球总览：Natural Earth（公有领域），tools/build_offline_maps.py 生成；
# 高细节区域（z7–z15）：OpenStreetMap 数据（ODbL）经 OpenFreeMap 矢量瓦片，由 tools/build_osm_detail.py 自绘。
_LOCAL_LOCK = threading.Lock()
_LOCAL_MAN = None
_LOCAL_MAN_LOADED = False
LOCAL_OCEAN = "#cfe7e6"
# 已解码（并按目标尺寸缩放）的离线瓦片 LRU 缓存：拖动/缩放后重叠瓦片无需反复读盘解码
_TILE_CACHE = OrderedDict()
_TILE_CACHE_LOCK = threading.Lock()
_TILE_CACHE_BYTES = [0]
_TILE_CACHE_MAX_BYTES = 48 * 1024 * 1024
_TILE_CACHE_MAX_ENTRIES = 512


def local_manifest(force=False):
    """读取离线底图包 manifest.json（带覆盖索引），没有包时返回 None。"""
    global _LOCAL_MAN, _LOCAL_MAN_LOADED
    if _LOCAL_MAN_LOADED and not force:
        return _LOCAL_MAN
    with _LOCAL_LOCK:
        if _LOCAL_MAN_LOADED and not force:
            return _LOCAL_MAN
        man = None
        try:
            if MAPS_MANIFEST.exists():
                data = json.loads(MAPS_MANIFEST.read_text(encoding="utf-8"))
                if (isinstance(data, dict) and int(data.get("tile_size", 0)) == 256
                        and isinstance(data.get("coverage"), list)):
                    # Merge optional per-city add-on packs installed in maps/packs/*.json
                    # (each city zip drops its PNG tiles into maps/tiles/ and one json here).
                    packs_dir = MAPS_MANIFEST.parent / "packs"
                    if packs_dir.is_dir():
                        data["regions"] = list(data.get("regions", []))
                        seen_names = {r.get("name") for r in data["regions"] if isinstance(r, dict)}
                        cov_keys = set()
                        for c in data["coverage"]:
                            try:
                                cov_keys.add((int(c["z"]), int(c["x0"]), int(c["x1"]), int(c["y0"]), int(c["y1"])))
                            except Exception:
                                continue
                        extra_tiles = 0
                        for pf in sorted(packs_dir.glob("*.json")):
                            try:
                                pk = json.loads(pf.read_text(encoding="utf-8"))
                                regs_in = pk.get("regions")
                                if not isinstance(regs_in, list):
                                    regs_in = [pk["region"]] if isinstance(pk.get("region"), dict) else []
                                for reg in regs_in:
                                    if isinstance(reg, dict) and reg.get("name") not in seen_names:
                                        data["regions"].append(reg)
                                        seen_names.add(reg.get("name"))
                                for c in pk.get("coverage", []):
                                    k = (int(c["z"]), int(c["x0"]), int(c["x1"]), int(c["y0"]), int(c["y1"]))
                                    if k not in cov_keys:
                                        cov_keys.add(k)
                                        data["coverage"].append(
                                            {"z": k[0], "x0": k[1], "x1": k[2], "y0": k[3], "y1": k[4]})
                                extra_tiles += int(pk.get("tiles", 0))
                            except Exception:
                                continue
                        if extra_tiles:
                            data["tiles"] = int(data.get("tiles", 0) or 0) + extra_tiles
                    idx = {}
                    for c in data["coverage"]:
                        try:
                            zi = int(c["z"])
                            idx.setdefault(zi, []).append(
                                (int(c["x0"]), int(c["x1"]), int(c["y0"]), int(c["y1"])))
                        except Exception:
                            continue
                    data["_index"] = idx
                    man = data
        except Exception:
            man = None
        _LOCAL_MAN, _LOCAL_MAN_LOADED = man, True
    return man


def install_map_pack_zip(zip_path, dest_root, progress_cb=None):
    """Safely extract a map-pack zip into the app folder, writing ONLY inside maps/.

    Rejects path traversal ("..") and non-maps entries. Returns number of files written.
    """
    import zipfile
    root = Path(dest_root).resolve()
    root_prefix = str(root) + os.sep
    with zipfile.ZipFile(str(zip_path)) as zf:
        items = []
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            if name.startswith("GPSStudio/maps/"):
                name = name[len("GPSStudio/"):]
            if not name.startswith("maps/") or name.startswith("/") or ".." in name.split("/"):
                continue
            target = (root / name).resolve()
            if not str(target).startswith(root_prefix):
                continue
            items.append((info, target))
        total = len(items)
        for i, (info, target) in enumerate(items, 1):
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst, 256 * 1024)
            if progress_cb and (i % 200 == 0 or i == total):
                progress_cb(i, total)
    local_manifest(force=True)
    return total


def _local_tile_span(zi, x0, y0, bw, bh):
    n = 1 << int(zi)
    tx0 = int(math.floor(x0 / 256.0))
    tx1 = int(math.floor((x0 + bw - 1e-9) / 256.0))
    ty0 = max(0, int(math.floor(y0 / 256.0)))
    ty1 = min(n - 1, int(math.floor((y0 + bh - 1e-9) / 256.0)))
    return n, tx0, tx1, ty0, ty1


def local_covers(zi, x0, y0, bw, bh, check_files=True):
    """离线包是否完整覆盖该底图帧（对应缩放级 + 瓦片范围，且文件存在）。"""
    man = local_manifest()
    if not man:
        return False
    zi = int(zi)
    covs = man.get("_index", {}).get(zi)
    if not covs:
        return False
    n, tx0, tx1, ty0, ty1 = _local_tile_span(zi, x0, y0, bw, bh)
    if ty0 > ty1 or tx1 < tx0:
        return False
    for tx in range(tx0, tx1 + 1):
        xm = tx % n
        if not any(cx0 <= xm <= cx1 and cy0 <= ty0 and cy1 >= ty1 for cx0, cx1, cy0, cy1 in covs):
            return False
    if check_files:
        tdir = MAPS_DIR / "tiles" / str(zi)
        ext = str(man.get("format", "png"))
        for tx in range(tx0, tx1 + 1):
            xm = tx % n
            for ty in range(ty0, ty1 + 1):
                if not (tdir / str(xm) / ("%d.%s" % (ty, ext))).exists():
                    return False
    return True


def fetch_local_frame(zi, x0, y0, bw, bh, scale=2.0):
    """从本地离线瓦片包拼接一张底图帧，输出 (bw*scale, bh*scale) 的 RGB 图。

    与在线底图使用同一套 Web Mercator 世界像素坐标，按整数像素贴到
    (tx*256 - x0) * scale 位置，保证与轨迹逐像素对齐。
    """
    from PIL import Image
    man = local_manifest()
    if not man:
        raise RuntimeError("未找到离线地图包")
    zi = int(zi)
    x0, y0, bw, bh = float(x0), float(y0), float(bw), float(bh)
    scale = max(0.25, min(4.0, float(scale or 2.0)))
    n = 1 << zi
    ow, oh = int(round(bw * scale)), int(round(bh * scale))
    if ow < 1 or oh < 1:
        raise RuntimeError("无效的底图尺寸")
    out = Image.new("RGB", (ow, oh), LOCAL_OCEAN)
    tw = max(1, int(round(256 * scale)))
    ext = str(man.get("format", "png"))
    tdir = MAPS_DIR / "tiles" / str(zi)
    _, tx0, tx1, ty0, ty1 = _local_tile_span(zi, x0, y0, bw, bh)
    for tx in range(tx0, tx1 + 1):
        xm = tx % n
        for ty in range(ty0, ty1 + 1):
            fp = tdir / str(xm) / ("%d.%s" % (ty, ext))
            if not fp.exists():
                raise RuntimeError("离线瓦片缺失 z%d/%d/%d" % (zi, xm, ty))
            ck = (str(fp), tw)
            with _TILE_CACHE_LOCK:
                tile = _TILE_CACHE.get(ck)
                if tile is not None:
                    _TILE_CACHE.move_to_end(ck)
            if tile is None:
                with Image.open(fp) as im:
                    tile = im.convert("RGB")
                if tile.size != (256, 256):
                    tile = tile.resize((256, 256), Image.LANCZOS)
                if tw != 256:
                    tile = tile.resize((tw, tw), Image.LANCZOS)
                tile.load()
                nbytes = tile.size[0] * tile.size[1] * 3
                with _TILE_CACHE_LOCK:
                    old = _TILE_CACHE.pop(ck, None)
                    if old is not None:
                        _TILE_CACHE_BYTES[0] -= old.size[0] * old.size[1] * 3
                    _TILE_CACHE[ck] = tile
                    _TILE_CACHE_BYTES[0] += nbytes
                    while ((_TILE_CACHE_BYTES[0] > _TILE_CACHE_MAX_BYTES
                            or len(_TILE_CACHE) > _TILE_CACHE_MAX_ENTRIES)
                           and len(_TILE_CACHE) > 1):
                        _, ev = _TILE_CACHE.popitem(last=False)
                        _TILE_CACHE_BYTES[0] -= ev.size[0] * ev.size[1] * 3
            dx = int(round((tx * 256.0 - x0) * scale))
            dy = int(round((ty * 256.0 - y0) * scale))
            sx0, sy0 = max(0, -dx), max(0, -dy)
            sx1, sy1 = min(tw, ow - dx), min(tw, oh - dy)
            if sx1 > sx0 and sy1 > sy0:
                out.paste(tile.crop((sx0, sy0, sx1, sy1)), (dx + sx0, dy + sy0))
    return out


_LOCAL_BEST_CACHE = {}
_LOCAL_BEST_LOCK = threading.Lock()


def local_best_zoom(zi, x0, y0, bw, bh):
    """返回能覆盖该帧的最高离线缩放级 z' <= zi；离线包不可用或帧中心在中国境内时返回 None。

    中国境内帧默认不算“可由离线包提供”：中国地图展示必须由合规的在线地图服务提供。
    纯离线模式（未配置高德 Key）下，境内有离线瓦片的区域（北上广深街道级等）同样可离线提供。
    若当前级别没有更细的离线瓦片（例如境外放大到 z14，而离线包只有全球 z0–z6 + 区域细节），
    则退到较低级别并放大补足，保证境外画面始终有离线底图、可断网。
    """
    zi = int(zi)
    la, lo = frame_center_latlon(zi, x0, y0, bw, bh)
    if is_china(la, lo) and not _OFFLINE_CHINA[0]:
        return None
    key = (zi, float(x0), float(y0), float(bw), float(bh))
    with _LOCAL_BEST_LOCK:
        if key in _LOCAL_BEST_CACHE:
            return _LOCAL_BEST_CACHE[key]
    best = None
    z = zi
    while z >= 0:
        f = 2.0 ** (zi - z)
        if local_covers(z, x0 / f, y0 / f, bw / f, bh / f):
            best = z
            break
        z -= 1
    with _LOCAL_BEST_LOCK:
        if len(_LOCAL_BEST_CACHE) > 512:
            _LOCAL_BEST_CACHE.clear()
        _LOCAL_BEST_CACHE[key] = best
    return best


def fetch_local_any(zi, x0, y0, bw, bh, scale=2.0):
    """取一帧离线底图：优先用同级瓦片；该级没有更细瓦片时，取能覆盖的最高级别放大补足。

    返回尺寸始终是 (bw*scale, bh*scale)，与在线底图帧的约定一致，便于逐像素贴到地图上。
    """
    from PIL import Image
    z = local_best_zoom(zi, x0, y0, bw, bh)
    if z is None:
        raise RuntimeError("离线地图包未覆盖该区域")
    if z == int(zi):
        return fetch_local_frame(zi, x0, y0, bw, bh, scale)
    f = 2.0 ** (int(zi) - z)
    img = fetch_local_frame(z, x0 / f, y0 / f, bw / f, bh / f, scale)
    tw, th = max(1, int(round(bw * scale))), max(1, int(round(bh * scale)))
    if img.size != (tw, th):
        img = img.resize((tw, th), Image.LANCZOS)
    return img


# 纯离线模式（未配置高德 Key 时自动开启）：中国境内帧也由离线底图包提供
# （世界总览 Natural Earth + 北上广深等城市街道级瓦片），不再请求任何在线地图。
_OFFLINE_CHINA = [False]


# UI language: "en" (default) or "zh"
_LANG = ["en"]


def _T(en, zh):
    return en if _LANG[0] != "zh" else zh


def set_offline_china(v):
    _OFFLINE_CHINA[0] = bool(v)


_CITY_COUNT_CACHE = [None]


def city_count():
    """离线包覆盖的城市数（manifest 里 osm-vector 区域数，吉隆坡 metro+detail 两条算一城）。"""
    if _CITY_COUNT_CACHE[0] is None:
        n = 80
        try:
            man = local_manifest() or {}
            regs = [r for r in man.get("regions", []) if isinstance(r, dict) and r.get("source") == "osm-vector"]
            names = {("kuala-lumpur" if str(r.get("name", "")).startswith("kuala-lumpur") else r.get("name")) for r in regs}
            if names:
                n = len(names)
        except Exception:
            pass
        _CITY_COUNT_CACHE[0] = n
    return _CITY_COUNT_CACHE[0]


def frame_prefers_local(zi, x0, y0, bw, bh):
    """该帧是否由离线底图包提供：中心不在中国境内，且离线包能覆盖（含低级别放大补足）。

    中国境内帧默认不走离线包（中国地图展示由合规的在线地图服务高德提供）；
    纯离线模式（未配置高德 Key）下，境内帧在离线包能覆盖时同样离线出图。
    """
    la, lo = frame_center_latlon(zi, x0, y0, bw, bh)
    if is_china(la, lo):
        if not _OFFLINE_CHINA[0]:
            return False
        return local_best_zoom(zi, x0, y0, bw, bh) is not None
    return local_best_zoom(zi, x0, y0, bw, bh) is not None


def fetch_map_frame(zi, x0, y0, bw, bh, key, gap=0.34, scale=2.0, info=None):
    """按区域选择底图来源。

    境外（帧中心不在中国境内）：全部使用软件目录 maps/ 里的离线底图包（Natural Earth，公有领域），
    任何缩放级都可离线出图——超出离线细节级别时自动用较低级别瓦片放大补足；只有离线包缺失
    或损坏时才回退在线源（高德 / Esri）。
    中国境内：始终走高德静态图（合规要求）。
    info（可选 dict）会写入实际使用的图源：local / amap / esri。
    """
    zi = int(zi)
    la, lo = frame_center_latlon(zi, x0, y0, bw, bh)
    china = is_china(la, lo)
    if not china:
        try:
            img = fetch_local_any(zi, x0, y0, bw, bh, scale)
            if info is not None:
                info["src"] = "local"
            return img
        except Exception as ex:
            try:
                print("offline frame failed, fallback online:", ex, file=sys.stderr)
            except Exception:
                pass
    try:
        if not china:
            if zi <= 7 and key and not key.startswith("Please apply"):
                try:
                    img = fetch_amap_frame(zi, x0, y0, bw, bh, key, gap)
                    if not _map_is_blank(img):
                        if info is not None:
                            info["src"] = "amap"
                        return img
                except Exception:
                    pass
            img = fetch_esri_frame(zi, x0, y0, bw, bh, scale)
            if info is not None:
                info["src"] = "esri"
            return img
        if china and _OFFLINE_CHINA[0]:
            # 纯离线模式：境内帧由离线底图包提供（缺失时直接报错，不请求在线源）
            img = fetch_local_any(zi, x0, y0, bw, bh, scale)
            if info is not None:
                info["src"] = "local"
            return img
        img = fetch_amap_frame(zi, x0, y0, bw, bh, key, gap)
        if info is not None:
            info["src"] = "amap"
        return img
    except Exception:
        if not china:
            try:
                img = fetch_local_any(zi, x0, y0, bw, bh, scale)
                if info is not None:
                    info["src"] = "local"
                return img
            except Exception:
                pass
        raise


def fetch_amap_frame(zi, x0, y0, bw, bh, key, gap=0.34):
    """请求 zoom=zi 下世界像素矩形 (x0,y0,bw,bh) 的高德底图。

    以 scale=2（2 倍像素密度）请求，单次最大 1024*1024，超出自动分块拼接，
    返回尺寸为 (2*bw, 2*bh) 的 RGB 图像。高德接口有 QPS 限制，请求之间自动间隔。
    """
    import io
    import time
    import requests
    from PIL import Image
    if not key or key.startswith("Please apply"):
        raise RuntimeError("未配置高德 Web 服务 Key")
    bw, bh = int(bw), int(bh)
    out = Image.new("RGB", (bw * 2, bh * 2), "#e8eef6")
    nx = max(1, int(math.ceil(bw / 1024.0)))
    ny = max(1, int(math.ceil(bh / 1024.0)))
    # 实测：高德静态图在 scale=2 时，zoom=Z 的画面比例等于标准墨卡托 Z+1 级；
    # 因此请求时用 zi-1，返回的 2*bw 像素才正好覆盖 zi 级的 bw 个世界像素，
    # 底图与轨迹才能严格对齐（否则底图放大一倍，轨迹会相对道路漂移）。
    api_zoom = max(1, int(zi) - 1)
    xs = [x0 + int(round(bw * i / nx)) for i in range(nx + 1)]
    ys = [y0 + int(round(bh * i / ny)) for i in range(ny + 1)]
    for i in range(nx):
        tx, tw = xs[i], xs[i + 1] - xs[i]
        for j in range(ny):
            ty, th = ys[j], ys[j + 1] - ys[j]
            if tw <= 0 or th <= 0:
                continue
            clat, clon = latlon_from_world(tx + tw / 2.0, ty + th / 2.0, zi)
            params = {"location": "%.6f,%.6f" % (clon, clat), "zoom": api_zoom,
                      "size": "%d*%d" % (tw, th), "scale": 2, "key": key}
            im = None
            err = "网络异常"
            for attempt in range(4):
                try:
                    with _MAP_QPS_LOCK:
                        wait = gap - (time.time() - _MAP_LAST_REQ[0])
                        if wait > 0:
                            time.sleep(wait)
                        r = requests.get("https://restapi.amap.com/v3/staticmap", params=params, timeout=15)
                        _MAP_LAST_REQ[0] = time.time()
                except requests.RequestException as ex:
                    err = "网络异常：%s" % ex
                    time.sleep(0.35)
                    continue
                if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
                    try:
                        im = Image.open(io.BytesIO(r.content)).convert("RGB")
                        break
                    except Exception as ex:
                        err = "图像解码失败：%s" % ex
                        continue
                txt = r.text[:200]
                err = _amap_err(r)
                if "CUQPS" in txt or "LIMIT" in txt or "QPS" in txt:
                    time.sleep(0.45 + attempt * 0.45)
                    continue
                break
            if im is None:
                raise RuntimeError("高德静态地图请求失败：%s" % err)
            if im.size != (tw * 2, th * 2):
                im = im.resize((tw * 2, th * 2), Image.LANCZOS)
            out.paste(im, ((tx - x0) * 2, (ty - y0) * 2))
    return out


# ---------------------------------------------------------------- 矢量渲染（PIL 超采样）
_FONT_FILES = {
    "regular": [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"],
    "bold": [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"],
    "mono": [r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\msyh.ttc"],
}
_FONT_TLS = threading.local()   # 每个线程独立的字体对象缓存（后台高清渲染与主线程不共享 FreeType 句柄）


def ui_font(px, style="regular"):
    from PIL import ImageFont
    key = (max(6, int(round(px))), style)
    cache = getattr(_FONT_TLS, "cache", None)
    if cache is None:
        cache = {}
        _FONT_TLS.cache = cache
    f = cache.get(key)
    if f is not None:
        return f
    f = None
    for path in _FONT_FILES.get(style, []):
        try:
            f = ImageFont.truetype(path, key[0])
            break
        except Exception:
            f = None
    if f is None:
        try:
            f = ImageFont.load_default(key[0])
        except Exception:
            f = ImageFont.load_default()
    cache[key] = f
    return f


SPEED_BANDS = [(5, "#16a34a", "≤5"), (15, "#2563eb", "5–15"), (30, "#f59e0b", "15–30"), (10 ** 9, "#dc2626", ">30 km/h")]
PAN_MARGIN = 180          # 拖拽插帧：超采样底图向四周多渲染的像素边距（画面外缓冲）


def _seg_info(t, by_speed):
    """每点的颜色与断档标记只与轨迹数据有关，按 (轨迹, 着色模式) 缓存，避免逐帧重复解析时间。"""
    ck = "_seg_speed" if by_speed else "_seg_plain"
    info = t.get(ck)
    if info is None:
        pts = t["pts"]
        gaps = bytearray(len(pts))
        cols = []
        prev = None
        for i, p in enumerate(pts):
            s = sec_of(p[4])
            if i > 0 and s - prev > 180:
                gaps[i] = 1
            prev = s
            cols.append(speed_color(p[3]) if by_speed else t["color"])
        info = (gaps, cols)
        t[ck] = info
    return info


def _dash_line(d, p0, p1, fill, width, S=2, on=6.0, off=4.5):
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy)
    if ln < 0.8:
        return
    ux, uy = dx / ln, dy / ln
    x0, y0 = x0 * S, y0 * S
    ln *= S
    on_s, off_s = on * S, off * S
    wd = max(1, int(round(width * S)))
    t = 0.0
    while t < ln:
        t2 = min(t + on_s, ln)
        d.line([(x0 + ux * t, y0 + uy * t), (x0 + ux * t2, y0 + uy * t2)], fill=fill, width=wd)
        t = t2 + off_s


def compose_base(w, h, zoom, center, layers, hq=True):
    """把若干底图层（由粗到细依次叠放）按当前视角合成为 w*h 的 RGB 底图。

    每层都按其世界像素矩形做重采样并贴到整数屏幕像素上；不足 1 像素的偏移放进
    重采样 box 里，这样底图与轨迹在小数像素上始终同步，不会出现相对抖动。
    """
    from PIL import Image
    bg = Image.new("RGB", (w, h), "#e8eef6")
    if not layers:
        return bg
    cxw, cyw = world_px(center[0], center[1], zoom)
    for bimg, bmeta in layers:
        if bimg is None or bmeta is None:
            continue
        zi, x0, y0, bw, bh = bmeta[:5]
        k = 2.0 ** (zoom - zi)
        if not (1e-4 < k < 1e6):
            continue
        iw, ih = bimg.size
        iwx = iw / float(bw)              # 底图像素 / 该级世界像素（高德 scale=2 时为 2）
        iwy = ih / float(bh)
        sc = iwx / k                      # 底图像素 / 屏幕像素（横向）
        scy = iwy / k
        ix0 = ((cxw - w / 2.0) / k - x0) * iwx
        iy0 = ((cyw - h / 2.0) / k - y0) * iwy
        bw2, bh2 = float(iw), float(ih)
        dx0, dx1 = -ix0 / sc, (bw2 - ix0) / sc
        dy0, dy1 = -iy0 / scy, (bh2 - iy0) / scy
        sx0, sx1 = max(0, int(math.floor(dx0))), min(w, int(math.ceil(dx1)))
        sy0, sy1 = max(0, int(math.floor(dy0))), min(h, int(math.ceil(dy1)))
        tw, th = sx1 - sx0, sy1 - sy0
        if tw < 1 or th < 1:
            continue
        bx0 = min(max(ix0 + sx0 * sc, 0.0), bw2)
        bx1 = min(max(ix0 + sx1 * sc, 0.0), bw2)
        by0 = min(max(iy0 + sy0 * scy, 0.0), bh2)
        by1 = min(max(iy0 + sy1 * scy, 0.0), bh2)
        if bx1 - bx0 <= 0.5 or by1 - by0 <= 0.5:
            continue
        if hq and sc >= 1.02:
            # 只有真正在缩小时才用 LANCZOS（清晰）；放大的旧帧/低分辨率层用双线性，省时间
            reg = bimg.resize((tw, th), Image.LANCZOS, box=(bx0, by0, bx1, by1))
        elif hq:
            reg = bimg.resize((tw, th), Image.BILINEAR, box=(bx0, by0, bx1, by1))
        elif sc > 1.0:
            reg = bimg.resize((tw, th), Image.BILINEAR, box=(bx0, by0, bx1, by1), reducing_gap=2.0)
        else:
            reg = bimg.resize((tw, th), Image.BILINEAR, box=(bx0, by0, bx1, by1))
        bg.paste(reg, (sx0, sy0))
    return bg


def draw_scene_decor(d, w, h, S, zoom, center, tracks, by_speed, attr=None):
    """在画布上绘制固定 UI 装饰：轨迹图例、速度图例、比例尺与底图署名。

    抽出来供整帧渲染与拖拽插帧（超采样底图平移合成）共用，保证插帧画面与正式帧装饰一致。"""
    # 4) 图例（左下角）
    ftxt = ui_font(9.2 * S, "regular")
    pad_t, row_h = 10, 21
    rows = len(tracks)
    widest = 0
    labels = ["%s · %s km" % (t["file"], t["distKm"]) for t in tracks]
    for lab in labels:
        widest = max(widest, d.textlength(lab, font=ftxt))
    box_w = max(widest + 46 * S, 170 * S)
    box_h = pad_t * 2 * S + row_h * S * rows
    lx, ly = 12 * S, h * S - 12 * S - box_h
    d.rounded_rectangle((lx + 1 * S, ly + 2 * S, lx + box_w + 1 * S, ly + box_h + 2 * S),
                        radius=11 * S, fill=(15, 23, 42, 26))
    d.rounded_rectangle((lx, ly, lx + box_w, ly + box_h), radius=11 * S,
                        fill=(255, 253, 248, 242), outline=(228, 217, 197, 255), width=max(1, S))
    for k, t in enumerate(tracks):
        yy = ly + (pad_t + row_h * k + row_h / 2.0) * S
        X0 = lx + 13 * S
        d.line([(X0, yy), (X0 + 14 * S, yy)], fill=t["color"], width=int(3.4 * S))
        d.ellipse((X0 - 2.2 * S, yy - 2.2 * S, X0 + 2.2 * S, yy + 2.2 * S), fill=t["color"])
        d.ellipse((X0 + 11.8 * S, yy - 2.2 * S, X0 + 16.2 * S, yy + 2.2 * S), fill=t["color"])
        d.text((X0 + 22 * S, yy), labels[k], font=ftxt, fill="#2f3a36", anchor="lm")

    # 5) 速度图例（按速度着色时显示在左上角）
    if by_speed:
        fs = ui_font(9.0 * S, "regular")
        segs = [(c, l) for _, c, l in SPEED_BANDS]
        widths = [d.textlength(l, font=fs) for _, l in segs]
        box_w2 = sum(22 * S + wd + 12 * S for wd in widths) + 8 * S
        bx, by = 12 * S, 12 * S
        d.rounded_rectangle((bx + 1 * S, by + 2 * S, bx + box_w2 + 1 * S, by + 30 * S + 2 * S),
                            radius=10 * S, fill=(15, 23, 42, 26))
        d.rounded_rectangle((bx, by, bx + box_w2, by + 30 * S), radius=10 * S,
                            fill=(255, 253, 248, 242), outline=(228, 217, 197, 255), width=max(1, S))
        cur = bx + 12 * S
        for (c, l), wd in zip(segs, widths):
            d.line([(cur, by + 15 * S), (cur + 11 * S, by + 15 * S)], fill=c, width=int(3.6 * S))
            d.text((cur + 16 * S, by + 15 * S), l, font=fs, fill="#2f3a36", anchor="lm")
            cur += 22 * S + wd + 12 * S

    # 6) 比例尺 + 版权（右下角）
    mpp = 40075016.686 * math.cos(math.radians(center[0])) / (256.0 * (2.0 ** zoom))
    target = 92 * mpp
    e = math.floor(math.log10(max(target, 1e-9)))
    nice = 10
    for c in (1, 2, 5, 10):
        if target / (10.0 ** e) <= c * 1.0000001:
            nice = c
            break
    nd = nice * (10.0 ** e)
    bar = nd / max(mpp, 1e-12)
    fa = ui_font(8.4 * S, "regular")
    fm = ui_font(8.4 * S, "mono")
    xr = (w - 13) * S
    yb = (h - 26) * S
    ink = (15, 23, 42, 235)
    d.line([(xr - bar * S, yb), (xr, yb)], fill=ink, width=int(1.7 * S))
    for xx in (xr - bar * S, xr):
        d.line([(xx, yb - 4.5 * S), (xx, yb + 4.5 * S)], fill=ink, width=int(1.7 * S))
    lab = ("%g km" % (nd / 1000.0)) if nd >= 1000 else ("%g m" % nd)
    d.text((xr - bar * S / 2.0, yb - 6 * S), lab, font=fm, fill="#0f172a", anchor="mb",
           stroke_width=int(2.4 * S), stroke_fill=(255, 255, 255, 235))
    attr = attr or (_T("© AMap", "底图 © 高德地图") if is_china(center[0], center[1]) else _T("© Natural Earth · © OpenStreetMap (offline pack)", "底图 © Natural Earth · © OpenStreetMap contributors（离线包）"))
    d.text((xr, (h - 8) * S), attr, font=fa, fill="#5b6660", anchor="rb",
           stroke_width=int(2.4 * S), stroke_fill=(255, 255, 255, 230))


def render_map_scene(w, h, zoom, center, base, base_meta, tracks, wpx0, selected, by_speed,
                     ss=2, hq=True, tlog=None, bg=None, attr=None, decor=True):
    """把底图 + 轨迹 + 图例合成为一张 w*h 的 RGB 图像（超采样抗锯齿）。

    bg 可传入已合成好的底图（App 会缓存复用），此时忽略 base/base_meta。"""
    from PIL import Image, ImageDraw
    _tt = time.perf_counter()

    def _mark(name):
        nonlocal _tt
        if tlog is not None:
            now = time.perf_counter()
            tlog[name] = now - _tt
            _tt = now
    w, h = max(1, int(w)), max(1, int(h))
    # ---- 底图（base 可以是单张底图 (img, meta)，也可以是多层底图列表 [(img, meta), ...]，
    #      由粗到细依次叠放，粗层用于在清晰底图尚未返回时填补空白）
    if bg is None:
        if base is None:
            layers = []
        elif base_meta is not None:
            layers = [(base, base_meta)]
        else:
            layers = list(base)
        bg = compose_base(w, h, zoom, center, layers, hq=hq)

    _mark("bg")
    # ---- 覆盖层：高质量帧按 ss 倍超采样（RGBA 预乘后降采样，抗锯齿）；交互帧（拖动 / 缩放
    #      动画）直接在底图副本上 1:1 以 RGBA 混合绘制，省去 2× 超采样与整幅降采样合成。
    direct = not hq
    if direct:
        S = 1
        canvas = bg.copy()
        d = ImageDraw.Draw(canvas, "RGBA")
    else:
        S = max(1, int(ss))
        ov = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov, "RGBA")
    cx, cy = world_px(center[0], center[1], zoom)
    ox, oy = cx - w / 2.0, cy - h / 2.0

    if not tracks:
        f1 = ui_font(15.5 * S, "bold")
        f2 = ui_font(9.5 * S, "regular")
        t1, t2 = _T("Drop .LOG files here", "把 .LOG 文件拖到这里"), _T("Tracks drawn on free offline maps · Scroll to zoom / Drag to pan / Double-click to zoom", "自动解析并在免费离线地图上绘制轨迹 · 滚轮缩放 / 拖动平移 / 双击放大")
        w1 = d.textlength(t1, font=f1)
        w2 = d.textlength(t2, font=f2)
        cw = max(w1, w2) + 56 * S
        ch = 86 * S
        X, Y = w * S / 2.0, h * S / 2.0
        d.rounded_rectangle((X - cw / 2, Y - ch / 2, X + cw / 2, Y + ch / 2), radius=16 * S,
                            fill=(255, 253, 248, 240), outline=(15, 118, 110, 70), width=max(1, S))
        d.text((X, Y - 15 * S), t1, font=f1, fill="#2f3a36", anchor="mm")
        d.text((X, Y + 17 * S), t2, font=f2, fill="#7a857f", anchor="mm")
    else:
        # 逐点换算屏幕坐标，并按 颜色/断档 切分成折线段
        prepared = []
        fz = 2.0 ** zoom
        keep_px = 0.5 if hq else 0.85   # 同一段折线上相距不足该像素的中间点省略（视觉无差）
        keep2 = keep_px * keep_px
        for idx, t in enumerate(tracks):
            wx = wpx0[idx]
            sel = (idx == selected)
            base_w = 4.0 if sel else 2.3
            bb = t.get("_wpx_bbox")
            if bb is None and wx:
                xs = [p[0] for p in wx]
                ys = [p[1] for p in wx]
                bb = (min(xs), min(ys), max(xs), max(ys))
                t["_wpx_bbox"] = bb
            if bb is not None and wx:
                b0x, b0y = bb[0] * fz - ox, bb[1] * fz - oy
                b1x, b1y = bb[2] * fz - ox, bb[3] * fz - oy
                if b1x < -40 or b0x > w + 40 or b1y < -40 or b0y > h + 40:
                    prepared.append((idx, t, [], [], [], sel, base_w, []))
                    continue
            sxy = [(x * fz - ox, y * fz - oy) for x, y in wx]
            gapmark, cols = _seg_info(t, by_speed)
            runs, gaps = [], []
            outline, ochunk = [], []
            run = []
            col = None
            for i in range(len(sxy)):
                x, y = sxy[i]
                if not (-40 <= x <= w + 40 and -40 <= y <= h + 40):
                    if len(run) > 1:
                        runs.append((col, run))
                    if len(ochunk) > 1:
                        outline.append(ochunk)
                    ochunk = []
                    run = []
                    col = None
                    continue
                if i == 0:
                    run = [(x, y)]
                    ochunk = [(x, y)]
                    col = cols[0]
                    continue
                px, py = sxy[i - 1]
                if gapmark[i]:
                    if len(run) > 1:
                        runs.append((col, run))
                    if len(ochunk) > 1:
                        outline.append(ochunk)
                    ochunk = [(x, y)]
                    if -40 <= px <= w + 40 and -40 <= py <= h + 40:
                        gaps.append((px, py, x, y))
                    run = [(x, y)]
                    col = cols[i]
                    continue
                ochunk.append((x, y))
                c = cols[i]
                if not run:
                    run = [(px, py), (x, y)]
                    col = c
                elif c != col:
                    if len(run) > 1:
                        runs.append((col, run))
                    run = [(px, py), (x, y)]
                    col = c
                else:
                    run.append((x, y))
            if len(run) > 1:
                runs.append((col, run))
            if len(ochunk) > 1:
                outline.append(ochunk)
            if runs and any(len(rr) > 6 for _, rr in runs):
                thinned = []
                for rc, rr in runs:
                    if len(rr) > 6:
                        # 抽稀：保留首尾点，中间省略与上一保留点几乎重合的点
                        out_r = [rr[0]]
                        lx, ly = rr[0]
                        for x, y in rr[1:-1]:
                            if (x - lx) * (x - lx) + (y - ly) * (y - ly) >= keep2:
                                out_r.append((x, y))
                                lx, ly = x, y
                        out_r.append(rr[-1])
                        rr = out_r
                    thinned.append((rc, rr))
                runs = thinned
            prepared.append((idx, t, sxy, runs, gaps, sel, base_w, outline))

        _mark("prep")

        def poly(pts, fill, width, caps=True):
            p = pts if S == 1 else [(x * S, y * S) for x, y in pts]
            wd = max(1, int(round(width * S)))
            # 顶点很多时相邻线段已充分重叠，用普通折线连接（省去逐点圆角，速度快一个量级，外观一致）
            joint = "curve" if len(p) <= 3000 else None
            d.line(p, fill=fill, width=wd, joint=joint)
            if caps:
                r = width * S / 2.0
                for (x, y) in (p[0], p[-1]):
                    d.ellipse((x - r, y - r, x + r, y + r), fill=fill)

        order = [p for p in prepared if not p[5]] + [p for p in prepared if p[5]]
        # 1) 白色描边（仅在高质量帧绘制，交互帧省略以提速）；按整段轨迹连续绘制，避免按颜色分段后
        #    成百上千次重复描边
        if hq:
            for idx, t, sxy, runs, gaps, sel, bwid, outline in order:
                for chunk in outline:
                    poly(chunk, (255, 255, 255, 210 if sel else 165), bwid + 1.9)
                for (xa, ya, xb, yb) in gaps:
                    _dash_line(d, (xa, ya), (xb, yb), (148, 163, 184, 230), 1.5, S=S)
        else:
            for idx, t, sxy, runs, gaps, sel, bwid, outline in order:
                for (xa, ya, xb, yb) in gaps:
                    _dash_line(d, (xa, ya), (xb, yb), (148, 163, 184, 230), 1.4, S=S)
        # 2) 轨迹本体
        for idx, t, sxy, runs, gaps, sel, bwid, outline in order:
            for col, run in runs:
                poly(run, col, bwid)
        # 3) 起终点
        for idx, t, sxy, runs, gaps, sel, bwid, outline in order:
            if not sxy:
                continue
            for (x, y), col, lab in ((sxy[0], "#16a34a", _T("S", "起")), (sxy[-1], "#dc2626", _T("E", "终"))):
                if -14 <= x <= w + 14 and -14 <= y <= h + 14:
                    r = 6.6 if sel else 5.0
                    X, Y = x * S, y * S
                    d.ellipse((X - (r + 2) * S, Y - (r + 1) * S, X + (r + 2.4) * S, Y + (r + 3.2) * S),
                              fill=(15, 23, 42, 40))
                    d.ellipse((X - (r + 2.2) * S, Y - (r + 2.2) * S, X + (r + 2.2) * S, Y + (r + 2.2) * S),
                              fill=(255, 255, 255, 255))
                    d.ellipse((X - r * S, Y - r * S, X + r * S, Y + r * S), fill=col)
                    if sel:
                        f = ui_font(9.2 * S, "bold")
                        d.text((X + 12 * S, Y - 11 * S), "%s · %s" % (t["file"], lab), font=f,
                               fill="#0f172a", anchor="lm", stroke_width=int(2.4 * S),
                               stroke_fill=(255, 255, 255, 235))

        _mark("tracks")
        if decor:
            draw_scene_decor(d, w, h, S, zoom, center, tracks, by_speed, attr)

    _mark("decor")
    if direct:
        return canvas
    # ---- 预乘 alpha（RGBa）后降采样，得到干净的抗锯齿边缘（无黑边）
    prem = ov.convert("RGBa")
    if S > 1:
        prem = prem.resize((w, h), Image.LANCZOS)
    prem = prem.convert("RGBA")
    _mark("resize")
    out = bg.convert("RGBA")
    out.alpha_composite(prem)
    _mark("comp")
    return out.convert("RGB")


def render_profile_chart(w, h, t, ss=2):
    """海拔 / 速度剖面图（白色背景，PIL 超采样抗锯齿）。t 为 None 时显示占位提示。"""
    from PIL import Image, ImageDraw
    w, h = max(40, int(w)), max(40, int(h))
    S = max(1, int(ss))
    big = Image.new("RGB", (w * S, h * S), "#ffffff")
    d = ImageDraw.Draw(big)
    if t is None:
        d.text((w * S / 2.0, h * S / 2.0), _T("Select a track on the left to view altitude & speed", "选择左侧轨迹查看海拔与速度曲线"),
               font=ui_font(9.2 * S, "regular"), fill="#94a3b8", anchor="mm")
        return big.resize((w, h), Image.LANCZOS)

    pts = t["pts"]
    alts = [p[2] if p[2] is not None else 0.0 for p in pts]
    a_min, a_max = min(alts), max(alts)
    span = max(a_max - a_min, 1.0)
    pl, pr, pt, pb = 50, 16, 12, 22
    pw, ph = max(w - pl - pr, 10), max(h - pt - pb, 10)
    f_axis = ui_font(8.0 * S, "mono")
    f_note = ui_font(8.0 * S, "regular")
    f_time = ui_font(8.0 * S, "mono")
    # 网格 + 海拔刻度
    for i in range(3):
        yy = (pt + ph * i / 2.0) * S
        d.line([(pl * S, yy), ((w - pr) * S, yy)], fill="#e5e7eb", width=max(1, S))
        d.text(((pl - 7) * S, yy), "%d m" % round(a_max - span * i / 2.0), font=f_axis,
               fill="#7a857f", anchor="rm")
    n = len(pts)
    if n >= 2:
        def X(i):
            return (pl + pw * i / float(n - 1)) * S

        def YA(i):
            return (pt + ph * (1.0 - (alts[i] - a_min) / span)) * S

        def YS(i):
            return (pt + ph * (1.0 - min(max(pts[i][3], 0.0), 60.0) / 60.0)) * S

        # 长轨迹按像素列重采样：几千个点挤在同一像素列时逐点描线纯属浪费，形状不变
        max_n = max(400, pw * 2)
        if n > max_n:
            step = (n - 1) / float(max_n - 1)
            idxs = [int(round(k * step)) for k in range(max_n)]
            idxs[-1] = n - 1
        else:
            idxs = list(range(n))
        # 海拔面积
        area = [(X(0), (pt + ph) * S)] + [(X(i), YA(i)) for i in idxs] + [(X(n - 1), (pt + ph) * S)]
        d.polygon(area, fill=(224, 237, 255))
        # 速度虚线
        prev_i = idxs[0]
        for i in idxs[1:]:
            _dash_line(d, (X(prev_i) / S, YS(prev_i) / S), (X(i) / S, YS(i) / S), "#94a3b8", 1.15, S=S,
                       on=3.2, off=2.8)
            prev_i = i
        # 海拔曲线
        d.line([(X(i), YA(i)) for i in idxs], fill=t["color"], width=max(2, int(1.9 * S)), joint="curve")
        # 最高点标记
        i_max = alts.index(a_max)
        r = 3.0 * S
        cx_, cy_ = X(i_max), YA(i_max)
        d.ellipse((cx_ - r - 1.5 * S, cy_ - r - 1.5 * S, cx_ + r + 1.5 * S, cy_ + r + 1.5 * S), fill="#ffffff")
        d.ellipse((cx_ - r, cy_ - r, cx_ + r, cy_ + r), fill=t["color"])
        d.text(((pl + 4) * S, (pt + 2) * S), "▲ %d m" % round(a_max), font=f_axis, fill="#5b6660", anchor="lt",
               stroke_width=int(2 * S), stroke_fill="#ffffff")
        # 时间轴
        d.text((pl * S, (h - 5) * S), pts[0][4][6:] + _T("", " 起"), font=f_time, fill="#7a857f", anchor="lb")
        d.text(((w - pr) * S, (h - 5) * S), pts[-1][4][6:] + _T("", " 止"), font=f_time, fill="#7a857f", anchor="rb")
    d.text(((w - pr) * S, (pt + 2) * S), _T("Area = Alt · Dash = Speed 0–60 km/h", "面积 = 海拔 · 虚线 = 速度 0–60 km/h"), font=f_note,
           fill="#94a3b8", anchor="rt")
    return big.resize((w, h), Image.LANCZOS)


# ---------------------------------------------------------------- GUI
def run_gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    import threading
    from PIL import ImageTk

    hires_timer = False
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        try:
            # 把系统定时器精度提到 1ms：Windows 默认 Tk after() 只能约 15.6ms 一跳（≈64fps 上限），
            # 提高精度后插帧/缩放动画才能真正跑到 120fps
            import ctypes
            ctypes.windll.winmm.timeBeginPeriod(1)
            hires_timer = True
        except Exception:
            hires_timer = False

    # 日系青橙主题：暖纸底 + 深青主色 + 柿橙强调色
    BG, PANEL, INK, MUTED, LINE = "#f7f1e5", "#fffdf8", "#27332f", "#7a857f", "#e4d9c5"
    ACCENT, ACCENT_SOFT, ACCENT_DARK = "#0f766e", "#d8eee9", "#0b5f59"
    ORANGE, ORANGE_DARK, ORANGE_SOFT = "#ea580c", "#c2410c", "#fde6d2"
    CANVAS_BG = "#cfe7e6"

    class App(tk.Tk):
        def __init__(self):
            super().__init__()
            self._hires_timer = hires_timer
            self.title(f"{APP_NAME} {VERSION} — Drop .LOG to map tracks")
            self.geometry("1240x800")
            self.minsize(980, 640)
            self.configure(bg=BG)
            self._set_window_icon()
            self.cfg = load_cfg()
            _LANG[0] = self.cfg.get("ui_lang") or "en"
            # 未配置有效高德 Key → 纯离线模式（中国境内帧也走离线底图包，轨迹不做 GCJ-02 偏移）
            rk = str(self.cfg.get("amap_rest_key", "") or "")
            self._amap_china = bool(rk) and not rk.startswith("Please apply")
            set_offline_china(not self._amap_china)
            self.library = lib_load()     # 素材库索引（拖入过的 LOG 原件副本）
            self.tracks = []
            self.selected = None
            self.out_file = None
            # 内置地图状态（境外离线底图包；中国境内高德在线）
            self.zoom = 1.8               # 打开即显示离线世界地图（全球总览）
            self.center = (10.0, 100.0)   # lat, lon（境外中心 → 走离线底图包；中国境内帧才走高德）
            self.by_speed = False
            self._bg_img = None          # 当前清晰底图（PIL 图像）
            self._bg_meta = None         # 当前清晰底图对应的 (zi, x0, y0, bw, bh)
            self._bg_cache = {}          # 已取到的底图帧（多缩放级别，按插入顺序做 LRU）
            self._fq_hi = []             # 高优先级队列：当前视角的帧（主线程入队，后台线程取）
            self._fq_lo = []             # 低优先级队列：预取帧
            self._fq_lock = threading.Lock()
            self._fq_cond = threading.Condition(self._fq_lock)
            self._fq_pending = set()     # 排队中/请求中的帧
            self._fq_threads = []        # [高优先级线程, 低优先级线程]
            self._want_hi = None         # 当前最需要的帧（后台据此丢弃过期任务）
            self._want_lo = set()        # 当前允许预取的帧
            self._lo_base = set()        # 当前视角对应的预取帧（不含缩放动画临时目标）
            self._hi_busy = False        # 高优先级线程是否正在请求（预取线程此时让路）
            self._bg_skip = set()        # 预取失败过的帧，避免反复重试
            self._world_key = None       # 全球底层底图（任何缩放/平移都不会露灰）
            self._backdrop_key = None    # 覆盖全部轨迹的区域底图
            self._dragging = False
            self._scene_photo = None     # 当前画布合成图（保持引用防回收）
            self._scene_item = None      # 画布上的图像项
            self._prof_photo = None
            self._drag = None
            self._anim = None            # 平滑缩放动画状态
            self._anim_job = None
            self._drag_job = None
            self._paint_job = None       # 合并重绘（底图到达时防抖，避免连续多帧）
            self._paint_hq = False
            self._bgf = None             # 已合成底图缓存 (sig, RGB 图像)
            self._tracks_ver = 0         # 轨迹集合版本号（用于缓存失效）
            self._wpx0_cache = None      # 各轨迹 zoom=0 世界像素坐标缓存
            self._wpx0_ver = -1
            self._bg_queue = []          # 底图请求结果队列（工作线程只入队，不触碰 Tk）
            self._src_map = {}           # 底图帧 key -> 实际图源（local / amap / esri）
            self._bg_poll = None
            self._pt = (0.0, 0.0, 0.0)
            self._scene_sig = None       # 最近一次合成画面的签名（相同则跳过重绘）
            self._bg_ref = None          # 保持当前底图引用，保证缓存签名稳定
            self._cfg_job = None         # 画布尺寸变化后的快速重绘（合并）
            self._resize_job = None      # 尺寸稳定后的高清重绘 + 取新底图（防抖）
            self._prof_job = None        # 剖面图尺寸变化防抖
            self._prof_key = None        # 剖面上次渲染参数（相同则跳过）
            self._lo_job = None          # 低优先级预取延迟任务（交互停下后再跑）
            self._lo_pending = []
            self._drag_last = 0.0        # 上一拖动帧时间（120fps 节拍）
            self._pan_src = None         # 拖拽插帧用超采样底图（含轨迹、无装饰）
            self._pan_disabled = False   # 本帧无可用超采样底图时，本次拖动回退直接快速渲染
            self._settle_job = None      # 交互停下后的合并收尾（取新底图 + 高清帧）
            self._prebuild_job = None    # 空闲时预构建拖拽插帧缓冲
            self._hq_lock = threading.Lock()
            self._hq_cond = threading.Condition(self._hq_lock)
            self._hq_job = None          # 待渲染的高清任务 (scene_sig, params)
            self._hq_results = []        # 后台渲染完成待主线程取回 [(scene_sig, PIL 图)]
            self._hq_sig = None          # 正在排队/渲染/等待应用的高清帧签名
            self._hq_thread = None
            self._hq_poll_job = None
            self._build_style()
            self._build_menu()
            self._build_ui()
            self._enable_dnd()
            self._bind_keys()
            self._set_status(_T("Ready · Drop .LOG files (or a folder) into the window to map your tracks", "就绪 · 把 .LOG 文件（或文件夹）直接拖进窗口，右侧地图会自动绘制轨迹"))
            self.after(250, self._startup_paint)
            self.after(420, self._restore_library)
            if not self._amap_china and not self.cfg.get("setup_skipped"):
                self.after(600, self.show_first_run)

        def destroy(self):
            try:
                if self._hires_timer:
                    import ctypes
                    ctypes.windll.winmm.timeEndPeriod(1)
                    self._hires_timer = False
            except Exception:
                pass
            super().destroy()

        def _set_window_icon(self):
            try:
                p = asset_path("icon.ico")
                if p is not None:
                    self.iconbitmap(default=str(p))
                    return
            except Exception:
                pass
            try:
                png = asset_path("logo_256.png")
                if png is not None:
                    from PIL import Image, ImageTk
                    self._win_icon = ImageTk.PhotoImage(Image.open(str(png)).convert("RGBA"))
                    self.iconphoto(True, self._win_icon)
            except Exception:
                pass

        def _brand_logo(self, px=26):
            p = asset_path("logo_256.png") or asset_path("logo.png")
            if p is None:
                return None
            try:
                from PIL import Image, ImageTk
                im = Image.open(str(p)).convert("RGBA").resize((px, px), Image.LANCZOS)
                return ImageTk.PhotoImage(im)
            except Exception:
                return None

        def _startup_paint(self):
            # 恢复素材库里的轨迹后统一绘制/适配，避免先画空图再跳一次视角
            if not self.library:
                self._paint(hq=True)
                self._ensure_base()

        def _apply_keys_mode(self):
            """按当前配置重新决定「高德中国底图 / 纯离线」模式，并刷新所有显示缓存。"""
            rk = str(self.cfg.get("amap_rest_key", "") or "")
            self._amap_china = bool(rk) and not rk.startswith("Please apply")
            set_offline_china(not self._amap_china)
            for t in self.tracks:
                t.pop("_dpts", None)          # GCJ-02 偏移模式可能变化，重建轨迹显示坐标
            self._tracks_ver += 1
            self._bg_cache.clear()
            self._bgf = None
            self._scene_sig = None
            self._pan_src = None
            self._paint(hq=True)
            self._ensure_base()

        def show_first_run(self):
            """首次使用引导：填入高德 Key 直接进入（中国境内走高德底图）；也可跳过用纯离线地图。"""
            if self.cfg.get("setup_skipped") or self._amap_china:
                return
            for w in self.winfo_children():
                if isinstance(w, tk.Toplevel) and w.winfo_exists() and w.title() in (
                        "First Run · AMap Key Setup", "首次使用 · 配置高德 Key"):
                    w.lift()
                    return
            win = tk.Toplevel(self)
            win.title(_T("First Run · AMap Key Setup", "首次使用 · 配置高德 Key"))
            win.configure(bg=PANEL)
            win.resizable(False, False)
            win.transient(self)

            def field(row, label, hint=""):
                tk.Label(win, text=label, bg=PANEL, fg=INK, font=("Microsoft YaHei UI", 9)).grid(
                    row=row, column=0, sticky="w", padx=18, pady=(12, 2))
                e = tk.Entry(win, width=52, bg="#fffdf8", fg=INK, insertbackground=INK,
                             relief="solid", bd=1, highlightthickness=1,
                             highlightbackground=LINE, highlightcolor=ACCENT)
                e.grid(row=row + 1, column=0, padx=18, sticky="we")
                if hint:
                    tk.Label(win, text=hint, bg=PANEL, fg=MUTED, font=("Microsoft YaHei UI", 8)).grid(
                        row=row + 2, column=0, sticky="w", padx=18)
                return e

            tk.Label(win, text=_T("Enter your AMap keys for online China maps (overseas uses offline maps).", "欢迎！填入高德开放平台密钥后，中国境内将使用高德在线底图（境外始终离线）。"),
                     bg=PANEL, fg=INK, font=("Microsoft YaHei UI", 9, "bold")).grid(
                row=0, column=0, sticky="w", padx=18, pady=(16, 0))
            e_rest = field(1, _T("AMap Web Service Key (China basemap)", "高德 Web 服务 Key（中国境内底图）"),
                           _T("Apply for a 'Web Service' key at https://console.amap.com/", "在 https://console.amap.com/ 申请「Web 服务」类型的 Key"))
            e_key = field(4, _T("AMap JS API Key (for HTML export, optional)", "Web端 (JS API) Key（导出网页用，可留空）"),
                          _T("'Web (JS API)' key type; leave blank if you do not export HTML", "「Web端 (JS API)」类型的 Key；不导出网页可以不填"))
            e_sec = field(7, _T("Security code jscode (for JS API Key, optional)", "安全密钥 jscode（与 JS API Key 配套，可留空）"))

            btns = tk.Frame(win, bg=PANEL)
            btns.grid(row=10, column=0, sticky="we", padx=18, pady=16)

            def save():
                self.cfg["amap_rest_key"] = e_rest.get().strip()
                self.cfg["amap_key"] = e_key.get().strip()
                self.cfg["amap_security_code"] = e_sec.get().strip()
                save_cfg(self.cfg)
                win.destroy()
                self._apply_keys_mode()
                self._set_status((_T("AMap key saved · China uses AMap online, overseas uses offline maps",
                                     "高德 Key 已保存 · 中国境内走高德底图，境外使用离线底图包")
                                  if self._amap_china else
                                  _T("No valid REST key · using offline maps (set keys later in Edit menu)",
                                     "未填有效 REST Key，使用纯离线地图（可在设置中重新填写）")))

            def skip():
                self.cfg["setup_skipped"] = True
                save_cfg(self.cfg)
                win.destroy()
                self._set_status(_T("Offline mode: global + China tier-1 city streets (set AMap keys anytime in the Edit menu)",
                                    "纯离线模式：全球 + 中国一线城市街道级离线底图（菜单里可随时填 Key 启用高德）"))

            tk.Label(win, text=_T("Skip for offline maps only (incl. China city streets). Keys can be set later in Edit menu.",
                                  "跳过则全程使用离线地图（含中国一线城市街道级），之后可随时在菜单填写。"),
                     bg=PANEL, fg=MUTED, font=("Microsoft YaHei UI", 8)).grid(row=9, column=0, sticky="w", padx=18)

            def switch_lang():
                lang = "zh" if _LANG[0] == "en" else "en"
                _LANG[0] = lang
                self.cfg["ui_lang"] = lang
                save_cfg(self.cfg)
                win.destroy()
                self._apply_lang_ui()
                self.show_first_run()

            tk.Button(btns, text="中文" if _LANG[0] == "en" else "English", command=switch_lang,
                      bg=PANEL, fg=ACCENT, relief="flat", padx=6, pady=5,
                      font=("Microsoft YaHei UI", 8, "underline"), cursor="hand2").pack(side="right")
            tk.Button(btns, text=_T("Skip · Offline Maps", "跳过，用离线地图"), command=skip, bg="#fffdf8", fg=INK,
                      activebackground=ACCENT_SOFT, relief="solid", bd=1, padx=14, pady=5,
                      cursor="hand2").pack(side="right")
            tk.Button(btns, text=_T("Save & Enter", "保存并进入"), command=save, bg=ACCENT, fg="#ffffff",
                      activebackground=ACCENT_DARK, activeforeground="#ffffff", relief="flat",
                      padx=18, pady=5, bd=0, cursor="hand2").pack(side="right", padx=(0, 8))

            # 居中显示 + 置顶 + 模态，确保引导页一定可见（映射后再定位）
            win.lift()
            try:
                win.attributes("-topmost", True)   # 首次配置页必须可见
                win.grab_set()
            except Exception:
                pass
            win.focus_set()
            win.update()
            # 窗口映射后再定位：居中于主窗口
            sw, sh = win.winfo_width(), win.winfo_height()
            wx, wy = self.winfo_rootx(), self.winfo_rooty()
            win.geometry("+%d+%d" % (wx + max(0, (self.winfo_width() - sw) // 2),
                                     wy + max(0, (self.winfo_height() - sh) // 2)))
            win.lift()

        # ---------- 样式 / 菜单 / 界面
        def _build_style(self):
            st = ttk.Style(self)
            try:
                st.theme_use("clam")
            except Exception:
                pass
            st.configure(".", font=("Microsoft YaHei UI", 9))
            st.configure("TFrame", background=BG)
            st.configure("Panel.TFrame", background=PANEL, relief="flat")
            st.configure("Bar.TFrame", background=PANEL)
            st.configure("TLabel", background=BG, foreground=INK)
            st.configure("Panel.TLabel", background=PANEL, foreground=INK)
            st.configure("Muted.TLabel", background=BG, foreground=MUTED)
            st.configure("BarMuted.TLabel", background=PANEL, foreground=MUTED)
            st.configure("Title.TLabel", background=PANEL, foreground=ACCENT,
                         font=("Microsoft YaHei UI", 10, "bold"))
            st.configure("TButton", background="#fffdf8", foreground=INK, bordercolor=LINE,
                         lightcolor="#fffdf8", darkcolor=LINE, padding=(12, 5), relief="flat")
            st.map("TButton", background=[("active", ACCENT_SOFT)], foreground=[("active", ACCENT)])
            st.configure("Accent.TButton", background=ACCENT, foreground="#ffffff", bordercolor=ACCENT,
                         lightcolor=ACCENT, darkcolor=ACCENT, font=("Microsoft YaHei UI", 9, "bold"),
                         padding=(12, 5), relief="flat")
            st.map("Accent.TButton", background=[("active", ACCENT_DARK)])
            st.configure("Warm.TButton", background=ORANGE, foreground="#ffffff", bordercolor=ORANGE,
                         lightcolor=ORANGE, darkcolor=ORANGE, font=("Microsoft YaHei UI", 9, "bold"),
                         padding=(12, 5), relief="flat")
            st.map("Warm.TButton", background=[("active", ORANGE_DARK)])
            st.configure("TCheckbutton", background=PANEL, foreground=INK)
            st.map("TCheckbutton", background=[("active", PANEL)])
            st.configure("TPanedwindow", background=BG)
            st.configure("Sash", sashthickness=8, gripcount=0)

        def _build_menu(self):
            mb = tk.Menu(self, tearoff=0)
            m_file = tk.Menu(mb, tearoff=0)

            def _light(m):
                try:
                    m.configure(bg="#fffdf8", fg=INK, activebackground=ACCENT_SOFT, activeforeground=ACCENT,
                                bd=0, activeborderwidth=0)
                except Exception:
                    pass
                return m

            _light(m_file)
            m_file.add_command(label=_T("Open Log Files...", "打开日志文件…"), accelerator="Ctrl+O", command=self.dlg_open_files)
            m_file.add_command(label=_T("Open Folder...", "打开文件夹…"), accelerator="Ctrl+Shift+O", command=self.dlg_open_folder)
            m_file.add_separator()
            m_file.add_command(label=_T("Regenerate Map", "重新生成地图"), accelerator="Ctrl+G", command=lambda: self.generate(False))
            m_file.add_command(label=_T("Open Exported Page in Browser", "在浏览器中打开导出页"), accelerator="Ctrl+B", command=self.open_result)
            m_file.add_command(label=_T("Open Output Folder", "打开输出文件夹"), command=self.open_out_dir)
            m_file.add_command(label=_T("Open Library Folder (cached originals)", "打开素材库文件夹（缓存的原文件）"), command=self.open_lib_dir)
            m_file.add_command(label=_T("Download Map Packs (GitHub)...", "下载离线地图资源包（GitHub）…"), command=self.dlg_packs)
            m_file.add_separator()
            m_file.add_command(label=_T("Exit", "退出"), accelerator="Ctrl+Q", command=self.destroy)
            mb.add_cascade(label=_T("File", "文件"), menu=m_file)

            m_edit = _light(tk.Menu(mb, tearoff=0))
            m_edit.add_command(label=_T("Set AMap Key / Security Code...", "设置高德 Key / 安全密钥…"), command=self.dlg_keys)
            m_edit.add_separator()
            m_edit.add_command(label=_T("Remove Selected Tracks", "移除选中的轨迹"), accelerator="Delete", command=self.remove_selected)
            m_edit.add_command(label=_T("Clear File List", "清空文件列表"), command=self.clear_all)
            mb.add_cascade(label=_T("Edit", "编辑"), menu=m_edit)

            m_view = _light(tk.Menu(mb, tearoff=0))
            m_view.add_command(label=_T("Fit Map to Tracks", "地图全览适配"), accelerator="F", command=self.fit_map)
            m_view.add_command(label=_T("Refresh Profile", "刷新剖面图"), accelerator="F5", command=self.refresh_info)
            mb.add_cascade(label=_T("View", "视图"), menu=m_view)

            m_lang = _light(tk.Menu(mb, tearoff=0))
            m_lang.add_command(label="English (default)", command=lambda: self.set_lang("en"))
            m_lang.add_command(label="简体中文", command=lambda: self.set_lang("zh"))
            mb.add_cascade(label="Language / 语言", menu=m_lang)

            m_help = _light(tk.Menu(mb, tearoff=0))
            m_help.add_command(label=_T("User Guide", "使用说明"), command=self.dlg_help)
            m_help.add_command(label=_T("Offline Map Pack...", "离线地图包…"), command=self.dlg_offline)
            m_help.add_command(label=_T("About", "关于"), command=self.dlg_about)
            mb.add_cascade(label=_T("Help", "帮助"), menu=m_help)
            self.config(menu=mb)

        def _build_ui(self):
            tk.Frame(self, bg=LINE, height=1).pack(fill="x")
            bar = ttk.Frame(self, style="Bar.TFrame", padding=(12, 8))
            bar.pack(fill="x")
            brand = tk.Frame(bar, bg=PANEL)
            brand.pack(side="left", padx=(0, 14))
            logo = self._brand_logo(26)
            if logo is not None:
                self._brand_photo = logo
                tk.Label(brand, image=logo, bg=PANEL, bd=0).pack(side="left", padx=(0, 6))
            tk.Label(brand, text="GPS STUDIO", bg=PANEL, fg=ACCENT,
                     font=("Microsoft YaHei UI", 10, "bold")).pack(side="left")
            tk.Label(brand, text="●", bg=PANEL, fg=ORANGE,
                     font=("Microsoft YaHei UI", 7)).pack(side="left", padx=(3, 0))
            tk.Frame(bar, bg=LINE, width=1, height=20).pack(side="left", padx=(2, 10))
            self._i18n_widgets = []
            self._reg(ttk.Button(bar, command=self.dlg_open_files), "Open Logs", "打开日志").pack(side="left")
            self._reg(ttk.Button(bar, command=self.dlg_open_folder), "Open Folder", "打开文件夹").pack(side="left", padx=(6, 0))
            self._reg(ttk.Button(bar, style="Warm.TButton",
                       command=lambda: self.generate(False)), "Generate Map", "生成地图").pack(side="left", padx=(6, 0))
            self._reg(ttk.Button(bar, command=self.open_out_dir), "Output Folder", "输出文件夹").pack(side="left", padx=(6, 0))
            self._reg(ttk.Button(bar, command=self.dlg_packs), "Map Packs", "资源包").pack(side="left", padx=(6, 0))
            self.lang_btn = tk.Button(bar, text="中文" if _LANG[0] != "zh" else "English", command=self.toggle_lang,
                                      bg="#fffdf8", fg=ACCENT, activebackground=ACCENT_SOFT, relief="solid", bd=1,
                                      font=("Microsoft YaHei UI", 8, "bold"), padx=8, pady=2, cursor="hand2")
            self.lang_btn.pack(side="right", padx=(8, 0))
            self._reg(ttk.Label(bar, style="BarMuted.TLabel"),
                      "Free offline maps (World + %d cities Z15) · Local only" % city_count(),
                      "青橙配色 · 免费离线底图（全球 + %d 城 Z15）· 数据仅在本机解析" % city_count()).pack(side="right")

            body = ttk.PanedWindow(self, orient="horizontal")
            body.pack(fill="both", expand=True, padx=10, pady=(10, 8))

            # 左侧：轨迹图层 + 详情
            left = ttk.Frame(body, style="Panel.TFrame", padding=10)
            self._reg(ttk.Label(left, style="Title.TLabel"), "Tracks", "轨迹图层").pack(anchor="w", pady=(2, 8))
            self.listbox = tk.Listbox(left, width=33, bg="#fffdf8", fg=INK, selectbackground=ACCENT_SOFT,
                                      selectforeground=ACCENT_DARK, bd=0, highlightthickness=1,
                                      highlightbackground=LINE, highlightcolor=ACCENT,
                                      font=("Consolas", 10), activestyle="none", exportselection=False)
            self.listbox.pack(fill="both", expand=True)
            self.listbox.bind("<<ListboxSelect>>", self._on_select)
            self._reg(ttk.Label(left, style="Title.TLabel"), "Track Details", "轨迹详情").pack(anchor="w", pady=(12, 6))
            self.info = tk.Text(left, height=13, bg="#fbf7ee", fg="#3a4641", bd=0, highlightthickness=1,
                                highlightbackground=LINE, highlightcolor=LINE,
                                font=("Microsoft YaHei UI", 9), wrap="word", padx=9, pady=9, insertbackground=INK)
            self.info.pack(fill="x")
            self.info.configure(state="disabled")
            body.add(left, weight=0)

            # 右侧：高德地图 + 海拔剖面
            right = ttk.Frame(body, style="Panel.TFrame")

            maphead = tk.Frame(right, bg=PANEL, highlightthickness=0)
            maphead.pack(fill="x", padx=10, pady=(10, 6))
            self._reg(tk.Label(maphead, bg=PANEL, fg=ACCENT,
                     font=("Microsoft YaHei UI", 10, "bold")), "Map Canvas · Track Overview", "地图画布 · 轨迹总览").pack(side="left")
            self._reg(ttk.Button(maphead, command=self.fit_map), "Fit", "全览").pack(side="right")
            ttk.Button(maphead, text="＋", width=3, command=lambda: self.zoom_step(1)).pack(side="right", padx=(0, 4))
            ttk.Button(maphead, text="－", width=3, command=lambda: self.zoom_step(-1)).pack(side="right", padx=(0, 4))
            self.var_speed = tk.BooleanVar(value=False)
            self._reg(tk.Checkbutton(maphead, variable=self.var_speed, bg=PANEL, fg=INK,
                           activebackground=PANEL, activeforeground=INK, selectcolor="#fffdf8",
                           highlightthickness=0, bd=0, font=("Microsoft YaHei UI", 9),
                           command=self._on_toggle_speed), "Color by Speed", "按速度着色").pack(side="right", padx=(0, 14))

            map_wrap = tk.Frame(right, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
            map_wrap.pack(fill="both", expand=True, padx=10)
            self.map_canvas = tk.Canvas(map_wrap, bg=CANVAS_BG, highlightthickness=0, bd=0, cursor="fleur")
            self.map_canvas.pack(fill="both", expand=True)
            self.map_canvas.bind("<Configure>", self._on_map_configure)
            self.map_canvas.bind("<ButtonPress-1>", self._map_press)
            self.map_canvas.bind("<B1-Motion>", self._map_drag)
            self.map_canvas.bind("<ButtonRelease-1>", self._map_release)
            self.map_canvas.bind("<MouseWheel>", self._map_wheel)
            self.map_canvas.bind("<Double-Button-1>", self._map_dblclick)

            mapfoot = tk.Frame(right, bg=PANEL)
            mapfoot.pack(fill="x", padx=10, pady=(5, 0))
            self.map_status = tk.Label(mapfoot, text=_T("Preparing basemap…", "底图准备中…"), bg=PANEL, fg=MUTED, anchor="w",
                                       width=40, font=("Microsoft YaHei UI", 8))
            self.map_status.pack(side="left")
            self.zoom_label = tk.Label(mapfoot, text=_T("Zoom", "缩放") + " 5.0", bg=PANEL, fg=MUTED, anchor="e",
                                       width=37, font=("Microsoft YaHei UI", 8))
            self.zoom_label.pack(side="right")

            prof = tk.Frame(right, bg=PANEL)
            prof.pack(fill="x", padx=10, pady=(10, 10))
            self.prof_title = tk.Label(prof, text=_T("Altitude / Speed Profile", "海拔 / 速度剖面"), bg=PANEL, fg=INK, anchor="w",
                                       width=10, font=("Microsoft YaHei UI", 9, "bold"))
            self.prof_title.pack(fill="x")
            self.profile = tk.Canvas(prof, bg="#ffffff", height=120, highlightthickness=1,
                                     highlightbackground=LINE, bd=0)
            self.profile.pack(fill="x", pady=(4, 0))
            self.profile.bind("<Configure>", self._on_profile_configure)
            body.add(right, weight=1)

            self.status = tk.Label(self, text="", bg="#efe6d5", fg="#5b6660", anchor="w", padx=12,
                                   width=10, pady=6, font=("Microsoft YaHei UI", 9))
            self.status.pack(fill="x")

        def _reg(self, w, en, zh):
            self._i18n_widgets.append((w, en, zh))
            w.config(text=_T(en, zh))
            return w

        def set_lang(self, lang):
            _LANG[0] = "zh" if lang == "zh" else "en"
            self.cfg["ui_lang"] = _LANG[0]
            save_cfg(self.cfg)
            self._apply_lang_ui()

        def toggle_lang(self):
            self.set_lang("zh" if _LANG[0] != "zh" else "en")

        def _apply_lang_ui(self):
            self.title(f"{APP_NAME} {VERSION} — " + _T("Drop .LOG to map tracks", "拖入 .LOG 即生成轨迹地图"))
            self._build_menu()
            for w, en, zh in getattr(self, "_i18n_widgets", []):
                try:
                    w.config(text=_T(en, zh))
                except Exception:
                    pass
            if hasattr(self, "lang_btn"):
                self.lang_btn.config(text="English" if _LANG[0] == "zh" else "中文")
            self.zoom_label.config(text=_T("Zoom", "缩放") + f" {self.zoom:.1f} · " +
                                   _T("Scroll to zoom · Drag to pan", "滚轮缩放 · 拖动平移"))
            self.map_status.config(text=_T("Basemap updated", "底图已刷新"))
            self._prof_key = None
            self._scene_sig = None
            self._pan_src = None
            self.refresh_info()
            self._paint(hq=True)

        def _bind_keys(self):
            self.bind("<Control-o>", lambda e: self.dlg_open_files())
            self.bind("<Control-O>", lambda e: self.dlg_open_folder())
            self.bind("<Control-g>", lambda e: self.generate(False))
            self.bind("<Control-b>", lambda e: self.open_result())
            self.bind("<Control-q>", lambda e: self.destroy())
            self.bind("<Delete>", lambda e: self.remove_selected())
            self.bind("f", lambda e: self.fit_map())
            self.bind("<F5>", lambda e: self.refresh_info())
            self.protocol("WM_DELETE_WINDOW", self.destroy)

        # ---------- 拖拽（Windows WM_DROPFILES）
        def _enable_dnd(self):
            if os.name != "nt":
                return
            try:
                import ctypes
                from ctypes import wintypes
                user32 = ctypes.windll.user32
                shell32 = ctypes.windll.shell32
                WM_DROPFILES, GWL_WNDPROC = 0x0233, -4
                LRESULT = ctypes.c_ssize_t
                WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
                shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
                shell32.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
                shell32.DragQueryFileW.restype = wintypes.UINT
                shell32.DragFinish.argtypes = [wintypes.HANDLE]
                user32.GetWindowLongPtrW.restype = ctypes.c_void_p
                user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
                user32.SetWindowLongPtrW.restype = ctypes.c_void_p
                user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
                user32.CallWindowProcW.restype = LRESULT
                user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

                self.update_idletasks()
                hwnd = int(self.wm_frame(), 16) or user32.GetParent(self.winfo_id())
                shell32.DragAcceptFiles(hwnd, True)
                old = user32.GetWindowLongPtrW(hwnd, GWL_WNDPROC)

                @WNDPROC
                def proc(hwnd_, msg, wp, lp):
                    if msg == WM_DROPFILES:
                        try:
                            hdrop = wintypes.HANDLE(wp)
                            n = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
                            files = []
                            for i in range(n):
                                ln = shell32.DragQueryFileW(hdrop, i, None, 0)
                                buf = ctypes.create_unicode_buffer(ln + 1)
                                shell32.DragQueryFileW(hdrop, i, buf, ln + 1)
                                files.append(buf.value)
                            shell32.DragFinish(hdrop)
                            self.after(10, lambda fs=files: self._on_drop(fs))
                        except Exception:
                            traceback.print_exc()
                        return 0
                    return user32.CallWindowProcW(old, hwnd_, msg, wp, lp)

                user32.SetWindowLongPtrW(hwnd, GWL_WNDPROC, ctypes.cast(proc, ctypes.c_void_p))
                self._dnd_proc, self._dnd_hwnd = proc, hwnd
            except Exception:
                traceback.print_exc()

        def _on_drop(self, files):
            paths = []
            for f in files:
                p = Path(f)
                if p.is_dir():
                    paths += sorted([str(x) for x in p.glob("*.LOG")] + [str(x) for x in p.glob("*.log")])
                elif p.suffix.lower() == ".log":
                    paths.append(str(p))
            if not paths:
                self._set_status("拖入的内容中没有 .LOG 文件")
                return
            self.add_files(paths)

        # ---------- 动作
        def dlg_open_files(self):
            files = filedialog.askopenfilenames(title="打开 GPS 日志文件",
                                                filetypes=[("NMEA 日志", "*.LOG *.log *.txt"), ("所有文件", "*.*")])
            if files:
                self.add_files(list(files))

        def dlg_open_folder(self):
            d = filedialog.askdirectory(title="选择包含 .LOG 的文件夹")
            if d:
                self._on_drop([d])

        def add_files(self, paths):
            was_empty = not self.tracks
            added = 0
            for p in paths:
                rp = str(Path(p).resolve())
                fname = Path(p).name
                if any(t.get("src", t.get("path")) == rp or t["file"] == fname for t in self.tracks):
                    continue
                try:
                    t = parse_log(p, len(self.tracks))
                    t["path"] = rp
                    t["src"] = rp
                    t["lib_id"] = None
                    try:
                        e = lib_add_file(p, self.library)
                        t["lib_id"] = e.get("id")
                    except Exception:
                        self._set_status(f"无法缓存 {fname} 到素材库（仍已加载）")
                    self.tracks.append(t)
                    added += 1
                except Exception as e:
                    messagebox.showwarning(APP_NAME, f"无法解析 {fname}：\n{e}")
            if not added:
                self._set_status("没有新增文件（可能已在列表中）")
                return
            self._tracks_ver += 1
            self.refresh_list()
            if self.selected is None:
                self.selected = 0
                self.listbox.selection_set(0)
            self.refresh_info()
            self.generate(False)
            # 只有第一次载入轨迹时才自动全览；之后新增文件不移动当前视角
            if was_empty:
                self.fit_map()
            else:
                self._paint(hq=True)
                self._ensure_base()

        def _restore_library(self):
            """启动时从素材库恢复之前拖入过的轨迹，原文件不在了也能显示。"""
            if not self.library or self.tracks:
                return
            try:
                for e in list(self.library):
                    p = LIB_DIR / e.get("saved", "")
                    if not p.exists():
                        src = Path(e.get("src", "") or "")
                        if e.get("src") and src.exists():
                            try:
                                lib_add_file(src, self.library)
                            except Exception:
                                pass
                    if not p.exists():
                        continue
                    try:
                        t = parse_log(p, len(self.tracks))
                    except Exception:
                        continue
                    t["file"] = e.get("name") or t["file"]
                    t["src"] = e.get("src") or ""
                    t["path"] = str(p)
                    t["lib_id"] = e.get("id")
                    self.tracks.append(t)
                if not self.tracks:
                    self._paint(hq=True)
                    self._ensure_base()
                    return
                self._tracks_ver += 1
                self.selected = 0
                self.refresh_list()
                self.listbox.selection_set(0)
                self.refresh_info()
                self.generate(False)
                self.fit_map()
                self._set_status(f"已从素材库恢复 {len(self.tracks)} 条轨迹 · 缓存目录：{LIB_DIR}")
            except Exception:
                traceback.print_exc()

        def open_lib_dir(self):
            d = LIB_DIR if LIB_DIR.exists() else out_dir()
            try:
                if os.name == "nt":
                    os.startfile(str(d))
                else:
                    webbrowser.open(Path(d).as_uri())
            except Exception as e:
                messagebox.showerror(APP_NAME, str(e))

        def remove_selected(self):
            i = self._sel_index()
            if i is None:
                i = self.selected
            if i is None or i >= len(self.tracks):
                return
            self._delete_tracks([i])

        def clear_all(self):
            if not self.tracks:
                return
            self._delete_tracks(list(range(len(self.tracks))))

        def _ask_delete_mode(self, names, srcs):
            """弹窗询问删除方式：仅从软件移除 / 同时删除原文件 / 取消。"""
            win = tk.Toplevel(self)
            win.title("移除轨迹")
            win.configure(bg=PANEL)
            win.resizable(False, False)
            win.transient(self)
            result = {"mode": None}
            tk.Label(win, text=f"要如何处理选中的 {len(names)} 条轨迹？", bg=PANEL, fg=INK,
                     font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", padx=20, pady=(16, 6))
            show = names[:6]
            detail = "\n".join(f"· {n}" for n in show)
            if len(names) > 6:
                detail += f"\n… 以及另外 {len(names) - 6} 个文件"
            tk.Label(win, text=detail, bg=PANEL, fg=INK, justify="left",
                     font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=20)
            tk.Label(win, text="仅从软件中移除：保留磁盘上的原文件，只删除软件内的缓存副本。\n"
                               "同时删除原文件：还会永久删除上面这些原始 .LOG 文件（不可恢复）。",
                     bg=PANEL, fg=MUTED, justify="left", font=("Microsoft YaHei UI", 8)).pack(
                anchor="w", padx=20, pady=(10, 12))
            btns = tk.Frame(win, bg=PANEL)
            btns.pack(fill="x", padx=20, pady=(0, 16))

            def pick(m):
                result["mode"] = m
                win.destroy()

            tk.Button(btns, text="仅从软件中移除", command=lambda: pick("lib"), bg=ACCENT, fg="#ffffff",
                      activebackground=ACCENT_DARK, activeforeground="#ffffff", relief="flat", bd=0,
                      padx=14, pady=5, cursor="hand2").pack(side="left")
            tk.Button(btns, text="同时删除原文件", command=lambda: pick("orig"), bg="#fee2e2", fg="#b91c1c",
                      activebackground="#fecaca", activeforeground="#991b1b", relief="flat", bd=0,
                      padx=14, pady=5, cursor="hand2").pack(side="left", padx=(8, 0))
            tk.Button(btns, text="取消", command=lambda: pick(None), bg="#fffdf8", fg=INK,
                      activebackground=ACCENT_SOFT, activeforeground=ACCENT, relief="solid", bd=1,
                      padx=14, pady=5, cursor="hand2").pack(side="right")
            win.update_idletasks()
            try:
                x = self.winfo_rootx() + max(0, (self.winfo_width() - win.winfo_width()) // 2)
                y = self.winfo_rooty() + max(0, (self.winfo_height() - win.winfo_height()) // 3)
                win.geometry(f"+{x}+{y}")
            except Exception:
                pass
            win.grab_set()
            win.wait_window()
            return result["mode"]

        def _delete_tracks(self, indices):
            """移除轨迹并同步清理素材库；可选择是否同时删除原文件。视角保持不动。"""
            indices = sorted(set(i for i in indices if 0 <= i < len(self.tracks)))
            if not indices:
                return
            picked = [self.tracks[i] for i in indices]
            names = [t["file"] for t in picked]
            srcs = [t.get("src") or t.get("path") or "" for t in picked]
            mode = self._ask_delete_mode(names, srcs)
            if mode not in ("lib", "orig"):
                return
            if mode == "orig":
                existing = [s for s in srcs if s and Path(s).exists()]
                if existing:
                    lst = "\n".join(existing[:8]) + ("\n…" if len(existing) > 8 else "")
                    ok = messagebox.askyesno(
                        "确认删除原文件",
                        "⚠️ 此操作非常危险，将永久删除以下原始文件且不可恢复！\n\n"
                        + lst + "\n\n确定要同时删除这些原文件吗？", icon="warning", parent=self)
                    if not ok:
                        return
            ids = {t.get("lib_id") for t in picked if t.get("lib_id")}
            lib_paths = [LIB_DIR / e.get("saved", "") for e in self.library if e.get("id") in ids]
            deleted_orig, failed = 0, []
            if mode == "orig":
                for s in srcs:
                    if not s:
                        continue
                    try:
                        p = Path(s)
                        if p.exists():
                            p.unlink()
                            deleted_orig += 1
                    except Exception as ex:
                        failed.append(f"{Path(s).name}: {ex}")
            for lp in lib_paths:
                try:
                    if lp.exists():
                        lp.unlink()
                except Exception:
                    pass
            if ids:
                self.library[:] = [e for e in self.library if e.get("id") not in ids]
                lib_save(self.library)
            for i in sorted(indices, reverse=True):
                self.tracks.pop(i)
            self._tracks_ver += 1
            for k, t in enumerate(self.tracks):
                t["id"] = k
            if self.tracks:
                self.selected = min(self.selected if self.selected is not None else 0, len(self.tracks) - 1)
            else:
                self.selected = None
            self.refresh_list()
            if self.selected is not None:
                try:
                    self.listbox.selection_set(self.selected)
                except Exception:
                    pass
            self.refresh_info()
            if self.tracks:
                self.generate(False)
                self._paint(hq=True)
                self._ensure_base()
            else:
                self.zoom = 5.0
                self.center = (34.5, 104.5)
                self._paint(hq=True)
                self._ensure_base()
            msg = f"已移除 {len(picked)} 条轨迹"
            if mode == "orig":
                msg += f" · 原文件已永久删除 {deleted_orig} 个"
            else:
                msg += " · 原文件已保留"
            if failed:
                msg += " · 部分删除失败：" + failed[0][:60]
            self._set_status(msg)

        def generate(self, open_browser=False):
            if not self.tracks:
                self._set_status("还没有加载任何日志文件")
                return None
            try:
                out = generate_html(self.tracks, self.cfg)
                self.out_file = out
                self._set_status(f"已生成：{out}（{len(self.tracks)} 个文件 / {sum(t['points'] for t in self.tracks)} 点）")
                if open_browser:
                    webbrowser.open(out.as_uri())
                return out
            except Exception as e:
                messagebox.showerror(APP_NAME, f"生成失败：\n{e}")
                self._set_status("生成失败：" + str(e))
                return None

        def open_result(self):
            if not self.out_file or not Path(self.out_file).exists():
                if not self.generate(True):
                    return
            webbrowser.open(Path(self.out_file).as_uri())

        def open_out_dir(self):
            d = out_dir()
            try:
                if os.name == "nt":
                    os.startfile(str(d))
                else:
                    webbrowser.open(d.as_uri())
            except Exception as e:
                messagebox.showerror(APP_NAME, str(e))

        def dlg_packs(self):
            """Download continent/city map packs from GitHub Releases and install into maps/."""
            import urllib.request
            win = tk.Toplevel(self)
            win.title(_T("Offline Map Packs · GitHub", "离线地图资源包 · GitHub"))
            win.configure(bg=PANEL)
            win.geometry("780x540")
            win.minsize(680, 480)
            win.transient(self)

            top = tk.Frame(win, bg=PANEL)
            top.pack(fill="x", padx=16, pady=(14, 4))
            tk.Label(top, text=_T("GitHub repo (owner/repo):", "GitHub 仓库 (owner/repo)："),
                     bg=PANEL, fg=INK, font=("Microsoft YaHei UI", 9)).pack(side="left")
            e_repo = tk.Entry(top, width=34, bg="#fffdf8", fg=INK, insertbackground=INK, relief="solid", bd=1)
            e_repo.pack(side="left", padx=(6, 8))
            e_repo.insert(0, self.cfg.get("packs_repo", "") or "hongxuan111/OM-system-GPS-LOG-helper")

            tk.Label(win, text=_T(
                "Downloads selected pack from GitHub Releases and extracts it into this app's maps/ folder automatically.",
                "从 GitHub Releases 下载所选资源包，并自动解压安装到本软件的 maps/ 目录（无需手动解压）。"),
                bg=PANEL, fg=MUTED, font=("Microsoft YaHei UI", 8)).pack(anchor="w", padx=16)

            lb = tk.Listbox(win, bg="#fffdf8", fg=INK, font=("Consolas", 10), activestyle="none",
                            selectbackground=ACCENT_SOFT, selectforeground=ACCENT_DARK)
            lb.pack(fill="both", expand=True, padx=16, pady=(12, 8))

            prog = ttk.Progressbar(win, mode="determinate")
            prog.pack(fill="x", padx=16, pady=(2, 4))
            lbl_prog = tk.Label(win, text=_T("Enter your GitHub owner/repo and click Fetch List.",
                                             "输入你的 GitHub owner/repo 后点击「获取列表」。"),
                                bg=PANEL, fg=MUTED, font=("Microsoft YaHei UI", 9), anchor="w")
            lbl_prog.pack(fill="x", padx=16)

            assets = []
            state = {"busy": False}

            def _set_prog(pct, txt):
                try:
                    prog["value"] = pct
                    lbl_prog.config(text=txt)
                except Exception:
                    pass

            def refresh_list():
                lb.delete(0, "end")
                for a in assets:
                    name = a.get("name", "")
                    mb = a.get("size", 0) / 1048576.0
                    installed = (MAPS_DIR / "packs" / (Path(name).stem + ".json")).is_file()
                    tag = _T("[Installed]", "[已安装]") if installed else _T("[Not installed]", "[未安装]")
                    lb.insert("end", f"{name}    ({mb:.1f} MB)    {tag}")

            def do_fetch():
                if state["busy"]:
                    return
                repo = e_repo.get().strip()
                repo = repo.replace("https://github.com/", "").replace("http://github.com/", "").strip("/")
                if not re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", repo):
                    messagebox.showwarning("GitHub", _T("Please enter a valid owner/repo (e.g. yourname/GPSStudio).",
                                                        "请输入正确的 owner/repo（例如 yourname/GPSStudio）。"), parent=win)
                    return
                self.cfg["packs_repo"] = repo
                save_cfg(self.cfg)
                e_repo.delete(0, "end")
                e_repo.insert(0, repo)
                state["busy"] = True
                _set_prog(0, _T("Fetching release list from GitHub…", "正在从 GitHub 获取 Release 列表…"))

                def work():
                    try:
                        req = urllib.request.Request(
                            f"https://api.github.com/repos/{repo}/releases?per_page=10",
                            headers={"User-Agent": "GPSStudio-MapPacks", "Accept": "application/vnd.github+json"})
                        with urllib.request.urlopen(req, timeout=25) as resp:
                            rels = json.loads(resp.read().decode("utf-8"))
                        found = []
                        for r in rels if isinstance(rels, list) else []:
                            if r.get("draft"):
                                continue
                            for a in r.get("assets", []):
                                nm = str(a.get("name", ""))
                                if nm.lower().endswith(".zip") and nm != "GPSStudio-Core-win64.zip":
                                    found.append(a)
                            if found:
                                break

                        def done():
                            nonlocal assets
                            assets[:] = found
                            state["busy"] = False
                            refresh_list()
                            _set_prog(0, _T(f"Found {len(found)} map pack(s). Select one to download & install.",
                                            f"找到 {len(found)} 个资源包，选中后点击下方下载安装。")
                                       if found else _T("No zip map packs found in the latest release of this repo.",
                                                        "该仓库最新 Release 下还没有 zip 资源包（请先上传发布包）。"))
                        self.after(0, done)
                    except Exception as ex:
                        def fail():
                            state["busy"] = False
                            _set_prog(0, _T("Fetch failed: ", "获取失败：") + str(ex)[:120])
                        self.after(0, fail)
                threading.Thread(target=work, daemon=True).start()

            tk.Button(top, text=_T("Fetch List", "获取列表"), command=do_fetch, bg=ACCENT, fg="#ffffff",
                      relief="flat", padx=14, pady=3, cursor="hand2").pack(side="left")

            def do_download():
                if state["busy"]:
                    return
                sel = lb.curselection()
                if not sel:
                    _set_prog(0, _T("Please select a pack in the list first.", "请先在列表里选中一个资源包。"))
                    return
                a = assets[sel[0]]
                name, url, size = a["name"], a.get("browser_download_url"), int(a.get("size", 0) or 0)
                if not url:
                    _set_prog(0, _T("Asset URL missing.", "缺少附件下载地址。"))
                    return
                state["busy"] = True
                tmpdir = base_dir() / "_packs_download_tmp"
                tmpdir.mkdir(parents=True, exist_ok=True)
                zpath = tmpdir / name

                def work():
                    try:
                        req = urllib.request.Request(url, headers={"User-Agent": "GPSStudio-MapPacks"})
                        done_b = [0]
                        last_ui = [0.0]
                        with urllib.request.urlopen(req, timeout=60) as resp, open(zpath, "wb") as out:
                            total = int(resp.headers.get("Content-Length") or size or 0)
                            while True:
                                chunk = resp.read(512 * 1024)
                                if not chunk:
                                    break
                                out.write(chunk)
                                done_b[0] += len(chunk)
                                now = time.time()
                                if now - last_ui[0] >= 0.25:
                                    last_ui[0] = now
                                    mb_d = done_b[0] / 1048576.0
                                    mb_t = total / 1048576.0
                                    pct = (done_b[0] * 100.0 / total) if total else 0
                                    self.after(0, lambda p=pct, d=mb_d, t=mb_t: _set_prog(
                                        p, _T(f"Downloading… {p:.0f}%  ({d:.1f} / {t:.1f} MB)",
                                              f"正在下载… {p:.0f}%（{d:.1f} / {t:.1f} MB）")))

                        self.after(0, lambda: _set_prog(100, _T("Extracting into maps/ …",
                                                                "正在解压安装到 maps/ 目录…")))
                        written = install_map_pack_zip(zpath, base_dir())
                        try:
                            zpath.unlink()
                            tmpdir.rmdir()
                        except Exception:
                            pass

                        def ok():
                            state["busy"] = False
                            _CITY_COUNT_CACHE[0] = None
                            self._bg_cache.clear()
                            self._scene_sig = None
                            self._pan_src = None
                            self._prof_key = None
                            self.refresh_info()
                            self._paint(hq=True)
                            self._ensure_base()
                            refresh_list()
                            _set_prog(100, _T(f"Installed {written} files · Map packs updated and ready!",
                                              f"安装完成（{written} 个文件）· 离线地图已生效！"))
                            self._set_status(_T("Offline map pack installed from GitHub", "已从 GitHub 安装离线地图资源包"))
                        self.after(0, ok)
                    except Exception as ex:
                        def fail():
                            state["busy"] = False
                            _set_prog(0, _T("Download / install failed: ", "下载或安装失败：") + str(ex)[:140])
                        self.after(0, fail)
                threading.Thread(target=work, daemon=True).start()

            btns = tk.Frame(win, bg=PANEL)
            btns.pack(fill="x", padx=16, pady=14)
            tk.Button(btns, text=_T("Download & Install Selected", "下载并安装所选资源包"), command=do_download,
                      bg=ACCENT, fg="#ffffff", activebackground=ACCENT_DARK, activeforeground="#ffffff",
                      relief="flat", padx=18, pady=6, cursor="hand2").pack(side="left")
            tk.Button(btns, text=_T("Close", "关闭"), command=win.destroy, bg="#fffdf8", fg=INK,
                      relief="solid", bd=1, padx=16, pady=5, cursor="hand2").pack(side="right")
            if e_repo.get().strip():
                do_fetch()

        def dlg_keys(self):
            win = tk.Toplevel(self)
            win.title(_T("AMap Keys", "设置高德 Key"))
            win.configure(bg=PANEL)
            win.resizable(False, False)
            win.transient(self)

            def field(row, label, value):
                tk.Label(win, text=label, bg=PANEL, fg=INK, font=("Microsoft YaHei UI", 9)).grid(
                    row=row, column=0, sticky="w", padx=16, pady=(12, 2))
                e = tk.Entry(win, width=56, bg="#fffdf8", fg=INK, insertbackground=INK, relief="solid", bd=1,
                             highlightthickness=1, highlightbackground=LINE, highlightcolor=ACCENT)
                e.grid(row=row + 1, column=0, padx=16, sticky="we")
                e.insert(0, value or "")
                return e

            e_rest = field(0, _T("AMap Web Service Key (online China basemap)", "高德 Web 服务 Key（内置静态地图用）"), self.cfg.get("amap_rest_key", ""))
            e_key = field(2, _T("AMap JS API Key (HTML export)", "Web端 (JS API) Key（导出网页用）"), self.cfg.get("amap_key", ""))
            e_sec = field(4, _T("Security code jscode (with JS API Key)", "安全密钥 jscode（与 JS API Key 配套）"), self.cfg.get("amap_security_code", ""))
            tk.Label(win, text=_T("Stored DPAPI-encrypted in config.secret (current Windows user only). Exported HTML embeds the JS Key — do not share it.",
                                  "保存位置：config.secret（Windows DPAPI 加密，仅本机当前用户可解密）；导出的网页 HTML 仍会内嵌 JS Key（高德 JS API 运行所需），请勿外传"), wraplength=470, justify="left", bg=PANEL, fg=MUTED,
                     font=("Microsoft YaHei UI", 8)).grid(row=6, column=0, sticky="w", padx=16, pady=(10, 0))
            btns = tk.Frame(win, bg=PANEL)
            btns.grid(row=7, column=0, sticky="e", padx=16, pady=14)

            def save():
                self.cfg["amap_rest_key"] = e_rest.get().strip()
                self.cfg["amap_key"] = e_key.get().strip()
                self.cfg["amap_security_code"] = e_sec.get().strip()
                save_cfg(self.cfg)
                win.destroy()
                if self.tracks:
                    self.generate(False)
                self._apply_keys_mode()
                self._set_status("Key 已保存 · " + ("中国境内走高德底图" if self._amap_china else "未填有效 Key，使用纯离线地图"))
            tk.Button(btns, text=_T("Save", "保存"), command=save, bg=ACCENT, fg="#ffffff", activebackground=ACCENT_DARK,
                      activeforeground="#ffffff", relief="flat", padx=18, pady=5, bd=0, cursor="hand2").pack(side="left", padx=(0, 8))
            tk.Button(btns, text=_T("Cancel", "取消"), command=win.destroy, bg="#fffdf8", fg=INK, activebackground=ACCENT_SOFT,
                      activeforeground=ACCENT, relief="solid", bd=1, padx=18, pady=5, cursor="hand2").pack(side="left")

        def dlg_help(self):
            messagebox.showinfo("使用说明",
                "1. 把 .LOG 文件（或包含 .LOG 的文件夹）直接拖进窗口，自动解析并在右侧内置地图上绘制轨迹；\n"
                "2. 底图来源：境外画面全部使用软件目录 maps/ 里的离线底图包，断网也能看——全球总览为 Natural Earth（公有领域，z0–z6）；高细节区域为 OpenStreetMap 数据（ODbL）自绘的街道级瓦片，覆盖 80 座全球一线与热门旅游城市（吉隆坡 / 巴生谷全域 + 79 城都心，z10–z15；放大超过细节级别时自动用较低级别放大补足）；中国境内（含港澳台）画面按合规要求使用高德在线底图；\n"
                "3. 地图支持平滑滚轮缩放（以光标为中心）、按住拖动平移、双击放大，右上角可按速度着色；\n"
                "4. 轨迹与地图严格对齐：生成后只有「缩放」和「拖动平移」会改变画面，点选列表/切换着色/新增文件都不会移动视角；\n"
                "5. 拖入过的 .LOG 原件会自动缓存到软件目录的 library 文件夹，下次打开软件自动恢复；\n"
                "6. 删除轨迹（Delete / 编辑菜单 / 清空列表）时会询问：「仅从软件中移除（保留原文件）」或「同时删除原文件」；\n"
                "7. 需要分享时可用「文件 → 在浏览器中打开导出页」打开独立 HTML 地图；「编辑 → 设置高德 Key」可修改密钥。")

        def dlg_offline(self):
            man = local_manifest()
            if not man:
                messagebox.showinfo("离线地图包",
                    "未检测到离线地图包。\n\n请将生成的离线底图包放到软件目录的 maps/ 文件夹（需包含 manifest.json 与 tiles/），\n"
                    "或使用仓库中的 tools/build_offline_maps.py 重新生成。\n\n当前查找路径：\n%s" % MAPS_MANIFEST)
                return
            regions = [r for r in (man.get("regions") or []) if isinstance(r, dict)]
            labels = [str(r.get("label") or r.get("name")) for r in regions]
            if len(labels) > 12:
                names = "、".join(labels[:12]) + " 等 %d 个区域（完整列表见 maps/manifest.json）" % len(labels)
            else:
                names = "、".join(labels)
            size_mb = float(man.get("bytes") or 0) / 1048576.0
            messagebox.showinfo("离线地图包",
                "路径：%s\n"
                "数据来源：%s\n"
                "署名 / 许可：%s\n"
                "缩放级别：z%s – z%s（全球总览 z0–z6；区域细节 z7–z15：%s）\n"
                "瓦片数量：%s 张 PNG · %.1f MiB\n"
                "覆盖区域：%s\n生成时间：%s\n\n"
                "使用规则：境外所有画面直接读离线瓦片（无需联网、无需 Key）；80 座城市的都心区域\n"
                "（吉隆坡 / 巴生谷全域 + 79 城都心）可放大到 z15 看清街道与建筑轮廓，其余区域放大超过\n"
                "细节级别时自动用较低级别瓦片插值放大。中国境内（含港澳台）画面按合规要求由高德在线底图提供，\n"
                "不使用离线包。完整城市列表见 maps/manifest.json 或 tools/osm_regions.json。" % (
                    MAPS_DIR, man.get("source", ""), man.get("attribution", ""), man.get("minzoom", "?"),
                    man.get("maxzoom", "?"), names or "无", man.get("tiles", "?"), size_mb,
                    names or "全球", man.get("generated", "")))

        def dlg_about(self):
            man = local_manifest()
            off = ("离线底图包：%s 张瓦片（z%s–z%s）" % (man.get("tiles", "?"), man.get("minzoom", "?"), man.get("maxzoom", "?"))
                   if man else "离线底图包：未安装")
            messagebox.showinfo("关于", f"{APP_NAME} {VERSION}\n\nNMEA 0183 日志解析 → 内置地图轨迹可视化\n"
                                     f"本机离线解析；境外底图来自软件目录 maps/ 离线包（© Natural Earth 公有领域；高细节区域 © OpenStreetMap contributors，ODbL），"
                                     f"中国境内底图经高德静态地图 API 在线加载。\n{off}")

        # ---------- 列表 / 信息
        def _sel_index(self):
            s = self.listbox.curselection()
            return s[0] if s else None

        def _on_select(self, _e=None):
            i = self._sel_index()
            if i is None or i >= len(self.tracks):
                return
            self.selected = i
            self.refresh_info()
            self._paint(hq=True)

        def refresh_list(self):
            self.listbox.delete(0, "end")
            for t in self.tracks:
                self.listbox.insert("end", f" ● {t['file']}   {t['distKm']} km · {t['points']} 点")
            if self.selected is not None and self.selected < len(self.tracks):
                self.listbox.selection_set(self.selected)

        def refresh_info(self):
            if self.selected is None or self.selected >= len(self.tracks):
                txt = _T("No tracks loaded yet.\n\nDrop .LOG files here to\nplot them on the map.",
                         "尚未加载轨迹。\n\n拖入 .LOG 文件即可自动\n生成地图轨迹。")
                self.prof_title.config(text=_T("Altitude / Speed Profile", "海拔 / 速度剖面"))
            else:
                t = self.tracks[self.selected]
                txt = (f"{t['file']}\n{t['label']}  ·  {t['regionName']}\n"
                       f"{_T('Time: ', '时间：')}{t['localStart'][5:]} ~ {t['localEnd'][5:]}\n"
                       f"{_T('Distance: ', '里程：')}{t['distKm']} km ({_T('walk', '步行')} {round(t['walkKm'] + t['slowKm'], 1)} / {_T('drive', '车行')} {t['vehKm']})\n"
                       f"{_T('Points: ', '点数：')}{t['points']} · {_T('Duration', '时长')}: {t['durationH']} h\n"
                       f"{_T('Altitude: ', '海拔：')}{t['altMin']} ~ {t['altMax']} m\n"
                       f"{_T('Gain/Loss: ', '爬升/下降：')}+{t['gainM']} / -{t['lossM']} m\n"
                       f"{_T('Max gap', '最大断档')}: {t['maxGapMin']} min · {_T('Bad checksum', '校验错误')}: {t['badChecksum']}")
                self.prof_title.config(text=f"{t['file']} · " + _T("Altitude / Speed", "海拔 / 速度剖面"))
            self.info.configure(state="normal")
            self.info.delete("1.0", "end")
            self.info.insert("1.0", txt)
            self.info.configure(state="disabled")
            self.draw_profile()

        def _set_status(self, s):
            self.status.config(text=s)

        # ---------- 内置地图（离线底图包优先；平滑分数缩放 + 超采样渲染）
        def _map_size(self):
            c = self.map_canvas
            return max(c.winfo_width(), 20), max(c.winfo_height(), 20)

        def _display_pts(self, t):
            dp = t.get("_dpts")
            if dp is None:
                # 高德底图是 GCJ-02 坐标系，境内轨迹需要偏移转换对齐道路；
                # 纯离线模式底图来自 OSM（WGS-84），直接用原始坐标才不会偏。
                if t.get("regionKey") == "sichuan" and self._amap_china:
                    dp = [wgs84_to_gcj02(p[0], p[1]) for p in t["pts"]]
                else:
                    dp = [(p[0], p[1]) for p in t["pts"]]
                t["_dpts"] = dp
            return dp

        def _display_bounds(self, t):
            """该轨迹显示坐标（中国境内经 GCJ-02 偏移后）的经纬度范围，结果缓存。"""
            if t.get("regionKey") != "sichuan":
                b = t["bounds"]
                return b[0], b[1], b[2], b[3]
            db = t.get("_dbounds")
            if db is None:
                las = [p[0] for p in self._display_pts(t)]
                los = [p[1] for p in self._display_pts(t)]
                db = (min(las), min(los), max(las), max(los))
                t["_dbounds"] = db
            return db

        def _wpx0(self):
            if self._wpx0_cache is not None and self._wpx0_ver == self._tracks_ver:
                return self._wpx0_cache
            data = [[world_px(la, lo, 0) for la, lo in self._display_pts(t)] for t in self.tracks]
            self._wpx0_cache, self._wpx0_ver = data, self._tracks_ver
            return data

        def _on_toggle_speed(self):
            self.by_speed = bool(self.var_speed.get())
            self._paint(hq=True)

        def _on_map_configure(self, _e=None):
            # 画布尺寸变化：先用快速帧跟随（合并到下一轮事件循环，不阻塞窗口拖动），
            # 尺寸稳定 150ms 后再补一张高清帧并请求匹配新尺寸的底图。
            if self._cfg_job is not None:
                try:
                    self.after_cancel(self._cfg_job)
                except Exception:
                    pass
            self._cfg_job = self.after(1, self._cfg_fast_paint)
            if self._resize_job is not None:
                try:
                    self.after_cancel(self._resize_job)
                except Exception:
                    pass
            self._resize_job = self.after(150, self._resize_settle)

        def _cfg_fast_paint(self):
            self._cfg_job = None
            if self._anim is None and not self._dragging:
                self._paint(hq=False)

        def _resize_settle(self):
            self._resize_job = None
            self._paint(hq=True)
            self._ensure_base()

        # ---- 绘制（hq=False 时直接 1:1 混合绘制快速帧，供拖动/缩放动画/窗口拖动使用；
        #      hq=True 的高清帧交给后台线程渲染 + 主线程只做 Tk 贴图，主线程不再被 LANCZOS 降采样阻塞）
        def _ensure_hq_worker(self):
            if self._hq_thread is not None and self._hq_thread.is_alive():
                return
            self._hq_thread = threading.Thread(target=self._hq_loop, daemon=True)
            self._hq_thread.start()

        def _hq_loop(self):
            try:
                # 后台高清渲染线程降为低于普通优先级，绝不给拖动插帧抢主线程 CPU
                import ctypes
                from ctypes import wintypes
                k32 = ctypes.windll.kernel32
                k32.GetCurrentThread.restype = wintypes.HANDLE
                k32.SetThreadPriority.argtypes = [wintypes.HANDLE, ctypes.c_int]
                k32.SetThreadPriority(k32.GetCurrentThread(), -1)
            except Exception:
                pass
            while True:
                with self._hq_cond:
                    while self._hq_job is None:
                        self._hq_cond.wait(0.5)
                    sig, param = self._hq_job
                    self._hq_job = None
                t0 = time.perf_counter()
                try:
                    img = render_map_scene(*param)
                    el = time.perf_counter() - t0
                except Exception:
                    traceback.print_exc()
                    img, el = None, 0.0
                with self._hq_cond:
                    self._hq_results.append((sig, img, el))
                    if len(self._hq_results) > 3:
                        self._hq_results = self._hq_results[-2:]

        def _poll_hq(self):
            self._hq_poll_job = None
            hit = None
            with self._hq_cond:
                sig_now = self._hq_sig
                for item in self._hq_results:
                    if item[0] == sig_now:
                        hit = item
                self._hq_results = []
            if hit is not None and (self._anim is not None or self._dragging):
                # 结果回来时视图已经开始新的交互，丢弃（交互帧会立即接替）
                self._hq_sig = None
                hit = None
            if hit is not None and sig_now is not None:
                sig, img, el = hit
                self._hq_sig = None
                if img is not None:
                    t0 = time.perf_counter()
                    try:
                        self._apply_scene(img, sig)
                    except Exception:
                        traceback.print_exc()
                    t1 = time.perf_counter()
                    self._pt = (el, t1 - t0, 0.0)
            with self._hq_cond:
                pending = self._hq_job is not None
            if (pending or self._hq_sig is not None) and self._hq_poll_job is None:
                self._hq_poll_job = self.after(6, self._poll_hq)

        def _hq_pending(self):
            with self._hq_cond:
                return self._hq_sig is not None or self._hq_job is not None or bool(self._hq_results)

        def _apply_scene(self, img, scene_sig):
            w, h = img.size
            if (self._scene_photo is not None and self._scene_photo.width() == w
                    and self._scene_photo.height() == h):
                self._scene_photo.paste(img)   # 复用同一 Tk 图像，省去重新分配与拷贝
                photo = self._scene_photo
            else:
                photo = ImageTk.PhotoImage(img)
            self._scene_photo = photo
            self._scene_sig = scene_sig
            c = self.map_canvas
            if self._scene_item is None:
                c.delete("all")
                self._scene_item = c.create_image(0, 0, anchor="nw", image=photo)
            else:
                c.itemconfigure(self._scene_item, image=photo)
                c.coords(self._scene_item, 0, 0)
            self.zoom_label.config(text=_T("Zoom", "缩放") + f" {self.zoom:.1f} · " + _T("Scroll to zoom · Drag to pan", "滚轮缩放 · 拖动平移"))

        def _paint(self, hq=True):
            w, h = self._map_size()
            if w < 10 or h < 10:
                return
            if self._anim is not None or self._dragging:
                hq = False
            try:
                t0 = time.perf_counter()
                layers = self._view_layers(w, h, hq)
                bg = None
                sig = None
                attr = self._scene_attr(layers[-1][1]) if layers else None
                if layers:
                    sig = (w, h, round(self.zoom, 5), round(self.center[0], 7), round(self.center[1], 7),
                           hq, tuple(l[1] for l in layers))
                    if self._bgf is not None and self._bgf[0] == sig:
                        bg = self._bgf[1]      # 视角与图层都没变：直接复用上次合成的底图
                if bg is None:
                    bg = compose_base(w, h, self.zoom, self.center, layers, hq=hq)
                    if sig is not None:
                        self._bgf = (sig, bg)
                self._bg_ref = bg
                scene_sig = (w, h, self.zoom, self.center[0], self.center[1], hq, id(bg),
                             self._tracks_ver, self.selected, self.by_speed, attr)
                if hq:
                    if scene_sig == self._scene_sig and self._scene_photo is not None:
                        return             # 画面内容完全没变（如重复的 Configure 事件）：跳过重绘
                    if scene_sig == self._hq_sig:
                        return             # 同一画面已在后台排队 / 渲染
                    self._hq_sig = scene_sig
                    param = (w, h, self.zoom, self.center, None, None,
                             list(self.tracks), self._wpx0(), self.selected, self.by_speed,
                             2, True, None, bg, attr)
                    with self._hq_cond:
                        self._hq_job = (scene_sig, param)
                        self._hq_cond.notify()
                    self._ensure_hq_worker()
                    if self._hq_poll_job is None:
                        self._hq_poll_job = self.after(6, self._poll_hq)
                    self._pt = (time.perf_counter() - t0, 0.0, 0.0)
                    self._schedule_prebuild(180)
                    return
                # 交互帧：立即绘制；作废尚未应用的高清任务，避免旧视角结果盖住新视角
                self._hq_sig = None
                with self._hq_cond:
                    self._hq_job = None
                if scene_sig == self._scene_sig and self._scene_photo is not None:
                    return
                img = render_map_scene(w, h, self.zoom, self.center, None, None,
                                       self.tracks, self._wpx0(), self.selected, self.by_speed,
                                       ss=2, hq=False, bg=bg, attr=attr)
                t1 = time.perf_counter()
                self._apply_scene(img, scene_sig)
                t2 = time.perf_counter()
                self._pt = (t1 - t0, t2 - t1, 0.0)
                self._schedule_prebuild(180)
            except Exception:
                traceback.print_exc()
                return

        def _request_paint(self, hq=True, delay=20):
            """合并重绘：短时间多次触发只画一次；拖动/缩放动画期间由插帧/动画循环负责画面，
            底图到达等异步事件不打断交互。"""
            if self._dragging or self._anim is not None:
                return
            if self._paint_job is not None:
                if hq:
                    self._paint_hq = True
                return
            self._paint_hq = bool(hq)
            self._paint_job = self.after(max(1, int(delay)), self._paint_now)

        def _paint_now(self):
            self._paint_job = None
            hq, self._paint_hq = self._paint_hq, False
            self._paint(hq=hq)

        # ---- 平滑缩放：滚轮或按钮推进目标级别，逐帧缓动并以光标为锚点
        def _screen_to_world(self, mx, my):
            w, h = self._map_size()
            cxw, cyw = world_px(self.center[0], self.center[1], self.zoom)
            return cxw + (mx - w / 2.0), cyw + (my - h / 2.0)

        def _stop_anim(self):
            if self._anim_job is not None:
                try:
                    self.after_cancel(self._anim_job)
                except Exception:
                    pass
                self._anim_job = None
            self._anim = None

        def _zoom_around(self, mx, my, target):
            target = max(1.6, min(17.0, float(target)))
            if abs(target - self.zoom) < 5e-4:
                return
            self._cancel_settle()
            self._pan_src = None
            w, h = self._map_size()
            wx, wy = self._screen_to_world(mx, my)
            self._anim = {"t0": time.perf_counter(), "dur": 0.24, "z0": self.zoom, "z1": target,
                          "wx": wx, "wy": wy, "mx": mx, "my": my}
            # 预取目标视图的底图，动画结束即可清晰呈现
            try:
                f1 = 2.0 ** (target - self.zoom)
                c1 = latlon_from_world(wx * f1 - (mx - w / 2.0), wy * f1 - (my - h / 2.0), target)
                self._ensure_base(zoom=target, center=c1, prefetch=True)
            except Exception:
                pass
            if self._anim_job is None:
                self._anim_job = self.after(4, self._anim_tick)

        def _anim_tick(self):
            a = self._anim
            if a is None:
                self._anim_job = None
                return
            p = (time.perf_counter() - a["t0"]) / a["dur"]
            if p > 1.0:
                p = 1.0
            e = 1.0 - (1.0 - p) ** 3
            z = a["z0"] + (a["z1"] - a["z0"]) * e
            w, h = self._map_size()
            f = 2.0 ** (z - a["z0"])
            self.zoom = z
            self.center = latlon_from_world(a["wx"] * f - (a["mx"] - w / 2.0),
                                            a["wy"] * f - (a["my"] - h / 2.0), z)
            t0 = time.perf_counter()
            self._paint(hq=False)
            if p < 1.0:
                # 120fps 节拍：把本帧绘制耗时计入周期，画面越重自动放宽间隔但不堆积
                el = (time.perf_counter() - t0) * 1000.0
                self._anim_job = self.after(max(1, int(round(8.0 - el))), self._anim_tick)
            else:
                self._anim_job = None
                self._anim = None
                self.zoom = a["z1"]
                self._schedule_settle(80)

        def zoom_step(self, dz):
            cur = self._anim["z1"] if self._anim else self.zoom
            w, h = self._map_size()
            self._zoom_around(w / 2.0, h / 2.0, cur + dz * 0.75)

        def _map_wheel(self, e):
            d = getattr(e, "delta", 0)
            if not d:
                return "break"
            cur = self._anim["z1"] if self._anim else self.zoom
            step = max(-1.0, min(1.0, (d / 120.0) * 0.5))
            self._zoom_around(e.x, e.y, cur + step)
            return "break"

        def _map_dblclick(self, e):
            # 双击 = 以光标为中心放大（只缩放，不重置/移动视角）
            cur = self._anim["z1"] if self._anim else self.zoom
            self._zoom_around(e.x, e.y, cur + 0.75)

        def fit_map(self):
            if not self.tracks:
                return
            la_min = lo_min = 1e30
            la_max = lo_max = -1e30
            for t in self.tracks:
                a0, o0, a1, o1 = self._display_bounds(t)
                if a0 < la_min: la_min = a0
                if o0 < lo_min: lo_min = o0
                if a1 > la_max: la_max = a1
                if o1 > lo_max: lo_max = o1
            if la_min > la_max or lo_min > lo_max:
                return
            w, h = self._map_size()
            pad_x, pad_t, pad_b = 58, 46, 78      # 避开左下角图例与右下角比例尺
            x0, y0 = world_px(la_min, lo_min, 0)
            x1, y1 = world_px(la_max, lo_max, 0)
            dx, dy = max(abs(x1 - x0), 1e-9), max(abs(y1 - y0), 1e-9)
            zx = math.log2(max(w - pad_x * 2, 60) / dx)
            zy = math.log2(max(h - pad_t - pad_b, 60) / dy)
            z = max(4.0, min(16.6, min(zx, zy)))
            self._stop_anim()
            self.zoom = z
            self.center = latlon_from_world((x0 + x1) / 2.0, (y0 + y1) / 2.0, 0)
            self._paint(hq=True)
            self._ensure_base()

        # ---- 拖动平移：超采样底图 + 120fps 亚像素插帧（大力水手插帧）
        #      拖动时预渲染一块四周各多 PAN_MARGIN 像素的「地图+轨迹」超采样画面（缓存在内存），
        #      每帧只按当前光标对应的平移量做亚像素重采样合成中间帧，再叠固定装饰（图例/比例尺/署名）；
        #      拖出缓冲边距时才重新预渲染一张，其余帧不重排底图缓存、不重绘轨迹。
        def _build_pan_super(self, w, h, force=False):
            m = PAN_MARGIN
            sw, sh = w + 2 * m, h + 2 * m
            key = (w, h, round(self.zoom, 6), self._tracks_ver, self.selected, self.by_speed)
            src = self._pan_src
            if not force and src is not None and src.get("key") == key:
                return True
            # 只用能完整覆盖当前画面的那一层清晰底图：不再叠粗层填补外沿（避免拖动时外沿发糊/接缝），
            # 可拖动的安全范围由该层实际覆盖余量 reach_x / reach_y 决定，超出前重建。
            layers = self._view_layers(w, h, False)
            if len(layers) != 1:
                return False
            limg, lmeta = layers[0]
            zi, x0, y0, bw, bh = lmeta[:5]
            f = 2.0 ** (self.zoom - zi)
            cxw, cyw = world_px(self.center[0], self.center[1], self.zoom)
            sx0 = x0 * f - (cxw - w / 2.0)
            sy0 = y0 * f - (cyw - h / 2.0)
            sx1 = (x0 + bw) * f - (cxw - w / 2.0)
            sy1 = (y0 + bh) * f - (cyw - h / 2.0)
            if sx0 > 1 or sy0 > 1 or sx1 < w - 1 or sy1 < h - 1:
                return False
            reach_x = int(min(m - 4, max(0.0, -sx0), max(0.0, sx1 - w)))
            reach_y = int(min(m - 4, max(0.0, -sy0), max(0.0, sy1 - h)))
            if reach_x < 20 or reach_y < 20:
                return False
            bg = compose_base(sw, sh, self.zoom, self.center, [(limg, lmeta)], hq=False)
            attr = self._scene_attr(lmeta)
            simg = render_map_scene(sw, sh, self.zoom, self.center, None, None,
                                    self.tracks, self._wpx0(), self.selected, self.by_speed,
                                    ss=1, hq=False, bg=bg, attr=attr, decor=False)
            self._pan_src = {"img": simg, "key": key, "cxw": cxw, "cyw": cyw,
                             "attr": attr, "reach_x": reach_x, "reach_y": reach_y}
            return True

        def _pan_draw(self):
            from PIL import ImageDraw
            w, h = self._map_size()
            if w < 10 or h < 10 or not self.tracks or self._pan_disabled:
                return False
            sig = ("pan", round(self.zoom, 5), round(self.center[0], 7),
                   round(self.center[1], 7), w, h, self._tracks_ver, self.selected, self.by_speed)
            if sig == self._scene_sig and self._scene_photo is not None:
                return True
            try:
                src = self._pan_src
                want = (w, h, round(self.zoom, 6), self._tracks_ver, self.selected, self.by_speed)
                if src is None or src.get("key") != want:
                    if not self._build_pan_super(w, h):
                        self._pan_disabled = True
                        return False
                    src = self._pan_src
                cxw, cyw = world_px(self.center[0], self.center[1], self.zoom)
                ix = int(round(cxw - src["cxw"]))
                iy = int(round(cyw - src["cyw"]))
                m = PAN_MARGIN
                if abs(ix) > src["reach_x"] or abs(iy) > src["reach_y"]:
                    if not self._build_pan_super(w, h, force=True):
                        self._pan_disabled = True
                        return False
                    src = self._pan_src
                    ix = iy = 0
                # 整数像素截取（纯内存拷贝，无重采样模糊）：与精确位置差不超过 0.5px，
                # 拖动过程保持地图/轨迹清晰锐利；落手后的高清帧再按精确坐标重绘。
                out = src["img"].crop((m + ix, m + iy, m + ix + w, m + iy + h))
                d = ImageDraw.Draw(out, "RGBA")
                draw_scene_decor(d, w, h, 1, self.zoom, self.center,
                                 self.tracks, self.by_speed, src.get("attr"))
                self._apply_scene(out, sig)
                return True
            except Exception:
                traceback.print_exc()
                self._pan_disabled = True
                return False

        # ---- 交互收尾合并：拖动/缩放停下后才取新底图、渲染高清帧、预构建下一次拖动缓冲；
        #      连续拖动/滚轮期间后台不抢 CPU，画面只走插帧/动画循环。
        def _cancel_settle(self):
            for attr in ("_settle_job", "_prebuild_job"):
                j = getattr(self, attr, None)
                if j is not None:
                    try:
                        self.after_cancel(j)
                    except Exception:
                        pass
                    setattr(self, attr, None)

        def _schedule_settle(self, delay=100):
            if self._settle_job is not None:
                try:
                    self.after_cancel(self._settle_job)
                except Exception:
                    pass
            self._settle_job = self.after(max(1, int(delay)), self._settle_now)

        def _settle_now(self):
            self._settle_job = None
            if self._dragging or self._anim is not None:
                self._settle_job = self.after(60, self._settle_now)
                return
            self._paint(hq=True)
            self._ensure_base()
            self._schedule_prebuild(220)

        def _schedule_prebuild(self, delay=220):
            if self._prebuild_job is not None:
                try:
                    self.after_cancel(self._prebuild_job)
                except Exception:
                    pass
            self._prebuild_job = self.after(max(1, int(delay)), self._prebuild_pan)

        def _prebuild_pan(self):
            self._prebuild_job = None
            if self._dragging or self._anim is not None or not self.tracks:
                return
            try:
                w, h = self._map_size()
                if w >= 10 and h >= 10:
                    self._pan_disabled = False
                    self._build_pan_super(w, h)
            except Exception:
                pass

        def _map_press(self, e):
            self._dragging = True
            self._drag_last = 0.0
            self._pan_disabled = False
            self._stop_anim()
            self._cancel_settle()
            # 拖动优先：取消排队的普通重绘与在途高清任务，画面交给插帧循环
            if self._paint_job is not None:
                try:
                    self.after_cancel(self._paint_job)
                except Exception:
                    pass
                self._paint_job = None
                self._paint_hq = False
            self._hq_sig = None
            with self._hq_cond:
                self._hq_job = None
            cx, cy = world_px(self.center[0], self.center[1], self.zoom)
            self._drag = {"x": e.x, "y": e.y, "cx": cx, "cy": cy}

        def _map_drag(self, e):
            d = self._drag
            if not d:
                return
            dx, dy = e.x - d["x"], e.y - d["y"]
            self.center = latlon_from_world(d["cx"] - dx, d["cy"] - dy, self.zoom)
            if self._drag_job is None:
                if self._drag_last:
                    wait = 0.008 - (time.perf_counter() - self._drag_last)
                    delay = max(1, int(wait * 1000.0) + 1) if wait > 0 else 1
                else:
                    delay = 1
                self._drag_job = self.after(min(delay, 8), self._drag_paint)

        def _drag_paint(self):
            self._drag_job = None
            if self._drag is not None:
                self._drag_last = time.perf_counter()
                t0 = time.perf_counter()
                if not self._pan_draw():
                    self._paint(hq=False)
                self._pt = (time.perf_counter() - t0, self._pt[1], self._pt[2])

        def _map_release(self, _e):
            self._dragging = False
            if self._drag is None:
                return
            if self._drag_job is not None:
                try:
                    self.after_cancel(self._drag_job)
                except Exception:
                    pass
                self._drag_job = None
            self._drag = None
            self._pan_src = None
            # 交互收尾延后：停手约 90ms 后才取新底图 / 渲染高清帧，连续拖动期间后台不抢 CPU
            self._schedule_settle(90)

        # ---- 多层底图：清晰层 + 缩小预览层 + 区域层 + 全球层，任何缩放/平移都不露灰
        def _view_layers(self, w, h, hq=True):
            """挑选当前视角要画的底图层，由粗到细返回 [(img, meta)]。
            若已有某层能完整盖住画面，只返回最清晰的这一层（快速帧只画这一层，最省时间；
            空闲帧再把最多 2 张更清晰的局部缓存帧叠上去）；否则用多级缓存拼满整个画面。"""
            zoom, center = self.zoom, self.center
            cxw, cyw = world_px(center[0], center[1], zoom)
            vx0, vy0, vx1, vy1 = cxw - w / 2.0, cyw - h / 2.0, cxw + w / 2.0, cyw + h / 2.0
            full, grid = [], []
            for idx, (key, img) in enumerate(self._bg_cache.items()):
                if img is None:
                    continue
                zi, x0, y0, bw, bh = key[:5]
                f = 2.0 ** (zoom - zi)
                rx0, ry0, rx1, ry1 = x0 * f, y0 * f, (x0 + bw) * f, (y0 + bh) * f
                if rx1 <= vx0 or rx0 >= vx1 or ry1 <= vy0 or ry0 >= vy1:
                    continue
                item = (zi, idx, key, img, rx0, ry0, rx1, ry1)
                grid.append(item)
                if rx0 <= vx0 and rx1 >= vx1 and ry0 <= vy0 and ry1 >= vy1:
                    full.append(item)
            if full:
                base_item = max(full, key=lambda c: (c[0], c[1]))
                layers = [base_item]
                if hq:
                    extra = [it for it in grid if it[0] > base_item[0]]
                    extra.sort(key=lambda c: (c[0], c[1]), reverse=True)
                    layers = list(reversed(extra[:2])) + layers   # 粗 → 细
                return [(it[3], it[2]) for it in layers]
            grid.sort(key=lambda c: (c[0], c[1]), reverse=True)   # 细 → 粗，优先保留清晰部分
            GW, GH = 14, 10
            need = {(i, j) for i in range(GW) for j in range(GH)}
            stepx, stepy = (vx1 - vx0) / GW, (vy1 - vy0) / GH
            kept = []
            for zi, idx, key, img, rx0, ry0, rx1, ry1 in grid:
                hit = set()
                for (i, j) in need:
                    px = vx0 + (i + 0.5) * stepx
                    py = vy0 + (j + 0.5) * stepy
                    if rx0 <= px <= rx1 and ry0 <= py <= ry1:
                        hit.add((i, j))
                if hit:
                    kept.append((img, key))
                    need -= hit
                    if not need:
                        break
            kept.reverse()   # 粗 → 细
            return kept

        def _base_plan(self, zoom=None, center=None, limit=1280.0):
            w, h = self._map_size()
            z = self.zoom if zoom is None else zoom
            lat, lon = self.center if center is None else center
            china = is_china(lat, lon)
            # 中国境内维持原低缩放级下限（高德静态图）；境外全球总览允许用 z2–z3 瓦片，
            # 同样画面只需 ~20 张瓦片（原来 z4 需要 140+ 张），启动更快、占用更小。
            zi = max(4, min(17, int(math.floor(z + 1e-9))))
            if not china:
                zi = max(2, min(17, int(math.floor(z + 1e-9))))
            k = 2.0 ** (z - zi)
            cxw, cyw = world_px(lat, lon, z)
            czx, czy = cxw / k, cyw / k
            hw, hh = w / (2.0 * k), h / (2.0 * k)
            lim = 256.0 * float(1 << zi)
            G = 64.0
            overseas = zi > 4 and not china
            if overseas:
                # 海外帧走 Esri 导出，图越大越慢：范围收窄一些，够当前画面即可
                limit = min(limit, 1024.0)
                ex_frac, ex_min = 0.10, 64.0
            else:
                ex_frac, ex_min = 0.22, 140.0

            def axis(c, half):
                lo, hi = max(0.0, c - half), min(lim, c + half)
                view = 2.0 * half
                extra = max(ex_min, view * ex_frac)
                extra = min(extra, max(0.0, (limit - view) / 2.0))
                a = max(0.0, math.floor((lo - extra) / G) * G)
                b = min(lim, math.ceil((hi + extra) / G) * G)
                return int(a), int(max(1.0, b - a))

            x0, bw = axis(czx, hw)
            y0, bh = axis(czy, hh)
            # s = 底图像素 / 该级世界像素：中国境内高德固定 2 倍（scale=2）。
            # 境外与纯离线模式下的本地离线帧让 s 跟随屏幕缩放比 k（0.25–2，1/8 档）：帧位图始终接近画面像素尺寸，
            # 低缩放级（世界总览）不再生成 4600px 宽、单张 50MB+ 的巨图，也不会浪费 CPU 做大图重采样。
            if china and not _OFFLINE_CHINA[0]:
                s = 2.0
            else:
                s = max(0.25, min(2.0, round(float(k) * 8.0) / 8.0))
            return zi, x0, y0, bw, bh, s

        def _backdrop_plan(self):
            """覆盖全部轨迹的区域底图（例如整座城市范围），缩小时/远距离平移时垫在下面。"""
            if not self.tracks:
                return None
            ver = self._tracks_ver
            if getattr(self, "_bd_ver", None) == ver:
                return getattr(self, "_bd_key", None)
            try:
                wpx = self._wpx0()
            except Exception:
                return None
            bx0 = by0 = 1e30
            bx1 = by1 = -1e30
            for idx, pts in enumerate(wpx):
                if not pts:
                    continue
                t = self.tracks[idx] if idx < len(self.tracks) else None
                bb = t.get("_wpx_bbox") if isinstance(t, dict) else None
                if bb is None:
                    xs = [p[0] for p in pts]
                    ys = [p[1] for p in pts]
                    bb = (min(xs), min(ys), max(xs), max(ys))
                    if isinstance(t, dict):
                        t["_wpx_bbox"] = bb
                if bb[0] < bx0: bx0 = bb[0]
                if bb[2] > bx1: bx1 = bb[2]
                if bb[1] < by0: by0 = bb[1]
                if bb[3] > by1: by1 = bb[3]
            if bx1 < bx0:
                return None
            span = max(bx1 - bx0, by1 - by0, 1e-9)
            cx0, cy0 = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
            L = int(min(12, max(2, math.floor(math.log2(max(1.0, 820.0 / span))))))
            scale = float(1 << L)
            wl = 256.0 * scale
            size = 1024.0
            cxL, cyL = cx0 * scale, cy0 * scale
            if wl <= size:
                key = (L, 0, 0, int(wl), int(wl), 1.0)
            else:
                G = 64.0
                x0 = int(max(0.0, min(wl - size, round((cxL - size / 2.0) / G) * G)))
                y0 = int(max(0.0, min(wl - size, round((cyL - size / 2.0) / G) * G)))
                key = (L, x0, y0, int(size), int(size), 1.0)
            self._bd_ver, self._bd_key = ver, key
            return key

        def _extras(self, zoom, center, key):
            """除当前清晰帧外值得预取的帧：缩小一级的预览帧、区域底图、全球底图。"""
            out = []
            try:
                low = self._base_plan(max(4.0, zoom - 1.0), center, limit=1024.0)
                if low != key:
                    out.append(low)
            except Exception:
                pass
            bk = self._backdrop_plan()
            self._backdrop_key = bk
            if bk and bk != key:
                out.append(bk)
            if self.tracks:
                wk = (2, 0, 0, 1024, 1024, 1.0)
                self._world_key = wk
                out.append(wk)
            res = []
            for k in out:
                if k == key or k in res or k in self._bg_cache or k in self._fq_pending or k in self._bg_skip:
                    continue
                res.append(k)
            return res

        def _rest_key(self):
            rk = self.cfg.get("amap_rest_key", "")
            return rk if (rk and not rk.startswith("Please apply")) else None

        @staticmethod
        def _need_amap_key(key):
            """只有帧中心位于中国境内的画面才需要高德在线底图；境外全部由离线底图包提供。"""
            zi, x0, y0, bw, bh = key[:5]
            la, lo = frame_center_latlon(zi, x0, y0, bw, bh)
            return is_china(la, lo)

        def _key_missing_blocks(self, key):
            """未配置高德 Key 时该帧是否真的无法加载：仅中国境内帧必须走高德。"""
            if self._rest_key() or not self._need_amap_key(key) or _OFFLINE_CHINA[0]:
                return False
            return True

        def _src_name(self, key):
            src = self._src_map.get(key)
            if src == "local":
                return "离线底图（Natural Earth + OSM · %d 城）" % city_count()
            if src == "esri":
                return "海外底图（Esri）"
            if src == "amap":
                return "高德底图"
            if App._need_amap_key(key):
                return "高德底图"
            return "离线底图（Natural Earth + OSM · %d 城）" % city_count()

        def _scene_attr(self, key):
            src = self._src_map.get(key)
            if src == "local":
                return _T("© Natural Earth · © OpenStreetMap (offline pack)", "底图 © Natural Earth · © OpenStreetMap contributors（离线包）")
            if src == "esri":
                return "底图 © Esri · HERE"
            if src == "amap":
                return _T("© AMap", "底图 © 高德地图")
            return None

        # ---- 后台抓图：两条工作线程。高优先级只跑当前视角的帧；低优先级只做预取，
        #      高优先级有活时自动让路；过期帧（用户已缩放到别的级别）直接丢弃。
        def _ensure_workers(self):
            if any(t.is_alive() for t in self._fq_threads):
                return
            for prio in (1, 0):
                t = threading.Thread(target=self._fetch_loop, args=(prio,), daemon=True)
                t.start()
                self._fq_threads.append(t)

        def _fetch_loop(self, prio):
            try:
                import ctypes
                from ctypes import wintypes
                k32 = ctypes.windll.kernel32
                k32.GetCurrentThread.restype = wintypes.HANDLE
                k32.SetThreadPriority.argtypes = [wintypes.HANDLE, ctypes.c_int]
                k32.SetThreadPriority(k32.GetCurrentThread(), -1)
            except Exception:
                pass
            while True:
                k = None
                with self._fq_cond:
                    if prio:
                        while not self._fq_hi:
                            self._fq_cond.wait(0.4)
                        k = self._fq_hi.pop(0)
                    else:
                        while True:
                            if not self._fq_hi and not self._hi_busy and self._fq_lo:
                                k = self._fq_lo.pop(0)
                                break
                            self._fq_cond.wait(0.35)
                if k is None:
                    continue
                if prio:
                    stale = (k != self._want_hi and k != self._world_key)
                else:
                    stale = (k != self._want_hi and k not in self._want_lo)
                if stale:
                    with self._fq_lock:
                        self._fq_pending.discard(k)
                    continue
                if prio:
                    self._hi_busy = True
                img, err, src = None, None, ""
                info = {}
                try:
                    rk = self._rest_key() if self._need_amap_key(k) else None
                    img = fetch_map_frame(k[0], k[1], k[2], k[3], k[4], rk, 0.34, k[5], info=info)
                    src = info.get("src", "")
                except Exception as ex:
                    err = str(ex)
                    try:
                        print("map fetch error:", k, err, file=sys.stderr)
                    except Exception:
                        pass
                if prio:
                    self._hi_busy = False
                    with self._fq_cond:
                        self._fq_cond.notify_all()
                self._bg_queue.append((k, img, err, src))

        def _queue_keys(self, hi=(), lo=()):
            added = False
            with self._fq_lock:
                for k in hi:
                    if k in self._bg_cache or k in self._fq_pending:
                        continue
                    self._fq_pending.add(k)
                    self._fq_hi.append(k)
                    added = True
                for k in lo:
                    if k in self._bg_cache or k in self._fq_pending or k in self._bg_skip:
                        continue
                    self._fq_pending.add(k)
                    self._fq_lo.append(k)
                    added = True
            if not added:
                return
            self._ensure_workers()
            with self._fq_cond:
                self._fq_cond.notify_all()
            if self._bg_poll is None:
                self._bg_poll = self.after(45, self._poll_bg)

        def _schedule_extras(self, extras):
            """低优先级预取：当前帧入队后立即排队（低优先级线程会等高优先级帧取完才跑），
            让缩小一级的预览帧/区域底图/全球底图尽快进内存缓存，拖动时始终有底图可垫。"""
            self._lo_pending = []
            self._lo_job = None
            ex = list(extras or [])
            if not ex:
                return
            self._want_lo = set(ex)
            self._queue_keys(lo=ex)

        def _flush_extras(self):
            self._lo_job = None
            ex = list(self._lo_pending)
            self._lo_pending = []
            if not ex:
                return
            self._want_lo = set(ex)
            self._queue_keys(lo=ex)

        def _ensure_base(self, zoom=None, center=None, prefetch=False):
            if not hasattr(self, "map_status"):
                return
            try:
                key = self._base_plan(zoom, center)
            except Exception:
                return
            z = self.zoom if zoom is None else zoom
            c = self.center if center is None else center
            if prefetch:
                # 缩放动画的目标帧：提前取，排在低优先级（当前视角的帧不受影响）；
                # 取消旧视角的延迟预取，避免动画期间/结束后预取过期帧
                if self._lo_job is not None:
                    try:
                        self.after_cancel(self._lo_job)
                    except Exception:
                        pass
                    self._lo_job = None
                self._lo_pending = []
                self._want_lo = set(self._lo_base) | {key}
                self._queue_keys(lo=[key])
                return
            if self._bg_meta == key and key in self._bg_cache:
                return
            try:
                extras = self._extras(z, c, key)
            except Exception:
                extras = []
            self._want_hi = key
            self._lo_base = set(extras)
            self._want_lo = set(extras)
            if key in self._bg_cache:
                img = self._bg_cache.pop(key)
                self._bg_cache[key] = img
                self._bg_img, self._bg_meta = img, key
                self._request_paint(hq=True, delay=1)
                self._schedule_prebuild(180)
                self.map_status.config(text=f"{self._src_name(key)}{_T(' loaded · zoom ', '已加载 · 缩放')}{self.zoom:.1f}")
                self._trim_cache()
                self._schedule_extras(extras)
                return
            if self._key_missing_blocks(key):
                self.map_status.config(text="未配置高德 Web 服务 Key，无法加载底图（编辑 → 设置高德 Key）")
                return
            self.map_status.config(text=_T("Loading basemap…", "底图加载中…"))
            # 先把全球总览帧（很小、很快）取回来垫底，再取当前清晰帧，避免大图等待期间露灰
            first = []
            wk = (2, 0, 0, 1024, 1024, 1.0)
            if self.tracks and wk not in self._bg_cache and wk not in self._fq_pending and wk != key:
                self._world_key = wk
                first.append(wk)
            self._queue_keys(hi=first + [key])
            self._schedule_extras(extras)

        def _poll_bg(self):
            self._bg_poll = None
            items = self._bg_queue[:]
            del self._bg_queue[:]
            for item in items:
                key, img, err = item[0], item[1], item[2]
                src = item[3] if len(item) > 3 else ""
                try:
                    self._bg_done(key, img, err, src)
                except Exception:
                    traceback.print_exc()
            with self._fq_lock:
                more = bool(self._fq_pending)
            if more:
                self._bg_poll = self.after(45, self._poll_bg)

        def _trim_cache(self):
            pinned = {self._bg_meta, self._world_key, self._backdrop_key}
            while len(self._bg_cache) > 8:
                for k in list(self._bg_cache.keys()):
                    if k not in pinned:
                        self._bg_cache.pop(k, None)
                        break
                else:
                    break
            if len(self._src_map) > 64:
                keep = set(self._bg_cache.keys())
                for k in list(self._src_map.keys()):
                    if k not in keep:
                        self._src_map.pop(k, None)

        def _bg_done(self, key, img, err, src=""):
            with self._fq_lock:
                self._fq_pending.discard(key)
            try:
                cur = self._base_plan()
            except Exception:
                cur = None
            if err:
                if key == cur:
                    if key not in self._bg_skip:
                        self.map_status.config(text="底图加载失败：" + err[:60])
                else:
                    self._bg_skip.add(key)
                return
            self._bg_skip.discard(key)
            if src:
                self._src_map[key] = src
            self._bg_cache.pop(key, None)
            self._bg_cache[key] = img
            self._trim_cache()
            if key == cur:
                self._bg_img, self._bg_meta = img, key
                self._pan_src = None
                self.map_status.config(text=f"{self._src_name(key)}{_T(' loaded · zoom ', '已加载 · 缩放')}{self.zoom:.1f}")
                self._request_paint(hq=True, delay=10)
                self._schedule_prebuild(200)
                return
            # 不是当前清晰帧：若它正好用来填补当前画面，合并重绘一次（不打断拖动/缩放动画）
            try:
                w, h = self._map_size()
                if w >= 10 and h >= 10 and any(m == key for _, m in self._view_layers(w, h, hq=False)):
                    self._request_paint(hq=True, delay=20)
            except Exception:
                traceback.print_exc()

        # ---------- 剖面图（明亮配色，PIL 超采样渲染）
        def _on_profile_configure(self, _e=None):
            # 尺寸连续变化时防抖，避免每次 Configure 都重画一张剖面图
            if self._prof_job is not None:
                try:
                    self.after_cancel(self._prof_job)
                except Exception:
                    pass
            self._prof_job = self.after(50, self._prof_now)

        def _prof_now(self):
            self._prof_job = None
            self.draw_profile()

        def draw_profile(self):
            c = self.profile
            w = max(c.winfo_width(), 140)
            h = max(c.winfo_height(), 96)
            t = None
            if self.selected is not None and self.selected < len(self.tracks):
                t = self.tracks[self.selected]
            key = (w, h, id(t) if t is not None else None,
                   (t.get("file"), t.get("points")) if t is not None else None)
            if key == self._prof_key and self._prof_photo is not None:
                return              # 尺寸与所选轨迹都没变：沿用上次的剖面图
            try:
                img = render_profile_chart(w, h, t, ss=2)
                photo = ImageTk.PhotoImage(img)
            except Exception:
                traceback.print_exc()
                return
            self._prof_key = key
            self._prof_photo = photo
            c.delete("all")
            c.create_image(0, 0, anchor="nw", image=photo)

    app = App()
    if "--guitest" in sys.argv:
        app.update()
        if args:
            app.add_files(args)
        app.update()
        wait, shot, setzoom = 0, "", None
        for a in sys.argv:
            if a.startswith("--wait="):
                try:
                    wait = int(a.split("=", 1)[1])
                except Exception:
                    wait = 0
            elif a.startswith("--shot="):
                shot = a.split("=", 1)[1]
            elif a.startswith("--setzoom="):
                try:
                    setzoom = float(a.split("=", 1)[1])
                except Exception:
                    setzoom = None
        if setzoom is not None:
            app._stop_anim()
            app.zoom = max(4.0, min(17.0, setzoom))
            app._paint(hq=True)
            app._ensure_base()
        if wait:
            app.after(wait, app.quit)
            app.mainloop()
            app.update()
        # 高清帧在后台线程渲染：截屏/输出状态前把事件循环再泵一小会儿等它贴到画布
        for _ in range(200):
            app.update()
            if not app._hq_pending():
                break
            time.sleep(0.005)
        if shot:
            try:
                from PIL import ImageGrab
                app.update()
                try:
                    # 屏幕截图前把窗口置顶，避免截到覆盖在上面的其他窗口
                    app.attributes("-topmost", True)
                    app.lift()
                    app.focus_force()
                    # 对话框类子窗口（如首次运行引导）也要保持在主窗口之上
                    for ch in app.winfo_children():
                        try:
                            if isinstance(ch, tk.Toplevel):
                                ch.lift()
                                ch.attributes("-topmost", True)
                                ch.update()
                        except Exception:
                            pass
                    app.update()
                    time.sleep(0.25)
                    app.update()
                except Exception:
                    pass
                x, y = app.winfo_rootx(), app.winfo_rooty()
                ww, hh = app.winfo_width(), app.winfo_height()
                ImageGrab.grab(bbox=(x, y, x + ww, y + hh)).save(shot)
                print("SHOT", shot, (ww, hh))
            except Exception as ex:
                print("SHOT FAILED", ex)
        print("GUITEST OK tracks:", len(app.tracks), "out:", app.out_file, "zoom:", round(app.zoom, 2),
              "map:", app._map_size(), "lib:", len(app.library), "bg:", app._bg_meta,
              "src:", app._src_map.get(app._bg_meta), "status:", app.map_status.cget("text"),
              "center:", tuple(round(v, 5) for v in app.center))
        app.destroy()
        return
    if args:
        app.after(250, lambda: app.add_files(args))
    app.mainloop()


# ---------------------------------------------------------------- 入口
if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--selftest" in sys.argv:
        cfg = load_cfg()
        files = args or [r"I:\GPSLOG\26070602.LOG", r"I:\GPSLOG\26070702.LOG", r"I:\GPSLOG\26070703.LOG",
                         r"I:\GPSLOG\26080201.LOG", r"I:\GPSLOG\26080301.LOG"]
        ts = []
        for i, f in enumerate(files):
            t = parse_log(f, i)
            t["path"] = str(Path(f).resolve())
            ts.append(t)
        out = generate_html(ts, cfg)
        print("SELFTEST OK", out, "tracks:", len(ts), "points:", sum(t["points"] for t in ts),
              "km:", round(sum(t["distKm"] for t in ts), 2))
        for t in ts:
            print(" ", t["file"], t["regionKey"], t["regionName"], t["points"], t["distKm"], t["altMin"], t["altMax"])
        sys.exit(0)
    if "--packstest" in sys.argv:
        import urllib.request
        _cfgp = load_cfg()
        _repo = str(_cfgp.get("packs_repo") or "hongxuan111/OM-system-GPS-LOG-helper").strip()
        _repo = _repo.replace("https://github.com/", "").strip("/")
        _req = urllib.request.Request(
            f"https://api.github.com/repos/{_repo}/releases?per_page=10",
            headers={"User-Agent": "GPSStudio-MapPacks", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(_req, timeout=30) as _resp:
            _rels = json.loads(_resp.read().decode("utf-8"))
        _found = []
        for _r in _rels if isinstance(_rels, list) else []:
            if _r.get("draft"):
                continue
            _found = [a for a in _r.get("assets", [])
                      if str(a.get("name", "")).startswith("GPSStudio-Pack-")
                      and str(a.get("name", "")).lower().endswith(".zip")]
            if _found:
                break
        print(f"PACKSTEST repo={_repo} releases={len(_rels) if isinstance(_rels, list) else 0} packs={len(_found)}")
        for a in _found:
            print(" ", a["name"], round(int(a.get("size", 0)) / 1048576.0, 1), "MB")
        sys.exit(0 if len(_found) >= 6 else 1)
    if any(a == "--verify-pack" or a.startswith("--verify-pack=") for a in sys.argv):
        # Verify an extracted installation (Core alone or Core + continent packs) end to end.
        _arg = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--verify-pack=")), "core")
        _cfgv = load_cfg()
        _rkv = str(_cfgv.get("amap_rest_key", "") or "")
        set_offline_china(not (_rkv and not _rkv.startswith("Please apply")))
        _targets = {
            "core": [("Pacific overview", 0.0, -140.0, 4, 4), ("Europe overview", 48.0, 10.0, 4, 4)],
            "Asia": [("Tokyo", 35.68, 139.76, 15, 15), ("Osaka", 34.69, 135.50, 15, 15),
                     ("Seoul", 37.57, 126.98, 15, 15), ("Singapore", 1.35, 103.82, 15, 15),
                     ("Bangkok", 13.75, 100.50, 15, 15), ("Delhi", 28.61, 77.21, 15, 15),
                     ("Beijing", 39.91, 116.40, 15, 15), ("Shanghai", 31.23, 121.47, 15, 15),
                     ("Guangzhou", 23.13, 113.26, 15, 15), ("Shenzhen", 22.54, 114.06, 15, 15),
                     ("Kuala Lumpur low-res", 3.14, 101.70, 11, 11)],
            "Europe": [("Paris", 48.86, 2.35, 15, 15), ("London", 51.51, -0.13, 15, 15),
                       ("Rome", 41.90, 12.50, 15, 15), ("Berlin", 52.52, 13.40, 15, 15),
                       ("Madrid", 40.42, -3.70, 15, 15), ("Amsterdam", 52.37, 4.90, 15, 15)],
            "North-America": [("Washington DC", 38.90, -77.04, 15, 15), ("New York", 40.75, -73.99, 15, 15),
                              ("Los Angeles", 34.05, -118.24, 15, 15), ("San Francisco", 37.77, -122.42, 15, 15),
                              ("Las Vegas", 36.17, -115.14, 15, 15), ("Chicago", 41.88, -87.63, 15, 15)],
            "South-America": [("Sao Paulo", -23.55, -46.63, 15, 15), ("Rio de Janeiro", -22.91, -43.17, 15, 15),
                              ("Buenos Aires", -34.60, -58.38, 15, 15), ("Lima", -12.05, -77.04, 15, 15)],
            "Oceania": [("Sydney", -33.87, 151.21, 15, 15), ("Melbourne", -37.81, 144.96, 15, 15),
                        ("Brisbane", -27.47, 153.03, 15, 15), ("Perth", -31.95, 115.86, 15, 15),
                        ("Auckland", -36.85, 174.76, 15, 15)],
            "Africa": [("Cairo", 30.04, 31.24, 15, 15), ("Cape Town", -33.92, 18.42, 15, 15),
                       ("Nairobi", -1.29, 36.82, 15, 15)],
        }
        _sel = _targets.get(_arg)
        if _sel is None:
            print("VERIFY-PACK unknown target:", _arg)
            sys.exit(2)
        _ok = True
        _manv = local_manifest(force=True)
        print(f"VERIFY-PACK target={_arg} maps_dir={MAPS_DIR} manifest_loaded={bool(_manv)} regions={len((_manv or {}).get('regions', []))}")
        for _name, _lat, _lon, _zmin, _zreq in _sel:
            _zi, _x0, _y0, _bw, _bh, _s = 0, 0, 0, 0, 0, 2.0
            _zi = _zreq
            _k = 1.0
            _cx, _cy = world_px(_lat, _lon, _zi)
            _x0, _y0, _bw, _bh = int(_cx - 256), int(_cy - 192), 512, 384
            _bz = local_best_zoom(_zi, _x0, _y0, _bw, _bh)
            _frame_ok = False
            if _bz is not None and _bz >= _zmin:
                try:
                    _im = fetch_local_any(_zi, _x0, _y0, _bw, _bh, scale=2.0)
                    _cols = _im.convert("RGB").getcolors(maxcolors=65536)
                    _frame_ok = _im.size == (1024, 768) and (_cols is None or len(_cols) > 6)
                except Exception as _e:
                    print("  frame error:", _e)
            print(f"  {_name}: best_zoom={_bz} required>={_zmin} frame_ok={_frame_ok}")
            if not (_bz is not None and _bz >= _zmin and _frame_ok):
                _ok = False
        print("VERIFY-PACK", "OK" if _ok else "FAILED")
        sys.exit(0 if _ok else 1)
    if "--offlinetest" in sys.argv:
        ok = True
        # 与 GUI 一致：未配置有效高德 Key 时进入纯离线模式（境内帧可由离线包提供）
        _cfg0 = load_cfg()
        _rk0 = str(_cfg0.get("amap_rest_key", "") or "")
        set_offline_china(not (_rk0 and not _rk0.startswith("Please apply")))

        def _content(im):
            cols = im.convert("RGB").getcolors(maxcolors=8192)
            return True if cols is None else len(cols) > 6

        def _plan(zoom, lat, lon, w=900, h=620):
            zi = max(4, min(17, int(math.floor(zoom + 1e-9))))
            k = 2.0 ** (zoom - zi)
            cxw, cyw = world_px(lat, lon, zoom)
            czx, czy, hw, hh = cxw / k, cyw / k, w / (2.0 * k), h / (2.0 * k)
            lim, G = 256.0 * (1 << zi), 64.0

            def axis(c, half):
                lo, hi = max(0.0, c - half), min(lim, c + half)
                view = 2.0 * half
                extra = max(140.0, view * 0.22) if zi <= 7 else max(64.0, view * 0.10)
                extra = min(extra, max(0.0, (lim - view) / 2.0))
                a = max(0.0, math.floor((lo - extra) / G) * G)
                b = min(lim, math.ceil((hi + extra) / G) * G)
                return int(a), int(max(1.0, b - a))

            x0, bw = axis(czx, hw)
            y0, bh = axis(czy, hh)
            s = 2.0
            return zi, x0, y0, bw, bh, s

        man = local_manifest(force=True)
        print("OFFLINETEST manifest:", bool(man), "tiles:", (man or {}).get("tiles"),
              "zoom:", (man or {}).get("minzoom"), "-", (man or {}).get("maxzoom"), "dir:", MAPS_DIR)
        ok &= bool(man)

        # global overview must be complete for z0-z6
        bad = []
        for z in range(0, 7):
            n = 1 << z
            if not local_covers(z, 0, 0, n * 256, n * 256):
                bad.append("z%d" % z)
        good = not bad
        ok &= good
        print("  global z0-z6 complete -> %s%s" % ("OK" if good else "FAIL ", bad))

        # world overview frame (from offline pack)
        wk = (2, 0, 0, 1024, 1024, 1.0)
        cov = local_covers(*wk[:5])
        wimg = fetch_local_frame(*wk[:5], scale=wk[5]) if cov else None
        good = bool(cov and wimg is not None and wimg.size == (1024, 1024) and _content(wimg)
                    and frame_prefers_local(*wk[:5]))
        ok &= good
        print("  world key %s covers=%s size=%s content=%s prefer_local=%s -> %s" % (
            wk, cov, wimg.size if wimg else None, _content(wimg) if wimg else None,
            frame_prefers_local(*wk[:5]), "OK" if good else "FAIL"))

        # Kuala Lumpur: exact z5-z15 tiles (Natural Earth overview + OSM street-level detail up to z15)
        for zoom, expect_cov, expect_best in ((5.0, True, 5), (8.0, True, 8), (10.0, True, 10),
                                              (11.0, True, 11), (14.0, False, 11), (15.0, False, 11)):
            zi, x0, y0, bw, bh, s = _plan(zoom, 3.12, 101.70)
            cov = local_covers(zi, x0, y0, bw, bh)
            pref = frame_prefers_local(zi, x0, y0, bw, bh)
            best = local_best_zoom(zi, x0, y0, bw, bh)
            size, content = None, None
            try:
                img = fetch_local_any(zi, x0, y0, bw, bh, s)
                size, content = img.size, _content(img)
            except Exception as ex:
                print("  fetch_local_any error:", ex)
            good = bool(cov == expect_cov and pref is True and best == expect_best
                        and size == (int(round(bw * s)), int(round(bh * s))) and content)
            ok &= good
            print("  KL zoom=%.1f zi=%d covers=%s prefer_local=%s best=%s size=%s content=%s -> %s" % (
                zoom, zi, cov, pref, best, size, content, "OK" if good else "FAIL"))

        # overseas detailed frames anywhere (not just configured regions) are served locally
        for zoom, lat, lon, label in ((10.0, 3.12, 101.70, "KL"), (15.0, 3.12, 101.70, "KL"),
                                      (12.0, 35.68, 139.76, "Tokyo"), (15.0, 35.68, 139.76, "Tokyo"),
                                      (10.0, 48.86, 2.35, "Paris"), (15.0, 48.86, 2.35, "Paris"),
                                      (15.0, 37.57, 126.98, "Seoul"), (15.0, 34.69, 135.50, "Osaka"),
                                      (15.0, 41.90, 12.50, "Rome"), (15.0, 25.20, 55.27, "Dubai")):
            zi, x0, y0, bw, bh, s = _plan(zoom, lat, lon)
            info = {}
            img = None
            err = None
            try:
                img = fetch_map_frame(zi, x0, y0, bw, bh, "", 0.34, s, info=info)
            except Exception as ex:
                err = ex
            good = bool(err is None and info.get("src") == "local"
                        and img.size == (int(round(bw * s)), int(round(bh * s))) and _content(img))
            ok &= good
            print("  routing %s z%.0f -> src=%s size=%s err=%s -> %s" % (
                label, zoom, info.get("src"), img.size if img else None, err, "OK" if good else "FAIL"))

        # z16 in a detailed city falls back to its z15 tiles; outside any detail region
        # (Casablanca) z16 falls back to the global z6 overview. Both served locally offline.
        for lat, lon, label, expect_best in ((48.86, 2.35, "Paris z16", 15),
                                              (40.42, -3.70, "Madrid z16", 15),
                                              (33.57, -7.59, "Casablanca z16", 6)):
            zi, x0, y0, bw, bh, s = _plan(16.0, lat, lon)
            info = {}
            try:
                dimg = fetch_map_frame(zi, x0, y0, bw, bh, "", 0.34, s, info=info)
                dsize = dimg.size
            except Exception as ex:
                dsize = None
                print("  deep zoom fetch error:", ex)
            best = local_best_zoom(zi, x0, y0, bw, bh)
            good = bool(info.get("src") == "local" and dsize == (int(round(bw * s)), int(round(bh * s)))
                        and best == expect_best)
            ok &= good
            print("  deep zoom %s -> src=%s size=%s best=%s (want %d) -> %s" % (
                label, info.get("src"), dsize, best, expect_best, "OK" if good else "FAIL"))

        # compliance guard: frames centred in Chinese territory (mainland, HKSAR, Macao SAR,
        # Taiwan, Hainan, South China Sea islands) never use / fall back to the offline pack
        # 高德模式：境内帧永远不走离线包（必须由高德在线底图提供）；
        # 纯离线模式：境内帧不请求任何在线源，有瓦片用瓦片、无瓦片回退 NE 概览。
        offline_mode = _OFFLINE_CHINA[0]
        for lat, lon, zoom, label in ((30.67, 104.06, 8.0, "Chengdu"), (22.54, 114.06, 5.0, "Shenzhen"),
                                      (39.90, 116.40, 8.0, "Beijing"), (22.30, 114.17, 10.0, "HongKong"),
                                      (25.04, 121.51, 8.0, "Taipei"), (18.25, 109.51, 8.0, "Sanya")):
            zi, x0, y0, bw, bh, s = _plan(zoom, lat, lon)
            pref, best = frame_prefers_local(zi, x0, y0, bw, bh), local_best_zoom(zi, x0, y0, bw, bh)
            if offline_mode:
                info = {}
                img = fetch_map_frame(zi, x0, y0, bw, bh, "", 0.34, s, info=info)
                good = bool(is_china(lat, lon) and info.get("src") == "local" and _content(img))
                print("  guard %s z%.0f (offline) src=%s china=%s -> %s" % (
                    label, zoom, info.get("src"), is_china(lat, lon), "OK" if good else "FAIL"))
            else:
                good = (pref is False) and (best is None) and (is_china(lat, lon) is True)
                print("  guard %s z%.0f zi=%d china=%s prefer_local=%s best=%s -> %s" % (
                    label, zoom, zi, is_china(lat, lon), pref, best, "OK" if good else "FAIL"))
            ok &= good
        # border-adjacent foreign cities must NOT be captured by the China guard
        for lat, lon, label in ((37.57, 126.98, "Seoul"), (21.03, 105.85, "Hanoi"),
                                (28.61, 77.21, "Delhi"), (27.72, 85.32, "Kathmandu"),
                                (33.59, 130.40, "Fukuoka")):
            good = is_china(lat, lon) is False
            ok &= good
            print("  guard-foreign %s china=%s -> %s" % (label, is_china(lat, lon), "OK" if good else "FAIL"))

        # 纯离线模式下，中国一线城市（北上广深）应有 z15 街道级离线瓦片并可离线出图；
        # 离线包未包含这些城市时（主开发仓库）自动跳过。
        for lat, lon, label in ((39.90, 116.40, "Beijing"), (31.23, 121.47, "Shanghai"),
                                (23.13, 113.26, "Guangzhou"), (22.54, 114.06, "Shenzhen")):
            zi, x0, y0, bw, bh, s = _plan(15.0, lat, lon)
            best = local_best_zoom(zi, x0, y0, bw, bh)
            if best != 15:
                print("  cn-detail %s z15: offline pack lacks this city (skip)" % label)
                continue
            info = {}
            img = fetch_map_frame(zi, x0, y0, bw, bh, "", 0.34, s, info=info)
            good = bool(info.get("src") == "local" and _content(img)
                        and img.size == (int(round(bw * s)), int(round(bh * s))))
            ok &= good
            print("  cn-detail %s z15 -> src=%s size=%s -> %s" % (
                label, info.get("src"), img.size if img else None, "OK" if good else "FAIL"))

        print("OFFLINETEST", "OK" if ok else "FAIL")
        sys.exit(0 if ok else 1)
    if "--maptest" in sys.argv:
        cfg = load_cfg()
        im = fetch_static_map(33.1, 103.9, 9, 320, 220, cfg.get("amap_rest_key", ""))
        print("MAPTEST OK", im.size, im.mode)
        sys.exit(0)
    run_gui()
