# A decompiler with an executable meaning at every boundary

## Decision and scope

The engine should preserve a small, executable bit-vector graph and derive source trees from it.
It should never make a source-level guess a prerequisite for correct execution.
A wrong type, alias guess, variable merge, or structuring choice must be replaceable without lifting the function again.
The implementation in this branch proves the lift, overlapping storage, frame promotion, local value rewriting, liveness, region structuring, and executable C boundaries.
It is a slice, not the complete design described below. The final section identifies the missing parts.

The surrounding system already supplies these contracts:

- `Processor.decode` owns instruction semantics. `write_pcode` includes flags, internal branches, and register extension writes.
- `Code.inputs` names storage with explicit byte widths. Unique temporaries need instruction scope, even when their numeric offsets repeat.
- `Emulator.call` supplies an independent machine-code execution path with its own register and memory state.
- `Graph.links` supplies dominators, post-dominators, and nested strongly connected loops. Its loops can have multiple entries.
- `Lens` records reads. `refresh` replaces a stage result and suppresses downstream work when its result is unchanged.
- `Local` already anchors an edit with function, storage, and defining instruction. `Text` links spans to addresses and individual `Slot`s.

These are ownership constraints, not APIs to wrap in another forwarding layer.
The architecture and synthesis require separate slots for independent edits, tracked reads, and unions of instruction origins.
Their rationale is visible in the existing model, lens, and cache implementations. No external service or network research was used.

## Usage before types

The proposed production entry points are:

```text
source = decompile.query(mut lens, function, .Source(.C), mut cache)
targets = decompile.query(mut lens, function, .Targets(branch), mut cache)
effects = decompile.query(mut lens, function, .Effects, mut cache)
```

The requests share the same prepared function and value analysis. A caller never schedules the individual passes.
`cache` belongs to one worker or foreground request. Publishing the resulting facts belongs to the analysis engine.
Neither the cache nor any IR object can read `Program` directly.
The executable slice instead accepts function bytes, a processor, an explicit integer ABI, and supplied prototypes.
Its thin tool reads a JSON job and prints C. `--raw` prints the unreduced witness.

## Alternatives and synthesis

Candidate A uses typed arenas, block-argument SSA, explicit effects, and a separate source tree.
Its caller asks for a semantic result and does not coordinate ownership, aliasing, or rewrite passes.
Candidate B uses a persistent expression tree with symbolic path conditions and reconstructs loops from repeated symbolic states.
That design makes branch refinement and expression sharing attractive, but exposes widening, path merging, and expression growth to every consumer.
It also makes irreducible flow and ordered memory effects harder to represent than the input graph.

Choose A. Take B's explicit path refinements for branch-local constants, with a bounded abstract interpreter over A's graph.
Reject a whole-program sea of nodes. Scheduling control dependencies and preserving unknown effects would become responsibilities of every pass author.
Reject an e-graph as the main IR. Saturation has an unstable memory cost, and extracting readable code still needs effects and a CFG.
An optional, bounded equality search may later optimize a single pure expression with a fixed input boundary.
Reject a translated Ghidra `Funcdata`. Its heritage, type propagation, speculative merging, and actions share more mutable state than this project needs.
Ghidra's delayed stack heritage is useful evidence for keeping memory promotion reversible, not a reason to duplicate its object hierarchy.

One author compared these candidates independently.
Both were screened for shallow modules, information leakage, execution-order modules, and pass-through APIs.
The selected split follows knowledge: bit-vector semantics, effects and calls, source reconstruction, and program facts.

## Representation and edits

Production `Function` owns flat arenas of `Block`, `Operation`, `Value`, operands, uses, and origins.
`BlockId`, `OpId`, `ValueId`, `RegionId`, and `OriginId` are distinct integer types.
An operation has an opcode, result values, operand and effect-token ranges, its block, and an origin set.
A value has a bit width and exactly one definition: parameter, operation result, block parameter, constant, or explicit undefined input.
A block owns an ordered operation chain, typed parameters, and a terminator. Each outgoing edge supplies the target's parameters.
The function records its entry, discovered extents, assumptions, problems, and completeness.
Address spaces remain distinct. The processor-to-model space mapping is an explicit input to the production API.

