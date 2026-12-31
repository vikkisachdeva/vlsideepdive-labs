# vlsideepdive Labs

Free Verilog/SystemVerilog simulator that runs entirely in the browser, served at https://vlsideepdive.com.

- Simulator: [Icarus Verilog 12.0](https://github.com/steveicarus/iverilog) (GPL-2.0), compiled to WebAssembly with WASI SDK 25. Changes: `icarus-wasm.patch`, `static_dl.c`.
- Browser WASI runtime: [browser_wasi_shim](https://github.com/bjorn3/browser_wasi_shim) (MIT/Apache-2.0).
- Editor: CodeMirror 5 (MIT).

See `licenses.html` for details.

## STA Lab (`/sta/`)

Static timing analysis in the browser with [OpenSTA](https://github.com/parallaxsw/OpenSTA) (GPL-3.0), compiled to WebAssembly together with Tcl 8.6, CUDD, zlib and an exception-enabled LLVM libc++. Example libraries: SkyWater SKY130 HD (Apache-2.0) and ASAP7 (BSD-3-Clause). See `sta/licenses.html`.

## Layout

- `/` – labs home page (cards generated from `labs.js`)
- `/verilog/` – Verilog simulator (Icarus Verilog)
- `/sta/` – STA lab (OpenSTA)
- `/tips/` – Vikas Sachdeva's tips: edit `tips/tips.md` to add tips (instructions at the top of that file)

## SoC & AXI labs (`/soc/`)

18 labs for the SoC Architecture & AXI course (memory map, boot, AHB-Lite, UART, NVIC, AXI handshakes, bursts, WSTRB, IDs, arbiter, AXI-Lite, mini-SoC). Source: `tools/soc/g_*.py`. `python3 tools/soc/inject.py .` writes them into `verilog/app.js` (page `data-lab="soc"`, run on the /dv/ simulator), `python3 tools/soc/integrate.py .` updates indexes and cache hashes, `node tools/soc/check.js` (site on :8765) checks every starter fails and every solution passes.

To add a new lab, put it in its own folder and add one entry to the `LABS` list in `labs.js`.

## RISC-V labs (`/rv/`)

46 labs for the RISC-V CPU Design & Verification course, in five tracks: ISA building blocks (fields, encoder, immediates, ALU, register file, branches, byte loads), assembly programs written with Verilog tasks and run on a real core, the single-cycle processor, multicycle and pipelined processors (FSM, forwarding, hazards), and verification (scoreboard, coverage, constrained-random, debug capstone). Lab ideas follow the structure of *Digital Design and Computer Architecture: RISC-V Edition* by Sarah Harris and David Harris (https://pages.hmc.edu/harris/ddca/ddcarv.html); every design, program and testbench is our own. Source: `tools/rv/` (`rvlib.py` assembler + reference ISS that produces the expected values, `cores.py` the RTL, `tbgen.py` testbench generator, `g_*.py` the labs). Check locally with `python3 tools/rv/labcheck.py` (needs `iverilog`); put them in the site with `python3 tools/rv/inject.py .` (after `tools/soc/inject.py`) and `python3 tools/rv/integrate.py .`; browser check `node tools/rv/check.js`. Videos for each track are in `rv/videos.txt`: add the RISC-V design and verification series (P1 to P4) there as they publish.

## Low power (UPF) labs: `/lp/`

36 labs for the video "Complete Zero to Hero on Low Power Design & Verification with UPF" in five tracks:
static checks (11), simulation checks (8), architecture & PPA (7), power-saving techniques (8), and a capstone plus a 12-question self-check quiz.
- `lp/engine.js`: UPF reader, static LP checker (isolation, clamp, level shifters, control domains, PST, retention, netlist cells), power-aware simulation rewrite for Icarus (corruption, isolation, retention, `LP ERROR` run-time checks), VCD toggle power estimate, and the PPA models.
- `lp/app.js` + `lp/index.html`: the page; it runs Icarus through `/verilog/worker.js`.
- Lab sources: `tools/lp/g_*.py`. `python3 tools/lp/build.py` writes `lp/labs-data.js`.
- `node tools/lp/check.js [--power-json]` (site on :8765) checks every starter fails and every solution passes; `--power-json` refreshes the power baselines in `tools/lp/power.json` (rebuild after).
- `python3 tools/lp/integrate.py` refreshes the cache-busting hashes after any change.


The RISC-V page also has an RTL writing group (`g_hdl.py`, 18 labs: fix and write-it-yourself Verilog blocks) and four more assembly labs (byte swap, function call, sort function, recursive factorial). Twelve more "Write the RISC-V RTL" labs (`g_rtl.py`: empty module, you write it) are in the same page; there is one RISC-V card on the home page (58 labs). The home-page leaderboard was removed and `/leaderboard/` redirects to `/`.
