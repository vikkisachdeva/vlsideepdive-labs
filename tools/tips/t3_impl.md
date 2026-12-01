## Read the cell report: area by cell type
Topic: Synthesis
Labs: syn-mux, syn-adder, synth

After synthesis, `stat` lists every cell type and its count. A 2:1 mux should map to one MUX2 cell or a couple of NAND/AOI cells; if you see flip-flops in a combinational block, something went wrong. Comparing the cell report before and after a change is the fastest way to see what your RTL edit really did.

## Synthesis builds what you write: + is an adder, * is a multiplier
Topic: Synthesis
Labs: syn-adder, syn-alu, l29-rca

Every operator becomes hardware. An ALU with `a + b`, `a - b` and a compare may get three separate adders unless you share one (resource sharing) or write it as one adder with an inverted B input. Look at the gate-level diagram: it shows what each line of RTL cost.

## A counter is flops plus an incrementer
Topic: Synthesis
Labs: syn-counter, p4-cnt

A 4-bit counter synthesises to 4 flip-flops and a small incrementer (a half-adder chain). Reset, load and enable add muxes in front of the D pins. If your counter has more flops than bits, look for a signal you registered by accident.

## Big designs: check hierarchy, flops and the worst path first
Topic: Synthesis
Labs: syn-ibex, ws-lab15

On a full core like ibex, start with the summary: number of flops (does it match what the RTL should have?), area per module, and any latches or black boxes. Unexpected black boxes mean a missing file; a big drop in flops means logic was optimized away because an output was unconnected.

## A latch in the synthesis report is usually a bug
Topic: Synthesis
Labs: syn-alu, syn-mux, p2-mux4, s05-alu

If the report lists latch cells (DLATCH, $_DLATCH_) and you wrote no latch on purpose, a combinational always block has a path that does not assign an output. Find it, add a default assignment, and re-run.

## Know your clock domains before you check CDC
Topic: CDC
Labs: cdc-clocks, sdc-c5, sdc-c16

A CDC tool needs to know which clocks are asynchronous, which are related (divided or generated from the same source) and which are the same domain. Get this wrong and you get thousands of false violations, or worse, miss the real ones. Start every CDC run by reviewing the clock and domain report.

## Metastability does not go away; MTBF makes it rare
Topic: CDC
Labs: cdc-find, x-consolidate, cdc-fix

A flop sampling a changing input can hang between 0 and 1. A second flop gives it one more clock period to resolve, and MTBF grows exponentially with that time. That is why we use two (or three, at high frequency) flops back to back, with nothing between them, placed close together.

## Pulses need a pulse synchronizer
Topic: CDC
Labs: cdc-pulse, x-mcp

A single-cycle pulse from a fast clock can fall between two edges of a slow clock and vanish. Convert it to a toggle (level change) in the source domain, synchronize the toggle, and make a pulse again with an XOR edge detector in the destination. Pulses must be spaced by at least a few destination cycles.

## Buses cross with a qualifier, not a synchronizer per bit
Topic: CDC
Labs: cdc-bus, x-mcp, cdc-fix

Synchronising each bit of a bus separately lets bits arrive in different cycles, so the destination can see a value that never existed. Hold the bus stable, send one enable (or toggle) through a synchronizer, and capture the bus when the synchronized enable arrives. This is the MCP formulation; add an acknowledge to know when the next value may be sent.

## Closed-loop handshakes are safe and slow
Topic: CDC
Labs: cdc-handshake, sva-a6

req crosses to the destination, ack comes back to the source: each crossing costs two to three cycles of the receiving clock, so a full four-phase handshake costs around 8 to 10 cycles per transfer. Use it for control and low-rate data; use an async FIFO when you need throughput.

## Async FIFOs are the high-throughput crossing
Topic: CDC
Labs: cdc-fifo, x-fifo, p4-afifo