Arena IDs do not move or get reused during a run. Deleted entries become tombstones.
Intrusive use lists make replacing an operand O(1), replacing a value O(number of uses), and deleting an operation O(arity).
Appending is amortized O(1). Moving an operation between blocks is O(1), followed by an order-index rebuild for affected blocks.
Splitting a block costs its moved operations and outgoing edges. Rebuilding SSA after a changed CFG is initially a whole-function operation.
Compact snapshots are immutable cache values. A writer edits a private working copy and publishes only after validation.

Partition register storage at the boundaries of overlapping accesses. Read a range with explicit extracts and concatenation.
Write a range by replacing only its covered atoms. AL, AH, AX, EAX, and RAX therefore cannot silently become independent variables.
The EAX zero-extension is an explicit p-code write and must survive the importer. Flags are ordinary one-bit values.
`Piece`, `Extract`, and explicit carry operations represent values split between registers without inventing a larger machine register.
No pass may infer a signed integer merely because one use compares it as signed.

`OriginId` names a shared union DAG with instruction-address leaves. Replacing an expression joins the old operation and all consumed origins.
This gives O(1) unions and avoids copying a growing address set at every rewrite.
Expansion is iterative and visits each union node once. Origin growth consumes the same function budget as other IR growth.
The slice implements this union DAG, canonical overlapping storage, typed IDs, and block-local value DAGs.
Its instruction and operation limits bound the simpler linear storage searches.
Partial-register extraction is iterative. Repeated extraction and origin expansion consume cumulative work counters.

## Stages and their checks

| Result | Input and operation | Invariant and checker |
|---|---|---|
| Lifted graph | Bytes, processor mode, supplied extents, flow overrides | All targets resolve or end at an explicit unknown exit. Check widths, arena references, extents, scoped temporaries, and p-code branch offsets. |
| Register SSA | Lifted graph and storage partitions | One definition per value, operands dominated by definitions, edge argument arity and widths agree. Check dominance and every use. |
| Value facts | SSA, readonly bytes, assumptions, summaries | Constants, intervals, known bits, affine addresses, and target sets conservatively contain all behaviors. Replay transfer checks and boundary tests. |
| Memory and call SSA | Value facts, escape information, convention, prototypes | Ordered effects and explicit havoc for every possible clobber. Check effect-token continuity and access widths. |
| Reduced graph | Checked rewrites and branch refinements | Same observable values, memory, effects, and exits. Execute before and after each pass in tests. |
| Typed variables | Reduced graph and type constraints | Representation widths unchanged, user constraints applied or conflicts reported, coalesced live ranges do not interfere. |
| Source tree | CFG, variable plan, bounded structuring search | Every reachable edge represented once, or by an explicit `goto`. Expand the tree back into a graph and compare edges and effects. |
| Printed text | Source tree, language and display choices | Every expression has a defined evaluation order and a valid width interpretation. Check token ranges, edit slots, and recompilation. |

Use pruned block-argument SSA with sealed blocks, as in "Simple and Efficient Construction of Static Single Assignment Form", 2013.
The decoder seals a block only when its incoming edges are complete for the current discovery epoch.
A dominator-frontier implementation from "Efficiently Computing Static Single Assignment Form and the Control Dependence Graph", 1991, remains the simpler batch fallback for large repaired graphs.
Check both constructors against one interpreter and require alpha-equivalent results on generated graphs.

Value facts can reveal jump tables, new function fragments, indirect targets, stack aliases, and calls that do not return.
They return proposals with their dependencies, rather than editing the running graph behind another pass.
The discovery driver admits each new edge or byte extent once per epoch, invalidates the affected SSA, and starts a new epoch.
Deleting flow after a stronger no-return fact also starts an epoch. A contradictory assumption produces a problem, not an oscillating rewrite.
Finite byte and edge bounds, a maximum of eight discovery epochs, and a decreasing work counter guarantee termination.
Each value lattice has finite height or widens after three loop updates. Type and summary iterations have separate bounds.

## Rules that other authors can add

A rule declares its root opcode, input widths, effect class, named captures, guard, replacement, and cost phase.
For example, `xor(x, x) -> 0` requires equal widths and a pure value. It unions all origins even when the result is constant.
Rules are indexed by root opcode and width class. A changed definition wakes only its uses and adjacent effect operations.
Match traversal cannot cross a memory operation, call, or undefined value without a rule-specific contract.
Editors validate a replacement before committing it and record rule ID, captures, guard facts, and origins in a bounded trace.

