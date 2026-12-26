# GPS Studio 网页版

`web/` 是一个**纯静态、免安装、零构建**的浏览器版本：双击 `web/index.html` 就能用，也可以原样丢到 GitHub Pages / 任意静态托管上，得到一个「点开链接直接在浏览器里打开」的在线版。

> 网页版与桌面版（`src/GPSStudio.pyw` / `GPSStudio.exe`）共用同一套 NMEA 解析算法与字段定义，`tests/` 里的解析基准对两者通用。

## 1. 能做什么

| 功能 | 网页版 | 说明 |
| --- | --- | --- |
| 拖拽 / 多选 `.LOG`、读取文件夹内多个日志 | ✅ | 只在浏览器内存里解析，**不上传任何服务器** |
| NMEA 0183 解析（`$GPGGA` + `$GPRMC`、校验和、UTC+8） | ✅ | 与桌面版 `parse_log()` 结果逐字段一致 |
| 汇总与单条统计（里程、有效里程、车行/步行/慢速、海拔、爬升/下降、断档、校验错误） | ✅ | 字段与桌面版相同 |
| 高德地图底图（中国境内） | ✅ | 高德 JS API 2.0，中国境内轨迹自动做 WGS-84 → GCJ-02 偏移校正 |
| 境外底图（马来西亚等） | ✅ | `showOversea: true`，境外保持 WGS-84，不做错误偏移 |
| 按速度着色 / 起终点标记 / 断档 >3 分钟灰色虚线 | ✅ | 与桌面版同一套阈值与配色 |
| 海拔 / 速度剖面图 | ✅ | 选中轨迹后实时绘制 |
| 区域筛选、显示/隐藏、移除、清空 | ✅ | 与桌面版一致的交互 |
| 素材库缓存 | ✅ | 保存在浏览器 `localStorage`（≈4 MB 上限），刷新后自动恢复；清空不影响原文件 |
| 坐标预览（不依赖 Key / 网络） | ✅ | 在经纬度平面上直接绘制轨迹，并附时间轴剖面 |
| 日系青橙界面、印章风 Logo | ✅ | 与桌面版同一套视觉 |
| 离线 Natural Earth 瓦片包 | ❌ | 仅桌面版内置（`maps/`，6.6 MB）；网页版在联网时走高德 / Esri 在线数据 |

## 2. 快速开始

### 直接打开

双击 `web/index.html`（`file://` 即可运行）。点击「加载演示日志」或把 `.LOG` 拖进窗口即可看到轨迹。

> 首次打开时，如果 `web/js/config.js` 里填的是有效的高德 Key，会直接显示高德地图；如果 Key 未配置，页面会自动切到「坐标预览」，所有解析、统计、剖面功能照常可用。

### 配置高德 Key（Recommended）

