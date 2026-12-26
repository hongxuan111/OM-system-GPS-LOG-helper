# 架构说明

GPS Studio 是一个单文件桌面应用（`src/GPSStudio.pyw`，约 2,700 行；中国守卫位图在 `src/china_guard.py`），运行时只依赖 `Pillow`、`requests` 与 Python 标准库（tkinter）。下面按数据流说明各模块的职责。

## 1. 目录与数据

```text
GPSSTUDIO_HOME（打包后为 exe 所在目录，开发时可由环境变量指定）
├─ config.json         高德 Key 配置（DEFAULT_CFG）
├─ library/            素材库：拖入的 .LOG 原件副本 + library.json 索引
├─ output/             导出的 gps_tracks_amap.html
├─ maps/               离线底图包：manifest.json + tiles/{z}/{x}/{y}.png
│                      两层数据：Natural Earth（z0–z6 全球 + 区域概览）+ OSM 高细节（z7–z15，80 城，tools/build_osm_detail.py 自绘）
└─ assets/             logo_256.png / icon.ico（打包时也嵌入 _MEIPASS/assets）
```

`base_dir()` 依次取 `GPSSTUDIO_HOME` → PyInstaller `sys.executable` 目录 → 源码目录；`asset_path(name)` 依次在 `sys._MEIPASS/assets` 与 `base_dir()/assets` 中查找资源。

## 2. 日志解析（NMEA 0183）

- `parse_log(path, idx)` 读取 `.LOG`，校验 `$GPGGA` / `$GPRMC` 的 XOR 校验和，按时间戳配对定位点；`dmd()` 把度分格式（`ddmm.mmmm`）转为十进制度。
- 每条定位点记录 UTC 时间、经纬度、海拔，并换算为 UTC+8 本地时间；相邻点时间差 `0 < dt <= 180 s` 计算速度（km/h），否则计入断档 `gaps`（界面以灰色虚线表示 >3 分钟断档）。
- `classify(lat, lon)` 用 `is_china()` 区分中国境内（`regionKey = "sichuan"`）与境外。`is_china` 读取 `src/china_guard.py` 的 0.02° 位图（`tools/build_china_guard.py` 由高德行政区划 API 的中国国界多边形生成，包含内地、海南、台湾、香港、澳门与南海诸岛，向外膨胀约 2 km），与高德底图服务范围一致。
- 中国境内轨迹显示前经 `wgs84_to_gcj02()` 转为 GCJ-02；境外保持 WGS-84（否则马来西亚轨迹会偏移约 500 m）。
- `lib_add_file()` 把拖入的 `.LOG` 以 `原名_路径哈希.LOG` 复制进 `library/`，写入 `library.json`；启动时 `_restore_library()` 按索引恢复。

## 3. 投影与底图帧

- 所有底图与轨迹共用 Web Mercator 世界像素坐标：`world_px(lat, lon, zoom)`，`latlon_from_world(x, y, zoom)` 为其逆变换。缩放级别 `zoom` 为浮点数（1.6–17.0，`_base_plan` 的 `zi` 最小 4）；启动默认 `zoom=1.8`、中心 `(10.0, 100.0)` 显示离线世界地图。
- 一次底图请求由 `_base_plan()` 决定 key：`(zi, x0, y0, bw, bh, s)`，其中 `zi = floor(zoom)`（最小 4），`(x0, y0, bw, bh)` 是 `zi` 级世界像素矩形（覆盖视口并向外扩边、按 64 px 网格对齐以便缓存命中），`s` 是底图像素 / 世界像素倍率（高德固定 2.0，境外按当前缩放取 1.0–2.0 的 0.25 档）。
- `fetch_map_frame()` 按区域与缩放级别选择来源，并在 `info["src"]` 记录实际来源：

| 条件 | 来源 |
| --- | --- |
| 境外（帧中心不在中国境内，任意 `zi`） | `fetch_local_any()`：同级瓦片 `fetch_local_frame()`；无同级瓦片时由 `local_best_zoom()` 取最高可覆盖级别并放大到目标尺寸 |
| 境外且离线包缺失 / 瓦片损坏 | `fetch_amap_frame()`（`zi <= 7` 有 Key 且非空白）或 `fetch_esri_frame()`（bbox 4326 → imageSR 3857，jpg 导出） |
| 中国境内（任意 `zi`） | `fetch_amap_frame()`（合规要求，不参与离线） |

