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
