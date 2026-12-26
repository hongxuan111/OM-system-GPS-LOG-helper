# 离线地图包说明

`maps/` 目录是 GPS Studio 的离线底图包：普通 XYZ PNG 瓦片（256×256，128 色调色板）+ `manifest.json` 清单，无需数据库或额外运行时。默认包由两层数据合并而成：

| 层 | 数据来源 | 许可 | 覆盖 |
| --- | --- | --- | --- |
| 全球 / 区域概览 | [Natural Earth](https://www.naturalearthdata.com/) | 公有领域 | 全球 z0–z6；马来西亚及周边 z6–z9 |
| 高细节层 | [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，经 [OpenFreeMap](https://openfreemap.org/) 矢量瓦片获取 | ODbL 1.0（数据）；瓦片为本项目自绘 | **80 座城市 / 81 个区域**：吉隆坡 / 巴生谷 z7–z15；其余 79 座全球一线与热门旅游城市都心 z10–z15 |

两层都使用同一套日系青橙配色，由本项目脚本本地渲染：

- `tools/build_offline_maps.py`：Natural Earth Shapefile → 瓦片（`tools/offline_regions.json`）
- `tools/mvt.py` + `tools/build_osm_detail.py`：Mapbox Vector Tile → 自绘街道级瓦片（`tools/osm_regions.json`）
- `tools/build_china_guard.py`：高德行政区划 API 中国国界 → `src/china_guard.py`（合规守卫位图）

## 1. 包内容（默认）

### 1.1 Natural Earth 层（`tools/build_offline_maps.py`）

| 区域 | 缩放级别 | 说明 |
| --- | --- | --- |
| 全球总览 | z0–z6 | 1:50m 陆地、湖泊、河流、国界、主要城市（英文名）；z6 按横向条带渲染 |
| 马来西亚及周边（`malaysia-overview`） | z6–z9 | 1:10m 数据；区域总览 |
| 吉隆坡 / 雪兰莪（`kuala-lumpur`） | z6–z12 | 1:10m 数据；其中 z7–z12 的瓦片已被 OSM 高细节层覆盖为街道级画面 |

配色常量：海洋 `#cfe7e6`、陆地 `#faf6ec`、城市 `#efe6d6`、湖泊 `#bee0e0`、道路 `#f08a4b`、文字 `#2f3a36`、图钉/圆点 `#e2662a`。共 6,465 张瓦片，约 4.5 MiB。

### 1.2 OpenStreetMap 高细节层（`tools/build_osm_detail.py`）

覆盖 **80 座城市**（`tools/osm_regions.json`，81 个区域）：

| 分组 | 城市 |
| --- | --- |
| 东亚（7） | 东京、大阪、京都、福冈、札幌、首尔、釜山 |
| 东南亚（13） | 新加坡、曼谷、吉隆坡 / 巴生谷、胡志明市、河内、岘港、普吉岛、清迈、巴厘岛、雅加达、马尼拉、暹粒、槟城 |
| 南亚（4） | 德里、孟买、斋浦尔、加德满都 |
| 中东（3） | 迪拜、伊斯坦布尔、耶路撒冷 |
| 非洲（4） | 开罗、马拉喀什、开普敦、内罗毕 |
| 欧洲（25） | 巴黎、伦敦、罗马、佛罗伦萨、威尼斯、米兰、巴塞罗那、马德里、阿姆斯特丹、柏林、慕尼黑、维也纳、布拉格、布达佩斯、里斯本、雅典、圣托里尼、哥本哈根、斯德哥尔摩、雷克雅未克、都柏林、爱丁堡、莫斯科、圣彼得堡、杜布罗夫尼克 |
| 北美（12） | 纽约、洛杉矶、旧金山、拉斯维加斯、芝加哥、波士顿、迈阿密、多伦多、温哥华、墨西哥城、坎昆、檀香山 |
| 南美（6） | 圣保罗、里约热内卢、布宜诺斯艾利斯、利马、库斯科、卡塔赫纳 |
| 大洋洲（6） | 悉尼、墨尔本、布里斯班、珀斯、奥克兰、皇后镇 |

- 吉隆坡 / 巴生谷拆成两个区域：`kuala-lumpur-metro`（`100.7, 2.45, 102.55, 3.8`，z7–z12）+ `kuala-lumpur-detail`（`101.46, 2.88, 101.88, 3.25`，z13–z15）。
- 其余 79 城每城一个都心区域（`z10–z15`）：以市中心为基准取约 0.11–0.24° 经度 × 0.07–0.16° 纬度的矩形；完整 bbox 见 `tools/osm_regions.json` 或 `maps/manifest.json` 的 `regions`。
- 高细节层共输出 **23,830 张瓦片**（其中 z15 16,828 张，替换原吉隆坡 Natural Earth 瓦片 529 张）；合并后整包 **29,766 张瓦片、约 672.4 MiB**（不含 PBF 缓存）。
- 图层（由底到顶）：土地覆盖（森林 / 草地 / 农田 / 湿地 / 沙地）→ 用地（居住、商业、零售、工业、学校、医院、公园、运动场、墓地等）→ 水系面（含岛屿镂空）→ 水系线 → 机场跑道 → 步行广场 / 站台 → 轨道（虚线）→ 步道 / 小径（虚线）→ 六级道路（服务道、支路、次干、主干、次干道、高速；先描边再填充）→ 行政边界（虚线）→ 建筑轮廓 → 标注。
- 配色：陆地 `#f4efe5`、水系 `#a9d3e5`、建筑填充 `#e9d8c5` / 描边 `#d3bca5`、高速 `#f2a35c`、主干 `#fdcf9a`、次干 `#fce0ba`、支路 `#fffdf9`、绿地 `#c9e0ca`、铁路 `#7e8c96`。
- 标注：地名（国家 / 州 / 城市 / 镇 / 郊区 / 街区 / 村庄，按级别与 rank 设优先级）与沿路名（高速 / 干道 / 主干 / 次干 / 支路，按道路方向旋转）。标注只在所属瓦片内绘制并做贪心避让，z15 切块时限制在各自象限内，避免跨缝截断。
- 字体：拉丁（含扩展）、希腊文、西里尔文与中日文字符用 Arial / Microsoft YaHei；韩文用 Malgun Gothic（`malgun.ttf` / `malgunbd.ttf`，存在时启用）；泰文、阿拉伯文、希伯来文、天城文等需要复杂排版或缺少字形的文字自动回退英文名（`name_en` / `name_int`）或跳过，避免方块字。
- **z15 不是位图放大**：z≤14 用同级矢量瓦片渲染（512px 画布 2× 超采样后降采样到 256）；z15 由父级 z14 矢量瓦片在 1024px 画布上按 z15 样式绘制，再切成 2×2 个 512px 象限，各自降采样为 256px 瓦片，几何与文字均为真实 z15 细节。
- 矢量瓦片来源：OpenFreeMap 公共实例的 planet 构建（`https://tiles.openfreemap.org/planet/latest.pmtiles` 返回的 TileJSON 给出当前构建的 `{z}/{x}/{y}.pbf` 模板），源最大级别 z14。下载缓存位于 `.cache_osm/`，按瓦片文件缓存，可反复重建、离线重建（缓存齐全时不访问网络）；**构建完成并验证后应删除 `.cache_osm/`**（本项目发布前已清空）。

![offline world](images/offline_world.png)

![offline Kuala Lumpur](images/offline_kuala-lumpur.png)

吉隆坡市中心 z15（OSM 高细节层，3×3 瓦片拼接，768 px 原图）：

![offline Kuala Lumpur z15 detail](images/offline_kuala-lumpur-detail-z15.png)

新覆盖城市 z15 预览（首尔 / 大阪 / 罗马 / 莫斯科 / 迪拜 / 开罗 / 纽约 / 里约 / 悉尼，每城 2×2 瓦片）：

![new cities z15 detail](images/offline_detail_cities_v29.png)

## 2. 目录结构

```text
maps/
├─ manifest.json       清单与覆盖范围（version 2）
├─ ATTRIBUTION.txt     数据来源与许可（Natural Earth + OSM ODbL）
└─ tiles/
   └─ {z}/{x}/{y}.png  XYZ 瓦片（x 自西向东，y 自北向南，256 px）
packs/
├─ index.json          城市离线包索引（SHA-256 / 字节 / 瓦片数 / bbox）
├─ gpsstudio-pack-*.zip 每城一个包（git 忽略，由 tools/pack_offline.py 生成）
└─ README.md           打包、上传 GitHub Release 与抓包说明
```

### manifest.json（v2 摘要）

```json
{
  "name": "GPS Studio Offline Basemap (Natural Earth + OpenStreetMap)",
  "version": 2,
  "generated": "2026-12-26T10:21:44Z",
  "source": "Natural Earth (public domain) for the global overview z0–z6; OpenStreetMap contributors (ODbL) via OpenFreeMap vector tiles for high-detail regions",
  "attribution": "全球概览 © Natural Earth（公有领域）· 高细节区域 © OpenStreetMap contributors（ODbL）",
  "license": "Natural Earth: public domain · OpenStreetMap data: ODbL 1.0 · rendered tiles & pack scripts: MIT",
  "tile_size": 256,
  "format": "png",
  "scheme": "xyz",
  "minzoom": 0,
  "maxzoom": 15,
  "coverage": ["…每级覆盖矩形，共 493 条…"],
  "regions": ["…81 个区域（Natural Earth + 80 城 OSM）…"],
  "detail": {
    "source": "OpenStreetMap contributors via OpenFreeMap planet vector tiles",
    "url": "https://tiles.openfreemap.org/planet/…/{z}/{x}/{y}.pbf",
    "license": "ODbL 1.0 (OpenStreetMap data); rendered tiles by GPS Studio",
    "attribution": "© OpenStreetMap contributors",
    "style": "GPS Studio teal-orange renderer (tools/build_osm_detail.py)",
    "source_maxzoom": 14,
    "output_maxzoom": 15,
    "coverage": ["…OSM 区域贡献的覆盖矩形…"]
  },
  "tiles": 29766,
  "bytes": 705078703
}
```

应用只信任 `coverage`（每个缩放级别的瓦片矩形范围）与磁盘上的实际瓦片文件；`coverage` 中同级别的多个区间取并集。`detail.coverage` 记录 OSM 高细节层贡献的矩形，`update_manifest()` 在重建时先移除旧记录再写入新区域，删除或调整区域不会留下过期覆盖。

## 3. 应用如何使用

实现位于 `src/GPSStudio.pyw` 的「离线底图包」段：

- `local_manifest()`：加载清单并建立 `z -> [(x0, x1, y0, y1), ...]` 索引。
- `local_covers(zi, x0, y0, bw, bh)`：把底图帧矩形换算为瓦片范围，检查是否被 `coverage` 完整包含、瓦片文件是否存在。
- `fetch_local_frame(...)`：按 `(tx*256 - x0) * s` 拼接到 `(bw*s, bh*s)` 画布，输出与在线帧完全一致的 Web Mercator 坐标。
- `local_best_zoom(...)`：在 `zi, zi-1, ...` 中找第一个完整覆盖该帧的级别；帧中心在中国境内直接返回 `None`。
- `fetch_local_any(...)`：同级有瓦片就 `fetch_local_frame`；否则取 `local_best_zoom` 的结果放大到 `(bw*s, bh*s)`。
- `frame_prefers_local(...)` 与 `fetch_map_frame(...)` 的路由顺序：

| 场景 | 行为 |
| --- | --- |
| 境外高细节区域（80 城，如首尔 / 大阪 / 罗马 / 迪拜 / 悉尼 z15） | 直接读取同级 OSM 瓦片，零网络、无 Key |
| 境外其他位置 / 超出细节级别（如巴黎 z16 → z15，马德里 z16 → z15，卡萨布兰卡 z16 → z6） | 直接离线；`local_best_zoom` 选最高可覆盖级别，放大补足 |
| 境外且离线包缺失 / 瓦片损坏 | 回退在线源：高德（`zi <= 7`，有 Key 且非空）或 Esri |
| 中国境内（`is_china` 为真） | 始终高德在线；不优先、不兜底离线 |
| 软件启动（无轨迹） | 默认缩放 1.8 显示离线世界地图 |

> **合规说明**：中国境内画面必须由合规的在线地图服务（高德）提供。离线包不包含任何中国境内区域（含港澳台），应用也不会用离线包渲染中国境内帧。`src/china_guard.py` 由 `tools/build_china_guard.py` 从高德行政区划 API 的中国国界多边形生成（0.02° 位图 + 1 格膨胀，约 2 km），覆盖内地、海南、台湾、香港、澳门与南海诸岛（含三沙），并**不再误伤首尔、河内、德里、加德满都、福冈等境外城市**。`tests/test_basic.py` 同时校验中国城市在守卫内、境外城市在守卫外、所有高细节区域 bbox 的角点与中心都不在守卫内。

## 4. 构建与扩展

依赖：`pip install -r requirements-dev.txt`（Pillow、requests、pyshp；OSM 高细节层、中国守卫与 Natural Earth 层均复用这些依赖）。

```bash
# 0) 高德国界位图（读取 config.json 的 amap_rest_key，或 --key 传入）
python tools/build_china_guard.py

# 1) Natural Earth 全球总览 + 马来西亚区域（写入 G:/GPSStudio/maps）
python tools/build_offline_maps.py --out "G:/GPSStudio/maps"

# 2) OSM 高细节层（读取 tools/osm_regions.json；自动下载缓存、渲染并合并 manifest）
python tools/build_osm_detail.py --jobs 12

# 只重建部分区域（其余区域瓦片与覆盖保持不变）
python tools/build_osm_detail.py --only seoul,osaka --jobs 12

# 样式预览：各缩放级中心瓦片输出到 .cache_osm/preview（3× 放大 + 原始 256px）
python tools/build_osm_detail.py --only seoul --preview .cache_osm/preview --preview-zooms 13,14,15

# 仅下载矢量瓦片缓存（不渲染）
python tools/build_osm_detail.py --download-only --jobs 12

# 3) 城市离线包（GitHub Release 风格 zip + 索引）
python tools/pack_offline.py --base-url "https://github.com/OWNER/REPO/releases/latest/download/"
python tools/pack_offline.py --only seoul,osaka --out packs

# 4) 抓包验证（本地索引或 GitHub Release；默认自动清缓存）
python tools/fetch_packs.py --list
python tools/fetch_packs.py --index G:/GPSStudio/packs/index.json --city tokyo
python tools/fetch_packs.py --repo OWNER/REPO --all
```

新增 / 修改高细节区域：编辑 `tools/osm_regions.json`（`name`、`label`、`bbox`、`minzoom`、`maxzoom ≤ 15`），然后重新运行 `build_osm_detail.py`。若缩小或删除区域，脚本会更新清单，但已写入磁盘的旧区域瓦片不会自动删除，可手动清理 `maps/tiles/<z>/<x>/<y>.png`。

`bbox = [west, south, east, north]`（WGS-84 度）。脚本按 bbox 计算每个级别的瓦片窗口：z≤14 逐瓦片拉取同级矢量瓦片并渲染（每个瓦片在 512px 画布上 2× 超采样）；z15 按 z14 父瓦片分组，一次渲染 1024px 画布并切出 2×2 子瓦片。渲染使用 `ProcessPoolExecutor` 多进程并行；80 城共需下载 7,002 张源矢量瓦片、渲染 11,209 个作业 / 23,830 张输出瓦片（12 进程时约数分钟至十几分钟，视网络而定）。构建完成后删除 `.cache_osm/`。

### GitHub 抓包流程

1. `tools/pack_offline.py` 读取 `maps/manifest.json` 里的 `osm-vector` 区域，按区域生成 `packs/gpsstudio-pack-<name>.zip`（`tiles/`、`region.json`、`ATTRIBUTION.txt`）和 `packs/index.json`（`file`、`bytes`、`tiles`、`sha256`、`bbox`、`base_url`）。
2. 把 `index.json` 与所有 zip 上传到 GitHub 仓库 Release 资产（`gh release create` 或网页上传）。
3. `tools/fetch_packs.py --repo OWNER/REPO --all` 会从 `https://github.com/OWNER/REPO/releases/latest/download/index.json` 读索引，逐个下载 zip 到 `.cache_packs/`，校验 SHA-256 与瓦片数，只解包 `tiles/**/*.png`（拒绝 `..` 绝对路径），随后调用 `update_manifest()` 重建 `maps/manifest.json` 与 `ATTRIBUTION.txt`，最后删除 `.cache_packs/`（`--keep-cache` 可保留）。也支持 `--index URL` 与本地路径，方便不联网验证。

### Natural Earth 层渲染图层

| 级别 | 图层（由底到顶） | 数据 |
| --- | --- | --- |
| 全球 z0–z6 | 海洋 → 陆地 → 湖泊 → 河流 → 国界 → 城市点与标注 | 1:50m |
| 区域 z6–z12 | 海洋 → 陆地 → 城市建成区 → 湖泊 → 河流 → 州界 → 国界 → 次要道路 → 主要道路 → 城市标注 | 1:10m |

城市标注按 `pop_max` 阈值随缩放递减，国家首都适度放宽；贪心避让并带白色描边。中文名优先取 `NAME_ZH`。

### 瓦片体积

固定配色的矢量图对 PNG 调色板量化非常友好：128 色、无抖动。Natural Earth 海面瓦片可小至 100 字节；OSM 城市 z15 瓦片约 15–50 KiB。单城都心 z15 通常 100–300 张瓦片；扩展大面积高细节区域时建议每级只保留必要的 bbox（z15 每张瓦片在地面约 1.2 km 宽）。

## 5. 排查

- 帮助 → 离线地图包…：显示包路径、数据来源、署名、瓦片数、缩放范围、覆盖区域摘要与生成时间（区域超过 12 个时折叠）。
- 画布右下角 / 状态栏显示「底图 © Natural Earth · © OpenStreetMap contributors（离线包）」说明当前帧由离线包提供；若显示「底图加载失败」且离线包缺失瓦片，请重新运行构建脚本或 `fetch_packs.py` 补包。
- 运行 `python src/GPSStudio.pyw --offlinetest`（可配合 `GPSSTUDIO_HOME`）检查覆盖率、拼接尺寸、z15 路由、深层放大回退与中国守卫。
- 运行 `python -m unittest discover -s tests -v` 运行完整冒烟测试（含精确守卫、80 城配置、z15 瓦片内容与网页版解析一致性）。
- 重新完整构建顺序：`build_china_guard.py` → `build_offline_maps.py` → `build_osm_detail.py` → `pack_offline.py` → `build_exe.py --deploy`；最后清理 `.cache_osm/` 与 `.cache_packs/`。
