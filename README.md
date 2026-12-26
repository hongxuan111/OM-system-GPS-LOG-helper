# OM system GPS LOG helper (GPS Studio)

> Drop raw NMEA `.LOG` files onto the map and instantly turn them into vivid track stories — a Japanese teal-and-orange inspired desktop map studio with offline maps.

![screenshot](docs/images/screenshot.png)

<p>
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-ea580c?style=flat-square" alt="Windows 10/11 x64">
  <img src="https://img.shields.io/badge/offline%20basemap-ready-0f766e?style=flat-square" alt="Offline basemap ready">
  <img src="https://img.shields.io/badge/UI-English%20%2F%20中文-0f766e?style=flat-square" alt="English / Chinese UI">
  <img src="https://img.shields.io/badge/license-MIT-ea580c?style=flat-square" alt="MIT License">
</p>

## Highlights

- **Drag & drop `.LOG` / NMEA logs** (`$GPGGA` / `$GPRMC`) — computes distance, altitude, speed and time gaps, drawn pixel-aligned on the map canvas.
- **Smooth map navigation**: cached offline frames, multi-track comparison, altitude/speed profile charts, speed-based coloring, and **one-click interactive HTML export**.
- **Default English UI with instant Chinese switch**: click the top-right **中文 / English** button or use `Language / 语言`. Your choice is remembered in `config.json`.
- **First-run setup — your choice, zero built-in keys**:
  - **Enter your own AMap keys** (Web Service Key, plus optional JS API Key & security code) and click **Save & Enter** to go straight into the app: online AMap basemap inside China, offline basemap overseas. Keys are stored encrypted via Windows DPAPI in `config.secret`, never in plain text.
  - **Click Skip** to use **offline maps everywhere** — no key, no network needed for basemaps. Includes street-level z15 offline maps for Beijing, Shanghai, Guangzhou and Shenzhen. In pure-offline mode, tracks in China are drawn directly on WGS-84 OSM tiles without GCJ-02 offset.

## Download & Run (Windows 10/11 x64 — no Python needed)

Go to **[Releases](https://github.com/hongxuan111/OM-system-GPS-LOG-helper/releases)** and download from the latest release:

1. **Core package (required)** — `GPSStudio-Core-win64.zip`
   - The program plus the global offline overview map (Natural Earth).
   - Unzip anywhere and run `GPSStudio/GPSStudio.exe`.
2. **Continent offline packs (pick the ones you want)** — each adds street-level **z10–z15** offline maps for that continent's major cities (**47 expanded full-city metros** plus existing city centers, Kuala Lumpur / Klang Valley full metro at reduced resolution z7–z11, and Beijing/Shanghai/Guangzhou/Shenzhen at z15):
   - `GPSStudio-Pack-Asia.zip`
   - `GPSStudio-Pack-Europe.zip`
   - `GPSStudio-Pack-North-America.zip` (includes Washington DC, New York, Los Angeles, San Francisco, Las Vegas, Chicago, Boston, Miami, Toronto, Vancouver)
   - `GPSStudio-Pack-South-America.zip`
   - `GPSStudio-Pack-Oceania.zip` (Sydney, Melbourne, Brisbane, Perth, Auckland)
   - `GPSStudio-Pack-Africa.zip`

### Installing continent packs

- **Directly inside the app (recommended)**: click **Map Packs** on the top bar (or `File → Download Map Packs (GitHub)`). The official repository `hongxuan111/OM-system-GPS-LOG-helper` is prefilled — click **Fetch List**, select the continent pack(s) you want, and click **Download & Install Selected**. The app downloads them from GitHub Releases, safely extracts them into your local `maps/` directory (with path-traversal protection), and refreshes the map immediately.
- **Manual zip install**: unzip `GPSStudio-Pack-<Continent>.zip` directly into the folder containing `GPSStudio.exe` (so its `maps/` folder merges with yours), then restart `GPSStudio.exe`.

## Map Data & Attribution

- Global overview: **Natural Earth** (public domain).
- Street-level offline detail: rendered locally from **© OpenStreetMap contributors** data under **ODbL 1.0** (see `maps/ATTRIBUTION.txt`). Attribution is also displayed on the map canvas.

## Source & Development

- Run from source (Python 3.13+ with tkinter, Pillow): `python src/GPSStudio.pyw`
- Build standalone EXE (PyInstaller): `python tools/build_exe.py`
- Run tests: `python -m unittest discover -s tests -p "test*.py"`
- Command-line self-tests:
  - `--offlinetest` — offline coverage, tile stitching and routing checks
  - `--verify-pack=core|Asia|Europe|North-America|South-America|Oceania|Africa` — verifies an extracted Core or Core + continent pack installation by reading real tiles
  - `--packstest` — verifies fetching continent pack listings from GitHub Releases over HTTPS
- Also included: a static web version under [`web/`](web/index.html) (see [docs/WEB.md](docs/WEB.md)) and release tooling (`tools/release_upload.py`, `tools/release_verify.py`).

## Privacy & License

All `.LOG` parsing happens locally on your PC. AMap keys are encrypted with Windows DPAPI (`config.secret`). Exported HTML embeds your JS API key as required by AMap JS API — avoid sharing exported HTML publicly.

Code is licensed under [MIT](LICENSE). Offline map data: Natural Earth (public domain) and © OpenStreetMap contributors (ODbL 1.0).
