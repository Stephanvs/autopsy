# Comparison

Comparison answers two questions about a binary that somebody has already studied. The first is what changed between two programs, two saved states of one program, or two functions. The second is how to move finished work, such as names, types and comments, from an old version of a program to a new one. A vendor ships an update, the addresses shift, and the notes from last month no longer line up. This area finds which old function became which new function, shows what differs, and copies the notes across.

The full list is in [features.tsv](features.tsv).

## Compare two builds

Start in the repository root. Open both builds once. If you have already opened a sample, reuse its project.

```sh
gut open samples/bin/linux-x86_64/control_flow-O0
gut open samples/bin/linux-x86_64/control_flow-O2
gut --project control_flow-O2 compare control_flow-O0
gut --project control_flow-O2 compare control_flow-O0 --by mnemonics
gut --project control_flow-O2 compare control_flow-O0 --unmatched
```

The argument to `compare` names the source project. The current project is the destination. Both projects keep their edits and suggestions. The comparison reads one snapshot at a time and requires the same processor variant on both sides.

The default comparison uses every byte in the recovered body, including byte edits. It reads body parts in address order, skips gaps and counts overlaps once. The sample has six unique byte pairs. One links `__libc_csu_fini` at `0x10023a0` to `function_1002020` at `0x1002020`. The other five show why you should check the operands. For example, the same six-byte jump at two addresses leads to `snprintf` in one build and `puts` in the other. The terminal marks these functions with `[stub]`.

With `--by mnemonics`, Gutted compares ordered instruction names and ignores operands. Seven jump stubs on the source side and six on the destination side share one sequence. Each appears separately in the ambiguous group identified by `0x10023c0`. Only a sequence that occurs once on each side produces a unique pair.

Use `--unmatched` to list complete functions with no counterpart under the chosen method. A missing or unreadable body or a failed flow walk counts as incomplete. Check `gut list problems` in the affected project before drawing conclusions about missing code.

Use `--limit 5` and continue with the returned `--after` value, keeping both projects and the options unchanged. Each page reports totals for the whole comparison. In `--json` output, `Comparison.page.rows` contains unique pairs, members of ambiguous groups or unmatched functions. Each address belongs to the indicated project. Length counts bytes or instructions according to the method.

Run `python tools/check_compare.py PATH_TO_GUT` to check the results against disassembly on x86-64 and AArch64.

### Narrow a match

```sh
gut --project control_flow-O2 compare control_flow-O0 --by mnemonics --minimum-length 2 --unique
gut --project control_flow-O2 compare control_flow-O0 --source-from 0x10023a0 --source-through 0x10023a0 --destination-from 0x1002020 --destination-through 0x1002020
```

The first command omits one-instruction stubs and lists only unique pairs. The minimum uses bytes for the default method and instruction count for `--by mnemonics`. The summary counts short functions separately from incomplete and unmatched functions.

The second command compares two six-byte bodies. Each range selects entries, so even a range containing just the entry address includes the entire body. Use any combination of the four inclusive bounds. Names resolve in the project on their side. The two bounds on one side must use the same address space.

Gutted groups matches after restricting both sets of entries. A pair can be unique in the selection and ambiguous in the full program. Check the unrestricted result before transferring an annotation. The `transfer` command always checks the full projects. In JSON, `Comparison.page.scope` records the ranges and minimum length. `--unique` and `--unmatched` select different rows and cannot be combined.

### Match symbols or defined data

Use the same two Linux projects to find items that moved. Both commands are read-only and require completed analyses for the same processor variant.

```sh
gut --project control_flow-O2 match-symbols control_flow-O0
gut --project control_flow-O2 match-data control_flow-O0 --limit 5
gut --project control_flow-O2 match-data control_flow-O0 --minimum-length 9 --unique
```

`match-symbols` finds six unique imported functions in the unedited samples. It matches case-sensitive names within each kind, keeping functions, imported functions and data separate. It skips section names, standalone labels, automatic names and names borrowed by unnamed stubs.

Visible aliases participate even without a primary name. Each address counts once per matching name and kind, with the primary spelling preferred. The comparison accepts up to one million candidate names across both projects.