- `fetch_amap_frame()` 以 `scale=2` 请求，`api_zoom = zi - 1`（实测静态图 `scale=2` 的画面比例等于标准墨卡托 `zoom + 1` 级），单次超过 1024×1024 自动分块；所有高德请求经 `_MAP_QPS_LOCK` 串行限速。
- `fetch_local_frame()` 读取 `maps/tiles/{zi}/{x}/{y}.png`，按 `(tx*256 - x0) * s` 贴到 `(bw*s, bh*s)` 输出画布上，与在线帧处于同一坐标系。

## 4. 离线路由与合规守卫

- `local_manifest()` 读取 `maps/manifest.json` 并建立每级覆盖区间索引；`local_covers()` 检查该帧所需的瓦片范围是否被覆盖区间包含且文件存在。清单可同时包含 Natural Earth 与 OpenStreetMap 高细节层的 coverage，同一 `(z,x,y)` 以高细节瓦片为准。
- 高细节层（OSM，ODbL）由 `tools/mvt.py` 解码向量瓦片、`tools/build_osm_detail.py` 以 512px 超采样 / z15 由 z14 父瓦片 1024px 渲染切块生成，覆盖 80 座全球一线与热门旅游城市（81 个区域：吉隆坡 / 巴生谷区域与市中心 + 79 城都心 z10–z15），瓦片布局与 Natural Earth 完全相同，因此应用无需区分来源。
- 城市包可按 GitHub Release 方式拆包/抓取：`tools/pack_offline.py` 生成 `packs/*.zip` 与 `packs/index.json`（SHA-256），`tools/fetch_packs.py` 从 GitHub Release 或本地索引抓包、校验、解包并重建清单，缓存 `.cache_packs/` 用完即清。
- `local_best_zoom(zi, x0, y0, bw, bh)`：从 `zi` 递减检查 `local_covers(z, x/f, y/f, bw/f, bh/f)`，返回最高可覆盖级别并缓存；帧中心在中国境内直接返回 `None`。
- `fetch_local_any(zi, ...)`：`z == zi` 时直接拼瓦片；否则用该级别瓦片帧 LANCZOS 放大到 `(bw*s, bh*s)`，保证任意缩放级都能离线出图。
- 中国境内帧（`is_china(la, lo)`，高德国界位图）不参与离线；`_need_amap_key()` 仅对中国境内帧返回真，`_key_missing_blocks()` 在无 Key 时阻止中国境内帧入队并提示配置 Key；境外帧无 Key 也能加载。旧版粗略矩形（18–54°N / 73–135°E）会误伤首尔、河内、德里等城市，现已改为国界位图，港澳台与南海诸岛仍在守卫内。

## 5. 渲染管线

1. **底图合成** `compose_base(w, h, zoom, center, layers, hq)`：把若干底图层（由粗到细）按各自世界像素矩形重采样并贴到整数屏幕像素上；不足 1 像素的偏移放进重采样 `box`，因此底图与轨迹在小数像素上保持同步。`hq` 时缩小的层用 `LANCZOS`，放大的层用 `BILINEAR` 提速；快速帧启用 `reducing_gap`。
2. **整帧场景** `render_map_scene(...)`：高清帧在底图上叠加 2× 超采样的 RGBA 覆盖层（轨迹描边、着色、起终点、图例、比例尺与署名），预乘 `RGBa` 后单次 `LANCZOS` 降采样合成；交互帧（拖动 / 缩放动画 / 窗口拖动）直接在底图副本上 1:1 以 RGBA 混合绘制，省去超采样与降采样。
   - 轨迹按包围盒剔除视口外部分、折线按亚像素阈值抽稀、长折线省略逐点圆角，描边按整段连续绘制。
   - **帧像素密度自适应**：境外离线帧的 `scale` 跟随屏幕缩放比 `k`（0.25–2，1/8 档），任何缩放级别下单帧位图都接近画面像素尺寸（世界总览约 1.4 MB，而不是旧版 z4×2 的 57 MB 巨图）；低缩放级优先使用 z2–z3 全球瓦片，全球底层帧与区域底图用 1× 密度。
