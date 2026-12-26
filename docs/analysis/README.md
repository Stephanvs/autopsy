# Analysis

A loader puts the bytes of a program into memory. Analysis works out what those bytes mean. It finds the code and the functions, follows values through registers and the stack, recovers switch statements, and links instructions to the data they use. For a person who is studying a binary, it answers the question "what is in here, and how do the parts connect?" before that person has typed a single command. Every later view depends on it. A missed function is missing from the call graph, and a wrong stack offset spoils the pseudocode.

## What it covers

The full list is in [features.tsv](features.tsv). The rows fall into these groups:

- **The framework.** It decides which analysis runs, in what order, over which addresses, and with which settings. It also reports progress, caps the work spent on hostile functions, and keeps an analysis from overwriting what a person entered.
- **Code and function discovery.** The sources of evidence are entry points, call targets, pointers, byte patterns, tables in the file format, and, as a last resort, guesses about undefined bytes. This group also covers thunks, tail calls, import stubs, and function bodies in several pieces.
- **Functions that do not return.** One missed `exit` makes the engine decode whatever follows the call as code. This group finds such functions and repairs the damage.
- **Switch recovery.** An indirect jump hides its targets in a table. This group finds the table, its size, and the value behind each case.
- **Stack analysis.** It tracks the stack pointer, solves for calls with an unknown effect, and turns stack slots into variables and parameters.
- **Value tracking.** It follows constants through registers and memory, resolves addresses that several instructions build together, and finds global pointer values.
- **Arguments.** It connects the parameters of a called function to the instructions that supply them in the caller.
- **References, strings, and embedded files.** It decides which numbers are addresses, and which bytes are text, pointer tables, images, or audio.
- **Checks.** It lists the places where analysis failed or guessed, and it can test the finished program for signs of a bad run, such as references into the middle of instructions.

## How Ghidra does it

Ghidra calls each analysis an analyzer. An analyzer declares three things: the kind of change that starts it, a priority, and a test for the programs it supports. The kinds of change are new bytes, instructions, data, functions, function modifiers, and function signatures. `AutoAnalysisManager` listens for changes to the program, hands each analyzer the set of addresses that changed, and runs one analyzer at a time in priority order. The results of one analyzer are changes too, so they start the next round.

The named priorities start with format, block, disassembly, code, function, reference, and data. Certain facts come first and speculative ones come last. An analyzer can ask the manager to run the more urgent work that it has just caused, wait for that work, and then continue.

Most value tracking uses one class, `SymbolicPropogator`. It executes the p-code of each instruction with values that are constant, relative to a register, or unknown. P-code is the intermediate representation that every Ghidra processor definition produces, so the same engine serves all processors. Subclasses add the rules that only one processor needs, such as the global pointer on MIPS. The stack analyzer uses the same engine with the stack pointer as its starting symbol.

Ghidra splits switch recovery in two. A few processor analyzers match known instruction sequences. The general solution runs the decompiler on the function, reads the recovered jump table, and writes the targets and case labels back to the listing.

For functions that do not return, Ghidra combines a list of names with evidence. It looks at what follows each call. Data, a new function, or a reference from elsewhere each count as one hint, and three hints are enough by default. It then clears the code after the calls and decodes the area again.

Settings live in the program itself. A person can save a set of settings under a name and apply it to the next program. Helper functions with odd effects, such as `__chkstk`, get a call fixup, a short piece of p-code that replaces the call.

## How IDA does it

IDA has one background queue that holds address ranges for a fixed set of passes. The analysis indicator shows the active pass: tracing flow, creating functions, attaching function tails, tracing the stack pointer, applying types, matching signatures, or making the final pass. A command from a person takes precedence over the queue.

The passes are part of the kernel and the processor modules, not a list of plugins. A person controls them with three pages of kernel options and with parameters in `ida.cfg`. Plugins add further analyses for a language or a file format.

Several processor modules share one register tracker. IDA uses the values it finds to resolve indirect calls, to recognize switches, and to add references. IDA 9.5 extended the tracker to registers that a loop advances by a fixed step, which reveals calls through arrays of function pointers. Settings limit how many references, instructions, and values it may examine in a complex binary.

Processor modules recognize switches by their instruction patterns, and a person can describe a switch by hand. Since version 9.5 the decompiler also finds jump tables with its own data-flow analysis and no longer relies on the result of the disassembler.

When several calls in a function have an unknown stack effect, IDA treats them as a system of linear equations and solves it with the simplex method. This works for x86 only. If the stack pointer still does not balance at a return instruction, IDA records a problem.