When data crosses every cycle, only a FIFO keeps up: data goes through a dual-port memory, and only the Gray-coded pointers cross through synchronizers. Partition the FIFO so each flop clearly belongs to one domain; most FIFO CDC violations are a write-domain signal used in the read domain by accident.

## CDC assertions: stable data, spaced pulses, one-bit Gray changes
Topic: CDC
Labs: cdc-assert, x-gray

Structural CDC checks see synchronizers; they cannot see whether the protocol around them is respected. Add assertions: the bus is stable while the enable crosses, pulses are far enough apart, and a Gray pointer changes at most one bit per cycle. Simulation then catches protocol misuse that the CDC tool waived.

## Gray counters: increment in binary, register in Gray
Topic: CDC
Labs: x-gray, l16-gray

Convert Gray to binary, add one, convert back, and register the Gray value. Never synchronize a binary counter: when it goes from 0111 to 1000 all four bits change, and the destination can sample any mix of old and new bits.

## Gate-level simulation: the first synchronizer flop will go X
Topic: CDC
Labs: x-gls-sdf

With SDF timing checks, the first flop of a synchronizer will see setup/hold violations, by design, and will go X. That X then spreads through the design. Turn off the timing check (or X propagation) for that one flop, not for the whole design, and keep the checks everywhere else.

## Reconvergence: two synchronized signals can arrive a cycle apart
Topic: CDC
Labs: x-recon, x-recon-fix

Two control bits that are synchronized separately and then used together may arrive in different cycles, so the logic sees a combination that never existed in the source. Do not waive it. Send one control signal across and derive the others from it in the destination, or treat the group as data qualified by one enable.

## Consolidate synchronizers in one cell
Topic: CDC
Labs: x-consolidate, cdc-fix

Use one synchronizer module from your library everywhere. CDC tools recognise it, layout keeps its flops together, gate-level simulation can disable its first-flop checks in one place, and you can swap in a three-flop version later. Hand-written flop pairs scattered in the RTL are hard to find and easy to break.

## Setup fails? Check the period before you fix the path
Topic: STA
Labs: violation, sdc-c18, ws-lab3, ws-lab12, ws-lab1

Setup slack = period + capture clock latency - launch clock latency - data delay - setup time - uncertainty. Before fixing a failing path, confirm the period is the one the spec asks for and that the path really is single-cycle. Then look at the logic depth: how many gates fit in one clock is a design decision.

## Compute one path by hand before you trust the report
Topic: STA
Labs: ws-lab3, ws-lab8, ws-lab12, basic

Take the worst path and add up the arrival time yourself: clock latency, clock-to-Q, each cell and net delay. Then compute the required time. When your number matches the tool's, you understand every line of the report, and the next unusual report will not scare you.

## Input and output delays describe the world outside the block
Topic: Constraints
Labs: io, sdc-c13, sdc-c19

set_input_delay is how much of the clock period the outside world already used before the data reaches your input; set_output_delay is how much the outside world needs after your output. Derive them from the datasheet (clock-to-out, setup, board delay) or the budget at the top level, not by guessing.

## Use a virtual clock for I/O
Topic: Constraints
Labs: sdc-c13, sdc-c19

The external device's clock does not enter your chip, so define it as a virtual clock (`create_clock -name vclk -period 10`) and reference it in the I/O delays. Its latency can then differ from your internal clock tree, which is exactly the real situation.

## OCV derates and CRPR go together
Topic: STA
Labs: ocv, ws-lab4, so-s6, ws-lab11

On-chip variation makes the launch clock path slow and the capture path fast (for setup), which is pessimistic for the part of the clock tree both paths share: one buffer cannot be slow and fast at the same time. CRPR (clock reconvergence pessimism removal) gives that pessimism back. Always enable it when you use derates.

## Setup at the slow corner, hold at the fast corner
Topic: STA
Labs: corners, ws-lab11, so-s9, pd-s1

