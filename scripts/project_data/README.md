# Research figure inputs

Run `python scripts/generate_projects.py` from the repository to rebuild all seven animated figures and their static counterparts offline. The renderer uses Python's standard library. The manifest pins every research source to its inspected commit.

## Physical layout

`morph-layout.json` contains area-density reductions of top-cell GDS drawing layers 8, 10, 30 and 50. The top cell is `tt_um_rattandeep_morph_v2`, with a boundary of 1724.160 × 710.640 µm. Each texture samples the top-level Manhattan wires and rectangles on a 400 × 165 grid. The figure projects these four planes and expands their vertical spacing. Standard-cell interiors and vias are outside the scope of this reduction.

Geometry comes from the `tt_submission` archive of MORPH engineering run 44727701671 at commit `1290ce43340776ee7572a82d46e6abbf18121240`. The extractor verifies the original GDS SHA-256 before writing. To reproduce the extraction, download that run's archive and execute `python scripts/extract_morph_layout.py path/to/tt_submission.zip`. GitHub controls artifact retention. The committed reduction remains sufficient after the upstream archive expires. The source distribution includes the Apache 2.0 license, reproduced in [MORPH-LICENSE.txt](MORPH-LICENSE.txt). The new color mapping, projection and composite were produced for this profile. [MORPH physical-design run](https://github.com/Vlastimir0500/MORPH/actions/runs/44727701671)

The Pulse Link lanes reproduce the eight edges in the project's digital self-test. The separate serial strip illustrates normalized UART, SPI and I²C timing. Clock cycles and fabricated-device measurements cannot be inferred from the serial strip.

## Experimental data

`observations.json` holds plotted values from immutable research sources. Run `python scripts/extract_project_data.py` with network access to regenerate it. Normal profile refreshes use the committed copy.

| Figure | Basis |
| --- | --- |
| Adaptive-DRST | Percentile ranks derived from the 140 secondary-effluent target predictions; reported coverage and mean errors. DANN and embedding views are conceptual. |
| Q-CyberSelect | All 42 predictors, the four selected predictors and locked held-out F1 scores from the project's final benchmark table. |
| Hawkes–OFI | Archived BTCUSDT capture 04. The reducer checks depth-update continuity, reconstructs the best quotes, then aggregates signed L1 OFI. Candles summarize trade prices in ten-second exchange-event bins. The buy intensity uses illustrative exponential decay with a 3 s time constant, jump 0.08 and baseline 0.4. It is not a fitted project estimate. |
| Tail index | Published window counts from the research README. The Student-t density and seeded Pareto threshold study illustrate the Hill method. |
| Monte Carlo Greeks | Cash-digital Delta RMSE from the 30-replicate summary. GBM paths and the separate volatility-smile study are synthetic. The smile does not enter the project's constant-volatility benchmark. |
| Prompt Shield | Defensive architecture described in the prototype README. Routing animation illustrates the design. |
