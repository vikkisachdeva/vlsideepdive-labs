<!--
HOW TO ADD A TIP
================
Edit this file on GitHub (open it and click the pencil icon), then click "Commit changes".
The tips page updates about a minute later.

Each tip starts with a line beginning "## " followed by the tip's title.
The next line can say "Topic: ..." to group tips (for example STA, CDC, Verification, Career).
Another line can say "Labs: ..." with lab ids separated by commas (for example
Labs: cdc-fix, cdc-bus). The tip then shows first in the "Vikas's tip" box of those labs,
and the tips page links to them. Lab ids are in /share-index.json (or the ?lab= in a lab's URL).
Write the tip underneath in plain text. Leave a blank line between paragraphs.
Optional formatting: **bold**, *italic*, `inline code`, [link text](https://example.com),
and code blocks between lines of three backticks (```).

Example of a tip (write yours below this comment block, not inside it):

## Always check your clock definitions first
Topic: STA

Before chasing a violation, run `report_clock_properties` and make sure every clock
has the period and waveform you expect.

Tips appear on the page in the order they are written here, newest first if you add new
ones at the top.
-->

## Check your constraints before you chase a violation
Topic: STA
Labs: so-s2, io, ws-lab1, sdc-c17, sdc-c21, ws-lab9

Many "timing problems" are really constraint problems: a missing clock, a port with no input or output delay, or a path nobody constrained. Before you start fixing paths, run:

```
report_clock_properties
check_setup -verbose
```

`check_setup` lists unconstrained endpoints and ports with missing delays. An unconstrained path always "passes", which is exactly why it is dangerous. Try it in the [STA lab](/sta/): the basic example flags the `out` port because it has no `set_output_delay`.

## Read a timing report from the bottom up
Topic: STA
Labs: basic, violation, ws-lab1, so-s5

Start with the last line: slack = data required time − data arrival time. Then walk up the arrival section and look for the stage with the biggest delay. Add `-fields {slew cap fanout}` to `report_checks` and you will usually see why: a weak driver, a long net or a high fanout shows up as a large slew on the next pin.

## Hold violations do not care about your clock frequency
Topic: STA
Labs: ws-lab8, basic, pd-c3, corners

Setup depends on the clock period; hold does not. Slowing the clock will never fix a hold violation, because hold compares data launched and captured on the same edge. Fix hold by adding delay on the data path (or by fixing clock skew), and always check hold with the clock tree in place (`set_propagated_clock`), since ideal clocks hide the skew that causes most real hold failures.

## Every multicycle path needs a matching hold adjustment
Topic: Constraints
Labs: exceptions, sdc-c9, sdc-c20, ws-lab13, ver-v1

`set_multicycle_path -setup 2` moves the setup check one cycle later, but it also moves the default hold check one cycle later, which is almost never what you want. Pair it with `-hold 1` so hold is checked at the original edge:

```
set_multicycle_path -setup 2 -from [get_cells r2] -to [get_cells r3]
set_multicycle_path -hold  1 -from [get_cells r2] -to [get_cells r3]
```

And write down why each false path and multicycle path is safe. An exception nobody can justify is a silicon bug waiting to happen.

## A two-flop synchronizer is for single bits only
Topic: CDC
Labs: cdc-fix, cdc-find, cdc-bus, cdc

Two flops in the destination domain are the right fix for one slowly changing control bit. They are the wrong fix for a bus: each bit can resolve on a different cycle, so the destination can see a value that never existed in the source. For multi-bit data use a handshake, a mux-recirculation scheme with a synchronized enable, or an asynchronous FIFO with Gray-coded pointers. See the synchronizer example in the [Verilog simulator](/verilog/).

## Assert resets asynchronously, release them synchronously
Topic: CDC
Labs: cdc-reset, p3-sync-async, vh-p3-sync-async, dv-2, ws-lab7

An asynchronous reset is fine to assert at any time, but releasing it close to a clock edge can make some flops leave reset a cycle later than others, or go metastable. Pass the reset de-assertion through a reset synchronizer in each clock domain it feeds, so every flop in that domain comes out of reset on the same clock edge.

## Non-blocking in clocked blocks, blocking in combinational blocks
Topic: Verilog
Labs: p3-dff, p4-sr5, s01-reg, p2-mux4

Use `<=` inside `always @(posedge clk)` and `=` inside `always @(*)`. Mixing them up creates simulation races that may not match the synthesised hardware. In combinational blocks, give every output a default value at the top of the block, or synthesis will infer a latch for any branch that does not assign it.

## Make every testbench check itself
Topic: Verification
Labs: p4-cnt-tb, vh-p4-cnt-tb, dv-4, s06-memtb

A testbench that only prints values relies on someone reading the waveform correctly every time. Compare the design's output against an expected value inside the testbench and finish with a clear PASS or FAIL line, so a regression run can tell you in one word whether anything broke. The ripple-carry adder example in the [Verilog simulator](/verilog/) checks all 512 input combinations this way.

## NAND and NOR are universal for a reason
Topic: Logic design
Labs: l02-nand, l03-nor, l01-gates, iq-universal

CMOS gives you inversion for free: a NAND or NOR is four transistors, while an AND is a NAND plus an inverter. That is why cell libraries are built around inverting gates. Remember the three building blocks: NOT is a NAND with its inputs tied, AND is NAND followed by NOT, and OR is a NAND of the inverted inputs (De Morgan). An XOR takes exactly four 2-input NANDs; count the gates in the lab and see if you can beat your first try.

## De Morgan: push the bubble through and flip the gate
Topic: Logic design
Labs: l05-demorgan, l04-sop-pos, l02-nand, l03-nor

~(a & b) = ~a | ~b and ~(a | b) = ~a & ~b. In practice: when an inversion bubble moves across a gate, AND becomes OR and OR becomes AND. Draw the circuit, push every bubble to the inputs or outputs, and a NAND-NAND circuit turns into plain AND-OR. Synthesis tools do exactly this when they map your logic to inverting cells.

## SOP from the 1s, POS from the 0s: pick the shorter one
Topic: Logic design
Labs: l04-sop-pos, l06-kmap

Sum of products lists the rows where the output is 1; product of sums lists the rows where it is 0. If a function is 1 on only a few rows, write the SOP; if it is 0 on only a few, write the POS and save terms. Both describe the same function, so check one against the other in the simulator: the truth tables must match row for row.

## Don't-cares are free logic: use them
Topic: Logic design
Labs: l07-dontcare, l06-kmap, l20-7seg, l19-bcdadd

A BCD digit never takes the values 10 to 15, so a BCD-to-7-segment decoder does not care what happens there. Mark those cells X on the K-map and include them in a group only when it makes the group bigger. Bigger groups mean fewer literals and fewer gates. In Verilog, a case default of 'x' gives the same freedom to synthesis.

## K-maps: groups of 1, 2, 4 or 8, and they wrap around
Topic: Logic design
Labs: l06-kmap, l07-dontcare

Groups must be powers of two and rectangular, and the map wraps left to right and top to bottom (the four corners of a 4-variable map are one group). Make every group as large as possible, use as few groups as you can, and every 1 must be covered at least once. If your simplified function fails the testbench, the usual cause is a wrong Gray order on the map axes: 00, 01, 11, 10.

## Parity is the XOR of all the bits
Topic: Logic design
Labs: l08-parity, iq-crc8, iq-popcount

Even parity bit = ^data (the reduction XOR). The checker XORs the data and the parity bit together: 0 means no error detected. Parity catches any odd number of flipped bits and misses every even number, which is why memories use ECC and links use CRC. A CRC is the same idea with a polynomial: XOR feedback in a shift register.

## A multiplexer is a truth table in hardware
Topic: Logic design
Labs: l12-mux-fn, l13-mux-demux, iq-xor3-mux4, iq-mux-tree, p2-mux2, vh-p2-mux2

Any function of n inputs fits on a 2^n:1 mux: put the inputs on the select lines and the truth-table column on the data inputs. To halve the mux, put n-1 inputs on the selects and feed each data input with 0, 1, the last variable or its inverse. This is the trick behind FPGA LUTs and most "build it from muxes" interview questions.

## A decoder plus OR gates implements any function
Topic: Logic design
Labs: l11-dec-fa, l14-dec38, p2-dec24, vh-p2-dec24

A decoder produces every minterm; OR the minterms where the function is 1. A full adder from a 3-to-8 decoder: sum = m1 + m2 + m4 + m7 and carry = m3 + m5 + m6 + m7. Use the enables on a 74138-style decoder to cascade two 3-to-8 decoders into a 4-to-16.

## A priority encoder needs a valid output
Topic: Logic design
Labs: l15-enc83, p2-enc42, p2-penc42, vh-p2-enc42, vh-p2-penc42

When no input is active, a plain encoder outputs 0, which looks exactly like "input 0 is active". Add a valid (or "any") output and check it in the testbench. Also decide which end wins: in a priority encoder the highest-index input usually has priority, and an if/else chain written in that order expresses it directly.

## Subtract by adding the two's complement
Topic: Logic design
Labs: l10-sub, l18-addsub, p2-alu, vh-p2-alu

A - B = A + ~B + 1. One adder does both: put an XOR on each B input controlled by a SUB signal and feed SUB into the carry-in. The carry-out of a subtraction means "no borrow"; the overflow flag for signed numbers is carry into the MSB XOR carry out of the MSB.

## BCD addition: add 6 when the sum passes 9
Topic: Logic design
Labs: l19-bcdadd, iq-bcd-x5

A 4-bit sum over 9 skips the six unused codes 10 to 15, so add 6 (0110) to correct it and generate the decimal carry. The correction is needed when the binary carry is 1 or when the sum is 10 to 15: C = K + Z8·Z4 + Z8·Z2. Test the boundary cases 9+0, 9+1 and 9+9+1.

## Ripple carry is simple, and slow
Topic: Logic design
Labs: l29-rca, p2-add4, s10-gen, vh-p2-add4, vh-d10-gen, syn-adder, adder

In a ripple-carry adder each bit waits for the carry from the bit below, so the delay grows linearly with the width. Write `a + b` in RTL and let synthesis choose: under a tight clock it builds a carry-lookahead or parallel-prefix adder, under a loose clock a ripple adder that saves area. Compare the cell counts in the synthesis lab.

## Compare from the most significant bit down
Topic: Logic design
Labs: l17-cmp2, l30-cmp4, p2-cmp4, vh-p2-cmp4, iq-compare

A > B is decided by the first bit, from the MSB, where they differ. Cascaded 7485 comparators pass "greater, equal, less" from the lower stage, and the lower stage only matters when all the upper bits are equal. In RTL just write `a > b`; build it by hand only when the lab or the interviewer asks.

## Gray code: one bit changes at a time
Topic: Logic design
Labs: l16-gray, x-gray, cdc-fifo, p4-afifo

Binary to Gray: g = b ^ (b >> 1). Gray back to binary: each bit is the XOR of all the Gray bits above it. Because only one bit changes per step, a Gray counter sampled in another clock domain is never off by more than one, which is why async FIFO pointers cross in Gray code.

## The SR latch has a forbidden input for a reason
Topic: Logic design
Labs: l21-srlatch, l22-ffs

With a NAND latch, S = R = 0 (active low) forces both outputs to 1, so Q and Q' are no longer complements, and releasing both inputs at the same time is a race whose result depends on gate delays. Real designs avoid it by construction, or use a JK flip-flop, where J = K = 1 means toggle.

## JK and T flip-flops are D flip-flops with logic in front
Topic: Logic design
Labs: l22-ffs, l23-ripple, l24-sync

Write the next-state equation and you get a D input: T flip-flop D = T ^ Q; JK flip-flop D = J·Q' + K'·Q. Standard cell libraries mostly offer D flip-flops, so this is exactly what synthesis builds when you write a toggle or JK behaviour in RTL.

## Ripple counters make skewed, glitchy outputs
Topic: Logic design
Labs: l23-ripple, l24-sync, l32-updown

In a ripple counter each stage is clocked by the previous stage, so the bits change one after another. Decoding the count during that settling time gives glitches, and every stage is a new clock for STA. Use a synchronous counter (all flops on one clock) in real designs; it is what `count <= count + 1` gives you.

## Detect the terminal count; don't clear on the overflow value
Topic: Logic design
Labs: l27-mod6, p4-mod, vh-p4-mod

A MOD-6 counter should go from 5 back to 0 on the next clock: `if (count == 5) count <= 0;`. The textbook trick of asynchronously clearing the counter when it reaches 6 creates a very short pulse of 6 on the outputs and a reset that depends on gate delays. Keep it synchronous.

## Ring and Johnson counters trade flops for decode logic
Topic: Logic design
Labs: l25-ring, s09-johnson, vh-d09-johnson

A ring counter of N flops has N one-hot states and needs no decoding. A Johnson (twisted-ring) counter has 2N states, and each state decodes with a single 2-input gate. Both have unused states they can get stuck in after a glitch or a bad reset, so add self-correction or make sure reset puts them in a legal state.

## Draw the state diagram before you write the FSM
Topic: Logic design
Labs: l28-fsm, l33-traffic, s04-ctrl, vh-d04-ctrl, fsm

Every state, every arc, every output, on paper. Then the RTL is three parts: the state register, the next-state logic (a case on the state) and the outputs. Most FSM bugs are a missing arc: a state with no transition for some input combination. A default branch that goes to a safe state catches the rest.

## Traffic lights: use a timer, not more states
Topic: Logic design
Labs: l33-traffic

Do not create ten copies of the GREEN state to wait ten cycles. Keep one GREEN state and a counter that loads the duration when you enter it; the FSM leaves when the counter reaches zero. The design stays small and changing a duration becomes a one-line change.

## Dataflow, behavioral, structural: three ways to the same gates
Topic: Verilog
Labs: p1-ha-df, p1-ha-bh, p1-ha-st, p1-fa-df, p1-fa-bh, p1-fa-st, vh-p1-ha-df, vh-p1-ha-bh, vh-p1-ha-st, vh-p1-fa-df, vh-p1-fa-bh, vh-p1-fa-st

`assign` (dataflow), an `always` block (behavioral) and gate or module instances (structural) all describe the same half adder, and synthesis gives you the same cells. Use dataflow and behavioral code for RTL; structural code is what a netlist looks like, so learning to read it pays off when you debug gate-level simulation.

## Verilog will not warn you about widths and signs
Topic: Verilog
Labs: p1-ops, iq-widths, p2-alu, p2-add4

Verilog silently truncates and zero-extends: a 4-bit sum of two 4-bit values loses the carry unless you write `{cout, sum} = a + b + cin`. If any operand in an expression is unsigned, the whole expression is unsigned, even if the others are declared signed. Size your results first, then write the expression, and read the compiler warnings.

## Integer maths: multiply before you divide
Topic: Verilog
Labs: p1-c2f, vh-p1-c2f, iq-mul-const

In integer arithmetic 9/5 is 1, so F = C * (9/5) + 32 is wrong. Write F = C * 9 / 5 + 32 and the multiplication keeps the precision. In hardware the same applies, and dividing by a constant is often replaced with multiply-and-shift: x / 5 is close to (x * 205) >> 10 for small x.

## Combinational always blocks: assign everything, every time
Topic: Verilog
Labs: p2-mux4, p2-dec24, p2-alu, p3-dlatch, s05-alu, vh-p2-mux4

If some path through an `always @*` block does not assign an output, the output must keep its old value, and synthesis builds a latch. Put default assignments at the top of the block and a default in every case statement. Then a missing branch gives you a defined value instead of a latch.

## case or if: the priority is in the structure
Topic: Verilog
Labs: p2-enc42, p2-penc42, p2-mux4, vh-p2-penc42, p2-mux2, vh-p2-mux2, mux

An if/else-if chain is a priority structure: the first true condition wins. A case statement whose items cannot overlap is a parallel mux. Use if/else when priority is the point (a priority encoder, an arbiter) and case when it is not (a mux, an FSM next-state decode).

## A barrel shifter is log2(N) stages of muxes
Topic: Verilog
Labs: p2-bshift8, vh-p2-bshift8

An 8-bit barrel shifter is three stages: shift by 4 or not, by 2 or not, by 1 or not, each controlled by one bit of the shift amount. That is 24 2:1 muxes instead of a 8:1 mux per output bit. Writing `data << amt` gives synthesis the same structure.

## Latches are level-sensitive: transparent while enabled
Topic: Verilog
Labs: p3-dlatch, p3-dlatch-rst, iq-latch-mux, vh-p3-dlatch, vh-p3-dlatch-rst

A D latch passes D to Q while the enable is high and holds while it is low; a flip-flop only samples at the edge. Latches are smaller and allow time borrowing, but they make timing harder to reason about, so most RTL uses flip-flops and treats an unintended latch as a bug. A latch is a 2:1 mux with its output fed back to one input.

## An asynchronous reset belongs in the sensitivity list
Topic: Verilog
Labs: p3-dff-arh, p3-dff-arl, p3-dff-ash, p3-dff-neg-arh, vh-p3-dff-arh, vh-p3-dff-arl, vh-p3-dff-ash, vh-p3-dff-neg-arh

`always @(posedge clk or negedge rst_n)` and then the first `if` must test the reset with the same polarity: `if (!rst_n)`. Synthesis recognises this exact template as a flop with an asynchronous clear or set pin. Put anything else first, or mismatch the polarity, and you get a simulation/synthesis mismatch.

## A synchronous reset is just data-path logic
Topic: Verilog
Labs: p3-dff-srh, p3-dff-srl, p3-dff-srs, p3-sync-async, vh-p3-dff-srh, vh-p3-dff-srl, vh-p3-dff-srs, vh-p3-sync-async

A synchronous reset only acts on the clock edge, so the clock must be running for the reset to work. Synthesis builds it as an AND or mux in front of D. When a flop has both set and reset, the order of your if statements decides which wins: write it down in the spec, not just the code.

## Twin registers: one bus, separate enables
Topic: Verilog
Labs: p3-twin, vh-p3-twin, s01-reg, vh-d01-reg

Two registers sharing a data bus each need their own load enable, and the enable belongs inside the clocked block: `if (en) q <= d;`. Never gate the clock to make an enable in RTL. Synthesis turns enables into a mux in front of the flop, or into a proper clock-gating cell when you ask it to.

## Shift registers: concatenation does the shift
Topic: Verilog
Labs: p4-sr5, p4-usr5, l26-siso, l31-usr, vh-p4-sr5, vh-p4-usr5, syn-shift_register

`q <= {q[3:0], sin};` shifts left and brings a new bit in on the right. A universal shift register is a 4:1 mux per bit selecting hold, shift left, shift right or parallel load. Use non-blocking assignments: with blocking ones the order of your statements decides whether the data shifts one place or all the way.

## Load, enable, count: decide the priority first
Topic: Verilog
Labs: p4-cnt, p4-cnt-load, p4-updown, p4-range-udl, s03-cnt, vh-p4-cnt, vh-p4-cnt-load, vh-p4-updown, vh-d03-cnt, counter

A counter with reset, load and enable needs a stated priority: usually reset, then load, then count. The if/else order in the clocked block is that priority. Testbenches should hit the corners: load and count in the same cycle, load at the maximum value, count down through zero.

## Range counters: compare with >=, not ==
Topic: Verilog
Labs: p4-range, p4-range-udl, iq-skip-count, vh-p4-range, vh-p4-range-udl

If a counter wraps when `count == MAX`, a load of a value above MAX makes it run through every value until it wraps at the bit width. `count >= MAX` recovers in one cycle. The same defensive habit applies to FSMs: unreachable states should still lead somewhere safe.

## Divided clocks still need timing constraints
Topic: Verilog
Labs: p4-div2, p4-div4, p4-div3, sdc-c4, vh-p4-div2, vh-p4-div4, vh-p4-div3

A flop that divides a clock creates a new clock, and STA knows nothing about it until you write `create_generated_clock`. Even better, where you can, keep one clock and use an enable that is high once every N cycles. Fewer clocks means fewer crossings, simpler CTS and simpler constraints.

## Divide by 3 with 50% duty needs both edges
Topic: Verilog
Labs: p4-div3, iq-div-odd, vh-p4-div3

With rising edges alone, an odd divider gives a 1/3 or 2/3 duty cycle. Build the count on the rising edge, make a copy of one output delayed by half a cycle on the falling edge, and OR (or AND) the two. The result has 50% duty, at the price of using both clock edges, which STA must also check.

## FIFO full and empty: add one more pointer bit
Topic: Verilog
Labs: p4-fifo, iq-fifo-depth, dv-17, sva-a2, vh-p4-fifo, fifo

With N+1-bit pointers for a 2^N-deep FIFO, empty is "pointers equal" and full is "MSBs differ, the rest equal". Without the extra bit, a full FIFO and an empty FIFO have the same pointers and you need a separate counter. Test both corners: write until full and read until empty, and push and pop in the same cycle at each corner.

## Async FIFO: Gray pointers, synchronised, compared in each domain
Topic: Verilog
Labs: p4-afifo, cdc-fifo, x-fifo, vh-p4-afifo

Each pointer is converted to Gray code in its own domain, passed through a two-flop synchronizer into the other domain, and compared there. Full is computed in the write domain and empty in the read domain. Both flags are pessimistic (they release a few cycles late), which is safe: the FIFO never overflows or underflows.

## Mealy or Moore: one cycle and a glitch apart
Topic: Verilog
Labs: p4-mealy-nov, p4-mealy-ov, p4-moore-nov, p4-moore-ov, iq-det1011-mealy, iq-det1011-moore, vh-p4-mealy-nov, vh-p4-mealy-ov, vh-p4-moore-nov, vh-p4-moore-ov

A Mealy output depends on the state and the inputs, so it reacts in the same cycle and needs fewer states, but it can glitch when the inputs do. A Moore output depends only on the state: one cycle later, but clean. If the output leaves the block or drives a clock or enable, register it.

## Overlapping detection: where do you go after a match?
Topic: Verilog
Labs: p4-mealy-ov, p4-moore-ov, iq-det1011-mealy, iq-det1011-moore, iq-pattern-shift, vh-p4-mealy-ov, vh-p4-moore-ov, syn-det_1011

For 101 overlapping, the last 1 of a match is also the first 1 of the next, so after a match you go to the "seen 1" state, not back to idle. For any pattern, the next state is the longest suffix of what you have seen that is also a prefix of the pattern. When in doubt, a shift register and a compare is the reference model.

## always_ff, always_comb and always_latch catch mistakes
Topic: SystemVerilog
Labs: s01-reg, s03-cnt, s05-alu, s04-ctrl

They say what you intend, and the tools check it: an always_comb that would infer a latch, or a signal assigned from two always_ff blocks, becomes an error instead of a surprise in synthesis. always_comb also evaluates once at time zero, so outputs are not X until an input changes.

## Parameters for widths, generate for structure
Topic: SystemVerilog
Labs: s02-mux, s10-gen, vh-d02-mux, vh-d10-gen

Write a module once with `parameter WIDTH = 8` and instantiate it at any width. Use a generate loop when you need N copies of a structure, such as the full adders of a ripple-carry adder; give the generate block a name so the instances have readable hierarchical names in the waveform and in the netlist.

## enums make state machines readable
Topic: SystemVerilog
Labs: s04-ctrl, s08-cpu, sv

`typedef enum logic [2:0] {IDLE, FETCH, EXEC} state_t;` shows names in the waveform instead of numbers, and the compiler catches assignments of illegal values. You can still choose the encoding by giving explicit values, for example one-hot for speed.

## Packed structs bundle a bus into one signal
Topic: SystemVerilog
Labs: s07-struct, vh-d07-struct

A packed struct is a bit vector with named fields: pass one port instead of six, and refer to `pkt.addr` instead of `pkt[31:24]`. Adding a field changes one typedef instead of every module. In VHDL the same idea is a record.

## Testbench tasks: drive on the falling edge
Topic: SystemVerilog
Labs: s06-memtb, vh-d06-memtb, dv-7, p4-cnt-tb, vh-p4-cnt-tb

Drive DUT inputs away from the active clock edge: at the falling edge, a few time units after the rising edge, or through a clocking block. Driving at the same edge the DUT samples creates race conditions where the result depends on simulator scheduling. Put repeated sequences (write, read, check) into tasks.

## Dual-port RAM: decide the read-during-write behaviour
Topic: SystemVerilog
Labs: s11-dpram, vh-d11-dpram, iq-ram-1w2r

When one port writes an address that another port reads in the same cycle, the read returns either the old data or the new data, depending on how you wrote the RTL and which RAM macro you get. Decide which one the design needs, write it explicitly, and test exactly that cycle.

## UART transmitter: one counter for the bit time, one for the bits
Topic: SystemVerilog
Labs: s12-uart, vh-d12-uart, soc-uart-baud, dv-p4

Keep a baud counter that wraps every CLK/BAUD cycles and a bit counter for the 10 bits of an 8N1 frame (start, 8 data bits LSB first, stop). Hold TX high when idle. Most UART bugs are an off-by-one in one of the two counters: measure the bit width in the waveform.

## A CPU is a state machine with a datapath
Topic: SystemVerilog
Labs: s08-cpu, vh-d08-cpu, dv-rv1

Fetch, decode, execute, write back: each step is a state, and each instruction decides which registers load and which mux inputs are selected. Debug a CPU with a program trace: print the PC, the instruction and the register written on every instruction, and compare with what the program should do.

## numeric_std: std_logic_vector is not a number
Topic: VHDL
Labs: vh-p1-ops, vh-p2-add4, vh-p2-alu, vh-p4-cnt, vh-p1-c2f

std_logic_vector is just bits. Convert to `unsigned` or `signed` to do arithmetic: `y <= std_logic_vector(unsigned(a) + unsigned(b));`. Use ieee.numeric_std, not std_logic_arith or std_logic_unsigned, which are non-standard and differ between tools.

## Signals update after the process; variables at once
Topic: VHDL
Labs: vh-p3-dff, vh-p4-sr5, vh-p4-cnt, vh-p4-usr5

A signal assigned in a process takes its new value only when the process suspends, like a Verilog non-blocking assignment. A variable changes immediately, like a blocking assignment. Shift registers and counters normally use signals; variables are for intermediate values inside one process.

## rising_edge(clk), and process(all) for combinational logic
Topic: VHDL
Labs: vh-p3-dff, vh-p3-dff-arh, vh-p2-mux4, vh-p2-dec24, vh-p3-dlatch

Use `rising_edge(clk)` rather than `clk'event and clk = '1'`: it ignores transitions from X or U. For combinational processes use `process(all)` (VHDL-2008) so a missing signal in the sensitivity list cannot make simulation differ from synthesis.

## Generics and records keep VHDL reusable
Topic: VHDL
Labs: vh-d02-mux, vh-d07-struct, vh-d10-gen, vh-d05-alu

A generic is a VHDL parameter: one entity, any width. A record bundles related signals into one port. With a for-generate loop you build N instances. Together they make VHDL code as compact as SystemVerilog, and much easier to change.

## An immediate assertion is an executable comment
Topic: SVA
Labs: sva-b1, sva-b7

Every time you write a comment like "this can never be 3", write `assert (x != 3) else $error("x is 3");` instead. It documents the assumption and checks it on every run. Immediate assertions run like an if statement inside procedural code; concurrent assertions run on a clock. Give every assertion a label so reports and waveforms show a name.

## Concurrent assertions see the value from before the edge
Topic: SVA
Labs: sva-b3, sva-b2

Signals in a concurrent assertion are sampled in the preponed region, just before the clock edge. So an assertion sees the old value of a flop that changes at that edge, exactly like a flip-flop would. When an assertion seems to fail "one cycle early", put the cursor just before the edge in the waveform: that is the value it used.

## |-> checks the same cycle, |=> the next one
Topic: SVA
Labs: sva-b4, sva-b2

`req |-> ack` needs ack in the cycle where req is true; `req |=> ack` needs it one cycle later (it is the same as `req |-> ##1 ack`). Most handshake bugs in assertions are the wrong arrow. Read your spec sentence: "in the same cycle" or "in the next cycle".

## Use $rose for events, not levels
Topic: SVA
Labs: sva-b5, sva-a6

`req |=> ack` starts a new check in every cycle where req is high, so a request held for 5 cycles starts 5 threads, and some of them fail. If the spec talks about a request (an event), use `$rose(req) |=> ...`. If it talks about a level ("while busy, ..."), the level is right.

## Every assertion needs disable iff for reset
Topic: SVA
Labs: sva-b6, sva-a1, cdc-assert

During reset most rules do not hold, and an assertion that fires there is noise. `disable iff (!rst_n)` stops the checks and kills any attempt in flight when reset asserts. Put it in a default disable iff so you cannot forget it on one property.

## assert, assume, cover: one property, three jobs
Topic: SVA
Labs: sva-b8, sva-p8, cov-9

assert checks the design; assume constrains the inputs (in formal) or checks the environment (in simulation); cover tells you the scenario actually happened. A passing assertion means nothing if the triggering condition never happened, so cover the antecedent of every important assertion.

## Vacuous passes: check your checker
Topic: SVA
Labs: sva-p8, sva-b8, sva-b4

An implication whose left side never matches passes vacuously, every cycle, forever. The lab report shows vacuous counts: a property with zero real passes has not checked anything. Add `cover property (antecedent)` and, once, break the design on purpose to see the assertion fail.

## bind keeps checkers out of the RTL
Topic: SVA
Labs: sva-b9, sva-b10, dv-19

Write the assertions in their own module and `bind` it to the design module: every instance gets the checker, the RTL file stays untouched, and the designers do not need to accept a verification change in their code. Combine it with default clocking and property arguments for checkers you can reuse on every FIFO or handshake.

## ##[1:$] is unbounded: decide what happens at the end of the test
Topic: SVA
Labs: sva-s1, sva-p7

`req |-> ##[1:$] ack` cannot fail during simulation: it just waits. At the end of the test an unfinished attempt is not a failure by default. Use a bounded window (`##[1:16]`) when the spec has a latency limit, or a strong property (`s_eventually`) when "never acknowledged" must be an error.

## [*n], [->n] and [=n]: three kinds of repetition
Topic: SVA
Labs: sva-s2, sva-s3

`a[*3]` means three consecutive cycles. `a[->3]` means the third occurrence of a, ending exactly on it. `a[=3]` means three occurrences, not necessarily ending on the third. Goto repetition [->] is the one you want for "after 3 grants, ...". Draw a timeline for each before you choose.

## throughout: a condition held for a whole sequence
Topic: SVA
Labs: sva-s4, sva-s5

`enable throughout (start ##[1:10] done)` requires enable on every cycle from start to done. It replaces a long chain of `##1 enable`. within and intersect constrain how the lengths of two sequences relate; use them for windows like "the burst completes within the grant".

## first_match stops a property from forking
Topic: SVA
Labs: sva-s6, sva-s7

A range like `##[1:5]` creates one thread for every possible match, and the consequent is checked for each. `first_match(req ##[1:5] gnt)` keeps only the first. Use named sequences with arguments, and `.triggered` when another sequence or property needs to know that one has ended.

## $stable checks a handshake's payload
Topic: SVA
Labs: sva-p1, soc-axi-stable, soc-axi-deadlock, sva-a5

The VALID/READY rule in one line: `valid && !ready |=> valid && $stable(data)`. It catches a source that drops VALID or changes the data while waiting. The same property works on AXI, AXI-Stream and most internal handshakes: write it once and bind it everywhere.

## $past has a width, and an initial value
Topic: SVA
Labs: sva-p2

`$past(x, 2)` returns the value two cycles ago, and before two cycles have passed it returns the initial value, which is often X. Comparing `count == $past(count) + 1` can overflow in an unexpected width. Size the expression, and use a gating condition or disable iff to skip the first cycles.

## $onehot, $onehot0, $isunknown, $countones
Topic: SVA
Labs: sva-p3, sva-a1, sva-a4, soc-overlap

$onehot: exactly one bit set. $onehot0: at most one. Use them for grants, selects and one-hot FSMs. `!$isunknown(sig)` after reset is one of the most valuable assertions in any design: X on a control signal is a real bug that simulation often hides.

## Local variables carry data through a pipeline
Topic: SVA
Labs: sva-p5, sva-p6, soc-axi-id, iq-ooo-scoreboard

`(in_valid, v = in_data) |-> ##3 out_data == v + 1` stores the input in a local variable and checks the output three cycles later. With an ID in the local variable you can follow out-of-order transactions. This replaces a lot of scoreboard code for simple pipelines.

## FIFO assertions: no write when full, no read when empty
Topic: SVA
Labs: sva-a2, dv-19, p4-fifo, iq-fifo-depth

The basic set: no push when full, no pop when empty, full and empty never together, count within 0..DEPTH, and data out equals data in (with a local variable or a model). The scoreboard checks data; assertions catch the protocol misuse at the exact cycle it happens.

## Arbiter assertions: exclusive and fair
Topic: SVA
Labs: sva-a4, soc-axi-arb, iq-rr-arbiter, iq-prio-arbiter, dv-p2

Safety: at most one grant ($onehot0), and only to a requester. Liveness: every request is granted within N cycles. The fairness property is the one that catches starvation bugs that pass every functional test.

## APB: setup phase, then access phase
Topic: SVA
Labs: sva-a5, cov-8, dv-p3

PSEL rises with PENABLE low (setup), the next cycle PENABLE goes high (access), and address, write and data stay stable until PREADY. Three short properties check the whole protocol. APB is the best bus to learn SVA on before AXI.

## A four-phase handshake has a strict order
Topic: SVA
Labs: sva-a6, cdc-handshake

req rises, ack rises, req falls, ack falls: four properties, one per transition, each saying what must happen next and what must not change meanwhile. It is also the safest way to pass data between clock domains when the rate is low.

## UART checker: sample in the middle of each bit
Topic: SVA
Labs: sva-a7, dv-p4, soc-uart-baud

Detect the falling edge of the start bit, wait one and a half bit times, then sample eight data bits one bit time apart, then check the stop bit is 1. A framing error is a stop bit of 0. The same timing is what a real UART receiver does.

## Program counter assertions: load, increment, hold
Topic: SVA
Labs: sva-a8, s08-cpu

Three rules cover most PC bugs: on a load the PC takes the target, when enabled it increments by the instruction size, otherwise it holds. Write them as three properties with mutually exclusive antecedents, and cover each one.

## Name your coverage bins; automatic bins hide holes
Topic: Coverage
Labs: cov-1, cov-2

A coverpoint on a 32-bit address with automatic bins gives you 64 bins that mean nothing. Define the bins that matter: zero, max, each region of the memory map, boundaries. Coverage is a statement about your test plan, so the bins should read like the plan.

## Transition bins cover the arcs, not just the states
Topic: Coverage
Labs: cov-3, l28-fsm

Visiting every state is not enough: bugs live on the arcs. `bins arcs[] = (IDLE => RUN), (RUN => DONE), (RUN => IDLE);` lists the transitions, and a missing one in the report is a test you have not written.

## illegal_bins are checkers, ignore_bins are not
Topic: Coverage
Labs: cov-4

illegal_bins report an error when a value occurs; ignore_bins just leave values out of the coverage goal. Use illegal_bins for values the design must never produce, and do not use them as a substitute for assertions on design behaviour.

## Cross only what matters
Topic: Coverage
Labs: cov-5, cov-8

A cross of two 16-bin coverpoints is 256 bins, and most of them may be meaningless. Use binsof and intersect to keep only the interesting combinations, such as each command at each burst length. A small cross that you can close is worth more than a huge one you cannot.

## Sample transactions, not clocks
Topic: Coverage
Labs: cov-6, cov-7

Sampling a covergroup on every clock counts idle cycles as coverage. Call `cg.sample(tr)` when a transaction completes, with a `sample()` that takes arguments, and use `iff` to exclude reset. Per-instance coverage (`option.per_instance = 1`) tells you which instance was exercised.

## Coverage closure: read the holes, then write the test
Topic: Coverage
Labs: cov-9, dv-18

Random tests get you to 80% quickly; the last 20% is where the bugs are. For each hole, ask whether it is reachable, whether the constraints allow it, and whether a directed test or a constraint change is cheaper. Re-run the full regression after each change.

## Generate a clock that starts at a known value
Topic: Verification
Labs: dv-1, iq-clkgen

`initial clk = 0; always #5 clk = ~clk;` with a `timescale` that matches your units. A clock left at X until the first toggle makes the first edge ambiguous. For a 2 GHz clock you need a timescale precision of 1 ps or better, or the half period rounds to zero.

## Reset sequences: assert at time zero, release away from the edge
Topic: Verification
Labs: dv-2, p3-sync-async

Assert reset before the first clock edge, hold it for several cycles, and release it on the inactive edge (or a few time units after the active one). Test resets in the middle of traffic too: many bugs are state that a reset does not clear.

## $random, $urandom and seeds
Topic: Verification
Labs: dv-3, dv-11

$random returns a signed 32-bit value, so `$random % 10` can be negative: use `{$random} % 10` or `$urandom_range(0, 9)`. Every random test must print its seed, and a failing seed must reproduce the failure. Otherwise random testing finds bugs you can never debug.

## Write the test plan before the testbench
Topic: Verification
Labs: dv-4, dv-5, dv-17, p4-cnt-tb, vh-p4-cnt-tb

List the features, the corner cases and how each will be checked: directed test, random test, assertion or coverage. For a counter: reset, count, wrap, load, enable off, load at max. The plan tells you when you are done, and it is the first thing an interviewer asks about.

## Interfaces and modports bundle the pins and the rules
Topic: Verification
Labs: dv-7, s06-memtb

An interface groups the signals of a bus; modports say which side drives what. Put the driver tasks in the interface and every test reuses them. Virtual interfaces then let class-based testbenches reach the pins.

## Class handles: copy is not the same as clone
Topic: Verification
Labs: dv-8

`b = a;` copies the handle: both point to the same object. `b = new a;` is a shallow copy; nested objects are still shared. Write a `copy()` or `clone()` method for deep copies, or a scoreboard will compare an object with itself and always pass.

## fork...join_any and disable fork for timeouts
Topic: Verification
Labs: dv-9, iq-fork-kill, dv-10

Start the operation and a timer in a fork...join_any; whichever finishes first continues, and `disable fork` kills the other. Wrap it in its own begin-end (or a task) so disable fork does not kill unrelated threads started earlier. Every wait in a testbench needs a timeout.

## randc cycles through every value before repeating
Topic: Verification
Labs: dv-11, iq-randc-manual

`randc bit [3:0] x` gives all 16 values in a random order before any repeats, like dealing a shuffled deck. It is useful for addresses or IDs where you want full coverage quickly. Without randc, write the shuffle yourself: fill an array, shuffle() it, and pop values.

## dist: := weights each value, :/ shares the weight
Topic: Verification
Labs: dv-12

`x dist {0 := 10, [1:9] := 1}` gives 0 weight 10 and each of 1..9 weight 1. With `:/` the weight 1 is shared across the whole range. Bias toward corner values (0, max, boundaries) where the bugs are, and check the histogram once to see the distribution you really get.

## solve...before changes probabilities, not legality
Topic: Verification
Labs: dv-13

With `if (mode == SHORT) len < 4;` the solver picks uniformly from all legal (mode, len) pairs, so SHORT may be rare. `solve mode before len;` picks mode first, then len, making each mode equally likely. The set of legal solutions does not change.

## Array constraints: sum, unique and foreach
Topic: Verification
Labs: dv-14, iq-constraints

`arr.sum() with (int'(item)) == Z` avoids overflow in the sum. `unique {arr};` makes all elements different, and a foreach with pairwise inequality does the same by hand. Constrain the size first (`arr.size() == N`), then the elements.

## Inline constraints, constraint_mode and soft
Topic: Verification
Labs: dv-15

`tr.randomize() with { addr < 'h100; }` adds a constraint for one call. constraint_mode(0) turns a block off for an error-injection test. soft constraints give defaults that a test can override without a conflict. pre_randomize and post_randomize are for computed fields, like a CRC.

## Packages share types and functions
Topic: Verification
Labs: dv-16

Put typedefs, parameters, transaction classes and helper functions in a package and import it in the testbench and the checkers. One definition, no copy-paste drift. Avoid wildcard imports of many packages into one scope; name clashes are hard to debug.

## A scoreboard needs a reference model
Topic: Verification
Labs: dv-p1, dv-18, iq-ooo-scoreboard, soc-axi-id

The monitor captures what went in, the reference model predicts what should come out, and the scoreboard compares. In-order DUTs need a queue; out-of-order DUTs need a lookup by ID. At the end of the test, check that nothing is left in the queues: a lost transaction is a bug.

## Error injection proves the checkers work
Topic: Verification
Labs: dv-p4, dv-p3, soc-axil-regs

Inject a parity error, a framing error, a write to an unmapped address, and check that the DUT flags it and the testbench notices. A verification environment that has never seen a failure has not been tested.

## Compare against an instruction set simulator
Topic: Verification
Labs: dv-rv1, s08-cpu

For a CPU, the reference model is an ISS: run the same random program on both and compare the trace of PC, register writes and memory writes, instruction by instruction. The first mismatch points at the bug. This is how riscv-dv and every CPU verification team work.

## Build gates from a mux: the select line does the work
Topic: Interview
Labs: iq-xor-mux, iq-gates-mux, iq-fa-mux, iq-mux-tree, iq-latch-mux

With y = s ? d1 : d0: AND is s ? b : 0, OR is s ? 1 : b, NOT is s ? 0 : 1, XOR is a ? ~b : b. A 2:1 mux with its output fed back to d0 and the enable on s is a latch. Bigger muxes are trees: an 8:1 mux is seven 2:1 muxes in three levels.

## Multiply by a constant with shifts and adds
Topic: Interview
Labs: iq-mul-const, iq-bcd-x5

x*5 = (x << 2) + x; x*47 = (x << 5) + (x << 4) - x. Synthesis does this automatically for constants, but interviewers ask for it by hand. Count adders: the fewer the better, and subtraction often saves one (canonical signed digit).

## Bit tricks: x & (x - 1) clears the lowest 1
Topic: Interview
Labs: iq-bit-tricks, iq-popcount

x is a power of two when x != 0 and x & (x - 1) == 0. x & -x isolates the lowest set bit. Counting 1s is a tree of adders (or full adders as 3:2 compressors). These come up in arbiters, priority logic and free-list allocators.

## Add wide numbers in two passes with the carry
Topic: Interview
Labs: iq-add64-32

Add the low halves, store the carry in a flop, add the high halves plus the carry in the next cycle. This is how narrow ALUs handle wide arithmetic and how pipelined adders split long carry chains. Check the case where the low half carries into the high half.

## Edge detectors: one flop and a gate
Topic: Interview
Labs: iq-edge, iq-sticky

Rising edge = d & ~d_q, falling edge = ~d & d_q, any edge = d ^ d_q, where d_q is d delayed by one flop. If d comes from another clock domain, synchronize it first. A sticky bit is a set-dominant flop: once set it stays until cleared.

## Pipelines: one result per cycle after the latency
Topic: Interview
Labs: iq-fib, iq-moving-avg, iq-stream-sum, iq-acc-addr

A moving average of 4 samples keeps the last 4 in registers and a running sum: add the new sample, subtract the oldest. Accumulating per address needs a read-modify-write, and back-to-back updates to the same address need forwarding, or you add to stale data.

## LFSR: the taps decide the sequence length
Topic: Interview
Labs: iq-lfsr

An n-bit LFSR with taps from a primitive polynomial cycles through 2^n - 1 states (all except all-zeros, where it gets stuck). For 8 bits, taps 8, 6, 5, 4 work. LFSRs are cheap pseudo-random generators for BIST, scramblers and test patterns.

## Serial divisibility: track the remainder
Topic: Interview
Labs: iq-divisible

Bits arrive MSB first; each new bit makes the number 2n + b. So the next remainder is (2r + b) mod k, and the FSM has k states, one per remainder. Divisible means remainder 0. Draw the k states and the arcs for b = 0 and b = 1.

## Control FSMs: list the inputs and outputs first
Topic: Interview
Labs: iq-vending, iq-safe-lock

Vending machines and combination locks are FSM questions. Write down the inputs, the outputs and the states as a table before any code. Ask about the corners: two coins in one cycle, change to give back, a wrong digit in the middle of a code.

## A glitch-free clock switch
Topic: Interview
Labs: iq-clk-switch, ver-v9, sdc-c2

Each clock gets an enable flop clocked on its falling edge, and each enable waits until the other clock's enable has turned off (cross-coupled, usually through synchronizers). The output is the OR of the two gated clocks. Neither clock can be cut in the middle of a high phase, so no runt pulses.

## Cache address: tag, index, offset
Topic: Interview
Labs: iq-cache-addr, iq-dm-cache, iq-lru

Offset bits = log2(line size), index bits = log2(number of sets), tag = the rest. A 32 KB, 4-way cache with 64-byte lines has 128 sets: 6 offset bits, 7 index bits, 19 tag bits for a 32-bit address. A dirty bit says the line must be written back on eviction.

## MESI in one sentence per state
Topic: Interview
Labs: iq-mesi

Modified: only copy, dirty. Exclusive: only copy, clean. Shared: maybe other copies, clean. Invalid: no copy. A write to Shared must invalidate the others first; a read miss when another cache holds Modified gets the data from it and both go to Shared.

## LRU for 4 ways: tree pseudo-LRU is 3 bits
Topic: Interview
Labs: iq-lru

True LRU for 4 ways tracks an order of 4 (5 bits, or a matrix); tree pseudo-LRU uses 3 bits, one per node of a binary tree, pointing away from the most recently used half. Interviewers usually accept either if you explain the cost difference.

## Interrupt controllers: pending, enable, priority
Topic: Interview
Labs: iq-intc, soc-nvic-prio, soc-irq-pending

Three registers do most of the work: pending (latched events), enable (mask) and priority. The CPU takes the highest-priority pending and enabled interrupt, and the pending bit clears on acknowledge. Edge events must be latched, or they are lost while the CPU is busy.

## Sorting in hardware: compare and swap
Topic: Interview
Labs: iq-sort3, iq-merge-sorted

Three values sort with three compare-and-swap stages; a sorting network does N values in a fixed number of stages. Merging two sorted lists takes two pointers: take the smaller head each time. Both questions test whether you think in parallel hardware or sequential software.

## Read the cell report: area by cell type
Topic: Synthesis
Labs: syn-mux, syn-adder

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
Labs: sdc-c7, exceptions, so-s4

`-from` and `-to` name exact start and end points. `-through` matches every path through a pin, including ones you did not think of. Keep false paths as narrow as possible and check how many paths each exception removes. An exception that removes far more than you expected is hiding something.

## Multicycle -start or -end: count cycles of the right clock
Topic: Constraints
Labs: sdc-c9, ver-v3, ver-v4, ver-v5, ver-v6, ws-lab13

For a slow-to-fast path the multiplier counts destination (end) clock cycles, so use -end, the default for setup; for fast-to-slow count source cycles with -start. Getting it wrong moves the check by whole cycles of the wrong clock. Then add the hold adjustment, and check in simulation that the design really holds the data that long.

## Exception priority: the most specific one wins
Topic: Constraints
Labs: sdc-c10, so-s4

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

## Majority logic: the sum of the pairs
Topic: Logic design
Labs: l09-majority, l04-sop-pos, p1-fa-df

A 3-input majority voter is ab + bc + ca: any two inputs agree. It is also exactly the carry-out of a full adder, which is why the carry logic in adders is often called the majority function. Triple modular redundancy uses the same voter to mask a single faulty copy.

## Clock waveforms: write down the edges before you run STA
Topic: Constraints
Labs: sdc-c1, sdc-c5, sdc-c8

`create_clock -period 10 -waveform {0 4}` rises at 0 and falls at 4. For each path, write down the launch edge and the capture edge the tool should use, then check the report. With two clocks, the setup check uses the closest capture edge after the launch edge, so odd ratios give surprisingly tight paths.

## "No paths" usually means a constraint is missing
Topic: STA
Labs: ws-lab9, so-s2, so-s5

When report_checks returns nothing for a path you expect, the path is unconstrained, cut by an exception, or does not exist in the netlist. Check in that order: is there a clock on the start and end points (report_clock_properties, check_setup), is there a false path or clock group covering it (report_exceptions), and does the netlist connect them at all.

## not, if/else and implication in properties
Topic: SVA
Labs: sva-p4, sva-b4

`not` inverts a property: `not (a ##1 b)` says the sequence must never happen. Inside a property, `if (mode) p1 else p2` picks the check by a condition. Be careful with `not` on implications: `not (a |-> b)` is rarely what you mean. Write the forbidden scenario as a sequence and negate that.

## Memory assertions: data read equals data last written
Topic: SVA
Labs: sva-a3, dv-6, s11-dpram

Use a local variable to remember the data written to an address, then check that the next read of that address returns it: `(we, a = addr, d = wdata) |-> ##[1:$] (re && raddr == a)[->1] ##1 rdata == d`. Add access rules too: no read and write to the same address in one cycle unless the spec defines the result.

## Behavioural memories: use associative arrays for big address spaces
Topic: Verification
Labs: dv-6, s06-memtb

A 4 GB memory model as a fixed array cannot be allocated, but an associative array indexed by address stores only the locations you write. Use `exists()` to return a default for unwritten addresses. Dynamic arrays and queues cover packet payloads and transaction lists.

## Isolate on the receiving side's terms
Topic: Low power
Labs: lp-s2, lp-s3

When I review a UPF, I don't ask "what does the CPU output?" I ask "what does the block that stays on need to see while the CPU is off?" An interrupt input wants 0. An active-low request or reset wants 1. A bus that is sampled only with a valid may not need isolation at all, but its valid does. So walk every crossing from the receiver's side, write the safe value next to the port, and only then write the `set_isolation` lines. One strategy with clamp 0 for every output is the most common bug I see, and it is silent until silicon.

## Static check first, then simulate
Topic: Low power
Labs: lp-s1, lp-v1

Run the static low-power check before you start power-aware simulation, every time. It finds missing isolation, missing level shifters, wrong control domains and illegal power states in seconds, on every crossing, without a testbench. Simulation then answers the questions static checks cannot: is the sequence right, does state survive, does the design work again after wake-up. If you debug a missing isolation cell from an X in a waveform, you spent an hour on something the static check would have told you in a line.

## Every control signal must be always-on
Topic: Low power
Labs: lp-s5, lp-v2

Power switch enables, isolation enables, retention save and restore: each of these must hold its value while the domain it controls is off. So each must come from a domain that is on in every state where it is needed, usually the PMU. When a control comes from the domain it controls, the chip powers down once and never wakes up, or isolation lets go at the worst moment. Check the driver of every control net in the UPF, not just its name.

## Don't retain everything
Topic: Low power
Labs: lp-s6, lp-v4

Retention flops are bigger than normal flops and their shadow latches leak all the time on the always-on supply. Retaining a whole domain is the easy answer and usually the wrong one. Sit with the designer and sort the state: configuration and the program counter must survive; pipelines, FIFOs and scratch registers are rebuilt after reset anyway. Retain the first group only, and verify in simulation that the restore happens after reset and before isolation is released.

## Count the overhead before adding a domain
Topic: Low power
Labs: lp-a1, lp-a4

Every switchable domain brings switch cells, isolation on every output, a control path in the PMU, sequencing to verify and wake-up time. It pays only when the block leaks a lot and is idle for long stretches. Before you add a domain, do the arithmetic: leakage saved over the idle time, against switch and isolation area and the energy of one power cycle. Group blocks that are idle at the same time; split the ones that are not.

## Gate the clock, not the data
Topic: Low power
Labs: lp-g2, lp-g4

An enable like `if (en) q <= d` keeps the value, but the flop still gets every clock edge, and the clock pin plus the local clock tree is a big part of dynamic power. Write the enable in a form synthesis can turn into a clock gate, and check the clock-gating report: which registers were gated, and which were not and why. Gating a 2-bit register that changes every other cycle costs more than it saves; gating a wide register that is idle most of the time is where the saving is.

## Measure, don't guess
Topic: Low power
Labs: lp-g1, lp-g5

Every low-power technique has a cost: an ICG, an operand-isolation gate, an encoder, a retention latch. Whether it pays depends on the real switching activity of your design. Run your real workloads, dump the activity (VCD or SAIF), and estimate power before and after each change. I have seen clock gates that increased power and "obvious" optimisations that saved nothing because the logic was idle anyway. Numbers from simulation, not intuition, should decide what goes into the design.