IDA records doubt as well. The Problems window lists indirect jumps without targets, failed stack traces, code that IDA created without a reference, and guesses that it later undid.

The main difference is where the knowledge sits. Ghidra expresses it as independent analyzers over a shared p-code model, which makes them simple to add or switch off. IDA puts it into the processor modules, which allows very specific rules but means more work for each processor. Ghidra also reports the time each analyzer took and can use several threads for value tracking and stack analysis. IDA analyzes one database on a single thread, and its documentation describes no time report.

## What this means for Gutted

The core has to hold these facts:

- Every instruction, data item, function, and reference, each with a record of who supplied it. A person outranks imported symbols, and imported symbols outrank analysis. Without this record, a second run destroys manual work.
- For each function: its body as a set of ranges, whether it returns, how many bytes it removes from the stack, and whether it is a thunk.
- Assumed register values over address ranges, for processor modes and global pointers.
- A list of problems, each with an address and a kind.

This area depends on **loading** for memory, permissions, and relocations, and on **processors** for decoding and instruction semantics. It works closely with **disassembly**, which owns the act of creating code and data. The data-flow approach to switches needs the intermediate representation from **decompiler**.

The hard parts are these:

- **Order.** Finding a non-returning function late means that wrong code, wrong references, and wrong functions already exist. The engine must be able to undo what depended on a wrong fact.
- **Termination.** Analyses start each other. Two that disagree about one address can loop forever, so results must settle or a limit must stop them.
- **Precision against coverage.** Each speculative analysis finds real code and creates false code. Every guess needs a mark, and guesses must run last.
- **Repeatable results.** The same input should give the same output, including when several threads do the work.

## Try it in Gutted

Open `samples/bin/linux-x86_64/control_flow-O0` and run `gut graph flow countdown --format text`. Six computed edges lead to the arms of a switch. Run `gut graph calls countdown --format text` to see the seven calls to `puts` in the same function.

The [flow pass](../../core/analysis/flow.blood) follows branches and calls from known starts. When it reaches an unresolved computed jump in a function with at most 4,096 instructions, it can ask the [decompiler](../../core/decompile/jumps.blood) to recover the table. The decompiler tracks the index, uses a bound from the code and checks the destinations. This works for integer code on x86-64 and little-endian AArch64. If it cannot establish a table within the budget, the first walk still supplies the known instructions. `gut list problems` shows the unresolved jump.