Setup is worst when cells are slow (slow process, low voltage, and high temperature, or low temperature in advanced nodes with temperature inversion). Hold is worst when data is fast. Signoff checks every mode at every relevant corner; a design that only passes at typical is not done.

## Wires matter: SPEF changes the answer
Topic: STA
Labs: spef, ws-lab2, pd-s1, pd-r3

Before routing, STA estimates wires from wire-load models or placement; after routing, SPEF gives the real resistance and capacitance. Long nets add delay and degrade slew, which slows the next cell too. Expect slack to move between pre-route and post-route STA, and keep margin for it.

## Power reports: switching, internal, leakage
Topic: STA
Labs: gcd

Switching power depends on activity and the capacitance you drive; internal power is inside the cells; leakage is there even when nothing toggles. A power number without its activity assumption is meaningless, so check what toggle rate was used. Clock nets often switch the most and are a big share of dynamic power.

## Clock gating checks: the enable must be stable while the clock is high
Topic: STA
Labs: ws-lab6, ver-v7, ver-v8, iq-clk-switch

When a clock passes through an AND gate, the enable must not change while the clock is high, or you chop the clock pulse. STA infers a clock gating check on that gate: setup before the rising edge and hold after the falling edge. Integrated clock-gating cells (latch + AND) meet this by construction.

## Recovery and removal: setup and hold for asynchronous pins
Topic: STA
Labs: ws-lab7, cdc-reset

Asserting an asynchronous reset is not timed, but releasing it is: the release must not be too close to the clock edge, or some flops leave reset one cycle later than others. Recovery is like setup and removal is like hold. A reset synchronizer makes the release synchronous so these checks can be met.

## Fix setup first, then hold, and re-check both
Topic: STA
Labs: ws-lab5, so-s8, pd-s4, pd-c3

Upsizing, Vt swaps and buffering for setup speed paths up, which can create hold violations. Fixing hold adds delay, which can create setup violations on shared paths. Work setup, then hold, then run full STA again on every corner. Each ECO step has a different cost in area and leakage.

## Each mode has its own SDC
Topic: Constraints
Labs: ws-lab10, sdc-c11

Functional, test (scan shift and capture) and low-power modes have different clocks and exceptions. Analyse each mode, or merge them into one SDC only when you can prove the merged constraints are not looser than each mode. A mode merge that drops a clock relationship hides real paths.

## Half-cycle paths get half the time
Topic: STA
Labs: ws-lab14, sdc-c8

A path from a rising-edge flop to a falling-edge flop has half a period for setup, and its hold check moves too. These paths appear with negative-edge flops, DDR interfaces and some clock gating. Make sure they are intended, and false-path the edge combinations that are not real.

## Big designs: group paths and read the summary first
Topic: STA
Labs: ws-lab15, so-s1, so-s5

On a real core, start with the WNS/TNS per clock group and the count of violating endpoints, not the first path. Group I/O paths separately from reg-to-reg paths so one bad port does not hide the core's timing. Then query the design: report_checks -through, -from, -to.

## Generated clocks: define them at the source pin
Topic: Constraints
Labs: sdc-c3, sdc-c4, so-s3, p4-div2

`create_generated_clock -source [get_pins div_reg/CK] -divide_by 2 [get_pins div_reg/Q]`. The source must be the master clock's pin, and the generated clock is defined where it is created. Then latency through the divider is propagated correctly, and the relationship to the master is known to STA.

## A clock mux: two clocks on one pin
Topic: Constraints
Labs: sdc-c2, ver-v9, ver-v10, ver-v11, ver-v12, iq-clk-switch

After a clock mux both clocks propagate to the same flops. If only one is active at a time, tell STA: set_clock_groups -logically_exclusive (both exist, but not on these paths at once) or -physically_exclusive (they never coexist). Choose wrong and a real crossing disappears from the analysis; the Verify labs show it in simulation.

## Asynchronous clock groups cut every path between them
Topic: Constraints
Labs: sdc-c5, sdc-c16, cdc-clocks