The symbol workflow renames `gcd` to `divisor` in O0. Its `gcd` alias still matches `gcd_01001AD0` at `0x1001ad0` in O2. Gutted strips a final hexadecimal address suffix only when it equals the symbol’s own offset. The suffix needs at least four digits after `_` or a prefix of `_0x`. External names keep their suffixes.

`match-data` compares every byte of each complete, visible data item, including patches and fixups. Types may differ. Clipped items, unreadable bytes and gaps filled with synthetic zeros count as incomplete. The minimum length defaults to one byte. The data workflow retypes the same four bytes at `0x1000988` and `0x100054f` as unsigned and signed integers. It finds 24 unique pairs and one duplicate group.

Both commands calculate confidence as `1 / (source count × destination count)`. A unique pair scores `1/1`. In the data workflow, eight source slots and seven destination slots hold the same eight zero bytes. This counts as one group with 15 member rows and confidence `1/56`. Check the surrounding code before inferring a shared purpose.

Both commands accept `--unique` to hide ambiguous rows while keeping group totals. Use `--limit` from 1 to 1,000 and continue with the returned `--after` value and the same filters. A group can span pages. JSON returns `SymbolMatches.page` or `MatchData.page`.

Run `python tools/workflow_match_symbols.py PATH_TO_GUT` and `python tools/workflow_match_data.py PATH_TO_GUT` to reproduce the edits and checks in temporary projects.

### Match similar symbol names

Use `similar-symbols` to look for possible renames. Try the two unedited Linux x86-64 projects above.

```sh
gut --project control_flow-O2 similar-symbols control_flow-O0
```

```text
2 similar symbol pairs at 60% or higher by trigram similarity.
import  external:0x7 printf -> external:0x4 snprintf  (score 8/10)
import  external:0x4 snprintf -> external:0x7 printf  (score 8/10)
```

Both builds import both functions. Each pair scores 80% even though `printf` writes to standard output and `snprintf` writes to a bounded buffer. Check the call sites and prototypes before carrying over annotations.

A trigram is a sequence of three consecutive Unicode code points. All four distinct trigrams in `printf` occur among the six in `snprintf`. The score is twice the shared count divided by the sum of the two counts, or `2 × 4 / (4 + 6)`. Set `--minimum-score` to a whole percentage from 1 to 100. The default is 60. A threshold of 80 keeps both pairs and 81 drops both.

The command uses the same case, kind, visibility and address suffix rules as `match-symbols`. Visible aliases carry an `[alias]` marker. For each name and kind at an address, the primary spelling wins. Equal names after suffix removal and names shorter than three code points are skipped.

Results appear highest score first. Use `--limit 1` to see the first pair and add `--after 1` to see the second. Keep both projects and the threshold unchanged. JSON returns the total, rows and next cursor in `SimilarSymbols.page`.

`--limit` accepts 1 to 1,000 pairs. A page can end early when its rows reach 2 MiB. The full comparison allows one million candidate names, 128 MiB of name text, two million destination trigram entries, 16 million visits to those entries and 250,000 qualifying pairs. Reducing the page size leaves these comparison limits unchanged.

Run `python tools/workflow_similar_symbols.py PATH_TO_GUT` to check imports, renamed functions and data in temporary projects.

## Compare memory maps

```sh
gut --project control_flow-O2 diff-map control_flow-O0 --limit 10
gut --project control_flow-O2 diff-map control_flow-O0 --from 0x1002030 --through 0x100203f
```

The first comparison reports 39 changed, eight removed and five added ranges in the two Linux x86-64 builds. Gutted splits the map at each visible region boundary in either project. Each row gives the affected inclusive range, then the full bounds, permissions and name of each visible region. A changed boundary can produce several rows. Holes on both sides produce none.

Both projects must use the same processor variant. The optional bounds use destination names or addresses. Use `--after` with the returned cursor to continue with the same selection. In JSON, `DiffMap.page.rows` contains the differences and every page includes the totals.

## Compare saved types

