# How the terminal is built

The README is a single paragraph of image tiles laid edge to edge. GitHub strips CSS and scripts, so each tile carries its own animation: AVIF or WebP for rendered scenes, CSS inside SVG for the terminal.

| Directory | Contents |
| --- | --- |
| `render/` | Offline artwork: black-hole ray tracer, terrain, astronaut scene, six models, encoder |
| `pipeline/` | Market data, charts, portrait, navigation, footer, README builder, validator |
| `assets/` | Rendered tiles and fonts |
| `website/` | Interactive terminal: TypeScript, Three.js, GLSL |
| `config/` | Instruments and the account whose avatar is drawn |
| `terminal-live` branch | Market panel, ticker, footer and snapshot; one commit, replaced at each refresh |
| `archive/` | Earlier READMEs |

## Rendered scenes

**Black hole.** `render/blackhole.py` integrates the photon orbit equation u″ = −u + (3/2)u² for every pixel with a fourth-order Runge–Kutta step. An orbit stays in one plane, so its crossings of the disk plane fall at known angles, and the direct image, the secondary image and the photon ring all follow. Gas moves with a Keplerian profile. Two cross-faded advection phases keep the texture from winding up and close the loop at 20 seconds. Redshift and Doppler factors are computed and then softened, and the disk colour is artistic. The hole does not spin.

**Landscape.** `render/terrain.py` builds a height field on a camera-centred polar grid, so detail is even on screen. `render/landscape.py` models the astronaut and lights the scene from the disk's side; it is path traced in Cycles. Breathing, weight shift, head movement and light flicker are periodic over the loop. The camera drifts by less than a pixel per frame. Every fourth frame is path traced, and the frames between are motion-compensated from both neighbours. No dust is shown: nothing in the scene would lift it in a vacuum.

**Models.** `render/models.py` holds all six. Loops are 12 seconds at 15 frames per second. Where an object turns through part of a circle, its geometry repeats at that angle, so the seam is exact.

```sh
blender -b --factory-startup -P render/models.py -- quantum frames/quantum 0 180 1 --samples 28
python render/encode.py models quantum frames/quantum
```

The cortex needs `--brain FILE`, an extracted surface of the Colin27 template. `--export FILE` writes the geometry used by the website.

## Market data

| Instrument | Source | Frequency |
| --- | --- | --- |
| BTC, ETH | Kraken public REST, daily bars | Each refresh |
| SPYx, QQQx, NVDAx, AMDx, TSMx, GLDx | Kraken, tokenized trackers | Each refresh |
| 2 and 10 year yields | U.S. Treasury par curve | Daily |
| WTI | EIA spot price via FRED | Daily, a few days behind |
| USD/INR | ECB reference rates | Daily |

The S&P 500, Nasdaq-100 and VIX index values are copyrighted and their owners restrict redistribution, so the terminal shows tokenized trackers that trade on a public venue and labels them as such. Their prices can differ from the funds and indices they follow.

The workflow asks for a refresh every 15 minutes. GitHub may start scheduled jobs late or skip them, and its image proxy may hold a copy for several minutes, so the panel prints the time of its last successful fetch. Changes are measured from the previous UTC close, or from the previous published observation for daily series. The chart labels its replay as historical and marks the latest bar separately.

Each source fails on its own. A failed source keeps its last verified values, their original dates and a stale flag. If every exchange request fails, the panel turns red and keeps the old time. NYSE and LSE status follows rule-based calendars with holidays and early closes. Unscheduled closures are not known to it. No API key is used.

## Portrait

A daily job hashes the current avatar. If it changed, `pipeline/generate_portrait.py` separates the subject, converts luminance to a dot matrix and an ASCII field, and commits the result.

## Checks

```sh
python -m unittest discover -s tests
python pipeline/build_readme.py --check
python pipeline/validate_assets.py
```
