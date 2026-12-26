/*
 * GPS Studio · 网页版主程序
 * 拖入 .LOG → 本机解析 → 高德 JS API 绘制轨迹 / 海拔剖面 / 坐标预览
 */
(function () {
  "use strict";

  var P = window.GPSWebParser;
  var CFG = window.GPS_STUDIO_WEB || {};
  var STORE_KEY = "gpsstudio.web.library.v1";
  var MAX_STORE_CHARS = 4.2 * 1024 * 1024;   // localStorage 常见上限 5 MB，留出余量
  var $ = function (id) { return document.getElementById(id); };

  var state = {
    tracks: [],
    nextId: 1,
    selected: null,
    regionFilter: "all",
    bySpeed: true,
    showEnds: true,
    view: "map",
    map: null,
    mapReady: false,
    mapLoading: false,
    overlays: [],
    fitPolys: [],
    toastTimer: null
  };

  /* ============================================================ 工具 */
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function num(v, d) {
    if (v === null || v === undefined || isNaN(v)) return "—";
    return Number(v).toFixed(d === undefined ? 1 : d);
  }
  function coordText(la, lo) {
    var ns = la >= 0 ? "N" : "S", ew = lo >= 0 ? "E" : "W";
    return Math.abs(la).toFixed(4) + "°" + ns + ", " + Math.abs(lo).toFixed(4) + "°" + ew;
  }
  function toast(msg, ms) {
    var t = $("toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(function () { t.hidden = true; }, ms || 2600);
  }
  function setStatus(msg) { $("status").textContent = msg; }

  function matchesFilter(t, f) {
    if (f === "all") return true;
    return f === "china" ? t.regionKey === "sichuan" : t.regionKey !== "sichuan";
  }
  function shownTracks() {
    return state.tracks.filter(function (t) { return t.visible && matchesFilter(t, state.regionFilter); });
  }
  function selectedTrack() {
    for (var i = 0; i < state.tracks.length; i++) if (state.tracks[i].id === state.selected) return state.tracks[i];
    return null;
  }

  /* ============================================================ 本地缓存（素材库） */
  function saveStore() {
    try {
      var rows = state.tracks.map(function (t) { return { name: t.file, log: t._raw }; });
      var json = JSON.stringify(rows);
      if (json.length > MAX_STORE_CHARS) {
        // 从最旧的开始丢弃，保留最近能放下的部分
        while (rows.length > 1 && json.length > MAX_STORE_CHARS) {
          rows.shift();
          json = JSON.stringify(rows);
        }
      }
      if (json.length <= MAX_STORE_CHARS) localStorage.setItem(STORE_KEY, json);
    } catch (e) { /* 隐私模式或配额不足时静默跳过 */ }
  }
  function clearStore() { try { localStorage.removeItem(STORE_KEY); } catch (e) {} }
  function loadStore() {
    var rows;
    try { rows = JSON.parse(localStorage.getItem(STORE_KEY) || "[]"); } catch (e) { return; }
    if (!Array.isArray(rows)) return;
    rows.forEach(function (r) {
      if (r && typeof r.log === "string" && r.name) addLog(r.log, r.name, { silent: true, noSave: true, noFit: true });
    });
    if (state.tracks.length) {
      state.selected = state.tracks[state.tracks.length - 1].id;
      afterChange(false);
      toast("已从本机缓存恢复 " + state.tracks.length + " 条轨迹");
    }
  }

  /* ============================================================ 解析与增删 */
  function uniqueName(name) {
    var exists = function (n) { return state.tracks.some(function (t) { return t.file === n; }); };
    if (!exists(name)) return name;
    var dot = name.lastIndexOf(".");
    var base = dot > 0 ? name.slice(0, dot) : name, ext = dot > 0 ? name.slice(dot) : "";
    var i = 2;
    while (exists(base + " (" + i + ")" + ext)) i++;
    return base + " (" + i + ")" + ext;
  }

  function addLog(text, name, opt) {
    opt = opt || {};
    if (state.tracks.some(function (t) { return t._raw === text && t.file === name; })) {
      if (!opt.silent) toast("这条日志已经在列表里了");
      return false;
    }
    var id = state.nextId;
    var t;
    try {
      t = P.parseLog(text, uniqueName(name), 0);
    } catch (e) {
      if (!opt.silent) toast("解析失败：" + name + " — " + (e && e.message ? e.message : e));
      return false;
    }
    t.id = id;
    t.visible = true;
    t._raw = text;
    state.nextId++;
    state.tracks.push(t);
    state.selected = id;
    if (!opt.noSave) saveStore();
    if (!opt.noFit) afterChange(true); else renderAll();
    if (!opt.silent) {
      var km = t.distKm >= 100 ? num(t.distKm, 0) : num(t.distKm, 2);
      toast("已加载 " + t.file + " · " + t.points + " 点 · " + km + " km · " + t.regionName);
    }
    return true;
  }

  function addFiles(files) {
    var list = Array.prototype.slice.call(files || []).filter(function (f) {
      return /\.(log|txt)$/i.test(f.name) || f.type === "text/plain";
    });
    if (!list.length) { toast("没有找到 .LOG 文件（支持 .LOG / .log / .txt）"); return; }
    var ok = 0, pending = list.length;
    list.forEach(function (f) {
      var reader = new FileReader();
      reader.onload = function () {
        if (addLog(String(reader.result || ""), f.name, { silent: true })) ok++;
        if (--pending === 0) finish();
      };
      reader.onerror = function () {
        toast("读取失败：" + f.name);
        if (--pending === 0) finish();
      };
      reader.readAsText(f, "utf-8");
    });
    function finish() {
      if (ok) toast("已解析 " + ok + " 个文件，共 " + state.tracks.length + " 条轨迹");
      else toast("没有成功解析的文件，请确认是 NMEA 0183 格式的 .LOG");
    }
  }

  function deleteTrack(id) {
    var i = state.tracks.findIndex(function (t) { return t.id === id; });
    if (i < 0) return;
    state.tracks.splice(i, 1);
    if (state.selected === id) {
      var vis = shownTracks();
      state.selected = vis.length ? vis[0].id : (state.tracks.length ? state.tracks[0].id : null);
    }
    saveStore();
    afterChange(false);
  }

  function clearAll() {
    if (!state.tracks.length) { toast("列表已经是空的"); return; }
    if (!window.confirm("确定移除当前列表里的全部 " + state.tracks.length + " 条轨迹吗？\n（只清空浏览器内缓存，不影响你电脑上的 .LOG 原文件）")) return;
    state.tracks = [];
    state.selected = null;
    clearStore();
    afterChange(false);
    toast("已清空轨迹列表");
  }

  function afterChange(fit) {
    renderAll();
    drawMap();
    drawPlan();
    if (fit) fitAll();
  }

  /* ============================================================ 渲染：顶栏 / 列表 / 详情 / 图例 */
  function renderKpis() {
    var n = state.tracks.length, km = 0, pts = 0, veh = 0, walk = 0;
    state.tracks.forEach(function (t) {
      km += t.distKm; pts += t.points; veh += t.vehKm; walk += t.walkKm + t.slowKm;
    });
    $("kpiTracks").textContent = n;
    $("kpiKm").textContent = n ? num(km, km >= 100 ? 0 : 1) : "0";
    $("kpiPts").textContent = pts.toLocaleString("en-US");
    $("kpiMode").textContent = n ? num(veh, veh >= 100 ? 0 : 1) + " / " + num(walk, walk >= 100 ? 0 : 1) : "—";
  }

  function renderList() {
    var box = $("trackList");
    var list = state.tracks.filter(function (t) { return matchesFilter(t, state.regionFilter); });
    var html = list.map(function (t) {
      var cls = t.regionKey === "sichuan" ? "china" : "abroad";
      var sel = t.id === state.selected ? " selected" : "";
      var off = t.visible ? "" : " off";
      return '<div class="track-card' + sel + off + '" data-id="' + t.id + '" style="--tc:' + t.color + '">' +
        '<input class="tc-toggle" type="checkbox" ' + (t.visible ? "checked" : "") + ' title="在地图上显示 / 隐藏" aria-label="显示轨迹 ' + esc(t.file) + '">' +
        '<div class="tc-main">' +
          '<div class="tc-name" title="' + esc(t.file) + '">' + esc(t.file) + "</div>" +
          '<div class="tc-sub"><span class="tc-tag ' + cls + '">' + esc(t.regionName) + "</span>" + esc(t.label) + "</div>" +
        "</div>" +
        '<button class="tc-remove" type="button" title="移除这条轨迹" aria-label="移除 ' + esc(t.file) + '">×</button>' +
        '<div class="tc-stats"><span><b>' + num(t.distKm, 2) + "</b> km</span><span><b>" + t.points + "</b> 点</span><span><b>" + num(t.durationH, 2) + "</b> h</span></div>" +
        "</div>";
    }).join("");
    box.innerHTML = html;
    var hint = $("emptyHint");
    if (!state.tracks.length) {
      hint.innerHTML = "还没有轨迹。<br>拖入 .LOG 文件，或点上方「加载演示日志」。";
      hint.hidden = false;
    } else if (!list.length) {
      hint.innerHTML = "当前筛选条件下没有轨迹，<br>试试切换到「全部」。";
      hint.hidden = false;
    } else hint.hidden = true;
  }

  function renderDetail() {
    var t = selectedTrack();
    $("detailName").textContent = t ? t.file : "—";
    var g = $("detailGrid");
    if (!t) { g.innerHTML = '<div class="placeholder">在上方列表里点选一条轨迹，这里会显示里程、速度、海拔与断档统计。</div>'; return; }
    var rows = [
      ["文件", esc(t.file), true],
      ["区域", esc(t.regionName)],
      ["起止时间", esc(t.localStart) + " → " + esc(t.localEnd), true],
      ["时长", num(t.durationH, 2) + " h"],
      ["定位点", t.points + " 个"],
      ["总里程", num(t.distKm, 2) + " km"],
      ["有效里程", num(t.contKm, 2) + " km"],
      ["平均速度", num(t.avgSpd, 2) + " km/h"],
      ["最高速度", num(t.maxSpd, 1) + " km/h"],
      ["车行（>15）", num(t.vehKm, 2) + " km"],
      ["步行（2–15）", num(t.walkKm, 2) + " km"],
      ["慢速（≤2）", num(t.slowKm, 2) + " km"],
      ["海拔范围", num(t.altMin, 1) + " ~ " + num(t.altMax, 1) + " m"],
      ["平均海拔", num(t.altAvg, 1) + " m"],
      ["累计爬升", t.gainM + " m"],
      ["累计下降", t.lossM + " m"],
      ["时间断档", t.gaps.length + " 处" + (t.maxGapMin ? "（最长 " + t.maxGapMin + " 分钟）" : "")],
      ["校验错误", t.badChecksum + " 行"],
      ["坐标范围", "纬度 " + t.bounds[0].toFixed(5) + " ~ " + t.bounds[2].toFixed(5) + "<br>经度 " + t.bounds[1].toFixed(5) + " ~ " + t.bounds[3].toFixed(5), true]
    ];
    g.innerHTML = rows.map(function (r) {
      return "<div" + (r[2] ? ' class="wide"' : "") + "><dt>" + r[0] + "</dt><dd>" + r[1] + "</dd></div>";
    }).join("");
  }

  function renderLegend() {
    var box = $("legend");
    var vis = shownTracks();
    if (!vis.length) { box.innerHTML = ""; return; }
    var parts = [];
    if (state.view === "map" && state.bySpeed) {
      P.SPEED_BANDS.forEach(function (b) {
        parts.push('<span><i style="background:' + b.color + '"></i>' + b.label + "</span>");
      });
    } else {
      vis.slice(0, 6).forEach(function (t) {
        parts.push('<span><i style="background:' + t.color + '"></i>' + esc(t.file) + "</span>");
      });
      if (vis.length > 6) parts.push("<span>+" + (vis.length - 6) + " 条</span>");
    }
    parts.push('<span><i class="dash"></i>时间断档 &gt;3 分钟</span>');
    box.innerHTML = parts.join("");
  }

  function renderAll() { renderKpis(); renderList(); renderDetail(); renderLegend(); renderProfile(); }

  /* ============================================================ 剖面图 */
  function renderProfile() {
    var cv = $("profile");
    var dpr = window.devicePixelRatio || 1;
    var w = cv.clientWidth || 600, h = cv.clientHeight || 100;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    }
    var ctx = cv.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    var t = selectedTrack();
    var sub = $("profSub");
    if (!t) {
      sub.textContent = "选择左侧轨迹查看详细剖面";
      ctx.fillStyle = "#7c8b84";
      ctx.font = '12px "Segoe UI", "Microsoft YaHei UI", sans-serif';
      ctx.textAlign = "center";
      ctx.fillText("选择轨迹后，这里显示海拔（青绿面积）与速度（橙色虚线）剖面", w / 2, h / 2 + 4);
      ctx.textAlign = "left";
      return;
    }
    var pts = t.pts;
    sub.textContent = t.file + " · 海拔 " + num(t.altMin, 1) + "–" + num(t.altMax, 1) + " m · 最高 " + num(t.maxSpd, 1) + " km/h";
    if (pts.length < 2) return;

    var padL = 42, padR = 44, padT = 8, padB = 18;
    var pw = Math.max(10, w - padL - padR), ph = Math.max(10, h - padT - padB);
    var altMin = Infinity, altMax = -Infinity, spdMax = 60;
    pts.forEach(function (p) {
      if (p[2] !== null) { if (p[2] < altMin) altMin = p[2]; if (p[2] > altMax) altMax = p[2]; }
      if (p[3] > spdMax) spdMax = p[3];
    });
    if (!isFinite(altMin)) { altMin = 0; altMax = 1; }
    var altSpan = Math.max(altMax - altMin, 1);
    spdMax = Math.ceil(spdMax / 10) * 10;
    var X = function (i) { return padL + pw * i / (pts.length - 1); };
    var YA = function (a) { return padT + ph * (1 - (a - altMin) / altSpan); };
    var YS = function (v) { return padT + ph * (1 - Math.min(v, spdMax) / spdMax); };

    // 网格与刻度
    ctx.strokeStyle = "#eadfcd";
    ctx.fillStyle = "#7c8b84";
    ctx.lineWidth = 1;
    ctx.font = '10px "Segoe UI", "Microsoft YaHei UI", sans-serif';
    for (var i = 0; i <= 2; i++) {
      var y = padT + ph * i / 2;
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke();
      ctx.textAlign = "right";
      ctx.fillText(Math.round(altMax - altSpan * i / 2) + " m", padL - 5, y + 3);
      ctx.textAlign = "left";
      ctx.fillText(Math.round(spdMax - spdMax * i / 2) + " km/h", w - padR + 5, y + 3);
    }
    ctx.textAlign = "left";

    // 海拔（断档处断开）
    var segs = [], cur = [];
    for (var j = 0; j < pts.length; j++) {
      if (pts[j][2] === null) continue;
      if (j > 0 && P.localSec(pts[j][4]) - P.localSec(pts[j - 1][4]) > 180) { if (cur.length > 1) segs.push(cur); cur = []; }
      cur.push([X(j), YA(pts[j][2])]);
    }
    if (cur.length > 1) segs.push(cur);
    segs.forEach(function (s) {
      ctx.beginPath();
      s.forEach(function (p, k) { if (k) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]); });
      ctx.lineTo(s[s.length - 1][0], padT + ph);
      ctx.lineTo(s[0][0], padT + ph);
      ctx.closePath();
      ctx.fillStyle = "rgba(15, 111, 102, .14)";
      ctx.fill();
      ctx.beginPath();
      s.forEach(function (p, k) { if (k) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]); });
      ctx.strokeStyle = "#0f6f66";
      ctx.lineWidth = 1.8;
      ctx.lineJoin = "round";
      ctx.stroke();
    });

    // 速度（橙色虚线）
    ctx.beginPath();
    for (var k = 0; k < pts.length; k++) {
      var px = X(k), py = YS(pts[k][3]);
      if (k === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }
    ctx.strokeStyle = "#e8763a";
    ctx.lineWidth = 1.4;
    ctx.setLineDash([4, 3]);
    ctx.stroke();
    ctx.setLineDash([]);

    // 时间标签
    ctx.fillStyle = "#7c8b84";
    ctx.fillText(pts[0][4], padL, h - 4);
    var endTxt = pts[pts.length - 1][4];
    var tw = ctx.measureText(endTxt).width;
    ctx.fillText(endTxt, w - padR - tw, h - 4);
  }

  /* ============================================================ 坐标预览（离线平面图） */
  function drawPlan() {
    if (state.view !== "plan") return;
    var cv = $("planCanvas");
    var wrap = $("planWrap");
    var dpr = window.devicePixelRatio || 1;
    var w = wrap.clientWidth || 600, h = wrap.clientHeight || 400;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    }
    var ctx = cv.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    var tracks = shownTracks();
    if (!tracks.length) {
      ctx.fillStyle = "#7c8b84";
      ctx.font = '13px "Segoe UI", "Microsoft YaHei UI", sans-serif';
      ctx.textAlign = "center";
      ctx.fillText("没有可显示的轨迹", w / 2, h / 2);
      ctx.textAlign = "left";
      return;
    }

    var laMin = Infinity, laMax = -Infinity, loMin = Infinity, loMax = -Infinity;
    tracks.forEach(function (t) {
      var b = t.bounds;
      if (b[0] < laMin) laMin = b[0];
      if (b[1] < loMin) loMin = b[1];
      if (b[2] > laMax) laMax = b[2];
      if (b[3] > loMax) loMax = b[3];
    });
    var dLat = Math.max(laMax - laMin, 0.01), dLon = Math.max(loMax - loMin, 0.01);
    laMin -= dLat * 0.08; laMax += dLat * 0.08; loMin -= dLon * 0.08; loMax += dLon * 0.08;
    var aspect = Math.cos((laMin + laMax) / 2 * Math.PI / 180);
    var padL = 64, padR = 18, padT = 16, padB = 30;
    var pw = w - padL - padR, ph = h - padT - padB;
    var scale = Math.min(pw / ((loMax - loMin) * aspect), ph / (laMax - laMin));
    var ox = padL + (pw - (loMax - loMin) * aspect * scale) / 2;
    var oy = padT + (ph - (laMax - laMin) * scale) / 2;
    var X = function (lo) { return ox + (lo - loMin) * aspect * scale; };
    var Y = function (la) { return oy + (laMax - la) * scale; };

    // 经纬网格
    ctx.strokeStyle = "#e7dccb";
    ctx.fillStyle = "#7c8b84";
    ctx.lineWidth = 1;
    ctx.font = '10px "Segoe UI", "Microsoft YaHei UI", sans-serif';
    for (var i = 0; i <= 4; i++) {
      var gy = padT + ph * i / 4, gx = padL + pw * i / 4;
      ctx.beginPath(); ctx.moveTo(padL, gy); ctx.lineTo(padL + pw, gy); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(gx, padT); ctx.lineTo(gx, padT + ph); ctx.stroke();
      ctx.textAlign = "right";
      ctx.fillText((laMax - (laMax - laMin) * i / 4).toFixed(3) + "°", padL - 6, gy + 3);
      ctx.textAlign = "center";
      ctx.fillText((loMin + (loMax - loMin) * i / 4).toFixed(3) + "°", gx, h - 13);
    }
    ctx.textAlign = "left";

    var sel = selectedTrack();
    var ordered = tracks.filter(function (t) { return !sel || t.id !== sel.id; });
    if (sel && matchesFilter(sel, state.regionFilter) && sel.visible) ordered.push(sel);

    ordered.forEach(function (t) {
      var pts = t.pts, isSel = sel && t.id === sel.id;
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      var run = [];
      var flush = function () {
        if (run.length > 1) {
          ctx.beginPath();
          run.forEach(function (q, k) { if (k) ctx.lineTo(q[0], q[1]); else ctx.moveTo(q[0], q[1]); });
          ctx.strokeStyle = t.color;
          ctx.lineWidth = isSel ? 2.6 : 1.7;
          ctx.globalAlpha = isSel ? 1 : 0.75;
          ctx.stroke();
          ctx.globalAlpha = 1;
        }
        run = [];
      };
      for (var k = 0; k < pts.length; k++) {
        var q = [X(pts[k][1]), Y(pts[k][0])];
        if (k === 0) { run = [q]; continue; }
        var gap = P.localSec(pts[k][4]) - P.localSec(pts[k - 1][4]) > 180;
        if (gap) {
          flush();
          var prev = [X(pts[k - 1][1]), Y(pts[k - 1][0])];
          ctx.beginPath(); ctx.moveTo(prev[0], prev[1]); ctx.lineTo(q[0], q[1]);
          ctx.strokeStyle = "#9aa7a3"; ctx.lineWidth = 1.4; ctx.setLineDash([4, 3]); ctx.stroke(); ctx.setLineDash([]);
          run = [q];
        } else run.push(q);
      }
      flush();
      // 起终点
      var ends = [[pts[0], "#2f9e6f", 4.2], [pts[pts.length - 1], "#d9534f", 4.2]];
      ends.forEach(function (e) {
        var r = isSel ? e[2] + 0.8 : e[2] - 0.8;
        ctx.beginPath(); ctx.arc(X(e[0][1]), Y(e[0][0]), r, 0, Math.PI * 2);
        ctx.fillStyle = e[1]; ctx.fill();
        ctx.strokeStyle = "#fffdf8"; ctx.lineWidth = 1.5; ctx.stroke();
      });
    });

    // 左上角说明
    ctx.fillStyle = "rgba(255, 253, 248, .9)";
    ctx.strokeStyle = "#e6dac6";
    ctx.lineWidth = 1;
    roundRect(ctx, 12, 12, 236, 28, 9); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#40544f";
    ctx.font = '11px "Segoe UI", "Microsoft YaHei UI", sans-serif';
    ctx.fillText("WGS-84 坐标平面示意（不依赖网络与底图）", 22, 30);
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  /* ============================================================ WGS-84 → GCJ-02（仅中国境内轨迹） */
  function outOfChina(lat, lng) {
    return !(lng > 72.004 && lng < 137.8347 && lat > 0.8293 && lat < 55.8271);
  }
  function tLat(x, y) {
    var ret = -100 + 2 * x + 3 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * Math.sqrt(Math.abs(x));
    ret += (20 * Math.sin(6 * x * Math.PI) + 20 * Math.sin(2 * x * Math.PI)) * 2 / 3;
    ret += (20 * Math.sin(y * Math.PI) + 40 * Math.sin(y / 3 * Math.PI)) * 2 / 3;
    ret += (160 * Math.sin(y / 12 * Math.PI) + 320 * Math.sin(y * Math.PI / 30)) * 2 / 3;
    return ret;
  }
  function tLng(x, y) {
    var ret = 300 + x + 2 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * Math.sqrt(Math.abs(x));
    ret += (20 * Math.sin(6 * x * Math.PI) + 20 * Math.sin(2 * x * Math.PI)) * 2 / 3;
    ret += (20 * Math.sin(x * Math.PI) + 40 * Math.sin(x / 3 * Math.PI)) * 2 / 3;
    ret += (150 * Math.sin(x / 12 * Math.PI) + 300 * Math.sin(x / 30 * Math.PI)) * 2 / 3;
    return ret;
  }
  function wgs84ToGcj02(lat, lng) {
    if (outOfChina(lat, lng)) return [lat, lng];
    var a = 6378245.0, ee = 0.00669342162296594323;
    var dLat = tLat(lng - 105.0, lat - 35.0);
    var dLng = tLng(lng - 105.0, lat - 35.0);
    var radLat = lat / 180.0 * Math.PI;
    var magic = Math.sin(radLat); magic = 1 - ee * magic * magic;
    var sqrtMagic = Math.sqrt(magic);
    dLat = (dLat * 180.0) / ((a * (1 - ee)) / (magic * sqrtMagic) * Math.PI);
    dLng = (dLng * 180.0) / (a / sqrtMagic * Math.cos(radLat) * Math.PI);
    return [lat + dLat, lng + dLng];
  }
  // 返回 AMap 坐标 [lng, lat]；仅中国境内轨迹做偏移，境外保持 WGS-84
  function mapCoord(p, useGcj) {
    if (useGcj) { var g = wgs84ToGcj02(p[0], p[1]); return [g[1], g[0]]; }
    return [p[1], p[0]];
  }

  /* ============================================================ 高德地图 */
  function markerIcon(color, text) {
    var svg = '<svg xmlns="http://www.w3.org/2000/svg" width="26" height="34" viewBox="0 0 26 34">' +
      '<path d="M13 1C6.4 1 1 6.4 1 13c0 8.8 12 20 12 20s12-11.2 12-20C25 6.4 19.6 1 13 1z" fill="' + color +
      '" stroke="#fff" stroke-width="2"/><text x="13" y="17" font-size="11" font-weight="bold" fill="#fff" text-anchor="middle" font-family="sans-serif">' + text + "</text></svg>";
    return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  }

  function clearOverlays() {
    state.overlays.forEach(function (o) { try { o.setMap(null); } catch (e) {} });
    state.overlays = [];
    state.fitPolys = [];
  }

  function buildRuns(t) {
    var useGcj = t.regionKey === "sichuan";
    var pts = t.pts;
    var runs = [], run = [], col = null, last = null;
    var push = function () {
      if (run.length > 1) runs.push({ path: run.slice(), color: col, dashed: false });
      run = [];
    };
    for (var i = 0; i < pts.length; i++) {
      var xy = mapCoord(pts[i], useGcj);
      var c = state.bySpeed ? P.speedColor(pts[i][3]) : t.color;
      if (i === 0) { col = c; run = [xy]; last = xy; continue; }
      var gap = P.localSec(pts[i][4]) - P.localSec(pts[i - 1][4]) > 180;
      if (gap) {
        push();
        runs.push({ path: [last, xy], color: "#9aa7a3", dashed: true });
        col = c; run = [xy];
      } else if (c !== col) {
        run.push(xy);
        push();
        col = c; run = [last, xy];
      } else run.push(xy);
      last = xy;
    }
    push();
    return runs;
  }

  function drawTrackOnMap(t, isSelected) {
    var map = state.map;
    if (!map || !state.mapReady) return;
    var runs = buildRuns(t);
    var weight = isSelected ? 5 : 3.4;
    var opacity = isSelected ? 0.95 : 0.8;
    runs.forEach(function (r) {
      var opt = {
        path: r.path,
        strokeColor: r.color,
        strokeWeight: r.dashed ? (isSelected ? 2.6 : 2) : weight,
        strokeOpacity: r.dashed ? 0.9 : opacity,
        lineJoin: "round",
        lineCap: "round",
        zIndex: isSelected ? 60 : 40,
        map: map
      };
      if (r.dashed) {
        opt.strokeStyle = "dashed";
        opt.strokeDasharray = [8, 8];
      }
      var pl = new AMap.Polyline(opt);
      state.overlays.push(pl);
      if (!r.dashed) state.fitPolys.push(pl);
    });

    if (state.showEnds) {
      var useGcj = t.regionKey === "sichuan";
      var pts = t.pts;
      [[pts[0], "起", "#2f9e6f"], [pts[pts.length - 1], "终", "#d9534f"]].forEach(function (e) {
        var pos = mapCoord(e[0], useGcj);
        var m = new AMap.Marker({
          position: pos, icon: markerIcon(e[2], e[1]), zIndex: isSelected ? 90 : 70,
          title: t.file + " " + e[1] + "点", map: map
        });
        var info = new AMap.InfoWindow({
          offset: new AMap.Pixel(0, -28),
          content: '<div style="font-size:12px;line-height:1.7;min-width:170px;font-family:inherit">' +
            "<b>" + esc(t.file) + "</b> · " + e[1] + "点<br>时间：" + esc(e[0][4]) +
            "<br>海拔：" + (e[0][2] === null ? "—" : esc(e[0][2]) + " m") +
            "<br>里程：" + num(t.distKm, 2) + " km · " + t.points + " 点</div>"
        });
        m.on("click", function () { info.open(map, m.getPosition()); });
        state.overlays.push(m);
      });
    }
  }

  function drawMap() {
    if (!state.map || !state.mapReady) return;
    clearOverlays();
    var sel = selectedTrack();
    var tracks = shownTracks();
    // 先画未选中的，再画选中的，保证选中轨迹在最上层
    tracks.forEach(function (t) { if (!sel || t.id !== sel.id) drawTrackOnMap(t, false); });
    if (sel && sel.visible && matchesFilter(sel, state.regionFilter)) drawTrackOnMap(sel, true);
  }

  function fitAll() {
    if (state.view === "plan") { drawPlan(); return; }
    if (!state.map || !state.mapReady) return;
    var tracks = shownTracks();
    if (!tracks.length) return;
    var lo0 = Infinity, la0 = Infinity, lo1 = -Infinity, la1 = -Infinity;
    tracks.forEach(function (t) {
      var useGcj = t.regionKey === "sichuan";
      t.pts.forEach(function (p) {
        var xy = mapCoord(p, useGcj);
        if (xy[0] < lo0) lo0 = xy[0];
        if (xy[1] < la0) la0 = xy[1];
        if (xy[0] > lo1) lo1 = xy[0];
        if (xy[1] > la1) la1 = xy[1];
      });
    });
    if (!isFinite(lo0) || !isFinite(la0)) return;
    // 自行按 Web 墨卡托计算合适的缩放级别，再用 setZoomAndCenter 定位
    var box = $("map");
    var availW = Math.max(120, box.clientWidth - 140), availH = Math.max(120, box.clientHeight - 140);
    var mx = function (lng) { return (lng + 180) / 360; };
    var my = function (lat) {
      var s = Math.sin(lat * Math.PI / 180);
      s = Math.max(-0.9999, Math.min(0.9999, s));
      return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI);
    };
    var spanX = Math.max(mx(lo1) - mx(lo0), 1e-9);
    var spanY = Math.max(my(la0) - my(la1), 1e-9);
    var z = Math.min(Math.log(availW / (256 * spanX)) / Math.LN2, Math.log(availH / (256 * spanY)) / Math.LN2);
    z = Math.max(3, Math.min(17, z));
    var center = [(lo0 + lo1) / 2, (la0 + la1) / 2];
    var m = state.map;
    try {
      if (z >= 16.9) m.setZoomAndCenter(17, center, true);
      else m.setZoomAndCenter(Math.floor(z * 100) / 100, center, true);
    } catch (e) {}
  }

  function showMapNotice(html) {
    var n = $("mapNotice");
    n.innerHTML = '<div class="map-notice-box">' + html + "</div>";
    n.hidden = false;
  }
  function hideMapNotice() { $("mapNotice").hidden = true; }

  function mapFailNotice(reason) {
    state.mapReady = false;
    showMapNotice(
      "<h3>高德地图暂时不可用</h3>" +
      "<p>" + esc(reason || "") + "</p>" +
      "<p>常见原因：网络受限；<code>web/js/config.js</code> 里的 JS API Key 与安全密钥（jscode）不匹配；Key 未启用「Web端 (JS API)」服务；或部署后的域名不在控制台 Referer 白名单内。</p>" +
      "<p>不影响查看轨迹：可以切到「坐标预览」，或者按 F12 打开浏览器控制台查看高德返回的具体错误码。</p>" +
      '<button class="btn primary" id="btnToPlan" type="button">切到坐标预览</button> ' +
      '<button class="btn ghost" id="btnRetryMap" type="button">重试加载</button>'
    );
    var b1 = $("btnToPlan"), b2 = $("btnRetryMap");
    if (b1) b1.onclick = function () { setView("plan"); };
    if (b2) b2.onclick = function () { hideMapNotice(); loadAMap(); };
  }

  function initMap() {
    state.mapLoading = false;
    try {
      state.map = new AMap.Map("map", {
        zoom: 5, center: [104.5, 18.0], viewMode: "2D",
        showOversea: true,          // 境外街道级底图需要该 Key 已开通「世界地图」权限
        resizeEnable: true
      });
    } catch (e) {
      mapFailNotice("高德 SDK 初始化失败：" + (e && e.message ? e.message : e));
      return;
    }
    state.map.plugin(["AMap.Scale", "AMap.ToolBar"], function () {
      try {
        state.map.addControl(new AMap.Scale());
        state.map.addControl(new AMap.ToolBar({ position: "RB" }));
      } catch (e) {}
    });
    state.map.on("complete", function () {
      state.mapReady = true;
      hideMapNotice();
      setStatus("高德地图已加载 · 中国境内坐标已转换为 GCJ-02，境外保持 WGS-84");
      drawMap();
      fitAll();
    });
    setTimeout(function () {
      if (!state.mapReady) {
        mapFailNotice("等待底图加载超时（9 秒内未完成）。");
      }
    }, 9000);
  }

  function loadAMap() {
    if (state.mapLoading) return;
    var key = CFG.amapKey, code = CFG.amapSecurityCode;
    if (!key || /请替换|Please apply/.test(key)) {
      setStatus("未配置高德 Key · 当前显示坐标预览");
      $("tabMap").disabled = true;
      setView("plan");
      showMapNotice(
        "<h3>还没有配置高德 JS API Key</h3>" +
        "<p>把 <code>web/js/config.example.js</code> 复制为 <code>web/js/config.js</code>，填入高德开放平台的「Web端 (JS API)」Key 与配套安全密钥（jscode）后刷新页面即可看到真实地图。</p>" +
        "<p>没有 Key 也能用：当前「坐标预览」会按经纬度直接画出轨迹，并保留全部统计与剖面。</p>" +
        '<button class="btn primary" id="btnToPlan2" type="button">继续看坐标预览</button>'
      );
      var b = $("btnToPlan2");
      if (b) b.onclick = hideMapNotice;
      return;
    }
    state.mapLoading = true;
    if (code) window._AMapSecurityConfig = { securityJsCode: code };
    var s = document.createElement("script");
    s.src = "https://webapi.amap.com/maps?v=2.0&key=" + encodeURIComponent(key);
    s.async = true;
    s.onload = initMap;
    s.onerror = function () {
      state.mapLoading = false;
      mapFailNotice("高德 SDK 脚本加载失败，请检查网络连接。");
    };
    document.head.appendChild(s);
  }

  /* ============================================================ 视图切换 */
  function setView(v) {
    if (v === "map" && $("tabMap").disabled) v = "plan";
    state.view = v;
    var wrap = document.querySelector(".map-wrap");
    wrap.dataset.view = v;
    $("planWrap").hidden = v !== "plan";
    $("tabMap").classList.toggle("active", v === "map");
    $("tabPlan").classList.toggle("active", v === "plan");
    var attr = document.querySelector(".attribution");
    if (attr) {
      attr.textContent = v === "plan"
        ? "坐标预览 · WGS-84 经纬度平面示意，不依赖网络与底图 · 灰色虚线为 >3 分钟时间断档"
        : "底图 © 高德地图 · 中国境内 WGS-84 → GCJ-02 偏移校正 · 境外保持 WGS-84 · 灰色虚线为 >3 分钟时间断档";
    }
    renderLegend();
    if (v === "plan") drawPlan();
    else {
      hideMapNotice();
      if (state.map) { try { state.map.resize(); } catch (e) {} }
      drawMap();
    }
  }

  /* ============================================================ 事件绑定 */
  function bind() {
    // 选择文件
    $("btnPick").addEventListener("click", function (e) { e.stopPropagation(); $("fileInput").click(); });
    $("fileInput").addEventListener("change", function () {
      addFiles(this.files);
      this.value = "";
    });
    // 加载演示日志
    $("btnDemo").addEventListener("click", function (e) {
      e.stopPropagation();
      var demo = window.GPS_STUDIO_DEMO;
      if (!demo) { toast("演示日志未加载"); return; }
      if (state.tracks.some(function (t) { return t.file === demo.name; })) { toast("演示日志已经在列表里了"); return; }
      addLog(demo.log, demo.name, {});
    });
    // 点击拖拽区
    $("dropzone").addEventListener("click", function (e) {
      if (e.target.closest("button")) return;
      $("fileInput").click();
    });

    // 拖拽（整页）
    var veilDepth = 0;
    var hasFiles = function (e) {
      return e.dataTransfer && Array.prototype.indexOf.call(e.dataTransfer.types || [], "Files") >= 0;
    };
    window.addEventListener("dragenter", function (e) {
      if (!hasFiles(e)) return;
      e.preventDefault();
      veilDepth++;
      $("dropVeil").hidden = false;
    });
    window.addEventListener("dragover", function (e) { if (hasFiles(e)) e.preventDefault(); });
    window.addEventListener("dragleave", function (e) {
      if (!hasFiles(e)) return;
      veilDepth = Math.max(0, veilDepth - 1);
      if (!veilDepth) $("dropVeil").hidden = true;
    });
    window.addEventListener("drop", function (e) {
      if (!hasFiles(e)) return;
      e.preventDefault();
      veilDepth = 0;
      $("dropVeil").hidden = true;
      addFiles(e.dataTransfer.files);
    });

    // 列表交互（事件委托）
    $("trackList").addEventListener("click", function (e) {
      var card = e.target.closest(".track-card");
      if (!card) return;
      var id = +card.dataset.id;
      if (e.target.classList.contains("tc-toggle")) {
        var t = state.tracks.find(function (x) { return x.id === id; });
        if (t) {
          t.visible = e.target.checked;
          saveStore();
          afterChange(false);
        }
        return;
      }
      if (e.target.closest(".tc-remove")) { deleteTrack(id); return; }
      selectTrack(id);
    });

    function selectTrack(id) {
      if (state.selected === id) return;
      state.selected = id;
      renderList();
      renderDetail();
      renderProfile();
      drawMap();
      drawPlan();
      renderLegend();
    }

    // 区域筛选
    $("regionChips").addEventListener("click", function (e) {
      var chip = e.target.closest(".chip");
      if (!chip) return;
      state.regionFilter = chip.dataset.region;
      Array.prototype.forEach.call(document.querySelectorAll(".chip"), function (c) {
        c.classList.toggle("active", c === chip);
      });
      var vis = shownTracks();
      if (!vis.some(function (t) { return t.id === state.selected; })) {
        state.selected = vis.length ? vis[0].id : (state.tracks.length ? state.tracks[0].id : null);
      }
      afterChange(true);
    });

    $("btnClear").addEventListener("click", clearAll);

    // 工具栏
    $("optSpeed").addEventListener("change", function () {
      state.bySpeed = this.checked;
      renderLegend();
      drawMap();
    });
    $("optEnds").addEventListener("change", function () {
      state.showEnds = this.checked;
      drawMap();
    });
    $("btnFit").addEventListener("click", fitAll);
    $("tabMap").addEventListener("click", function () { setView("map"); });
    $("tabPlan").addEventListener("click", function () { setView("plan"); });

    // 窗口尺寸变化
    var rz = null;
    window.addEventListener("resize", function () {
      clearTimeout(rz);
      rz = setTimeout(function () {
        renderProfile();
        if (state.view === "plan") drawPlan();
        if (state.map && state.mapReady) { try { state.map.resize(); } catch (e) {} }
      }, 120);
    });
  }

  /* ============================================================ 启动 */
  function boot() {
    if (!P) { toast("解析模块加载失败"); return; }
    bind();
    renderAll();
    setView("map");
    if (/[?&]demo=1\b/.test(window.location.search) && window.GPS_STUDIO_DEMO) {
      addLog(window.GPS_STUDIO_DEMO.log, window.GPS_STUDIO_DEMO.name, { silent: true });
    }
    loadStore();
    loadAMap();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();

  // 便于自动化测试与调试
  window.GPSStudioWeb = { state: state, addLog: addLog, fitAll: fitAll, setView: setView, drawMap: drawMap };
})();