Canonical rules strictly decrease a lexicographic measure of noncanonical forms, operation count, and expression depth.
Normal forms are documented per opcode. A rule cannot register in both normalization directions.
Expansion rules run in a separate phase, once per matched anchor, with a node allowance. They do not restart normalization indefinitely.
No pass relies on repeated whole-function sweeps until the output happens to stop changing.

Each rule ships a bit-vector argument, exhaustive tests at small widths, randomized boundary tests at production widths, and negative guard cases.
Effects, undefined inputs, oversized shifts, signed division overflow, and source-language undefined behavior are part of the argument.
External SMT checks can be a development test when available. They are not a runtime dependency or a substitute for the guard.
The slice includes modular folding, extraction through inserts, zero extension, common subexpressions, and the signed subtraction flag identity.
It does not contain hundreds of unreviewed patterns or source-function recognition.

## Memory and the stack

Track the entry stack pointer as a symbolic base with a signed offset, separate from ordinary integer constants.
Model frame pointers and callee cleanup as equations over that base. Conflicting paths yield an unknown offset.
Keep alignment operations, dynamic allocation, stack arguments, saved registers, outgoing arguments, and the red zone distinct.
An unknown offset never becomes a guessed stack variable.

Use sparse memory SSA with regions for proven frame objects, identified globals, readonly objects, and escaped or unknown memory.
A load reads the relevant effect token. A store writes every region it may alias.
Unknown pointers alias all compatible escaped regions. Disjoint frame objects require both offset proof and nonescape proof.
Intervals that overlap remain byte-addressed until their field layout is established.
Passing an object's address to an unknown call prevents scalar promotion of that object.
Readonly loads fold only through `Lens` reads of the complete byte range and its mutability fact.
Volatile and atomic operations remain ordered, unmerged effects. A discarded result does not discard the access.

Call summaries describe read sets, write sets, captured arguments, register clobbers, stack delta, exceptional exits, and return behavior.
An unknown call may write all escaped memory and globals and clobber every volatile ABI register.
Purity is a proven or stated summary. It is never inferred from the absence of a prototype attribute.
The slice promotes a frame only when all stack-derived accesses have fixed offsets and no address escapes.
Escaping fixed frames keep ordered byte loads and stores in a bounded executable witness.
Uncertain stack-derived addresses and oversized frames are refused even when the frame escapes.

## Calling conventions and whole-program inference

Compile `.cspec` prototype models into immutable decision tables supplied by the host alongside processor definitions.
Tables include integer and float banks, resource groups, alignment, extension rules, hidden results, preserved registers, and stack cleanup.
A parameter maps to a list of storage pieces with value offsets. Aggregates and two-register results do not need a different IR.
Reject an unsupported convention construct explicitly. Falling back to a familiar processor convention is unsound.
The slice accepts only the existing Linux integer x86-64 and AArch64 call layouts supplied by its tool.
Bind arguments, result channels, clobbers, and ABI stack effects before promoting stack accesses. Later call analysis refines this conservative binding.
The slice binds register and stack arguments before promotion and handles supplied prototypes and tail calls. Clobber inference remains outside the slice.

Every call initially has conservative effects and separately constrained argument and result channels.
Collect callee live-ins, caller stores, return uses, and stack deltas as evidence rather than immediately declaring a signature.
Solve recursive call-graph components together. Iterate monotone constraints within a component, then publish the summary in one draft.
Do not prove a component non-returning solely because every member calls another member whose return is unknown.
Use reachable return paths and known terminal effects. Preserve both normal and exceptional exits until proven absent.
Library and person-supplied prototypes constrain inference. A call-site override constrains that call only.
Variadic calls retain an unknown argument tail and ABI metadata. Format strings add constraints only after their bytes are validated.
`ret N` and convention cleanup constrain the caller's stack equation. An unresolved delta prevents promotion across that call.

## Types and variables

Keep bit-vector semantics separate from source types. Type constraints describe uses, not destructive changes to value widths.
Use access-path subtype constraints, following the useful part of Retypd, with bounded recursive type graphs and SCC solving.
Loads, stores, offsets, calls, and returns produce constraints. Arithmetic by itself does not prove a pointer.
An offset and access width propose a field. Repeated scaled access proposes an array.
Overlapping incompatible fields remain alternatives. They become a union only with supporting evidence or a person's choice.
Signed and unsigned uses may coexist and print casts. Strings need encoding, terminator, unit size, and a readable validated range.
Enums require an identified declaration or repeated constrained values. A small integer is not automatically an enum.
Stated and debug types are hard constraints with their own origins. Size-only unknown types constrain only size.
A conflict preserves the stronger fact and reports the incompatible use. It must not silently reinterpret the machine operation.
Interprocedural type constraints travel through the summary channels, with recursive components solved as above.