set_clock_groups -asynchronous tells STA not to time any path between the groups. That is correct only if every such path has a proper CDC structure. Pair it with a CDC check; the constraint removes the timing check, the synchronizer must remove the risk.

## Clock sense: stop a clock where it should not go
Topic: Constraints
Labs: sdc-c6

When a clock reaches a pin through logic where it should not be treated as a clock (or with only one polarity), set_sense (set_clock_sense) stops or restricts it. Use it after clock muxes and XOR-based clock logic to remove impossible timing paths.

## False paths: -through is the most dangerous option
Topic: Constraints
Labs: sdc-c7, exceptions

`-from` and `-to` name exact start and end points. `-through` matches every path through a pin, including ones you did not think of. Keep false paths as narrow as possible and check how many paths each exception removes. An exception that removes far more than you expected is hiding something.

## Multicycle -start or -end: count cycles of the right clock
Topic: Constraints
Labs: sdc-c9, ver-v3, ver-v4, ver-v5, ver-v6, ws-lab13

For a slow-to-fast path the multiplier counts destination (end) clock cycles, so use -end, the default for setup; for fast-to-slow count source cycles with -start. Getting it wrong moves the check by whole cycles of the wrong clock. Then add the hold adjustment, and check in simulation that the design really holds the data that long.

## Exception priority: the most specific one wins
Topic: Constraints
Labs: sdc-c10

When two exceptions match a path, a false path beats set_max_delay/set_min_delay, which beats a multicycle path; within one type, -from beats -to beats -through. Rather than relying on the rules, avoid overlapping exceptions. If they overlap, report_exceptions or a path report shows which one won.

## Promoting IP constraints: keep their clocks and exceptions
Topic: Constraints
Labs: sdc-c12

An IP block's SDC is written for the IP's ports. At the top level, its clocks become generated clocks or are replaced by top-level clocks, and its exceptions must be re-targeted to the hierarchical pins. Check that every exception still matches the same number of paths after promotion.

## Driving cells, loads and design rules
Topic: Constraints
Labs: sdc-c14

Without set_driving_cell, inputs are driven by an ideal source and look infinitely strong; without set_load, outputs drive nothing. Both make timing optimistic. Set max_transition, max_capacitance and max_fanout so the tools fix slow slews before they turn into timing and reliability problems.

## Before CTS: estimate latency, uncertainty and transition
Topic: Constraints
Labs: sdc-c15, ocv, pd-c1

Before the clock tree exists, set_clock_latency estimates insertion delay, set_clock_uncertainty covers jitter plus expected skew, and set_clock_transition gives a realistic clock slew. After CTS, switch to propagated clocks and reduce the uncertainty to jitter plus margin.

## Write an SDC in the same order every time
Topic: Constraints
Labs: sdc-c17, sdc-c21

Clocks, generated clocks, clock latency/uncertainty/transition, clock groups, I/O delays, driving cells and loads, design rules, then exceptions last. Then run check_setup. A fixed order makes reviews fast and keeps you from writing an exception before the clock it refers to exists.

## A multicycle path is a promise the design must keep
Topic: Constraints
Labs: ver-v1, ver-v2, ver-v7, ver-v8

The SDC says the data has two cycles; the RTL must guarantee it, usually with an enable that loads the destination every other cycle. Write an assertion for that guarantee. If the design ever captures on consecutive cycles (a burst mode, a new feature), the constraint becomes a silicon bug, and only simulation will tell you.

## Latches borrow time from the next stage
Topic: STA
Labs: so-s7

A latch is transparent for half a cycle, so data that arrives late can pass through and use time from the next stage. STA reports this as time borrowing. It helps meet timing on long paths, but the borrowed time must be paid back, so check the path out of the latch too.

## The whole flow on one design first
Topic: Physical design
Labs: pd-b0, pd-b1, pd-proj