Use the two projects from the [annotation example](#compare-annotations-by-address) and a different C declaration for each. Save these two headers, then import them.

```c
// earlier.h
struct Packet { unsigned count; unsigned flags:3; char data[2]; };
```

```c
// later.h
struct Packet { unsigned count; unsigned flags:4; char data[4]; };
```

```sh
gut --project earlier import types earlier.h
gut --project later import types later.h
gut --project later diff-types earlier --name Packet --kind struct
```

Look for the change in the width of `flags` from three bits to four and the larger `data` array. The summary counts the changed definition once and the changed fields separately. Field order, offsets, types and bit positions participate in the comparison. Reordering enum members also counts as a change.

The comparison uses visible saved declarations, including suggestions. It excludes library and debug declarations. Names must match exactly, so renaming a type or field produces a removal and an addition. Use `--ignore-case` with `--name` for an ASCII case-insensitive filter. Repeat `--kind` to select structures, unions, enums, aliases or named function prototypes.

JSON stores the counts and rows in `DiffTypes.page`. A field or enum member has its own row, so a long declaration can span pages. Use `--limit` and the returned `--after` value to continue with the same filters.

## Compare references

```sh
gut --project control_flow-O2 diff-references control_flow-O0 --from main+0x63 --through main+0x74 --limit 2
gut --project control_flow-O2 diff-references control_flow-O0 --from main+0x63 --through main+0x74 --kind call --kind pointer
```

The first example finds two changed references, two removals and one addition. At `0x1001d23`, operand 0 changes from a jump to `0x1001d3f` to a call to `0x1002040`. These are exact address comparisons. To follow code that moved between builds, [match functions](#compare-two-builds) first.

Gutted pairs visible references by instruction or data address and operand. If either side has several targets for an operand, only shared targets pair up. Other targets appear as removals or additions. A filter matches either side of a change. Repeat `--kind` to include calls, jumps, reads, writes or pointers.

The optional inclusive bounds resolve in the destination and select the addresses where references start. Use the returned `--after` value to continue. JSON stores the rows in `DiffReferences.page.rows`. A page holds at most 1,000 differences. The scan considers up to four million entries across both projects and up to 65,536 per starting address in each project.

## Compare project records

Use the [two Linux builds](#compare-two-builds) to check which imports and saved addresses changed.

```sh
gut --project control_flow-O2 diff-records control_flow-O0 --kind import
gut --project control_flow-O2 diff-records control_flow-O0 --kind property
gut --project control_flow-O2 diff-records control_flow-O0 --kind relocation --limit 2
gut --project control_flow-O2 diff-records control_flow-O0 --kind name --kind mode --from main --through main+0x40
```

In the first comparison, six imports stay the same. The symbol at `external:0x6` changes from `atoi` to `strtol` and the import at `external:0x8` disappears. The second comparison shows the `C main` property changing from `0x10021a0` to `0x1001cc0`. The third finds eight removed and seven added relocations. Use `--after 2` with that command to see the next two differences.

Repeat `--kind` to combine categories. Without a filter, the comparison visits all seven categories in the following order. A symbol can contribute both an import or export record and a name record.

| Kind | What corresponds across the two projects | What to check |
|---|---|---|
| `import` | External address | Stored name, library, ordinal and version. An ordinal can stand alone. |
| `export` | Address of a primary export | Exported name |
| `relocation` | Start address | Recorded bytes and target address, including its address space |
| `problem` | Address, author, cause and subject | A different report at the same address produces a removal and an addition. |
| `property` | Program-wide property name | Saved value |
| `name` | Primary at an address, then aliases by spelling at that address | Full spelling, role and author. The old primary can remain visible as an alias after a rename. |
| `mode` | Address and processor variable | Saved value at that point. This does not infer a range of instructions that use the value. |

Both projects must use the same processor variant. The optional inclusive bounds `--from` and `--through` accept addresses or names in the destination. Either bound selects a single address space and excludes program-wide properties. Generated display names do not participate. These comparisons use addresses as stored, so a moved item can appear as a removal and an addition.

In JSON, `DiffRecords.page` counts all selected records. Only differences appear in `rows`. A missing side is `null`. Keep both projects and filters unchanged when passing `more` to `--after`. Each page holds at most 1,000 differences and 2 MiB of row output. The shared scan budget covers one million entries and 64 MiB of text. Hidden records can use part of that budget.

## Compare two functions

Use `diff` when you know which functions to compare, even if `compare` found no exact match. Give the source project, its function and then the function in the current project. Each function can be an entry name or address.

```sh
gut --project control_flow-O2 diff control_flow-O0 gcd function_1001ad0
gut --project control_flow-O2 diff control_flow-O0 0x10023e0 0x1002040
```

In the first example, look for `DIV` at `0x1001f55` on the left. The optimized build uses `DIV ECX` at `0x1001ae4` on the right. In the second example, both jumps have the same bytes. Their operands point at different addresses.

| Mark | Meaning |
|---|---|
| `=` | Bytes and decoded instruction text agree. |
| `bytes` | Only the encoding changed. |
| `operands` | The same bytes decode to different operands at these addresses. |
| `both` | The bytes and operands changed. |
| `-` or `+` | The instruction appears only on the source or destination side of the alignment. |

Gutted pairs the longest sequence of matching mnemonics in order. If several alignments have the same length, it favors the one with more identical instructions. It shows raw operands so local renames do not hide address changes. Repeated instructions can have several plausible counterparts. A row is a reading aid and never authorizes a transfer.

The two functions must decode completely on the same processor variant. The command accepts up to 65,536 instructions per function and up to 4,194,304 pairs of positions to consider. Use `--limit` and `--after` to page through the result. In JSON, `Diff.page.rows` contains `Same`, `Changed`, `Removed` and `Added` rows. The counts cover the full alignment.

Run `python tools/check_diff.py PATH_TO_GUT` to check the rows against both disassemblies.

## Compare annotations by address

Use `diff-notes` when two projects use the same addresses. From the repository root, make two copies of the control flow sample and open each as its own project. Choose unused names for the copies.

```sh
cp samples/bin/linux-x86_64/control_flow-O0 earlier
cp samples/bin/linux-x86_64/control_flow-O0 later
gut open earlier
gut open later
gut --project earlier comment gcd "Euclid" --position header
gut --project later comment gcd "Greatest common divisor" --position header
gut --project earlier bookmark gcd "Review" --group Math
gut --project later bookmark gcd "Review" --group Arithmetic
gut --project later rename gcd divisor
gut --project later diff-notes earlier
```

```text
0 unchanged, 2 changed, 0 removed, 1 added

Source -> destination
0x1001f40  comment header  changed  "Euclid" -> "Greatest common divisor"
0x1001f40  bookmark  changed  "Review" in group "Math" -> "Review" in group "Arithmetic"
0x1001f40  label  added  (none) -> "divisor"
```

The source is `earlier` on the left. The current project is `later` on the right. A removal means only the source has that annotation. An addition means only the destination has it. Both projects keep their files and journals. Like `compare`, this command requires the same processor variant. It pairs exact addresses in the same address space, even if the functions there differ. Use `compare` to look for relocated functions.

The default includes all three kinds. Repeat `--kind` to select a subset. The inclusive bounds `--from` and `--through` accept addresses or names in the destination. Either bound restricts the result to its address space.

```sh
gut --project later diff-notes earlier --kind comment --kind bookmark --from divisor --through divisor+0x15
gut --project later diff-notes earlier --limit 2
gut --project later diff-notes earlier --limit 2 --after 2
gut --json --project later diff-notes earlier --kind label
```

Rows follow address order. At one address the command checks comments in order of position (`before`, `beside`, `after`, `header`), then the bookmark and the label. Moving a comment to another position produces a removal and an addition. A bookmark includes both its group and its text. Comments and bookmarks use the values visible in `list comments` and `list bookmarks`, including visible suggestions. Labels cover personal renames only. Generated names, imported symbols, aliases, suggested names and local variables are outside this comparison.

In JSON, `DiffNotes.page.rows` gives the address, field and change. A header has comment place `Function`. Each change supplies the source value for `Removed`, the destination value for `Added`, or both values for `Changed`. Unchanged values count toward `same` and have no row. Totals cover the entire selection. Use the returned `more` value with `--after` and keep the projects and filters unchanged. A page holds at most 1,000 differences and 2 MiB of annotation text and groups.

Run `python tools/workflow_notes.py PATH_TO_GUT` to check the example in temporary projects and verify that comparisons leave both projects unchanged.

## Review and copy an annotation

With the two projects above, add a comment at the old function entry and preview its transfer.

```sh
gut --project control_flow-O0 comment 0x10023a0 "Runtime cleanup"
gut --project control_flow-O2 transfer control_flow-O0 comment 0x10023a0
```

Check the source and destination addresses, the previous value and the proposed replacement. The preview leaves both projects unchanged. To copy the comment, repeat the second command with `--apply TOKEN`, substituting the token from the preview. Changing either journal, either input file, the symbol files or the receiving role invalidates the review. Run the preview again if it expires.

```sh
gut --project control_flow-O2 show 0x1002020
gut --project control_flow-O2 undo
gut --project control_flow-O2 redo
```

Each transfer records a single edit in the destination. You can also choose `name` or `bookmark` in place of `comment`. A bookmark includes its group. Use `--suggest` on both preview and apply to write to the separate suggestions journal.

You can also copy a comment or bookmark at an instruction inside a function. Try the instruction that restores the frame pointer.

```sh
gut --project control_flow-O2 diff control_flow-O0 0x10023a0 0x1002020
gut --project control_flow-O0 comment 0x10023a4 "Restore the frame pointer"
gut --project control_flow-O2 transfer control_flow-O0 comment 0x10023a4
```

The preview shows `POP RBP` at `0x10023a4` and `0x1002024`. Check the two instructions before applying the token. Gutted pairs instruction starts in body order, skipping gaps. It requires the same instruction boundaries, mnemonics and entry positions. It refuses a shared instruction or an address inside an instruction. Names still require a function entry.

The annotation must be a personal edit. Accept a source suggestion first if you want to use it. A transfer requires a unique byte match and excludes stubs. The command replaces the selected annotation only. It cannot infer whether a call reaches the same code in both projects.

Run `python tools/check_transfer.py PATH_TO_GUT` to test transfers, stale reviews and journal history.

## What it covers

- **Matching two versions.** Algorithms pair the functions and data of two programs. Some need identical bytes. Others compare names, shared references, or the behavior that the decompiler recovered.
- **Working with matches.** A person accepts, rejects, tags and filters the proposed pairs. An automatic pass can handle the clear cases.
- **Copying annotations.** Each name, signature, label, comment and data type of a matched item can be copied, skipped or merged on its own.
- **Comparing two databases.** Two copies of the same program are lined up by address and compared for each kind of information, from bytes to breakpoints.
- **Comparing functions.** Two functions appear side by side as disassembly, pseudocode or graphs, with the differences marked.
- **Text output.** Differences can be printed as a unified diff for a terminal, a build job or a script.

## How Ghidra does it

Ghidra has three separate tools for this work.

**Version Tracking** handles programs whose addresses differ. A session joins a source program, which has the annotations, with a destination program, which receives them. Before matching starts, a set of validators checks whether both programs were analyzed well enough. The analysis area owns the checks that make sense for a single program. Program correlators then propose matches. Each match has a similarity score and a confidence score, and the help warns against comparing scores from different correlators.

The correlators build on each other. The exact correlators look for functions or data that occur once in each program and are equal in bytes, masked instructions, mnemonics or name. The reference correlators then use the accepted matches as evidence. They compare which accepted items two functions refer to, and rare items weigh more than common ones. The BSim correlator compares feature vectors that the decompiler derives from control flow and data flow. It starts from high-scoring seed matches and follows the call graph to find more.

Accepting a match accepts the association between two addresses. Every other match that uses one of those addresses becomes blocked. Accepted pairs also imply new ones, because two matched functions usually call matching functions. Ghidra counts these implications as votes, and counts competing associations as conflicts.

Annotations are called markup items. A second kind of correlation maps addresses inside the matched function, so that a comment in the middle of the body lands on the right instruction. Every item keeps its original destination value, which makes a single item reversible.

**Program Diff** compares two programs with the same address spaces, address by address. It is meant for two copies of one program or for an older version of it. A person chooses the kinds of difference to look for, steps through the highlighted blocks, and applies the ones to keep. Each kind has a policy of ignore, replace or, for labels, comments and function tags, merge.

**Function Comparison** shows any two functions, also from different programs. The listing view lines up instructions and can ignore bytes, constants or registers. The decompiler view matches tokens by comparing the data flow of the two functions, so it can copy a variable name to its counterpart.

## How IDA does it

IDA has no built-in counterpart to Version Tracking in its documentation. Nothing there pairs the functions of two different builds inside the product. The closest route is Lumina, a server that stores metadata under an MD5 hash of each function. Pushing from an old database and pulling into a new one carries over names, prototypes and comments, but only for functions whose hash did not change. The signatures area lists that route.

What IDA does have is a thorough comparison of two databases, in the Teams add-on. A diff is a merge with two databases in which neither one is saved. To bring changes from one database into another, a person runs a real merge, which the collaboration area describes. IDA splits the work into a fixed series of steps, such as types, segments, items, functions, frames and cross-references. A person can move freely inside a step but cannot go back to an earlier one, because later steps depend on earlier results. Each step shows the changes in a normal IDA window with an optional details pane.

The list of steps covers more kinds of data than Program Diff. It includes local types, imports, relocations, exception blocks, folders, string encodings, the notepad and the edits that a person made in pseudocode. Plugins and processor modules add their own steps.

IDA can also print a diff as text. The `git-ida` helper registers itself as a Git diff driver, runs IDA without a window on both versions, and returns a unified diff. Each block names the kind of data and the location.

The two products differ in what they assume. Ghidra treats "same program, new build" as the main problem and builds an evidence model for it. IDA treats "same database, two authors" as the main problem and builds an ordered merge for it.

## What this means for Gutted

The core has to hold these facts:

- A session with two program identities, the settings of each run, and all results.
- An association between a source address and a destination address, with its status and the matches that support it.
- For each match, the algorithm, the similarity, the confidence and the lengths.
- For each annotation, the source value, the current and original destination value, the destination address and the status.
- For a database comparison, a list of differences, each with a kind, a location and both values.

Comparison depends on most other areas. Function matching needs correct function boundaries from analysis, decoded instructions from processors, and normalized data flow from the decompiler. Copying a signature needs types and calling conventions. Comparing revisions needs the storage and versions that collaboration owns, and collaboration needs the difference list for its merges. The feature vectors for similar functions are shared with signatures.

Three parts are hard. Matching must stay fast on programs with many thousands of functions, so exact hashes should remove the easy pairs first. Duplicate functions need care, because a wrong early match spreads through every algorithm that uses accepted matches as evidence. Copied types can pull in a large tree of other types, and the tree may conflict with types in the destination.

A sensible order to build in:

1. The database comparison as a list of differences with a text output. It is useful from the command line at once and it gives tests a way to compare results.
2. The exact correlators, the association model, and accept and reject.
3. Address alignment inside a function, then the copying of names and comments.
4. Reference correlators, implied matches with votes, and the automatic pass.
5. Copying signatures and data types.
6. Comparison of two functions as disassembly and as pseudocode.
7. Matching by decompiled behavior, which needs a stable intermediate representation.

Read-only results should come before anything that writes to the destination program. A person who can inspect a match list will trust the copy step more.

## Terms

- **Annotation.** Information that a person or an analysis added to a program, such as a name, a type or a comment. Ghidra calls it markup.
- **Association.** The claim that an item in one program corresponds to an item in the other. Several algorithms can support the same association.
- **Confidence.** A number for how likely a match is to be right. It usually grows with length and falls with the number of duplicates.
- **Correlator.** Ghidra's word for an algorithm that proposes matches between two programs.
- **Destination program.** The program that receives the annotations, normally the newer one.
- **Implied match.** A match that follows from another one, because two matched functions refer to it at the same position.
- **Masked instruction.** An instruction with its operands removed, so that a changed address or register does not matter.
- **Similarity.** A number between 0 and 1 for how alike two items are.
- **Source program.** The program that already has the annotations, normally the older one.
- **Unified diff.** The text format in which removed lines start with a minus sign and added lines start with a plus sign.
