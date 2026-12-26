# Implementation order

The [feature index](README.md) groups work by subsystem. A person reading a program crosses several of those groups in the first few minutes. Gutted already had a loader, instruction decoder, decompiler, emulator and edit journal. Putting those results together makes them useful earlier and exposes disagreements between the engines.

## Try the current workflow

Run these commands from the repository root with `gut` on your path.

```sh
gut open samples/bin/linux-x86_64/control_flow-O0
gut overview
gut symbols --kind function --sort references --descending --limit 5
gut dump gcd --count 16 --marks
gut list strings --function main --callees --matching "%s%s"
gut list imports --function main --callees --matching snprintf
gut find mnemonic DIV --function gcd
gut decompile gcd --literal 1=hex
gut bookmark gcd+0x15 "Remainder" --group Arithmetic
gut export html gcd main --callees --bookmarks --coverage > control-flow.html
gut emulate gcd 48 18
```

The overview should count 21 functions. In the [report](interface/README.md#browse-an-offline-report), select `Remainder` and check that `%` and `DIV` share address `0x1001f55`. The [emulated call](emulation/README.md) should return `6`. The [source](../samples/src/control_flow.c) gives an independent check. Run `gut list bookmarks` in a new terminal in the same folder to pick up where you left off.

Run `gut prototype first_pair_with_sum` to [review the inferred signature](decompiler/README.md#review-a-recovered-prototype). After saving it, compare `gut decompile main --argument-names` with the original caller. Try the [void correction](decompiler/README.md#correct-a-false-return-value) on `countdown` and check that every call to `puts` survives.

In `gcd`, open [Calls](graphs/README.md#explore-calls-in-an-offline-report) and choose **Callers**. Select `main` and press Shift+Enter to visit the call site. Press G and enter `file:0xf55` to return to the division using the original file offset.

In the report, open **Strings** and filter for `%s%s`. The result leads to `copy_twice` at the instruction listed by the command. The [stripped sample](interface/README.md#follow-a-string-to-its-users) shows how the same process works when local function names are gone.

In **Imports**, select `snprintf` to see its callers. [Filter by the caller](interface/README.md#filter-sort-and-share-results), sort by use address and copy the matching rows. In **Coverage**, [preview the instructions](interface/README.md#inspect-unexplained-bytes) in an unexplained range. Next, [compare two functions](comparison/README.md#compare-two-functions) and review a comment transfer to a relocated instruction. Undo the transfer and verify that the source project still has the comment.

## What comes next

Finish the smallest change that lets someone complete the next task. A wrong answer in an earlier task takes priority over a new command. Keep the request and its structured result in the Blood library so the CLI and future clients can share the same behavior.

| Order | Task | Work and acceptance check |
|---|---|---|
| 1 | Trust a result on optimized code | [Compare IR stages](decompiler/README.md#choose-an-ir-stage) to find where a value loses its origin or type. Check parameters and returns on both optimization levels and architectures. Every unsupported operation should have a visible diagnostic. |
| 2 | Read an unfamiliar stripped file | [Explain an entry](analysis/README.md#explain-a-function-entry) using recorded trials, calls and pointers in the CLI and offline report. Extend the evidence to explain why an incoming pointer was accepted and how a competing entry was ruled out. |
| 3 | Refine the analysis and resume | Extend [types](types/README.md), local-variable edits and bookmarks. Reopen a project, verify the same names and types in every view, then undo an edit without losing unrelated work. |
| 4 | Compare two builds | Save decisions about ambiguous [matches](comparison/README.md). Reopen both projects and verify which pairs were accepted, rejected or left for review. |
| 5 | Automate a repeatable review | Expose the tested requests through [scripting](scripting/README.md) and a local [MCP interface](assistants/README.md). Check that clients receive the same rows, links, warnings and continuation cursors as the CLI. |
| 6 | Work in a live desktop project | Build the editable [interface](interface/README.md) around the shared request API. Open, navigate, edit, save and reopen the same project from either client. |

Add processor and format support alongside these tasks when a sample exposes a gap. The [scoreboard](features.md) tracks all 19 areas, including work outside this sequence. A partial row still needs work even if one sample passes.

### Prioritize by sample results

Run `python -B tools/check_cli.py PATH_TO_GUT --only ir_corpus ir_float float_source` to check the graphs and [floating-point output](decompiler/README.md#read-floating-point-arithmetic). Across 858 functions in 16 builds, scalar floating-point recovery reduced warnings from 700 in 172 functions to 320 in 52. Of those remaining, 296 concern floating-point operations and conversions. These counts reflect the mix of code in the samples.

With Clang or GCC installed, the last check compiles six recovered copies of `average_temperature` at two optimization levels. It compares each result bit for bit with the original C for 79 lists, including the empty list. It also checks the types and layout in `push` without executing its absolute-address write.

The corpus check also counts individual operations. A warning appears once per operation name in each function, so repeated uses can share one warning. All 2,788 remaining floating-point placeholders in the optimized graphs involve a ten-byte input or result. Of these, 1,496 have two ten-byte inputs and a ten-byte result.

Start with the [x87 widths](decompiler/README.md#distinguish-x87-precision-from-storage) at `0x140006936` in the Windows x86-64 `data_types-O0.exe` sample. Follow each stack register through the surrounding loads, operations and pops. Compare the resulting values with extended-precision arithmetic before replacing a placeholder.

## Work in parallel

Group related rows around a shared operation and a sample that proves it works. For example, one set of result columns supplies the report's filter rules, sort keys, clipboard values and CSV headings. A new list can reuse all four.

Give each contributor a separate implementation and its tests. Agree on the request, result fields and example first. Keep registration, shared fixtures and the generated scoreboard with the person integrating the batch. Build once, run [focused checks](../README.md#work-on-gutted) during development, then run all sample workflows alongside native tests. A change to a shared result must pass the checks for every consumer.