Run synthesis, floorplan, placement, CTS, routing and signoff once on a small block before tuning anything. You learn which inputs each step needs (LEF, Liberty, SDC, tech files) and what each one produces. Most flow problems are a wrong or missing input, not a bad setting.

## Technology, cells and libraries: LEF for shape, Liberty for timing
Topic: Physical design
Labs: pd-b1

The tech LEF describes layers and rules, the cell LEF describes each cell's size and pins, Liberty (.lib) gives timing and power per corner. Mixing libraries from different corners or versions gives results that look fine and are wrong. Check that the corner names match your STA setup.

## Utilization: start around 50 to 70%
Topic: Physical design
Labs: pd-f1, pd-f5

Cells need room for buffers, clock tree and routing. Too high a utilization and placement cannot legalise or routing congests; too low and wires are long. The "bad floorplan" lab shows what too little area looks like: overflow and failed routing.

## Pins go near the logic that uses them
Topic: Physical design
Labs: pd-f2

Pin placement sets the direction of every I/O path. Put pins on the side facing the block they connect to at the top level, group bus bits together, and keep clocks away from noisy signals. A bad pin order shows up as long I/O wires and crossing nets.

## Macros on the edges, with halos
Topic: Physical design
Labs: pd-f3

Place RAMs and other macros along the die edges, pins facing the core, so the standard cells get one large contiguous area. A halo (keep-out) around each macro stops cells from crowding its pins. Macros in the middle of the die split the routing and the placement.

## Power planning: straps, rings and IR drop
Topic: Physical design
Labs: pd-f4, pd-s2

Every cell needs a solid VDD and VSS. Rings around the core, straps across it and rails on each row distribute the current. Too few straps and IR drop slows cells down (or breaks them). Plan the grid before placement, because adding straps later steals routing tracks.

## Placement density: spread cells before they congest
Topic: Physical design
Labs: pd-p1, pd-p3

Global placement minimizes wire length subject to a target density. A high target packs cells tightly and shortens wires but congests routing; a low target spreads them. Look at the density map and the congestion estimate together, not wire length alone.

## Timing-driven placement and design repair
Topic: Physical design
Labs: pd-p2

After placement, repair_design fixes slew, capacitance and fanout violations with buffers and resizing, and timing-driven placement pulls critical cells closer. Run STA after each step; a large slack change means wires are dominating, and the floorplan may be the real problem.

## Congestion: pad the cells, not the die
Topic: Physical design
Labs: pd-p3, pd-r1

When a region congests, cell padding or a lower local density gives routing space where it is needed, without growing the whole die. The global routing congestion map shows where: fix the hotspot, not the average.

## Blockages: hard keeps cells out, soft only during placement
Topic: Physical design
Labs: pd-p4, pd-f3

A hard placement blockage keeps all standard cells out of an area (over a macro edge or a sensitive analog area). A soft blockage keeps them out during global placement but allows buffers during optimization. Partial blockages limit density instead of forbidding it.

## CTS: balance skew without blowing up latency
Topic: Physical design
Labs: pd-c1, pd-c2, sdc-c15

The clock tree drives every flop with balanced arrival times. Lower skew needs more buffers and more power; longer latency adds more on-chip variation. Read the CTS report: skew, latency, buffer count and the worst clock slew.

## Fix hold after CTS, with the real clock tree
Topic: Physical design
Labs: pd-c3, ws-lab8, basic

Before CTS, ideal clocks hide skew, so hold numbers mean little. After CTS, propagate the clocks and fix hold by inserting delay cells on the short data paths. Check setup afterwards: hold buffers can land on paths that are also critical for setup.

## Global routing first, detailed routing second
Topic: Physical design
Labs: pd-r1, pd-r2

Global routing assigns nets to routing regions and shows overflow; detailed routing draws real wires and vias and must meet every spacing and width rule. If global routing overflows, detailed routing will leave DRC violations or opens. Fix congestion before detailed routing, not after.

