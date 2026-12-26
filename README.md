# GPS Studio

> 拖入 NMEA `.LOG` 日志，立刻在地图上看到你的轨迹 —— 日系青橙配色的桌面轨迹手帐。

![screenshot](docs/images/screenshot.png)

<p>
  <img src="https://img.shields.io/badge/python-3.9%2B-0f766e?style=flat-square" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-ea580c?style=flat-square" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/offline%20basemap-ready-0f766e?style=flat-square" alt="Offline basemap ready">
  <img src="https://img.shields.io/badge/license-MIT-ea580c?style=flat-square" alt="MIT License">
</p>

GPS Studio 是一个轻量的 Windows 桌面应用：把 OM Digital Solutions 等记录仪导出的 `.LOG`（NMEA 0183 `$GPGGA` / `$GPRMC`）直接拖进窗口，即可解析里程、海拔、速度与时间断档，并在内置地图画布上绘制轨迹。界面借鉴 Photoshop 的菜单栏 + 图层列表 + 画布布局，配色采用日系青橙（深青 `#0f766e` × 柿橙 `#ea580c` × 暖纸底）。

此外还提供**纯静态网页版** [`web/`](docs/WEB.md)：双击 `web/index.html` 即可在浏览器里拖入 `.LOG` 出图，不需要安装，也可以直接托管到 GitHub Pages，得到一个「点开链接就能用」的在线版。

