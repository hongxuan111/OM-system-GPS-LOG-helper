"""Minimal pure-Python Mapbox Vector Tile (MVT 2.x) decoder.

Only what GPS Studio's offline tile builder needs: no dependencies beyond the
standard library.  Returns plain Python structures::

    {layer_name: {"extent": 4096, "features": [
        {"id": int, "type": "Point"|"LineString"|"Polygon"|"MultiPolygon",
         "coords": [[(x, y), ...], ...]  # pixel units of the layer extent, y down
         "properties": {...}},
    ]}}

For Point/MultiPoint coords is a list of points; for LineString/MultiLineString
it is a list of lines; for Polygon/MultiPolygon it is a list of rings (each an
exterior ring followed by its holes, exterior rings identifiable by the signed
area convention documented in the MVT spec).
"""

from __future__ import annotations


def _varint(buf: bytes, pos: int) -> tuple[int, int]:
    result = 0
    shift = 0
    while True:
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7


def _sint(v: int) -> int:
    return (v >> 1) ^ -(v & 1)


def _fields(buf: bytes):
    """Yield (field_number, wire_type, value) for a protobuf message."""
    pos = 0
    n = len(buf)
    while pos < n:
        key, pos = _varint(buf, pos)
        field, wire = key >> 3, key & 7
        if wire == 0:
            v, pos = _varint(buf, pos)
        elif wire == 1:
            v = buf[pos:pos + 8]
            pos += 8
        elif wire == 2:
            ln, pos = _varint(buf, pos)
            v = buf[pos:pos + ln]
            pos += ln
        elif wire == 5:
            v = buf[pos:pos + 4]
            pos += 4
        else:  # pragma: no cover - malformed input
            raise ValueError(f"unsupported protobuf wire type {wire}")
        yield field, wire, v


def _packed_uint32(buf: bytes) -> list[int]:
    out, pos, n = [], 0, len(buf)
    while pos < n:
        v, pos = _varint(buf, pos)
        out.append(v)
    return out


def _decode_value(buf: bytes):
    for field, _wire, v in _fields(buf):
        if field == 1:
            return v.decode("utf-8", "replace")
        if field == 2:
            import struct
            return struct.unpack("<f", v)[0]
        if field == 3:
            import struct
            return struct.unpack("<d", v)[0]
        if field == 4:
            return v if v < (1 << 63) else v - (1 << 64)
        if field == 5:
            return v
        if field == 6:
            return _sint(v)
        if field == 7:
            return bool(v)
    return None


def _decode_geometry(geom: list[int]):
    """Return (type, lines/rings as coordinate lists) for one feature."""
    i = 0
    n = len(geom)
    x = y = 0
    parts: list[list[tuple[int, int]]] = []
    cur: list[tuple[int, int]] = []
    ftype = None  # 1 point, 2 linestring, 3 polygon
    while i < n:
        cmd = geom[i] & 7
        count = geom[i] >> 3
        i += 1
        if cmd == 1:  # MoveTo
            if cur:
                parts.append(cur)
                cur = []
            for _ in range(count):
                x += _sint(geom[i]); y += _sint(geom[i + 1]); i += 2
                cur.append((x, y))
            if ftype is None:
                ftype = 1
        elif cmd == 2:  # LineTo
            if ftype is None:
                ftype = 2
            for _ in range(count):
                x += _sint(geom[i]); y += _sint(geom[i + 1]); i += 2
                cur.append((x, y))
        elif cmd == 7:  # ClosePath
            if cur:
                cur.append(cur[0])
                parts.append(cur)
                cur = []
        else:  # pragma: no cover
            raise ValueError(f"bad geometry command {cmd}")
    if cur:
        parts.append(cur)
    if ftype is None:
        ftype = 2
    return ftype, parts


def _ring_area(ring) -> float:
    s = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        s += x1 * y2 - x2 * y1
    return s / 2.0


def decode_tile(buf: bytes) -> dict:
    layers = {}
    for field, _wire, layer_buf in _fields(buf):
        if field != 3:
            continue
        name = ""
        extent = 4096
        raw_features = []
        keys: list[str] = []
        values: list = []
        for lf, _lw, lv in _fields(layer_buf):
            if lf == 1:
                name = lv.decode("utf-8", "replace")
            elif lf == 2:
                raw_features.append(lv)
            elif lf == 3:
                keys.append(lv.decode("utf-8", "replace"))
            elif lf == 4:
                values.append(_decode_value(lv))
            elif lf == 5:
                extent = lv
        features = []
        for fb in raw_features:
            fid = None
            tags: list[int] = []
            gtype = 0
            geom: list[int] = []
            for ff, fw, fv in _fields(fb):
                if ff == 1:
                    fid = fv
                elif ff == 2:
                    tags.extend(_packed_uint32(fv) if fw == 2 else [fv])
                elif ff == 3:
                    gtype = fv
                elif ff == 4:
                    geom.extend(_packed_uint32(fv) if fw == 2 else [fv])
            props = {}
            for k in range(0, len(tags) - 1, 2):
                ki, vi = tags[k], tags[k + 1]
                if ki < len(keys) and vi < len(values):
                    props[keys[ki]] = values[vi]
            if not geom:
                continue
            _ft, parts = _decode_geometry(geom)
            if gtype == 1:
                coords = [p for part in parts for p in part]
                typ = "Point"
            elif gtype == 2:
                typ = "LineString" if len(parts) == 1 else "MultiLineString"
                coords = parts[0] if len(parts) == 1 else parts
            else:
                # Group rings: an exterior ring has positive area in MVT's y-down
                # coordinate system per spec (surveyor's formula on tile coords).
                polys: list[list] = []
                for ring in parts:
                    if len(ring) < 4:
                        continue
                    if _ring_area(ring) > 0 or not polys:
                        polys.append([ring])
                    else:
                        polys[-1].append(ring)
                coords = polys
                typ = "Polygon" if len(polys) == 1 else "MultiPolygon"
            features.append({"id": fid, "type": typ, "coords": coords, "properties": props})
        layers[name] = {"extent": extent, "features": features}
    return layers


if __name__ == "__main__":  # tiny inspector: python mvt.py tile.pbf
    import sys, time, collections
    raw = open(sys.argv[1], "rb").read()
    t0 = time.time()
    d = decode_tile(raw)
    print(f"decoded in {time.time() - t0:.2f}s, {len(d)} layers")
    for k, v in sorted(d.items(), key=lambda kv: -len(kv[1]["features"])):
        feats = v["features"]
        sample = feats[0]["properties"] if feats else {}
        print(f"{k:26s} {len(feats):7d}  e.g. {dict(list(sample.items())[:6])}")
