# The command line

This is the plan for the `gut` command. The table under [What exists today](#what-exists-today) says how far it is.

## What it looks like

```sh
gut open samples/bin/linux-x86_64/control_flow-O0
gut overview
gut symbols --kind function --sort references --descending --limit 5
gut list functions
gut list coverage
gut list strings --matching "%s%s"
gut find operand snprintf
gut find mnemonic DIV --function gcd
gut find immediate 30..84 --function main
gut strings-report --count
gut show "next-function(gcd)"
gut dump gcd --count 16 --marks
gut disassemble gcd
gut disassemble gcd+0x15 --count 2 --address function --byte-group 2
gut call-tree puts --callers --depth 2
gut graph flow gcd --format svg > gcd.svg
gut graph callers gcd --format json
gut graph neighborhood copy_twice --depth 2 --format svg > calls.svg
gut decompile gcd
gut decompile gcd --literal 1=hex
gut tree gcd
gut calls snprintf
gut diagnose gcd
gut metrics gcd
gut comment gcd "Euclidean algorithm" --position header
gut list comments
gut comment-history gcd
gut find local b --function gcd
gut export c gcd classify > selected.c
gut emulate gcd 48 18
gut bookmark gcd+0x15 "Remainder" --group Arithmetic
gut list bookmarks
gut export listing gcd > gcd.lst
gut export html gcd main --callees --bookmarks --syntax > control-flow.html
gut rename-local gcd b divisor
gut rename gcd greatest_divisor
gut --json decompile greatest_divisor
gut undo
gut undo
```

A place can be a name such as `main`, an address such as `0x401000`, or a generated name such as `function_401000`. You can also use `main+4` or [navigate by file offset, RVA or nearby function](search/README.md#navigate-by-address).

## Projects

`gut open FILE` makes a project in the current folder. For example, opening `samples/bin/linux-x86_64/control_flow-O0` creates `control_flow-O0.gut`. The project holds a copy of the file and a journal of edits.

A command uses the project in the current folder. If the folder has more than one project, the command lists them and stops, and `--project NAME` chooses. There is no hidden current project.

Use `gut identify FILE` to see the choices in a universal Mach-O file or an archive. Use the printed selectors with `open`, for example `gut open lib.a:arm64:main.o`. The project stores the selected bytes. See [loading](loading/README.md#choose-an-architecture-or-archive-member) for duplicate names and thin archives.

For a program with debug information, `gut disassemble push --source` adds file and line annotations. You can also use a source location as a place, for example `gut show data_types.c:49`. Use `gut show type specimen` for the member names and offsets of a type. See [symbols](symbols/README.md#use-debug-information) for companion files.

To change the parameters in the example, use `gut retype gcd "unsigned gcd(unsigned left, unsigned right)"` and run `gut decompile gcd` again. Use `gut undo` to restore the previous signature. To apply many declarations together, use `gut import types FILE` with a [C header](types/README.md#import-a-c-header).

Every change is on disk before the command says that it is done. `gut undo` therefore works on a change that another process made yesterday.

`gut` keeps reusable analysis outside the project in your system cache. Set `GUT_CACHE` to an absolute path to choose its directory, or set it to an empty string to disable it. Use a private directory. Cache files can contain program data and edits. The project still opens if the cache is missing, damaged or from another build.

`gut analyze` starts again from the program and the current journals, reads the installed library and refreshes the cache. Use `gut list problems` to inspect work that could not finish.

## Commands

The first group makes Gutted useful for reading a program. Each later group opens another area of the [feature index](README.md).

| Command | What it does | Area |
|---|---|---|
| **Read a program** | | |
| `identify FILE...` | Say which format each file has | [loading](loading/README.md) |
| `open FILE` | Make a project, load the file and analyze it | [loading](loading/README.md) |
| `overview` | Summarize the file, address range, processor and analysis results | [loading](loading/README.md#inspect-a-project) |
| `list KIND` | List functions, strings, imports, exports, regions, symbols, types or problems | [symbols](symbols/README.md), [search](search/README.md) |
| `strings-report` | Write complete quoted string definitions and their total to standard output | [string report](search/README.md#save-a-string-report) |
| `symbols` | Filter and sort primary names and aliases by origin, kind and reference count | [symbol table](symbols/README.md#browse-the-symbol-table) |
| `find-types` | Search stored declarations by name, kind, member, size, offset or enum value | [type search](types/README.md#find-a-type) |
| `diff-notes SOURCE` | Compare comments, bookmarks and personal labels at the same addresses | [annotation differences](comparison/README.md#compare-annotations-by-address) |
| `show PLACE` | Say what is known at a place, and who says it | [disassembly](disassembly/README.md) |
| `dump PLACE` | Show bytes as numbers and text | [program and file bytes](#inspect-program-and-file-bytes) |
| `disassemble PLACE` | Print instructions and data with optional [address and byte formats](disassembly/README.md#format-a-listing) | [disassembly](disassembly/README.md) |
| `decompile FUNCTION [--argument-names]` | Print pseudocode with optional argument labels and layout options | [decompiler](decompiler/README.md#format-pseudocode) |
| `tree FUNCTION` | Read typed statements and expressions with variable IDs and instruction origins | [syntax trees](decompiler/README.md#inspect-a-syntax-tree) |
| `calls FUNCTION [--argument-names]` | List direct calls with their recovered arguments | [call expressions](decompiler/README.md#inspect-calls-and-recovery-quality) |
| `diagnose [FUNCTION] [--problems]` | Compare instruction counts with source size and inspect warnings | [diagnostics](decompiler/README.md#inspect-calls-and-recovery-quality) |
| `metrics [FUNCTION]` | Count bytes, blocks, edges, complexity, callers and callees | [function metrics](graphs/README.md#measure-functions) |
| `call-tree FUNCTION [--callers\|--callees] [--depth N]` | Trace each branch in call order, with recursion and import markers | [call trees](graphs/README.md#read-a-call-tree) |
| `name-history PLACE`, `search-old-names NAME` | Read visible renames or look up a former spelling | [symbol history](symbols/README.md#follow-a-rename) |
| `prototype FUNCTION [--void-result] [--apply TOKEN]` | Review the inferred declaration, optionally discard the return value, or save the reviewed declaration | [decompiler](decompiler/README.md#review-a-recovered-prototype) |
| `references PLACE` | List what uses a place, or what a place uses | [search](search/README.md) |
| `find KIND QUERY` | Search stored text, instructions, memory or the original file | [search](search/README.md#search-a-project) |
| **Change what is known** | | |
| `bookmark PLACE TEXT [ALSO...] [--group NAME]` | Mark one or more places with a description | [search](search/README.md#bookmark-a-place) |
| `remove bookmark PLACE [ALSO...]` | Remove the selected bookmarks in a single undoable change | [search](search/README.md#bookmark-a-place) |
| `rename-local FUNCTION VARIABLE NAME` | Rename a parameter or local variable using its current spelling in the pseudocode | [decompiler](decompiler/README.md) |
| `comment PLACE TEXT [--position KIND] [--append]` | Set a function header or annotate an item before, beside or after it | [comments](disassembly/README.md#annotate-a-program) |
| `list comments`, `comment-history PLACE` | Read the current notes or inspect past edits to a place | [comments](disassembly/README.md#annotate-a-program) |
| `rename`, `retype`, `tag` | Give a place a name, a type or a tag | [types](types/README.md), [symbols](symbols/README.md) |
| `define KIND PLACE`, `remove KIND PLACE` | Say that a function, code or data is there, or is not | [disassembly](disassembly/README.md) |
| `patch PLACE BYTES` | Change bytes, or assemble an instruction in place | [disassembly](disassembly/README.md) |
| `undo`, `redo`, `history` | Take back a change, make it again, list all of them | [collaboration](collaboration/README.md) |
| `analyze` | Run an analysis again, or choose which ones run | [analysis](analysis/README.md) |
| **Use other knowledge** | | |
| `import types FILE`, `import symbols FILE` | Read a C header, a type library, a PDB or DWARF data | [types](types/README.md), [symbols](symbols/README.md) |
| `signatures make`, `signatures apply` | Recognize the functions of known libraries | [signatures](signatures/README.md) |
| `compare SOURCE` | Find matching, ambiguous and unmatched functions across two projects | [comparison](comparison/README.md) |
| `diff SOURCE OLD NEW` | Read two functions side by side and see which instructions changed | [comparison](comparison/README.md#compare-two-functions) |
| `transfer SOURCE KIND PLACE` | Review a name, comment or bookmark before copying it to a unique byte match | [comparison](comparison/README.md#review-and-copy-an-annotation) |
| `merge OTHER` | Join the work of two people on one file | [collaboration](collaboration/README.md) |
| **Take it further** | | |
| `graph KIND PLACE` | Export a call, flow or reference graph in eleven formats | [graphs](graphs/README.md) |
| `export KIND` | Write a listing, C code, a header, the patched program or the whole project | [loading](loading/README.md) |
| `emulate FUNCTION [ARGUMENTS...] [--steps N]` | Evaluate an integer function in isolated memory | [emulation](emulation/README.md) |
| `debug PROGRAM` | Run a program, or attach to one, with the same names and types | [debugging](debugging/README.md) |
| `unpack`, `triage` | Look into packed and hostile files | [malware](malware/README.md) |
| `run SCRIPT` | Run a script against a project | [scripting](scripting/README.md) |
| `serve` | Offer the same requests to AI agents over MCP | [assistants](assistants/README.md) |

Recovery that depends on the source language, such as C++ classes or Go types, has no command of its own. It runs as part of `analyze` and shows up in the other commands. The [languages](languages/README.md) area describes it.

## Inspect program and file bytes

`gut dump PLACE` reads memory at a name or address, including fixups and patches. Use `file:0x0` for the start of the original file or `"file-offset(gcd)"` for the file bytes at `gcd`. The command leaves the project unchanged.

The first four bytes of the Linux sample identify an ELF file.

```console
$ gut dump file:0x0 --count 4 --marks
file:0x0  7f 45 4c 46  .ELF  FFFF
```

| Option | Default | Meaning |
|---|---|---|
| `--count` | `128` | Range length in bytes, 1 to 4096, including unmapped addresses |
| `--columns` | `16` | Bytes per row, 1 to 64 |
| `--offset` | `0` | Blank byte positions before the first byte. Must be less than `--columns`. |
| `--group` | `1` | Bytes per number. Choose 1 through 8, 10 or 16. The group size must divide `--columns` evenly. |
| `--radix` | `16` | Number base, 2, 8, 10 or 16 |
| `--signed` | Off | Show signed integers. Requires `--radix 10`. |
| `--formats` | Off | Choose columns in order from `hex`, `decimal`, `signed`, `octal`, `binary`, `float` and `hexfloat`. Omit `--radix` and `--signed` when using this option. |
| `--order` | `native` | Byte order for numbers, UTF-16 and UTF-32. Use the program's order (`native`), `little` or `big`. |
| `--encoding` | `ascii` | Text encoding, `ascii`, `utf8`, `utf16` or `utf32` |
| `--marks` | Off | Add one mark per byte. `C` means code, `D` data, `-` padding, `?` unknown and `F` original file. |

For example, `gut dump gcd --group 4 --order little --radix 10 --signed` reads signed 32-bit little-endian integers. Use `--columns 12 --group 3 --formats hex,signed` for four [24-bit integers](types/README.md#use-integers-of-3-5-6-or-7-bytes) per row.

Use `gut dump gcd --count 16 --group 4 --formats hex,decimal,signed,float` to see four interpretations of the same words. The `float` column prints decimal readings of 4-byte or 8-byte IEEE values. For an [exact hexadecimal reading](types/README.md#interpret-bytes-at-an-address), use `hexfloat` with groups of 2, 4, 8, 10 or 16 bytes. For example, `--columns 20 --group 10 --formats hex,hexfloat` reads two x87 values per row. Both floating-point formats honor `--order` and show partial groups as hexadecimal bytes with a `0x` prefix. Each column keeps its own links to the same addresses.

Each row starts with the address of its first byte. Gutted skips holes, leaves blank positions to preserve alignment and marks each subsequent region with `new region`. A partial group uses only the available bytes. Numbers and characters stop at region boundaries. The dump stops at the end of the file or address space. If the range contains no readable bytes, the command returns `NotFound`.

The text column shows `.` for invalid bytes and control characters. A character can span rows. Each continuation byte shows as `·`. UTF-16 and UTF-32 characters start at addresses divisible by 2 and 4 respectively. Wide glyphs can shift later columns in the terminal.

`gut --json dump gcd --marks` returns `Table.table`. Its `columns` are `address`, `values`, `text`, optional `marks` and, for multiple regions, `region`. Each entry in `rows[].cells[]` has `text` and `spans`. A span gives the token kind (`ink`), its first source address (`at`) and any related region or coverage fact (`about`). The offsets `from` (inclusive) and `to` (exclusive) count UTF-8 bytes within the cell.

## Output

Without options, a command prints text for a person. `--json` prints the same answer for a program. Long lists stop after 1,000 rows and say how to continue.

Redirect exports to a file in a shell that preserves UTF-8. On Windows, PowerShell 7.4 and later preserve the bytes written by `gut.exe`. In Windows PowerShell 5.1 use `cmd.exe` for redirection.

| Exit code | Meaning |
|---|---|
| 0 | The command did what it says. |
| 1 | The request failed. The message says why and what to do. |
| 2 | The command line itself was wrong. |

A damaged file is not a failure. The command answers with what it could read, and `gut list problems` says what is wrong with the rest.

## How it stays small

The library has one type for everything that a front end can ask, `Request`, and one for what comes back, `Answer`. Blood derives both the command line parser and the JSON format from `Request`. The command does four things:

1. It turns the words into a `Request`.
2. It hands the library the bytes of the project.
3. It writes the new line of the journal, if there is one.
4. It prints the `Answer`.

The planned MCP server will read the same `Request` from a message. A graphical interface will be able to make one from a click.

## What exists today

| Command | State |
|---|---|
| `identify`, `open`, `analyze` | Identify files, make a project and repeat the full analysis |
| `overview` | Report file and memory properties, counts and analysis problems |
| `check-coverage` | [Check instruction and data coverage](analysis/README.md#check-instruction-and-data-coverage) against a minimum percentage |
| `list unreferenced` | [Find function entries without known references](search/README.md#find-unreferenced-functions) |
| `bookmark`, `list bookmarks`, `remove bookmark` | Save, find and remove [project bookmarks](search/README.md#bookmark-a-place) |
| `emulate` | [Evaluate a function](emulation/README.md) on supported Linux ELF targets and report its return value or stop reason |
| `list`, `show`, `references`, `disassemble` | Inspect project facts, references and instructions |
| `dump` | [Inspect program and file bytes](#inspect-program-and-file-bytes) as numbers and text, with optional coverage marks |
| `find` | Search [names, comments and instructions](search/README.md#names-comments-and-instructions) or [bytes, encoded text and numbers](search/README.md#bytes-and-numbers). Use `--preview` to check a byte pattern. |
| `find pseudocode`, `find local` | [Search recovered lines](decompiler/README.md#search-pseudocode) and follow a local variable through a function |
| `find immediate` | [Find a constant or range](search/README.md#find-numeric-operands-and-integer-data) in decoded instructions and integer data |
| `strings-report` | [Count or save string definitions](search/README.md#save-a-string-report) by address and text |
| `list strings`, `list coverage` | Find [strings and their uses](disassembly/README.md#strings-and-typed-data-in-gutted) and check [how many executable bytes belong to functions](analysis/README.md#function-discovery-and-coverage) |
| `import types`, `retype` | Import a [C header](types/README.md#import-a-c-header) or assign a type or prototype to a single place |
| `interpret PLACE KIND` | [Read an identifier, variable-length integer, timestamp, packed color or floating-point value](types/README.md#interpret-bytes-at-an-address) without editing the project |
| `preview-values PLACE` | [Compare several readings](types/README.md#preview-several-readings) of the same bytes in the order you choose |
| `enum-value NAME VALUE` | [Explain an integer](types/README.md#read-an-enum-value) using an enum's constants and any remaining bits |
| `layout NAME` | [Inspect member offsets, sizes and padding](types/README.md#inspect-a-record-layout) in nested structures and unions |
| `import symbols`, `show type`, `disassemble --source` | Read [debug information](symbols/README.md#use-debug-information) and inspect types and source locations |
| `decompile`, `tree` | Recover [C-like pseudocode](decompiler/README.md) or inspect its typed syntax tree on x86-64 and AArch64 |
| `ir FUNCTION [--stage STAGE]` | [Inspect a decompiler stage](decompiler/README.md#choose-an-ir-stage) and [trace constants to instructions](decompiler/README.md#trace-a-constant-to-an-instruction) |
| `ir-uses FUNCTION VALUE` | [Follow a live value](decompiler/README.md#follow-an-ir-value) to its definition, ordered inputs and direct users |
| `ir-block FUNCTION BLOCK` | [Inspect a block](decompiler/README.md#inspect-an-ir-block) with its predecessors, operations and exit. Use the same `--stage` on all three commands. |
| `discovery` | Review [accepted and rejected function entries](analysis/README.md#review-function-entry-decisions) from the leftover code pass |
| `entry-evidence FUNCTION` | [Explain a function entry](analysis/README.md#explain-a-function-entry) with calls, pointers and recorded decisions |
| `calls`, `diagnose`, `metrics` | Read [call expressions and recovery diagnostics](decompiler/README.md#inspect-calls-and-recovery-quality) or [measure control flow](graphs/README.md#measure-functions) |
| `name-history`, `search-old-names` | [Follow a renamed symbol](symbols/README.md#follow-a-rename) through edits, undo and redo |
| `symbols`, `find-types` | [Find names and aliases](symbols/README.md#browse-the-symbol-table) and [search type declarations](types/README.md#find-a-type) |
| `diff-notes` | [Compare stored annotations](comparison/README.md#compare-annotations-by-address) without editing either project |
| `diff-references` | [Compare reference types and targets](comparison/README.md#compare-references) at each address and operand |
| `diff-records` | [Compare imports, exports, relocations, problems, properties, names and processor modes](comparison/README.md#compare-project-records) |
| `diff-types` | [Compare saved declarations and members](comparison/README.md#compare-saved-types) by name |
| `compare`, `diff`, `diff-map` | [Match functions](comparison/README.md#compare-two-builds), align instructions or [compare memory maps](comparison/README.md#compare-memory-maps) |
| `match-symbols`, `match-data` | [Match stored names or defined data](comparison/README.md#match-symbols-or-defined-data) across builds |
| `similar-symbols SOURCE` | [Rank similar names](comparison/README.md#match-similar-symbol-names) across builds by shared three-character sequences |
| `comment`, `remove comment`, `list comments`, `comment-history` | [Edit positioned comments and review their history](disassembly/README.md#annotate-a-program) |
| `export c` | Write [selected functions or a page of project pseudocode](decompiler/README.md#export-pseudocode) to standard output. Add `--callees` to follow calls from selected functions. Both C and HTML accept [`--argument-names`](decompiler/README.md#label-call-arguments). |
| `export listing`, `export html` | Save a [text listing](loading/README.md#export-assembly) or a [standalone code browser](interface/README.md#browse-an-offline-report) with assembly and pseudocode |
| `export ir` | [Save optimized SSA graphs as JSON](decompiler/README.md#export-optimized-ir) for a selection, its callees or the whole project |
| `program-graph` | [Draw every known call or only calls between selected functions](graphs/README.md#draw-a-program-call-graph) |
| `call-tree`, `graph flow`, `graph calls`, `graph callers`, `graph neighborhood` | Read a [call tree](graphs/README.md#read-a-call-tree) or export [basic blocks and call sites](graphs/README.md#draw-a-graph). Use `--depth` to follow calls through several functions. |
| `graph refs-from`, `graph refs-to` | Trace references from or to an exact address. Use `--depth` to follow more than one link. |
| `rename`, `rename-local`, `comment`, `remove`, `accept`, `undo`, `redo` | Edit the project and review suggestions |
| Other commands above | Planned |
