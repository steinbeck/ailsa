First release under the name AILSA (AI + LSD + Agents): package version 0.1.0, milestone v11.0 (both tags mark the same commit).

AILSA is an AI-agent system for computer-assisted structure elucidation of organic natural products from NMR data, built on the LSD solver by Jean-Marc Nuzillard.

## Added

- The `ailsa` package and command-line interface (`--format json` on the analysis commands).
- The CASE agent-team skill (version 0.3.2): `/ailsa:*` commands and five `ailsa-*` agents, installed with `ailsa skill install ailsa`; the lean skill `ailsa-lite` (version 0.3.2).
- The run record (`ailsa run ...`, `ailsa-hook`) and `ailsa parity check`.
- NUS reconstruction (`ailsa nus`) and JCAMP-DX input (`ailsa jcamp`).
- `ailsa database download` for the pre-built reference database ([DOI 10.6084/m9.figshare.31073554](https://doi.org/10.6084/m9.figshare.31073554)); sources, licences and credits are in the [README](https://github.com/steinbeck/ailsa/blob/master/README.md#license--citation).
- 13C shift prediction and ranking with shiftpred 1.2.0.
- The blind evaluation in [docs/BENCHMARK.md](https://github.com/steinbeck/ailsa/blob/master/docs/BENCHMARK.md): 182 of 256 datasets (71.1 %) with the correct structure at rank 1, 193 (75.4 %) within the top 10.

## Requirements

Python 3.10 or newer; LSD installed separately.

## Installation

See the [Installation section of the README](https://github.com/steinbeck/ailsa/blob/master/README.md#installation).

Full history: [CHANGELOG.md](https://github.com/steinbeck/ailsa/blob/master/CHANGELOG.md).