## Fillers, antennas and extraction finish the layout
Topic: Physical design
Labs: pd-r3, pd-s3

Filler cells complete the rows and the well connection. Antenna rules protect gate oxide from charge collected by long wires during manufacturing; fix them with diodes or layer jumps. Then extract parasitics into SPEF for signoff STA.

## Signoff STA uses extracted parasitics
Topic: Physical design
Labs: pd-s1, spef, corners

Post-route STA with SPEF is the real timing. Compare it with pre-route numbers: big differences point to long nets, detours around congestion or weak drivers. Run every corner, and check slew and capacitance violations as well as slack.

## Physical verification: DRC, LVS and antenna
Topic: Physical design
Labs: pd-s3

DRC checks the layout against manufacturing rules, LVS (or connectivity) checks that the layout matches the netlist, and antenna checks protect the transistors. A chip with timing closed but DRC errors cannot be manufactured; a chip with LVS errors does not do what you designed.

## ECO after route: small, local, then re-check everything
Topic: Physical design
Labs: pd-s4, ws-lab5, so-s8

After routing, fix the remaining violations with minimal changes: resize a cell, swap Vt, add a buffer in existing space. Each change needs incremental routing, extraction and STA. Big ECOs disturb the routing and can create new violations elsewhere.

## A RISC-V core end to end
Topic: Physical design
Labs: pd-proj, syn-ibex, ws-lab15

On a whole core every issue shows up at once: the floorplan must fit the register file, the clock tree is large, and a few long paths through the ALU set the frequency. Keep a table of WNS, TNS, area, utilization and DRC count after each step, so you see which step caused a problem.

## Decode regions on size-aligned boundaries
Topic: SoC
Labs: soc-memmap, soc-overlap, iq-cache-addr

A 4 KB peripheral at 0x4000_1000 is selected by comparing haddr[31:12] with 0x40001. Aligning every region to its size keeps the decoder a simple compare of upper bits. Write the memory map as a table first, and generate the decoder and the C header from that same table.

## Every address needs a slave: add a default slave
Topic: SoC
Labs: soc-overlap, soc-mini

An access to an unmapped address must still finish, or the CPU hangs. The default slave answers with an ERROR response, and software gets a bus fault it can debug. Check that the regions do not overlap: two slaves answering one address corrupt the read data.

## Cortex-M boot: SP from word 0, PC from word 1
Topic: SoC
Labs: soc-boot

After reset the core reads the initial stack pointer from VTOR + 0 and the reset handler address from VTOR + 4. Bit 0 of the handler address is the Thumb bit; the PC uses the address with bit 0 cleared. When a new chip does not boot, check the vector table address and these two words first.

## AHB is pipelined: address now, data next cycle
Topic: SoC
Labs: soc-ahb-phase, soc-ahb-wait

The address and control of transfer N are on the bus while the data of transfer N-1 is. A slave registers HADDR, HWRITE and HTRANS in the address phase and uses them in the data phase. Writing with the current HADDR and HWDATA pairs each address with the previous transfer's data.

## HREADY stretches the data phase
Topic: SoC
Labs: soc-ahb-wait, soc-ahb-phase

A slow slave drives HREADYOUT low in its data phase for as many wait states as it needs. The interconnect sends it back as HREADY to all masters and slaves, and the next address phase is only accepted when HREADY is high. Slaves capture the address phase only when HREADY is high, too.

## UART baud error: about 2% per side is the limit
Topic: SoC
Labs: soc-uart-baud, s12-uart

The receiver samples mid-bit and resynchronises on each start bit, so over a 10-bit frame the accumulated error must stay under half a bit, shared between transmitter and receiver: keep each side within about 2%. Divider = round(clock / baud): 434 at 50 MHz and 115200 baud, an error of 0.01%.

## NVIC priority: lower number, higher priority
Topic: SoC
Labs: soc-nvic-prio, iq-intc

