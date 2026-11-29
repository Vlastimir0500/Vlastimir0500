# Building Vlastimir Terminal

The public interface is [the profile README](../README.md). Images, observations, project evidence and renderers live in this repository. A visitor can read the project results and follow the evidence links using ordinary GitHub Markdown.

## Offline build

Use Python 3.12 and install the two render dependencies once. The commands below run from the repository root. Each generator also runs independently.

```sh
python -m pip install -r requirements.txt
python scripts/generate_portrait.py
python scripts/render_blackhole.py
python scripts/generate_topology.py
python scripts/generate_projects.py
python scripts/generate_project_mobile.py
python scripts/generate_ticker.py
python scripts/generate_activity.py
python scripts/build_readme.py
python -m unittest discover -s tests -v
python scripts/validate_assets.py
```

The default commands use committed inputs. Add `--links` to the validator for an online check of external README links. The portrait and topology generators accept `--braille PATH` for a monochrome text study. The black-hole and topology renderers accept `--poster` for a quick static render.

| File or directory | Purpose |
| --- | --- |
| `config/theme.json` | Event Horizon Spectrum, type stacks, terminal dimensions and motion timings |
| `config/optics.json` | Camera, sampling, frame sizes and loop timing |
| `config/projects.json` | Reviewed project names, repository links, status, results and pinned evidence |
| `config/profile.json` | Identity, portfolio link and package inventory |
| `scripts/project_data/` | Reduced layout geometry, archived observations and layout attribution |
| `data/` | Last successful market and GitHub observations with UTC timestamps |
| `assets/` | Delivered artwork, including still alternatives beside each animation |
| `archive/` | Original README and first-generation portrait workflow |

## The instruments

**Astrophysics.** A fourth-order Runge–Kutta integrator tabulates null orbits in spherical Schwarzschild geometry. Rays intersect thin disk layers to form primary and secondary disk images. Periodic plasma patterns, an asymmetric emission transfer and bloom give the rotating disk its appearance. The displayed inclination is an illustration parameter. A full Kerr metric, plasma dynamics and radiative transfer are outside the model.

**Identity.** The original 460 × 460 illustrated GitHub avatar matches the repository image byte-for-byte. Bilateral smoothing, local contrast, gamma correction and serpentine Floyd–Steinberg diffusion quantize its luminance. A 136-sample grid maps the resulting levels to round, subpixel-positioned vector dots. Its reconstruction settles after two seconds. The original GitHub image has SHA-256 `f36d6240ea7bf07c8a9999bb5db00f08405eafd384933e517622a6c62d4f2550`. [Avatar source](https://avatars.githubusercontent.com/u/308704130?v=4)

**Hardware.** The MORPH generator projects top-cell routing-density maps from four GDS layers into a stack. The per-layer texture comes from the routed design. Layer spacing and moving signals explain the architecture. The published M6 verification figures and the later layout artifact have separate evidence links. To regenerate the compact maps, pass the downloaded `tt_submission` ZIP to `scripts/extract_morph_layout.py`. The extractor checks the GDS SHA-256. The extracted material carries the upstream Apache 2.0 license. [CI artifact](https://github.com/Vlastimir0500/MORPH/actions/runs/44727701671) · [License](../scripts/project_data/MORPH-LICENSE.txt)

**Project figures.** The Adaptive-DRST figure plots archived error and risk ranks. Q-CyberSelect compares feature-selection methods on the same split. Prompt Shield diagrams the documented screening pipeline. The Hawkes panel reconstructs candles and imbalance from archived trades and order-book updates. Its intensity kernel is illustrative. The tail and Greeks exhibits distinguish explanatory models from published observations. Each module links its evidence in the README. To re-extract project observations from pinned sources, run `python scripts/extract_project_data.py`.

**Mathematics.** A perspective-projected Möbius strip shares the plate with a Klein immersion, a 4D cube projection, a numerically integrated Lorenz trajectory, a power-eight Mandelbulb, Poincaré disk geodesics and a Flamm embedding. The atlas and optical scene use an indexed color palette for GIF delivery.

## Data and updates

The six EUR pairs come from the ECB’s daily reference series. Each percentage compares two consecutive published observations. Sparklines show up to twenty reference dates. The ECB publishes on working days. A successful fetch can still flag old observations as stale. Dates in the files remain authoritative between refreshes. [ECB data](https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml) · [ECB reuse terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html)

GitHub supplies the public repository list, primary languages, received stars, forks, latest default-branch commits and published releases. The committed initial calendar comes from GitHub’s public contribution table. Scheduled updates query the GitHub GraphQL contribution calendar with the Actions token. The calendar follows GitHub’s contribution rules. Primary-language bars count repositories. Recent commit headlines can include work by contributors other than the profile owner. [GraphQL contribution collection](https://docs.github.com/en/graphql/reference/objects#contributionscollection)

| Workflow | UTC schedule | Refresh |
| --- | --- | --- |
| `update-markets.yml` | 16:43 Monday–Friday | ECB cache, ticker, market chart and dependent README assets |
| `update-research.yml` | 06:23 Monday, Wednesday and Friday | GitHub cache, calendar, feed and dependent README assets |
| `validate-profile.yml` | Push, pull request, manual | Tests, asset validation and an offline rebuild of the lightweight outputs |

A failed fetch retains the last good observation time and marks the cache stale. Retries respect short quota waits. The two writers share a concurrency group per branch and commit only changed outputs. The manual refresh entry points are `python scripts/generate_ticker.py --refresh` and `python scripts/generate_activity.py --refresh`. The latter reads `GITHUB_TOKEN` from the environment. GitHub schedules workflows from the default branch. The local review branch can be used to inspect every generated file before publication.

## Presentation and recovery

The profile uses local SVG image documents, native GIFs, Markdown links and responsive `picture` elements. The small-screen sources rearrange the identity and dashboard panels. The static alternatives honor the reduced-motion media query where the GitHub client supports it. Browsers without SVG animation support use the underlying SVG drawing. Commands and initialization messages are presentation sequences. All scientific computation happens during asset generation.

The Arch Linux mark uses the official symbol outline from the standard scalable logo. Arch Linux retains its trademark. [Official artwork](https://archlinux.org/art/) · [Trademark policy](https://terms.archlinux.org/docs/trademark-policy/)

The original README is available in [the backup](../archive/README.pre-terminal.md) and at Git commit `576136a6e2de818158cf0bf9309cf4f4ebf95021`. The original banner, avatar, ASCII portrait and Fastfetch assets remain in the repository. The previous scheduled ASCII workflow is archived. Its unpinned Pillow installation, action tags, external auto-commit action, third-party typing animation, Shields badges, two statistics services and visitor counter belonged to the earlier design.

Seven featured modules have publicly accessible evidence. The review excluded RETECO because the public repository inventory contained no matching project. The profile links the owner’s verified GitHub Pages portfolio. The old Discord invite could not be verified. Current workstation specifications and private activity figures were unavailable.
