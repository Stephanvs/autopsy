# Run the executable decompiler slice

Build with the installed Blood and LLVM toolchains on `PATH`:

```text
blood build gutted.tools.decompiler.main -o build/decompiler.exe
./build/decompiler.exe tools/decompiler-example.json
```

The job contains a language ID, an entry address, contiguous function bytes as hexadecimal, and an integer prototype.
The tool loads the repository's processor definitions and calls the real processor engine.
It prints standalone C with fixed-width arithmetic helpers. Compile the output with Clang.
The default view has structured control flow. Select a boundary with `--stage lifted`, `frame`, `values`, or `source`.
`--raw` is an alias for the lifted view.

Supported language IDs are `x86:LE:64:default` and `AARCH64:LE:64:v8A`, with Linux integer calling conventions.
Prototype spellings are `void`, `bool`, `i8`, `u8`, `i16`, `u16`, `i32`, `u32`, `i64`, `u64`, `ptr`, `i32*`, and `u8*`.
The result cannot be an aggregate. Variadic calls, unknown callees, indirect transfers, floating point, and dynamic stack addresses are refused.
Function names must be C identifiers distinct from the runtime helpers. Parameter names are made unique when they conflict with generated C names.
Calls are records with `address`, `name`, `result`, and `parameters`. A call to the current entry uses its own prototype automatically.
Register and stack argument reads become explicit operands before frame promotion.
Generated calls remain C extern declarations. Link implementations when compiling a function that calls them.
The witness uses host pointers. It does not relocate absolute machine globals into host memory.

`--answers path.json` also runs the cases in the isolated machine-code emulator.
Each case has `arguments` and optional byte `data`, mapped at `0x60000000`.
External callees need optional hexadecimal `bytes` in their call records for this execution check.
Answers contain the raw return register, data after the call, and the emulator's stop reason.
Without `--answers`, the tool prints C and does not execute the function.

The slice limits input to 64 KiB, 4,096 instructions, 4,096 blocks, and 65,536 lifted operations.
It supports fixed frame accesses within 8 KiB on either side of the entry stack pointer.
Uncertain stack addresses and oversized frames are refused even when the frame escapes.
The value arena has 262,144 entries and the origin arena has 1,048,576 entries.
Repeated extraction and origin expansion consume cumulative work budgets, including repeated visits.
There are additional solver, span, and text limits. A failure exits with status 1 and prints no C.
The current limit diagnostic does not identify which counter ran out.
Job files have a 32 MiB read limit. The core packages have `caps: []`.

## Reproduce the comparisons

The differential runner compiles and executes generated C from the known fixtures.
It compares return values and memory with both the machine emulator and independent source-derived results.
Every subprocess has a timeout of 110 seconds. Run these batches separately:

```text
python tools/decompiler_verify.py --all-stages --count 128 --export
python tools/decompiler_verify.py --retained --all-stages --count 128
python tools/decompiler_verify.py --extra --all-stages --count 128
python tools/decompiler_verify.py --extra --stage source --c-opt 2 --count 128
python tools/decompiler_verify.py --extra --stage source --stress-names --count 128
```

`--oracle directory` optionally measures the matching Ghidra text in the supplied oracle output directory.
An absent standalone Ghidra function remains absent in the report. It does not get a fabricated comparison.
Reports and generated jobs are under `build/decompiler`. `--filter text` selects a build or function name.
`--job path.json` checks one trusted custom fixture using one of the runner's source-result specifications.

Original optimized samples retain several functions that the oracle's function table omits.
Their locations are the existing emulator fixtures' locations. No source pattern is used in the decompiler.
The optimized static `checksum` was inlined. The retained suite extracts its body from the sample source and compiles it with retention attributes.
That suite also supplies AArch64 O0 code, which is not present in the shipped Linux sample set.
Fixture compilation disables vectorization and inlining to keep the independent integer tests within the slice's domain.

The extra suite covers pointer writes, aliasing pointers, signed division, 64-bit results, 128-bit multiplication, carries, recursive callees, tail calls, eight arguments, and escaped locals.
One escaped-local test passes the address as an integer, so a prototype's type cannot conceal an alias.
Blood tests also compile a literal wide IR graph at C O0 and O2, check origin retention and structuring edges, exercise damaged bytes, and reject a 50,000-block graph at the budget.
The 5,000-write regression uses the native runner. The VM runner's 64 MiB cap refuses this test.
Each differential-runner invocation compiles its fixtures in a separate temporary directory.
`decompiler_results.json` records the final run. `decompiler_examples` contains the exact requested source-view outputs.
The complete design and the unimplemented production work are in [the design](../docs/design/decompiler.md).