The [analysis engine](../../core/analysis/engine.blood) tracks which answers each unit used. After an edit it revisits the affected units. The library can report progress and check for cancellation between batches. The CLI runs synchronously. See [the project guide](../cli.md#projects) for cache settings and full reanalysis.

### Check instruction and data coverage

Run `gut check-coverage --minimum 90` on the unoptimized Linux x86-64 control flow sample. Gutted counts 1,692 of 1,888 executable bytes marked as instructions or data. The remaining bytes include 110 padding bytes and 86 unmarked bytes. The total is 89.6%, so the command warns that coverage falls below 90%.

The default minimum is 90. Set a whole percentage from 0 through 100. Gutted compares the exact fraction with the threshold before truncating the displayed percentage. A warning leaves the exit status successful. In JSON, check `CoverageCheck.check.total.below_minimum`. The total is absent when there are no executable bytes.

Use `--limit` and `--after` to page through executable regions. Every page includes the total. The check counts instructions even outside functions and includes defined data. For a measure of function recovery, use `gut list coverage` instead.

### Function discovery and coverage

Run `gut list coverage` to see how much of each executable region belongs to functions. In the control flow sample, the first row describes the `.text` region.

```text
.text  1750 bytes  1650 in functions (94.2%)  100 padding  0 data  0 unknown
```

Gutted divides the bytes in function bodies by all bytes in the region and truncates the percentage to one decimal place. A byte shared by several functions counts once. Data and padding take precedence over a function body. The `unknown` column includes any remaining bytes, even decoded instructions outside a function.

Use `gut list coverage --limit 1` for the first row and `gut list coverage --after 1 --limit 1` for the next. The last row totals all executable regions. Find it with `gut list coverage --matching total`.

Run `gut show countdown` to inspect the ranges that make up one function. The sample has one range for `countdown`, from `0x1001e10` through `0x1001e99` inclusive.

The [pointer pass](../../core/analysis/pointers.blood) looks for addresses in readable data backed by the file. Evidence includes a relocation, a known function entry or a second pointer in the next slot. The [code search](../../core/analysis/leftovers.blood) also checks gaps in executable code, including bytes after returns and padding. It uses alignment, function prologues and a trial decode to judge possible entries. A trial that reaches an invalid instruction or data defined by the user fails.

The [prologue matcher](../../core/analysis/prologues.blood) can use library patterns for 32- and 64-bit x86, little-endian AArch64, ARM and MIPS. Analysis still runs when the library lacks patterns for the processor.

These guesses can miss a function that shares its last instructions with another. A case after an unresolved jump can look like a separate function. Check `gut list problems` for unresolved jumps when reviewing a surprising result. Coverage measures how Gutted classified the file. It cannot tell you which functions ran or how many entries are correct.

For the data that instructions use, see [strings and typed data](../disassembly/README.md#strings-and-typed-data-in-gutted).

### Review function entry decisions

The leftover code pass records its final decision each time it tries a possible entry. Run these commands from a checkout without an existing `control_flow-O2.gut` project, or open the macOS sample by its full path in a fresh directory.

```sh
gut open samples/bin/macos-aarch64/control_flow-O2
gut discovery --outcome accepted
gut show 0x100001aec
gut discovery --outcome rejected --limit 5
gut --json discovery --from 0x1000004b0 --through 0x1000004b0
```

The macOS sample has one accepted trial and 187 rejected trials. The pass found a function at `0x100001aec`, the start of `__TEXT,__stub_helper`. The trial at `0x1000004b0` found an isolated instruction without enough evidence for another entry. On ARM, an accepted trial can instead confirm the processor mode at a known function.

The list covers the final trials in the current analysis. It excludes the preliminary scan, alignment padding and addresses skipped because the file or a person already supplied code or data. An unlisted address has no recorded outcome. Other passes can still find functions there. The [offline report](../interface/README.md#inspect-unexplained-bytes) shows the same reasons in **Coverage**.

Both address bounds are inclusive and can use names. Use `--limit` and the returned `--after` value to page through one selection. In JSON, `Discovery.page.accepted` and `rejected` count all recorded trials in the range before the outcome filter. The engine retains at most 256 trials per analysis unit and 65,536 per project. Check `truncated` before using the counts. Reports include up to 1,000 decisions. An incomplete analysis can make the record unavailable.

### Explain a function entry

Open the two Linux x86-64 control flow builds in their own projects. Use an exact entry name or address.

```sh
gut --project control_flow-O0 entry-evidence gcd
gut --project control_flow-O2 entry-evidence main
gut --json --project control_flow-O2 entry-evidence 0x1002040 --limit 4
```

In O0 the ELF file already identifies `gcd`. The call at `0x1002267` appears as **reference only**. In the stripped O2 build the constants pass found a pointer at `0x100194d`. The same analysis of the startup function at `0x1001930` also identified `main` at `0x1001cc0`.

The heading names the source of the visible function entry. Each row names the source of a visible call or pointer. **Also claimed entry** means the same unit of work supplied both the reference and a function claim at the destination. Several references can support one claim. This records the current evidence and cannot establish which reference was found first. For entries visited by the leftover code pass, the command also prints its recorded decision.

Export with `--coverage` to include the first page of evidence for each exported function. In the [offline report](../interface/README.md#inspect-unexplained-bytes), select the function and open **Coverage** → **Function entry evidence**.

In JSON, `EntryEvidence.page.total` counts incoming calls and pointers, and `claims` counts rows with `claims_entry` set. Both cover every page. The O2 stub at `0x1002040` has 13 calls. Continue with the returned `--after` value. The command refuses an incomplete analysis or a scan over 65,536 incoming reference records. Recheck after edits. For example, removing the O0 caller `main` withdraws its reference to `gcd` and undo restores it.

## Terms

- **Basic block.** A run of instructions with one entry at the top and one exit at the bottom.
- **Call fixup.** A replacement effect for a helper function that does not behave like a normal call.
- **Cross-reference.** A record that one address uses another, for example by a call, a jump, a read, or a write.
- **Fall-through.** The instruction that runs next when no branch is taken.
- **Global pointer.** A register that holds one fixed data address for the whole program.
- **Jump table.** An array of addresses or offsets that an indirect jump uses to select a case.
- **Prolog and epilog.** The instructions that set up a stack frame at the start of a function and remove it at the end.
- **Purge.** The number of argument bytes that a function removes from the stack when it returns.
- **Relocation.** A note in the file that says which bytes hold an address that the loader must adjust.
- **Tail call.** A jump to another function in the last step of a function, in place of a call and a return.
- **Thunk.** A small function that only passes control to another function.
