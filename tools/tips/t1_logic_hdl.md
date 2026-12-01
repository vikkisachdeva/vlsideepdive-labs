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
Labs: l12-mux-fn, l13-mux-demux, iq-xor3-mux4, iq-mux-tree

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
Labs: l29-rca, p2-add4, s10-gen, vh-p2-add4, vh-d10-gen, syn-adder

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
Labs: l28-fsm, l33-traffic, s04-ctrl, vh-d04-ctrl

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
Labs: p2-enc42, p2-penc42, p2-mux4, vh-p2-penc42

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
Labs: p4-sr5, p4-usr5, l26-siso, l31-usr, vh-p4-sr5, vh-p4-usr5

`q <= {q[3:0], sin};` shifts left and brings a new bit in on the right. A universal shift register is a 4:1 mux per bit selecting hold, shift left, shift right or parallel load. Use non-blocking assignments: with blocking ones the order of your statements decides whether the data shifts one place or all the way.

## Load, enable, count: decide the priority first
Topic: Verilog
Labs: p4-cnt, p4-cnt-load, p4-updown, p4-range-udl, s03-cnt, vh-p4-cnt, vh-p4-cnt-load, vh-p4-updown, vh-d03-cnt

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
Labs: p4-fifo, iq-fifo-depth, dv-17, sva-a2, vh-p4-fifo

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
Labs: p4-mealy-ov, p4-moore-ov, iq-det1011-mealy, iq-det1011-moore, iq-pattern-shift, vh-p4-mealy-ov, vh-p4-moore-ov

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
Labs: s04-ctrl, s08-cpu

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