程序**内置免费离线世界底图包**：打开软件即显示离线世界地图，境外任何缩放级都由本地瓦片提供——全球总览为 [Natural Earth](https://www.naturalearthdata.com/)（公有领域，z0–z6）；**全球 80 座一线与热门旅游城市**（东京、大阪、首尔、曼谷、新加坡、巴黎、伦敦、罗马、纽约、洛杉矶、悉尼、迪拜、开罗、里约等，完整列表见 [`tools/osm_regions.json`](tools/osm_regions.json)）为 [OpenStreetMap](https://www.openstreetmap.org/copyright) 数据（ODbL）自绘的街道级瓦片，**最高可放大到 z15 看清街道与建筑轮廓**，超出细节级别自动用低级别瓦片插值放大，**无需任何 API Key、断网也能用**。中国境内（含港澳台）底图按合规要求始终走高德在线服务。

---

## 功能亮点

- **拖拽即用**：拖入 `.LOG` 文件或整个文件夹自动解析并绘制；支持 PNG 级整帧合成渲染，轨迹与底图逐像素对齐。
- **平滑缩放 / 拖动**：滚轮每格 0.5 级、240 ms ease-out 动画、以光标为锚点；双击放大；拖动时底图与轨迹同步合成，不抖动、不漂移。
- **多级底图，无灰块**：区域帧、缩小预览帧、全球总览帧与轨迹区域底图多级缓存叠加，底图未返回时也不会露灰底。
- **青橙日系视觉**：自绘 Logo / EXE 图标（富士山、朝阳与橙色路线），暖纸色界面，橙色主按钮，离线底图同为青橙配色。
- **离线底图包**：`maps/` 目录内约 29,766 张 PNG 瓦片（约 672.4 MiB）。全球总览 Natural Earth z0–z6（约 4.5 MiB）；高细节层 OpenStreetMap z7–z15 覆盖 **80 座城市**：吉隆坡 / 巴生谷全域 z7–z15，其余 79 座全球一线与热门旅游城市都心 z10–z15，内容含道路分级、建筑轮廓、水系、绿地、工业/商业/校园用地、地名与路名标注（支持拉丁 / 希腊 / 西里尔 / 中日韩文字，韩文使用 Malgun Gothic）。启动软件即呈现离线世界地图；境外任何位置、任何缩放级都直接读本地瓦片（超出细节级别用低级别瓦片插值放大），不联网、不依赖 Key。
- **合规地图源策略**：中国境内（内地、港澳台、海南与南海诸岛，按高德官方国界位图判断）始终使用高德静态地图；离线包（Natural Earth + OpenStreetMap 高细节层）仅用于境外，不参与中国境内画面。
- **素材库缓存**：拖入过的 `.LOG` 原件自动复制到软件目录 `library/`，下次启动自动恢复；删除时可选择「仅从软件中移除」或「同时删除原文件」。
- **轨迹分析**：里程、车行 / 步行拆分、海拔极值与爬升下降、>3 分钟断档（灰色虚线）、平均 / 最大速度、海拔与速度剖面图。
- **多轨迹与着色**：多条轨迹不同颜色叠加；支持按速度着色（≤5 / 5–15 / 15–30 / >30 km/h 四档）。
- **导出**：一键生成独立 HTML 轨迹地图（高德 JS API，含 `showOversea` 境外显示与离线坐标预览）。

## 网页版（web/）

`web/` 目录是一个免安装、免构建的单页应用，与桌面版共用同一套 NMEA 解析算法、速度分段与统计字段：

- **拖入即用**：整页拖拽 / 多选 `.LOG` 文件，浏览器本地 `FileReader` 解析，**不上传任何服务器**；
- **双底图源**：高德 JS API 2.0（`showOversea: true`），中国境内自动 WGS-84 → GCJ-02，境外保持 WGS-84；
- **同样的交互**：按速度着色、起终点标记、>3 分钟断档灰色虚线、区域筛选、显示/隐藏/移除/清空、海拔与速度剖面；
- **坐标预览兜底**：没有高德 Key、断网或配额用尽时，也能在经纬度平面上查看轨迹与统计；
- **本机缓存**：`localStorage` 自动记住加载过的日志（约 4 MB 上限），刷新不丢；
- **上线方式**：本地双击 `web/index.html`；或托管到 GitHub Pages / 任意静态托管，得到可分享的网址。

配置方式与部署步骤详见 [docs/WEB.md](docs/WEB.md)。`web/js/config.js` 已加入 `.gitignore`，仓库只保留 `config.example.js` 模板。

## 快速开始

### 直接运行（推荐）

1. 打开 Photo 盘中的软件文件夹：`G:\GPSStudio\`
2. 双击 `GPSStudio.exe`（桌面快捷方式 `GPS Studio` 指向它）。
3. 把 `.LOG` 文件拖进窗口 —— 完成。

> 首次使用中国境内地图时，请通过「编辑 → 设置高德 Key / 安全密钥…」填入自己的高德 Web 服务 Key（详见下文）。境外轨迹无需任何 Key 即可使用离线底图。

### 从源码运行

```bash
pip install -r requirements.txt
python src/GPSStudio.pyw
```

开发时可以用 `GPSSTUDIO_HOME` 指定数据目录（放置 `config.json`、`maps/`）：

```bash
set GPSSTUDIO_HOME=G:\GPSStudio
python src/GPSStudio.pyw
```

## 离线地图包

离线底图位于软件目录的 `maps/` 文件夹，格式为普通 XYZ PNG 瓦片 + `manifest.json` 清单，无需数据库或额外运行时。

| 项目 | 内容 |
| --- | --- |
| 数据来源 | 全球总览：Natural Earth（公有领域）；高细节层：OpenStreetMap 数据（ODbL 1.0），经 OpenFreeMap 矢量瓦片下载并用 `tools/build_osm_detail.py` 本地自绘 |
| 缩放级别 | 全球 z0–z6；吉隆坡 / 巴生谷 z7–z15；另外 79 座全球一线与热门旅游城市都心 z10–z15（共 80 城） |
| 体积 | 约 29,766 张瓦片，约 672.4 MiB（其中 Natural Earth 6,465 张约 4.5 MiB；z15 共 16,828 张） |
| 配色 | 青橙日系配色：青绿海洋、暖纸陆地、柿橙高速、米白街道、浅褐建筑、柔绿公园（两个构建脚本内定义） |
| 署名 | `maps/ATTRIBUTION.txt` / 画布右下角「底图 © Natural Earth · © OpenStreetMap contributors（离线包）」 |

使用规则（实现见 `fetch_map_frame` / `frame_prefers_local`）：

1. **境外帧（帧中心不在中国境内）全部读离线包**：当前级别有细节瓦片就用同级瓦片；没有更细瓦片（如高细节区域以外的普通地区，或超出 z15 的放大）时，由 `local_best_zoom()` 选能覆盖的最高级别瓦片（全球 z0–z6 兜底，高细节区域到 z15），再用 `fetch_local_any()` 插值放大到当前级别。零网络请求、不需要 Key。
2. 只有在离线包缺失或瓦片损坏时，境外帧才回退在线源（`z <= 7` 高德静态图，`z >= 8` Esri World Street Map）。
3. 打开软件（无轨迹时）默认显示缩放 1.8 的离线世界地图；加载轨迹后自动「全览」适配。
4. 中国境内帧（由 `src/china_guard.py` 的高德国界位图判断，含内地 / 港澳台 / 海南 / 南海诸岛）在任何级别都不使用离线包，始终走高德在线底图。

重建 / 扩展离线包（需要 `pip install -r requirements-dev.txt`）：

```bash
# 0) 生成高德国界位图（中国境内合规守卫，读取 config.json 的 amap_rest_key）
python tools/build_china_guard.py

# 1) 全球 Natural Earth 总览 + 马来西亚 Natural Earth 区域（写入 G:\GPSStudio\maps）
python tools/build_offline_maps.py --out "G:/GPSStudio/maps"

# 2) 高细节层（OpenStreetMap z7–z15，80 城，读取 tools/osm_regions.json，自动合并 manifest）
python tools/build_osm_detail.py --jobs 12

# 只做样式预览（不写瓦片）
python tools/build_osm_detail.py --only seoul --preview .cache_osm/preview --preview-zooms 15

# 3) 打包成 GitHub Release 风格的城市离线包 + packs/index.json
python tools/pack_offline.py --base-url "https://github.com/OWNER/REPO/releases/latest/download/"

# 4) 从 GitHub Release（或本地 packs/index.json）抓包到 maps/（校验 SHA-256，缓存用完即清）
python tools/fetch_packs.py --repo OWNER/REPO --all
python tools/fetch_packs.py --index G:/GPSStudio/packs/index.json --city seoul,osaka,rome
```

高细节层使用 OpenFreeMap 公共矢量瓦片（OpenStreetMap 数据，ODbL 1.0）：`tools/mvt.py` 纯 Python 解码 MVT，`tools/build_osm_detail.py` 用 Pillow 自绘 256px PNG（z≤14 同级渲染，z15 由 z14 矢量瓦片 4× 渲染后切四块，真实清晰度），并按区域写入清单。下载缓存位于 `.cache_osm/`，构建完成后应删除；抓包缓存位于 `.cache_packs/`，`fetch_packs.py` 默认自动清除。

### GitHub 城市离线包（抓包）

`tools/pack_offline.py` 把每个高细节区域打成独立 zip（内含 `tiles/`、`region.json`、`ATTRIBUTION.txt`），并生成 `packs/index.json`（记录文件名、大小、SHA-256、bbox、瓦片数）。把这些 zip 与 `index.json` 上传到 GitHub 仓库的 Release（资产地址如 `https://github.com/OWNER/REPO/releases/latest/download/`）后：

- `python tools/fetch_packs.py --repo OWNER/REPO --list` 查看可抓包城市；
- `--all` 抓全部，或 `--city seoul,osaka,rome` 只抓指定城市；
- 下载到 `.cache_packs/` → 校验 SHA-256 → 安全解包进 `maps/tiles/` → 自动重建 `maps/manifest.json` → 删除缓存（`--keep-cache` 可保留）。

当前仓库尚未配置 GitHub 远程地址 / 令牌；`packs/index.json` 里的 `base_url` 可用 `--base-url` 在打包时指定。

更详细的清单格式、渲染流程与区域配置见 [docs/OFFLINE_MAPS.md](docs/OFFLINE_MAPS.md)。

## 高德 Key 配置

应用需要**高德 Web 服务 Key**（静态地图）来加载中国境内底图；导出 HTML 另需 JS API Key 与安全密钥。境外底图全部离线，无需任何 Key。Key 只保存在本机软件目录的 `config.json`，仓库不包含任何真实 Key。

1. 到 [高德开放平台](https://console.amap.com/) 创建应用，添加「Web 服务」与「Web 端 (JS API)」类型的 Key。
2. 在软件中打开「编辑 → 设置高德 Key / 安全密钥…」填入并保存；或复制 `config.example.json` 为 `config.json` 后编辑：

```json
{
  "amap_rest_key": "你的高德 Web 服务 Key",
  "amap_key": "你的高德 JS API Key",
  "amap_security_code": "你的高德安全密钥 jscode",
  "auto_open": false
}
```

> 没有 Key 时，境外轨迹与离线世界地图照常使用；只有中国境内底图会提示未配置 Key。

## 操作方式

| 操作 | 说明 |
| --- | --- |
| 拖入文件 / 文件夹 | 添加轨迹并绘制（缓存原件到 `library/`） |
| 鼠标滚轮 | 以光标为中心平滑缩放（每格 0.5 级） |
| 按住拖动 | 平移地图（底图与轨迹整帧合成，不漂移） |
| 双击 | 以光标为中心放大 |
| `F` | 地图全览适配 |
| 点击列表项 | 选中轨迹（不移动视角） |
| `Delete` | 移除选中轨迹（询问仅移除 / 同时删除原文件） |
| `Ctrl+O` / `Ctrl+Shift+O` | 打开日志文件 / 打开文件夹 |
| `Ctrl+G` | 重新生成地图与导出页 |
| `Ctrl+B` | 打开导出的 HTML 地图 |
| `Ctrl+Q` | 退出 |

菜单栏：**文件 / 编辑 / 视图 / 帮助**（含离线地图包信息与素材库入口）。

## 项目结构

```text
.
├─ src/
│  ├─ GPSStudio.pyw            # 桌面应用（tkinter + Pillow + 高德 / 离线瓦片）
│  └─ china_guard.py           # 中国境内合规守卫位图（由 tools/build_china_guard.py 生成）
├─ web/                        # 网页版（纯静态，无构建；详见 docs/WEB.md）
│  ├─ index.html
│  ├─ css/style.css
│  ├─ js/{parser,app,demo,config.example}.js
│  └─ assets/                  # 与桌面版共用的 Logo / 图标
├─ tools/
│  ├─ build_offline_maps.py    # Natural Earth → 离线瓦片包 + manifest.json
│  ├─ offline_regions.json     # Natural Earth 离线区域配置（马来西亚总览 + 吉隆坡）
│  ├─ build_osm_detail.py      # OpenStreetMap 矢量瓦片 → 街道级离线瓦片（z7–z15，80 城，青橙自绘）
│  ├─ build_china_guard.py     # 高德官方国界多边形 → src/china_guard.py 位图
│  ├─ pack_offline.py          # 城市瓦片 → GitHub Release 风格 zip 包 + packs/index.json
│  ├─ fetch_packs.py           # 从 GitHub Release / 本地索引抓包、校验、解包、清缓存
│  ├─ mvt.py                   # 纯 Python Mapbox Vector Tile 解码器
│  ├─ osm_regions.json         # 高细节区域配置（80 城 / 81 个区域）
│  ├─ make_assets.py           # 用 Pillow 程序化绘制 Logo / icon.ico
│  ├─ make_demo_log.py         # 生成合成 NMEA 演示日志
│  └─ build_exe.py             # PyInstaller 打包 + 一键部署
├─ assets/                     # logo.png / logo_256.png / icon.ico
├─ docs/                       # 架构、离线包说明、网页版说明、截图
├─ examples/demo-kl.LOG        # 合成演示日志（非真实个人数据）
├─ tests/                      # unittest 冒烟测试
├─ config.example.json         # Key 配置模板（占位符，不含真实 Key）
├─ 使用说明.txt                 # 面向最终用户的简要说明
├─ requirements.txt            # 运行依赖
├─ requirements-dev.txt        # 构建 / 离线包工具依赖
├─ README.md / CHANGELOG.md / CONTRIBUTING.md / LICENSE
```

部署到 `G:\GPSStudio\` 后的目录额外包含：`GPSStudio.exe`、`maps/`（离线包）、`assets/`、`library/`（用户日志缓存）、`output/`（导出 HTML）、`config.json`（本机 Key）。

## 开发与构建

```bash
pip install -r requirements-dev.txt

# 1) 重新绘制 Logo / 图标
python tools/make_assets.py

# 2) 生成离线底图包（写入 G:\GPSStudio\maps）
python tools/build_china_guard.py
python tools/build_offline_maps.py --out "G:/GPSStudio/maps"
python tools/build_osm_detail.py --jobs 12

# 2b) 可选：打包城市 zip 并验证从本地索引抓包（GitHub Release 资产）
python tools/pack_offline.py
python tools/fetch_packs.py --index packs/index.json --city seoul --list

# 3) 冒烟测试
python -m unittest discover -s tests -v
set GPSSTUDIO_HOME=G:\GPSStudio
python src/GPSStudio.pyw --offlinetest

# 4) 打包并部署到 G:\GPSStudio（保留 config.json / library / output / maps）
python tools/build_exe.py --out "G:/GPSStudio/GPSStudio.exe" --deploy "G:/GPSStudio"
```

内置命令行自测：

| 参数 | 作用 |
| --- | --- |
| `--offlinetest` | 校验离线包覆盖率、瓦片拼接尺寸与内容、路由选择与中国境内合规守卫 |
| `--guitest <log> [--wait=ms] [--setzoom=z] [--shot=out.png]` | 无交互启动界面、加载日志、等待取图并截图 |
| `--selftest <log...>` | 解析日志并生成 HTML，打印统计 |

架构与渲染流程详见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)；网页版说明见 [docs/WEB.md](docs/WEB.md)。

## 隐私与合规

- **本地解析**：`NMEA` 日志只在本机读取；桌面版素材库缓存位于软件目录 `library/`，网页版缓存位于浏览器 `localStorage`，均不会上传。请勿把含真实轨迹的 `.LOG`、`config.json` 或 `web/js/config.js` 提交到公开仓库。
- **中国地图合规**：中国境内画面仅使用高德在线底图；离线包由中国境外区域使用，且不包含中国境内区域。`is_china()` 使用高德官方行政区划国界多边形生成的位图（内地、港澳台、海南与南海诸岛），不再使用粗略矩形。高德 Key 需自行申请并遵守高德开放平台条款。
- **境外底图署名**：全球总览为 Natural Earth 公有领域数据；高细节层地图数据 © OpenStreetMap contributors，按 ODbL 1.0 使用并经 OpenFreeMap 获取，瓦片由本项目本地自绘。公开再分发这些瓦片时必须保留 OSM 署名与 ODbL 声明（见 `maps/ATTRIBUTION.txt`）。仅在离线包缺失时才回退高德 / Esri 在线底图，画布右下角实时标注当前底图来源。
- **非导航用途**：本工具用于日志可视化与分析，不提供导航、救援或测绘级精度。

## 致谢

- 地图数据：[Natural Earth](https://www.naturalearthdata.com/)（公有领域）、[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)（ODbL 1.0，高细节层，经 [OpenFreeMap](https://openfreemap.org/) 矢量瓦片获取）
- 在线底图（仅中国境内帧，及离线包缺失时的兜底）：[高德地图](https://lbs.amap.com/)、[Esri World Street Map](https://server.arcgisonline.com/arcgis/rest/services/World_Street_Map/MapServer)
- 依赖：[Pillow](https://python-pillow.org/)、[requests](https://requests.readthedocs.io/)、[PyInstaller](https://pyinstaller.org/)

## License

代码与脚本采用 [MIT License](LICENSE)；离线底图中的 Natural Earth 数据为公有领域内容，OpenStreetMap 数据按 ODbL 1.0 使用（衍生瓦片须保留署名与相同方式共享义务）；第三方地图服务与依赖遵循各自许可。
