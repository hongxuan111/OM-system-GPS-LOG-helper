# packs/ — GitHub 城市离线包

这个目录存放 `tools/pack_offline.py` 生成的 **城市离线包** 与索引，设计成可以直接放到 GitHub Release 供 `tools/fetch_packs.py` 抓包：

- `index.json`：包清单（城市名、bbox、缩放范围、瓦片数、zip 大小、SHA-256、`base_url`）。
- `gpsstudio-pack-<城市>.zip`：每个高细节区域一个包，内含 `tiles/{z}/{x}/{y}.png`、`region.json`、`ATTRIBUTION.txt`。zip 文件不提交 git（见 `.gitignore`），由脚本生成。

## 生成

```bash
python tools/pack_offline.py \
  --base-url "https://github.com/OWNER/REPO/releases/latest/download/"
```

把 `--base-url` 换成你的 GitHub 仓库 Release 下载前缀（`OWNER/REPO` 换成实际仓库）。

## 上传到 GitHub Release

方式一（网页）：在 GitHub 仓库新建 Release（Tag 如 `packs-v1`），把 `packs/index.json` 和所有 `packs/gpsstudio-pack-*.zip` 作为附件上传。

方式二（GitHub CLI，本机未安装则跳过）：

```bash
gh release create packs-v1 packs/index.json packs/gpsstudio-pack-*.zip \
  --title "GPS Studio Offline Detail Packs" \
  --notes "Per-city street-level offline tiles (z10-z15, OSM ODbL). Fetch with tools/fetch_packs.py --repo OWNER/REPO --all"
```

## 抓包到本地

```bash
# 从 GitHub Release 抓全部包（下载到 .cache_packs/，校验 SHA-256，解包到 maps/，自动重建 manifest，最后清缓存）
python tools/fetch_packs.py --repo OWNER/REPO --all

# 只抓指定城市
python tools/fetch_packs.py --repo OWNER/REPO --city seoul,osaka,rome

# 不上传 GitHub 也可以先用本地索引验证
python tools/fetch_packs.py --index G:/GPSStudio/packs/index.json --city tokyo
```

许可：地图数据 © OpenStreetMap contributors，ODbL 1.0；瓦片为本项目自绘（MIT）。公开再分发必须保留署名与 ODbL 义务。
