# Implementation order

The [feature index](README.md) groups work by subsystem. A person reading a program crosses several of those groups in the first few minutes. Gutted already had a loader, instruction decoder, decompiler, emulator and edit journal. Putting those results together makes them useful earlier and exposes disagreements between the engines.

## Try the current workflow

Run these commands from the repository root with `gut` on your path.

```sh
gut open samples/bin/linux-x86_64/control_flow-O0
gut overview
gut list strings --function main --callees --matching "%s%s"
gut find mnemonic DIV --function gcd
gut bookmark gcd+0x15 "Remainder" --group Arithmetic
gut export html gcd main --callees --bookmarks > control-flow.html
gut emulate gcd 48 18
```

The overview should count 21 functions. In the [report](interface/README.md#browse-an-offline-report), select `Remainder` and check that `%` and `DIV` share address `0x1001f55`. The [emulated call](emulation/README.md) should return `6`. The [source](../samples/src/control_flow.c) gives an independent check. Run `gut list bookmarks` in a new terminal in the same folder to pick up where you left off.

In the report, open **Strings** and filter for `%s%s`. The result leads to `copy_twice` at the instruction listed by the command. The [stripped sample](interface/README.md#follow-a-string-to-its-users) shows how the same process works when local function names are gone.

## What comes next

Finish the smallest change that lets someone complete the next task. A wrong answer in an earlier task takes priority over a new command. Keep the request and its structured result in the Blood library so the CLI and future clients can share the same behavior.

| Order | Task | Work and acceptance check |
|---|---|---|
| 1 | Trust a result on optimized code | Improve [decompiler](decompiler/README.md) origin tracking, parameters and return types. Compare the same functions on both optimization levels and architectures. Every unsupported operation should have a visible diagnostic. |
| 2 | Read an unfamiliar stripped file | Follow an import to its uses as you can now do with strings. Connect the report to [function discovery](analysis/README.md) and [coverage](search/README.md) so readers can see which bytes remain unexplained. |
| 3 | Refine the analysis and resume | Extend [types](types/README.md), local-variable edits and bookmarks. Reopen a project, verify the same names and types in every view, then undo an edit without losing unrelated work. |
| 4 | Compare two builds | Start [comparison](comparison/README.md) with exact function matches. Show ambiguous matches separately. Let a person review a proposed annotation transfer and undo it. |
| 5 | Automate a repeatable review | Expose the tested requests through [scripting](scripting/README.md) and a local [MCP interface](assistants/README.md). Check that clients receive the same rows, links, warnings and continuation cursors as the CLI. |
| 6 | Work in a live desktop project | Build the editable [interface](interface/README.md) around the shared request API. Open, navigate, edit, save and reopen the same project from either client. |

Add processor and format support alongside these tasks when a sample exposes a gap. The [scoreboard](features.md) tracks all 19 areas, including work outside this sequence. A partial row still needs work even if one sample passes.
