/*
 * GPS Studio · 网页版 —— NMEA 0183 解析核心
 *
 * 与桌面版 src/GPSStudio.pyw 的 parse_log() 保持同一套算法与字段，
 * 纯前端运行：.LOG 文件只在浏览器本地读取，不会上传到任何服务器。
 *
 * 可在浏览器（window.GPSWebParser）或 Node.js（require）中使用。
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.GPSWebParser = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var COLORS = ["#e0603a", "#0f8a80", "#e39a2d", "#3f6f9e", "#7d6a9c", "#2d9bb5", "#7fa650", "#f08a4b"];

  // 速度分段（用于图例与按速度着色）
  var SPEED_BANDS = [
    { max: 5, color: "#16a34a", label: "≤5 km/h" },
    { max: 15, color: "#2563eb", label: "5–15" },
    { max: 30, color: "#f59e0b", label: "15–30" },
    { max: Infinity, color: "#dc2626", label: ">30 km/h" }
  ];

  function speedColor(v) {
    for (var i = 0; i < SPEED_BANDS.length; i++) if (v <= SPEED_BANDS[i].max) return SPEED_BANDS[i].color;
    return SPEED_BANDS[SPEED_BANDS.length - 1].color;
  }

  function round(v, d) {
    var k = Math.pow(10, d);
    return Math.round((v + (v >= 0 ? 1 : -1) * 1e-12) * k) / k;
  }

  function haversine(a, b) {
    var R = 6371008.8;
    var p1 = a[0] * Math.PI / 180, p2 = b[0] * Math.PI / 180;
    var dp = p2 - p1;
    var dl = (b[1] - a[1]) * Math.PI / 180;
    var h = Math.sin(dp / 2) * Math.sin(dp / 2) + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) * Math.sin(dl / 2);
    return 2 * R * Math.asin(Math.sqrt(h));
  }

  // 'MM-DD HH:MM:SS' -> 可比较的秒数，用于识别 >180s 的时间断档
  function localSec(s) {
    var p = s.split(" ");
    var d = p[0].split("-"), t = p[1].split(":");
    return (((+d[0] * 31 + +d[1]) * 24 + +t[0]) * 3600) + (+t[1]) * 60 + (+t[2]);
  }

  function nmeaChecksum(line) {
    var star = line.indexOf("*");
    if (star < 0) return [null, null];
    var body = line.slice(0, star), given = line.slice(star + 1).trim().toUpperCase();
    if (body.charAt(0) !== "$") return [null, null];
    var x = 0;
    for (var i = 1; i < body.length; i++) x ^= body.charCodeAt(i);
    var hex = (x & 0xff).toString(16).toUpperCase();
    if (hex.length < 2) hex = "0" + hex;
    return [hex, given];
  }

  // NMEA 度分格式 ddmm.mmmm -> 十进制度
  function dmd(v, hemi) {
    if (v.indexOf(".") < 0) v += ".0";
    var p = v.split("."), dm = parseInt(p[0], 10);
    var d = Math.floor(dm / 100), m = (dm % 100) + parseFloat("0." + p[1]);
    var deg = d + m / 60.0;
    return (hemi === "S" || hemi === "W") ? -deg : deg;
  }

  function isChina(lat, lon) {
    return lat >= 18.0 && lat <= 54.0 && lon >= 73.0 && lon <= 135.0;
  }

  function classify(lat, lon) {
    if (isChina(lat, lon)) return ["sichuan", "中国境内"];
    if (lat >= 0.5 && lat <= 7.5 && lon >= 99 && lon <= 120) return ["malaysia", "马来西亚"];
    return ["malaysia", "境外"];
  }

  function pad2(n) { return (n < 10 ? "0" : "") + n; }

  function fmtLocal(ms) {
    // 固定按 UTC+8 显示，不受浏览器所在时区影响
    var d = new Date(ms + 8 * 3600 * 1000);
    return d.getUTCFullYear() + "-" + pad2(d.getUTCMonth() + 1) + "-" + pad2(d.getUTCDate()) + " " +
      pad2(d.getUTCHours()) + ":" + pad2(d.getUTCMinutes()) + ":" + pad2(d.getUTCSeconds());
  }

  function parseLog(text, fileName, idx) {
    idx = idx || 0;
    if (text && text.charCodeAt(0) === 0xfeff) text = text.slice(1);
    var lines = text.split(/\r?\n/).map(function (l) { return l.trim(); }).filter(function (l) { return l.length > 0; });
    var raw = [], bad = 0, pending = null;

    for (var li = 0; li < lines.length; li++) {
      var line = lines[li];
      if (line.charAt(0) !== "$") continue;
      var cs = nmeaChecksum(line);
      if (cs[0] !== cs[1]) bad++;
      var parts = line.split("*")[0].split(",");
      var kind = parts[0];
      if (kind === "$GPGGA" && parts.length >= 11) {
        try {
          pending = {
            t: parts[1],
            lat: dmd(parts[2], parts[3]),
            lon: dmd(parts[4], parts[5]),
            alt: parts[9] ? parseFloat(parts[9]) : null
          };
          if (!isFinite(pending.lat) || !isFinite(pending.lon)) pending = null;
        } catch (e) { pending = null; }
      } else if (kind === "$GPRMC" && parts.length >= 10 && pending && pending.t === parts[1]) {
        var t = parts[1], date = parts[9];
        var hh = parseInt(t.slice(0, 2), 10), mm = parseInt(t.slice(2, 4), 10), ss = parseFloat(t.slice(4));
        var dd = parseInt(date.slice(0, 2), 10), mo = parseInt(date.slice(2, 4), 10), yy = parseInt(date.slice(4, 6), 10);
        var epoch = Date.UTC(2000 + yy, mo - 1, dd, hh, mm, Math.floor(ss), Math.round((ss - Math.floor(ss)) * 1000)) / 1000;
        if (!isFinite(epoch)) { pending = null; continue; }
        raw.push({ epoch: epoch, lat: pending.lat, lon: pending.lon, alt: pending.alt, local: fmtLocal(epoch * 1000) });
        pending = null;
      }
    }
    if (!raw.length) throw new Error("未解析到有效的 GGA/RMC 定位点");

    var comp = [], dists = [0.0];
    for (var i = 0; i < raw.length; i++) {
      var spd = 0.0;
      if (i > 0) {
        var dt = raw[i].epoch - raw[i - 1].epoch;
        if (dt > 0 && dt <= 180) {
          spd = round(haversine([raw[i - 1].lat, raw[i - 1].lon], [raw[i].lat, raw[i].lon]) / dt * 3.6, 1);
        }
      }
      comp.push([
        round(raw[i].lat, 6), round(raw[i].lon, 6),
        raw[i].alt !== null ? round(raw[i].alt, 1) : null,
        spd, raw[i].local.slice(5)
      ]);
    }

    var tot = 0, cont = 0, walk = 0, slow = 0, veh = 0, gain = 0, loss = 0, gaps = [];
    for (var j = 1; j < raw.length; j++) {
      var ddt = raw[j].epoch - raw[j - 1].epoch;
      var dd2 = haversine([raw[j - 1].lat, raw[j - 1].lon], [raw[j].lat, raw[j].lon]);
      tot += dd2;
      dists.push(dists[dists.length - 1] + dd2);
      if (ddt > 0 && ddt <= 180) {
        cont += dd2;
        var v = dd2 / ddt * 3.6;
        if (v <= 2) slow += dd2;
        else if (v <= 15) walk += dd2;
        else veh += dd2;
      }
      if (ddt > 180) gaps.push([raw[j - 1].local, raw[j].local, round(ddt / 60, 1)]);
      if (raw[j].alt !== null && raw[j - 1].alt !== null) {
        var da = raw[j].alt - raw[j - 1].alt;
        if (da > 0) gain += da; else loss += -da;
      }
    }

    var duration = raw[raw.length - 1].epoch - raw[0].epoch;
    var alts = raw.filter(function (p) { return p.alt !== null; }).map(function (p) { return p.alt; });
    if (!alts.length) alts = [0];
    var cls = classify(raw[0].lat, raw[0].lon);
    var maxGap = 0;
    for (var g = 0; g < gaps.length; g++) if (gaps[g][2] > maxGap) maxGap = gaps[g][2];
    var maxSpd = 0;
    for (var s = 0; s < comp.length; s++) if (comp[s][3] > maxSpd) maxSpd = comp[s][3];

    var latMin = Infinity, lonMin = Infinity, latMax = -Infinity, lonMax = -Infinity;
    for (var b = 0; b < raw.length; b++) {
      if (raw[b].lat < latMin) latMin = raw[b].lat;
      if (raw[b].lon < lonMin) lonMin = raw[b].lon;
      if (raw[b].lat > latMax) latMax = raw[b].lat;
      if (raw[b].lon > lonMax) lonMax = raw[b].lon;
    }
    var fn = fileName || "track.LOG";
    var altSum = alts.reduce(function (a, c) { return a + c; }, 0);

    return {
      id: idx,
      file: fn,
      label: raw[0].local.slice(5, 10) + " " + raw[0].local.slice(11, 16) + "–" + raw[raw.length - 1].local.slice(11, 16),
      color: COLORS[idx % COLORS.length],
      region: cls[1], regionKey: cls[0], regionName: cls[1],
      points: raw.length, lines: lines.length, badChecksum: bad,
      localStart: raw[0].local, localEnd: raw[raw.length - 1].local,
      durationH: round(duration / 3600, 2),
      maxGapMin: maxGap, gaps: gaps,
      start: [round(raw[0].lat, 6), round(raw[0].lon, 6), comp[0][2]],
      end: [round(raw[raw.length - 1].lat, 6), round(raw[raw.length - 1].lon, 6), comp[comp.length - 1][2]],
      bounds: [round(latMin, 5), round(lonMin, 5), round(latMax, 5), round(lonMax, 5)],
      distKm: round(tot / 1000, 2), contKm: round(cont / 1000, 2),
      walkKm: round(walk / 1000, 2), slowKm: round(slow / 1000, 2), vehKm: round(veh / 1000, 2),
      altMin: round(Math.min.apply(null, alts), 1), altMax: round(Math.max.apply(null, alts), 1),
      altAvg: round(altSum / alts.length, 1),
      gainM: Math.round(gain), lossM: Math.round(loss),
      avgSpd: duration > 0 ? round(tot / 1000 / (duration / 3600), 2) : 0,
      maxSpd: round(maxSpd, 1),
      pts: comp
    };
  }

  return {
    COLORS: COLORS,
    SPEED_BANDS: SPEED_BANDS,
    speedColor: speedColor,
    haversine: haversine,
    localSec: localSec,
    nmeaChecksum: nmeaChecksum,
    dmd: dmd,
    isChina: isChina,
    classify: classify,
    parseLog: parseLog
  };
});