Recover variables after SSA simplification. Mandatory address-tied groups and edge copies are separate from speculative coalescing.
Coalesce compatible values only when their live ranges do not interfere and no split constraint forbids the merge.
Lower edge arguments with parallel copies, splitting critical edges and saving cycles with temporaries.
Names prefer stated names, debug names, parameter roles, field roles, and then deterministic local numbers.
Keep each name, type, split, join, selected union field, and call override in a separate model slot.
IR numbers never appear in a saved edit. Resolve anchors from function, storage pieces, defining instruction, operand, and optional use selector.
If an anchor has several matches after changed bytes, show the conflict instead of applying the edit to an arbitrary value.
The current model needs new slots for splits, joins, union choices, operand formats, and call overrides. It also needs memory qualifiers, call-effect summaries, stack deltas, and explicit parameter-storage pieces. This branch does not modify it.

## Control flow and readable output

Compute dominators, post-dominators, and the existing graph package's nested SCC loops.
Reduce single-entry regions into sequences, `if`, natural loops, and switches, preserving the original graph underneath.
Choose loop exits by edge coverage and post-dominance, with terminal side exits represented as early returns.
Fold short-circuit conditions only when the second test has no newly unconditional effects.
Group switch cases by target and preserve fall-through. A table needs validated bounds and targets before it becomes a switch.
Irreducible regions keep local labels and `goto`. Do not duplicate side effects or introduce a dispatcher merely to eliminate the word.
Small pure regions may be duplicated under a fixed node allowance when that removes several labels.

Generate at most three candidates per region: guard clauses, an `if` with a common tail, and a loop or switch reduction.
Score the candidates by residual gotos, duplicated effects, temporary variables, nesting, and expression length, in that order.
Set node and search-depth limits so taste cannot cause unbounded search. Record the chosen cost for regression tests.
The slice builds a separate statement tree, uses the shared graph algorithms, keeps residual gotos, and schedules parallel copies.
Its loop spelling is `for (;;)`, with `break` and `continue`. Production loop normalization can choose `while`, `do`, or `for` afterward.

The final tree has typed expressions and language-neutral statements, variable references, labels, structured effects, and origin IDs.
C printing chooses precedence, parentheses, casts, signed interpretations, literal radix, enum spelling, and comments without changing the graph.
Use fixed-width unsigned arithmetic or explicit helpers when ordinary C would overflow or shift outside its defined domain.
An unknown operation prints a named intrinsic with its effect contract and a problem. It cannot disappear.
Each token carries an origin-set handle and independently optional name, type, field, or call edit slot.
`Text` currently carries one address per span. Repeated spans can express multiple origins, but a production token table should carry one set ID.
The slice links expression and assignment spans to origins and local name slots. It does not yet produce a full lexical token map.

## Execution tests and readability tests

Run machine code in `gutted.emulate` with the same arguments, mapped objects, call models, and initial unknown-input choices.
Run lifted operations with a separate bounded interpreter. SSA adds simultaneous block-argument assignment, not a different arithmetic implementation.
The source-tree interpreter follows explicit evaluation order and effects. Compare result values, observable memory, exits, and volatile traces.
Compile emitted C with Clang and run it against the same cases. Helpers define wide arithmetic and byte memory accesses.
Run selected tests under both optimization levels and sanitizers. A compiler optimization must not change the result.
Use deterministic random inputs, signed extrema, zero lengths, aliasing pointers, branch boundaries, and termination budgets.
Mutation tests must detect a missing write, wrong branch polarity, lost upper byte, and incorrect call clobber.

The slice's verifier compares emitted C at four boundaries, the existing independent machine emulator, and literal source-derived results.
The boundaries are lifted operations, frame promotion, reduced values with explicit edges, and structured source.
It tests the original sample bytes and independently compiled retained functions at O0 and O2 on both selected architectures.
Original optimized function tables omit several functions whose bytes remain in the binary. The existing emulator fixtures identify those addresses.
`checksum` is inlined in the shipped optimized sample. Its retained fixture is extracted from the sample source, not a claim about a nonexistent standalone function.
Readability comparisons use source and Ghidra output after masking names. Count labels, temporaries, casts, nesting, and statement count.
Human review of paired outputs remains necessary. Equality to Ghidra's formatting is not a correctness test.