3. **剖面图** `render_profile_chart(...)`：独立绘制海拔曲线、速度虚线与坐标标注；长轨迹按像素列重采样，画布尺寸变化防抖并缓存结果。
4. 画布只保留一张 `PhotoImage` 场景图，避免拖影与重排导致的横向位移；状态标签固定宽度，避免文案变化触发 `PanedWindow` 重排。

## 6. 缓存、并发与交互

- `_bg_cache` 保存最多约 8 张多级别底图帧（当前清晰帧、全球总览帧 `(2,0,0,1024,1024,1.0)`、覆盖全部轨迹的区域帧 `_backdrop_plan()` 固定保留）；`_bgf` 缓存按视角与图层签名复用的已合成底图。
- **内存缓存（以内存换 CPU）**：离线瓦片解码/缩放结果放入 48 MB LRU（`_TILE_CACHE`）；`_bg_cache` 保留最近 8 帧；相同画面签名与剖面参数直接跳过重绘，`PhotoImage` 原位 `paste` 更新。
- `_view_layers(w, h, hq)` 选择当前视角要画的层：若某层能完整覆盖画面则只画最清晰的一层（HQ 帧再叠最多 2 张更清晰的局部层）；否则按 14×10 网格用多级缓存拼满画面，避免露灰。
- 后台有两条抓图线程：高优先级处理当前视角与目标缩放帧，低优先级做预取；`_want_hi / _want_lo` 用于丢弃过期任务；结果经 `_bg_queue` 回到主线程 `_poll_bg()`。低优先级预览/区域/全球帧随当前帧一起入队（高优先级取完后才跑）。
- **高清帧后台渲染**：`_hq_loop` 线程执行 `render_map_scene(hq=True)`，主线程只 `paste` 到 `PhotoImage`；相同画面签名去重，交互帧会作废旧的高清结果；字体对象按线程独立缓存。
- **拖拽插帧**：`_build_pan_super` 只用能完整覆盖当前画面的单层清晰底图，预渲染四周各多 `PAN_MARGIN=180px` 的「地图+轨迹」缓冲画面（可拖安全范围 `reach_x/reach_y` 取该层实际覆盖余量）；拖拽期间 ~120fps 每帧用整数像素 `crop` 从缓冲取当前视口，再用 `draw_scene_decor` 叠固定装饰（无重采样模糊，落手后高清帧精确对齐）；超出安全范围才重建。空闲时 `_prebuild_pan` 预先构建，按下拖动首帧即出图；拖动/动画停下约 90ms 后 `_settle_now` 才取新底图 + 异步高清帧，连续交互期间后台线程（低于普通优先级）不抢 CPU。Windows 下用 `timeBeginPeriod(1)` 提高定时器精度（默认约 15.6ms）。
- 缩放动画以 8 ms 周期扣除本帧耗时推进（约 120fps），终点经 settle 异步请求高清帧。
- 交互：滚轮每格改变 ±0.5 级，`_zoom_around()` 以光标锚点记录 240 ms ease-out 动画；拖动使用 `_drag_job` 合并事件；底图到达时 `_request_paint()` 防抖重绘（动画/拖动期间强制快速帧）。
- 视角只在首次载入、启动恢复、手动「全览」时改变；点选轨迹、切换速度着色、增删文件都不会移动地图。

## 7. 内置自测

- `--offlinetest`：manifest、全球 z0–z6 完整性、世界帧、吉隆坡 z5/z8/z10/z12/z14/z15（精确命中，z15 为 OSM 街道级）、路由来源（吉隆坡 / 东京 / 巴黎 / 首尔 / 大阪 / 罗马 / 迪拜 z15）、深层放大回退（巴黎 z16 → z15，马德里 z16 → z15，卡萨布兰卡 z16 → z6）、中国境内守卫（成都 / 深圳 / 北京 / 香港 / 台北 / 三亚）与境外边界城市反例（首尔 / 河内 / 德里 / 加德满都 / 福冈）。
- `--guitest <log> [--wait=ms] [--setzoom=z] [--shot=png]`：无交互启动、加载日志、等待底图、截图并打印当前帧与来源。
- `--selftest <log...>`：解析日志并生成导出 HTML。