On Cortex-M, priority 0 is the most urgent; on a tie the lower exception number wins. Priorities can also be split into group priority (which can pre-empt) and sub-priority (which only orders pending interrupts). When an interrupt never runs, check its enable, its priority and BASEPRI/PRIMASK.

## Clear interrupt status by writing 1
Topic: SoC
Labs: soc-irq-pending, soc-mini

Peripheral status bits are usually write-1-to-clear: writing 1 clears the bit and writing 0 leaves it, so software can clear one event without a read-modify-write race. If the handler does not clear the status, the interrupt fires again as soon as the handler returns.

## VALID never waits for READY
Topic: AXI
Labs: soc-axi-deadlock, sva-p1

The AXI rule: a source must assert VALID when it has data, without waiting for READY; a destination may wait for VALID before asserting READY. If both waited for each other, the channel would deadlock. A transfer happens on a clock edge where both are high.

## Once VALID is high, hold it and the payload
Topic: AXI
Labs: soc-axi-stable, soc-axi-deadlock, sva-p1

After asserting VALID, the source must keep VALID high and the data unchanged until the handshake. The standard RTL pattern loads a new beat only when `!valid || ready`. Bind a $stable assertion to every VALID/READY interface in your design.

## Register slices: a skid buffer keeps throughput
Topic: AXI
Labs: soc-axi-skid

A register slice breaks long paths on an AXI channel. Registering READY makes it one cycle late, so one extra beat can arrive after the receiver stalls; the skid register holds it. Two entries give full throughput with no combinational path between the input and output READY.

## WRAP bursts start at the critical word
Topic: AXI
Labs: soc-axi-burst, iq-dm-cache

A cache miss fetches the whole line but needs one word first. A WRAP burst starts at that word and wraps at the line boundary, so the CPU restarts early. Also remember the AXI rule that INCR bursts must not cross a 4 KB boundary.

## WSTRB marks the byte lanes
Topic: AXI
Labs: soc-axi-wstrb, soc-axil-regs

A narrow write uses the byte lanes of its address: a halfword to 0x06 on a 32-bit bus is lanes 2 and 3, WSTRB = 1100. The subordinate must update only the strobed bytes. A slave that ignores WSTRB breaks byte writes from C code, such as `*(uint8_t *)p = x`.

## Read and write channels are independent
Topic: AXI
Labs: soc-axi-rw

AW/W/B and AR/R are separate, so a subordinate can serve reads while a slow write is in flight. The manager orders a read after a write to the same address by waiting for the write response (B). A read path that waits for the write path costs latency for nothing.

## AXI IDs allow out-of-order responses
Topic: AXI
Labs: soc-axi-id, sva-p6, iq-ooo-scoreboard

Responses with the same ID return in order; responses with different IDs may be reordered by the interconnect or the subordinate. Managers, monitors and scoreboards match responses by ID. A scoreboard that assumes request order works until the first fast/slow subordinate pair.

## Round-robin stops starvation
Topic: AXI
Labs: soc-axi-arb, iq-rr-arbiter, sva-a4

Fixed priority is fine when high-priority traffic is bounded; when it is not, low-priority masters (often DMA) starve. Round-robin makes the last winner the lowest priority, so each requester waits for at most N-1 others. Prove it with a fairness assertion, not just a functional test.

## AXI-Lite: accept AW and W in any order
Topic: AXI
Labs: soc-axil-regs, soc-axi-rw

The write address and write data are separate channels: a manager may send either first. Latch each when its handshake happens, perform the write when you have both, then send B. Answer SLVERR for addresses with no register, so software sees its mistake.

## SoC bring-up: follow the bus, one block at a time
Topic: SoC
Labs: soc-mini, soc-memmap, soc-irq-pending

When firmware fails on a new SoC, trace one access at a time: the address the CPU issues, the select line the decoder raises, the data the slave returns. Most bring-up bugs are a wrong address decode, a slave using the wrong address bits, or a status bit that never clears.