## Measured slice

The commands in [the runner guide](../../tools/DECOMPILER.md) reproduce the comparisons.
[The results](../../tools/decompiler_results.json) record counts, scope, measurements, and limitations.
The corpus has 94 build-functions: 18 shipped samples, 28 retained sample builds, and 48 independent extra builds.
The retained and extra suites each cover x86-64 and AArch64 at O0 and O2.
Each build has 128 deterministic input cases. Some domains, such as bounded Fibonacci arguments, repeat inputs.
At all four boundaries, Clang O1 output agrees with the machine emulator and an independent Python specification on returns and observable memory: 48,128 comparisons, zero mismatches or refusals.
The extra suite adds 6,144 comparisons at C O2 and 6,144 with colliding parameter names. All 60,416 differential cases pass.
These cases cover normal returns and mapped data. Faults, I/O, volatile traces, and concurrent memory are not validated.
The full native repository suite executes 319 tests without cached verdicts. Scoped lint reports zero findings.
Three frontend tests include 256 damaged inputs and eight compiled-C checks of wide arithmetic across stages and optimization levels.
The 5,000-partial-write regression passes natively. The VM runner refused that test at its 64 MiB harness cap; its other 18 selected core tests passed.
No sanitizer or mutation run was completed.

These are per-function internal timings on a shared host, with concurrent jobs and no warmup.
They exclude processor loading, process startup, C compilation, and execution. Percentiles use nearest rank over 94 builds.
The C byte counts exclude shared runtime helpers and the verification driver.

| Boundary | Median total, us | p95 total, us | Median C bytes | Total gotos |
|---|---:|---:|---:|---:|
| Lifted | 368.5 | 1,229 | 7,630.5 | 850 |
| Frame | 376 | 1,339 | 7,864 | 850 |
| Values | 592 | 2,411 | 657 | 398 |
| Source | 614.5 | 2,287 | 544 | 34 |

For source output, cumulative allocation has median 613,268 bytes and maximum 7,588,170 bytes. This is not peak resident memory.
A valid 50,000-block graph is refused in 11.97 ms with zero allocations during `render`; graph construction and validation are excluded.
That measures the slice's refusal boundary, not successful large-function decompilation.
Only eight shipped builds have matching standalone Ghidra text. Their source totals 50 nonempty lines, Ghidra 122, and this slice 195.
The slice has six residual gotos on that subset; Ghidra and the source have none. Register-like variables and casts still obscure the logic.
The exact requested outputs are in [the examples](../../tools/decompiler_examples), without manual cleanup.

The tests found and fixed outgoing stack arguments lost by promotion, incorrectly sized carry expressions, early truncation of wide arithmetic, unavailable division runtime helpers, and negative AArch64 offsets hidden behind sign extension.
They also exposed missing emulator fixture initialization and shared temporary compiler outputs in the runner.
Final review added cumulative origin budgets, iterative partial-register extraction, and parameter hygiene for recursive and external calls.

## Budgets, scale, and analyses

Production defaults are 200,000 instructions, 1,000,000 operations, 100,000 blocks, 128 MiB of function working storage, and 5 million rule matches.
The foreground host adds a two-second soft deadline and cancellation between chunks of at most 4,096 operations.
A 50,000-block function gets linear graph work first. Dominators use the existing near-linear algorithm, not a quadratic bit-matrix.
SSA and simplification target O(operations plus uses); region construction targets O(nodes plus edges) outside the bounded candidate search.
Type constraints, discovery, and irreducible structuring consume explicit additional counters. They may stop independently.
On exhaustion return the last checked graph, a problem with stage and spent budget, and partial source or intrinsics for unresolved regions.
The host can request a larger budget. The core cannot start a process or extend its own authority.