1. 打开 [高德开放平台控制台](https://console.amap.com/)，创建应用并添加 **「Web端 (JS API)」** 类型的 Key；
2. 复制 `web/js/config.example.js` 为 `web/js/config.js`；
3. 填入 JS API Key 与配套的**安全密钥 (jscode)**：
   ```js
   window.GPS_STUDIO_WEB = {
     amapKey: "你的 Web端 (JS API) Key",
     amapSecurityCode: "你的安全密钥 jscode"
   };
   ```
4. 刷新页面。境外要显示街道级底图，还需要该 Key 已开通高德「世界地图」权限。

`web/js/config.js` 已写入 `.gitignore`，不会被提交到公开仓库；`config.example.js` 是给协作者和部署者的模板。

### 起一个本地 HTTP 服务（可选）

如果浏览器对 `file://` 有限制（或想模拟线上环境）：

```bash
cd web
python -m http.server 8080
# 浏览器打开 http://localhost:8080/
```

## 3. 部署上线（以后想发布时）

### 方案 A：GitHub Pages（零成本、永久链接）

1. 把仓库推到 GitHub（`web/` 目录已在仓库里）；
2. 仓库 **Settings → Pages → Build and deployment**：Source 选 `Deploy from a branch`，分支选 `main`，目录选 `/web`（若界面只允许根目录，则改用 GitHub Actions 的 `actions/upload-pages-artifact`，path 填 `web`）；
3. 保存后等待 1–2 分钟，链接即为 `https://<用户名>.github.io/<仓库名>/`；
4. 打开高德控制台，把这个域名加入该 Key 的 **Referer 白名单**（不配置白名单通常也能用，但建议限制来源）；
5. 注意：GitHub Pages 上**不要**提交 `web/js/config.js`。先在本地把它改名为 `config.js` 之外的名字，或部署前用 GitHub Actions 的 Secret 注入一个 `config.js`。个人自用且仓库设为 Private 时，高德 JS Key 本身也会在浏览器可见，属于前端 Key 的常规用法；**不要**把高德 Web 服务（REST）Key 放进前端代码——网页版不需要它。

### 方案 B：任意静态托管

`web/` 是纯静态目录（HTML + CSS + JS + 一张 Logo），直接上传到 Cloudflare Pages、Vercel、Netlify、对象存储静态托管等即可，无需构建命令，输出目录填 `web`。

### 方案 C：WorkBuddy 一键发布

WorkBuddy 内置的站点发布能力可以把 `web/` 直接托管成一个可访问链接，无需 GitHub 账号；需要时再走这一步即可。

## 4. 常见问题

- **底图空白，但轨迹、剖面都在？** 打开浏览器 F12 控制台，如果看到 `USER_DAILY_QUERY_OVER_LIMIT`，说明当前高德 Key 的**当日配额已用尽**（尤其是境外矢量数据 / 世界地图查询次数），次日恢复，或到控制台提升配额 / 换一个 Key。此时可切到「坐标预览」继续查看轨迹。
- **提示「未配置高德 Key」？** 确认 `web/js/config.js` 存在且 `amapKey`、`amapSecurityCode` 不是占位文字。
- **`INVALID_USER_SCODE` / `INVALID_USER_KEY`？** JS API Key 与安全密钥不是配套的，或 Key 类型不是「Web端 (JS API)」。
- **部署后境外没图？** 检查 Key 是否开通「世界地图」权限；以及域名是否在 Referer 白名单内。
- **会泄露我的日志吗？** 不会。文件读取使用浏览器 `FileReader`，解析和绘制全部在本机完成；只有底图请求会带着瓦片坐标发往高德（与桌面版在线底图一致）。缓存的日志原文保存在浏览器 `localStorage`，点「清空」即可删除。

## 5. 目录结构

```
web/
├── index.html            # 页面结构（语义化，无框架依赖）
├── css/style.css         # 日系青橙主题
├── js/
│   ├── config.js         # 本地高德 Key（gitignore）
│   ├── config.example.js # 配置模板
│   ├── parser.js         # NMEA 解析核心（UMD，可在 Node 里直接测试）
│   ├── demo.js           # 合成演示日志（examples/demo-kl.LOG）
│   └── app.js            # 界面状态、高德地图绘制、剖面、坐标预览、本地缓存
└── assets/               # Logo / 图标（与桌面版共用）
```

## 6. 与桌面版的取舍

- 网页版**不需要**安装、不依赖 Python / PyInstaller，跨平台（Windows / macOS / 手机浏览器都能打开，界面在窄屏自动改为上下布局）；
- 桌面版独有：32 MB 单文件 EXE、拖拽文件夹、系统托盘级的离线瓦片包（Natural Earth，无网络也有底图）、导出独立 HTML；
- 网页版独有：一个链接即可分享、手机可用、无需安装；但高德 Key 与配额需要归属网站域名 / 分享者。

## 7. 测试

解析核心可在 Node.js 中直接与桌面版对比：

```bash
node -e "const P=require('./web/js/parser.js');const fs=require('fs');const t=P.parseLog(fs.readFileSync('examples/demo-kl.LOG','utf8'),'demo-kl.LOG',0);console.log(t.points,t.distKm,t.regionKey,t.pts.length)"
```

预期输出：`375 73.52 malaysia 375`（与桌面版 `parse_log('examples/demo-kl.LOG')` 完全一致）。
