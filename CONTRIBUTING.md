# Contributing to GPS Studio

感谢你愿意改进 GPS Studio！下面是参与贡献的简要约定。

## 开发环境

- Windows 10/11（主目标平台），Python 3.9+（开发环境为 Python 3.15）
- 安装依赖：

```bash
pip install -r requirements-dev.txt
```

## 本地运行与测试

```bash
# 源码运行（maps/ 与 config.json 放在 GPSSTUDIO_HOME 指向的目录）
set GPSSTUDIO_HOME=G:\GPSStudio
python src/GPSStudio.pyw

# 冒烟测试
python -m unittest discover -s tests -v
python src/GPSStudio.pyw --offlinetest

# 界面截图自测（需要离线包）
python src/GPSStudio.pyw --guitest examples/demo-kl.LOG --wait=4000 --shot=_shot.png
```

## 提交 Issue

请尽量包含：

1. 复现步骤（拖入的文件类型、当前缩放级别、是否联网 / 是否配置 Key）；
2. 期望结果与实际结果；
3. 截图或 `--guitest` 输出；
4. 系统版本与程序版本（帮助 → 关于）。

> 请勿在 Issue 中粘贴真实的高德 Key、`config.json` 或含个人位置的真实 `.LOG` 文件。

## Pull Request

1. 从 `main` 拉出分支，保持改动聚焦；
2. 不提交生成物与隐私数据：`maps/`、`config.json`、`library/`、`output/`、`_build/`、`tools/.cache/`；
3. 代码风格保持现有风格：标准库 + `requests` + `Pillow`，不做过度抽象；新增界面文案用简体中文；
4. 涉及地图来源 / 缩放对齐 / 坐标转换的改动，请运行 `--offlinetest` 并说明验证方式；
5. 更新对应的 `README.md` 或 `docs/`，并在 `CHANGELOG.md` 的 Unreleased 段补充说明。

## 合规提醒

- 中国境内地图展示必须走合规的在线地图服务（高德），不要用离线包或第三方瓦片渲染中国境内画面；
- 不要提交任何真实地图服务 Key；示例配置统一使用 `config.example.json` 中的占位符；
- 离线包仅使用可自由再分发的数据源（默认 Natural Earth，公有领域）并在 `maps/ATTRIBUTION.txt` 保留署名。