For 100,000 functions, keep summaries and dependency stamps, not 100,000 live IR graphs.
An LRU of immutable prepared functions serves foreground queries. Worker-local caches avoid locking a shared mutable decompiler.
Summaries should cost hundreds of bytes per ordinary function. A 64 MiB IR cache and 16 concurrent workers are host policy, not core requirements.
These are engineering targets, not measurements of this prototype.
For planning a 50,000-block, 500,000-operation function on one core, allow 200 ms for lifting, 500 ms for SSA and value facts, 400 ms for effects, 600 ms for rewriting, 300 ms for types and variables, and 300 ms for structuring and text.
Those unmeasured allowances total 2.3 seconds and exceed the soft foreground deadline. The foreground must therefore be able to return the last checked representation.
The slice has smaller hard bounds: 64 KiB of input, 4,096 instructions, 4,096 blocks, 65,536 operations, 2,048 lifted storage ranges, 8,192 total ranges, 262,144 values, 1,048,576 origin nodes, bounded solver work, and 1 MiB of text.
It refuses unsupported effects and missing targets rather than printing incomplete C as a success.
Its limit diagnostic does not identify the exhausted counter. Stage-specific problems and checked partial results remain production work.

Analysis queries stop at value facts or effects. Jump-table recovery uses bounded values, readonly memory, and target proposals.
No-return, constant-argument, indirect-call, and prototype analyses consume the same summaries and never run the printer.
The existing `refresh` can hold each immutable result. A foreground query and an analysis query share cache entries keyed by function, input digest, processor revision, assumptions, and rule version.
All fact and byte reads, including absent facts and readonly ranges, go through `Lens` inside the computation.
The analysis engine publishes proposals in its deterministic round order and replaces a unit's previous draft.
Changing a prototype invalidates call lowering and later results, while a rename invalidates only variable presentation and printing.
The current analysis processor stand-in must be replaced at its existing boundary. This branch calls the real processor directly and changes no analysis package.

## Six independent implementation units

| Owner and files | Interface and completion test | Until neighbors deliver |
|---|---|---|
| IR, `core/ir/{function,value,origin,edit,check,execute}.blood` | Checked arenas, bit-vector operations, block arguments, transactional edits. Random graph interpretation equals lifted execution. | Literal graphs and the existing p-code executor. |
| Discovery and values, `core/decompile/{lift,discover,abstract,stack}.blood` | Bytes and lens reads produce checked graphs and target proposals. Tables, indirect edges, repaired no-return flow, and stack deltas match oracle cases. | Conservative unknown targets and memory. |
| Calls and memory, `core/decompile/{abi,call,effects,memory,summary}.blood` | Compiled convention tables and conservative effects. ABI matrix, recursion, cleanup, escaped locals, and alias tests agree with execution. | Supplied prototypes and unknown summaries. |
| Types and variables, `core/decompile/{constraints,infer,variables,anchors}.blood` | Width-preserving type solution and noninterfering variable plan. Debug constraints, recursive structures, split/join reruns, and parallel-copy cycles pass. | Size-only types and one variable per value. |
| Source and printing, `core/decompile/{structure,tree,print_c,tokens}.blood` | Graph-preserving tree and linked text. Irreducible CFGs, switch fall-through, evaluation order, and compiled C pass. | Labels, gotos, fixed-width types, and explicit intrinsics. |
| Verification and integration, `tools/decompiler*`, scoped model changes later | Cross-stage differential runner, minimized failures, resource tests, and cache/lens integration. The same edits yield fresh and incremental results. | Existing emulator, generated fixtures, and documented missing slots. |

Freeze the ID types, width rules, effect contract, origin union, checker result, and summary schema on day one.
Require each owner to add executable fixtures at their boundary before introducing additional optimization rules.
No owner writes another owner's working graph. Compose immutable results and private edit transactions.

## What remains uncertain

The best production SSA constructor needs measurement on repaired graphs, not just small compiled functions.
Memory partitions and type access-path bounds need adversarial workloads before their defaults are credible.
There is no objective readability score that reliably ranks nested loops with shared exits. Keep the candidate search replaceable.
The slice has inter-block constants with origin tracking and a proved unsigned reciprocal-division rule. It still lacks global SSA, general reaching-definition propagation, whole-program inference, general `.cspec` compilation, switch recovery, a complete token map, and durable manual split/join edits.
Its supported executable C uses Clang's 128-bit integer extension and assumes ABI-conforming integer functions with a bounded ordinary frame.
The witness initializes unspecified incoming registers and untouched frame bytes to zero. Valid source functions must not derive observable results from that unspecified state.
Its conservative refusal behavior is less capable than returning a checked partial graph, which is the proposed production behavior.
If starting again, implement global block arguments before polishing C expressions. The remaining flags and compiler variables are largely reaching-definition problems.
