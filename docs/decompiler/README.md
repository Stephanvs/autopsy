# Decompiler

A decompiler turns machine code back into something that reads like C source. It answers the question "what does this function do?" for a person who has the program but not its source code. The original names, comments and types are usually gone, so the result is a reconstruction. A good one shows the same logic in a fraction of the lines, and it improves each time the person names a variable or corrects a type.

The complete list of features is in [features.tsv](features.tsv).

## Try it in Gutted

After you [open a project](../cli.md#projects), run `gut decompile NAME`. You can also give the start address or an address inside a function. When two functions share the same instructions, use the start address. To inspect an imported function, open the library that defines it.

`gut --json decompile NAME` returns a `Pseudocode` object. Its `at` field identifies the function. The `text` object contains the code and a list of spans. A span gives byte offsets into the text, the kind of token and, when available, the contributing instruction and the fact you can edit. The `warnings` array lists incomplete parts. The terminal prints those warnings above the function.

In the control flow sample, run `gut rename-local gcd b divisor` and decompile `gcd` again. The parameter and each use of it now read `divisor`. Select a variable by its current spelling in the output. Names that would break C syntax get a valid spelling in the output. The original names stay in the project. A rename applies only to that function and supports `undo`, `redo` and `--suggest`.

Use `gut comment gcd "Greatest common divisor" --position header` to annotate the function. [Positioned comments](../disassembly/README.md#annotate-a-program) follow the function entry and the instructions behind expressions and branches. A comment on an instruction that disappeared during simplification can be absent from the pseudocode.

The [decompiler](../design/decompiler.md) uses the program's calling convention to recover integer and pointer arguments on x86-64 and little-endian AArch64. It follows typedefs and uses the width and signedness of enums. For example, `gut show push` can retain `uint32_t id` from DWARF while the pseudocode prints `unsigned id`.

An explicit `void *` parameter keeps its declaration. When the body reads integers through `const void *values`, the output can show `((const int *)values)[i]`. A store through a pointer to a read-only object gets an explicit cast. The writer preserves `const` on the target of a single pointer. It still omits `volatile`, qualifiers on the pointer itself and qualifiers inside multiple levels of indirection.

When a parameter or local points to a known structure, Gutted can print a scalar access as `group->bonus`. It checks the offsets, alignment, widths and signedness against the program's declarations. Conflicting layouts, bit fields, indexed accesses and partial reads can leave the generic pointer expression in place.

The [C writer](../design/decompiler.md) uses compiler builtins for overflow and bit counts. A leading-zero count on a zero input returns the operand's bit width. When the result only feeds a comparison, a simpler test can replace the count. For example, a 32-bit word has 32 leading zeros exactly when it equals zero.

Complementary logical shifts of one value can become a rotation such as `__builtin_rotateleft32(x, 7)`. Gutted also recognizes byte swaps such as `__builtin_bswap64(x)` when the masks and shifts account for each byte exactly once. It leaves the original operations visible when the widths, counts or source values disagree. Use Clang for C containing these builtins.

For known `printf` family prototypes, a literal format can tell Gutted how many arguments to recover from registers and stack slots. It counts width and precision arguments such as the two stars in `%*.*s`. It reads the compiler's size of `long` and accounts for the macOS arm64 rule that puts all unnamed arguments on the stack. Positional arguments, floating-point conversions and formats computed at run time can leave a call incomplete.

The decompiler refuses known signatures with unsupported values, including floating-point parameters and structures passed by value. Pointers to unsupported types can appear as `void *`. Missing declarations, unusual stack layouts and many vector operations can give incomplete results. A function without warnings can still contain mistakes. Use `gut disassemble NAME` to check a result.

## Read floating-point arithmetic

Try the linked list in [data_types.c](../../samples/src/data_types.c).

```sh
gut open samples/bin/linux-x86_64/data_types-O0
gut decompile push
gut decompile average_temperature
gut export ir average_temperature
```

In `push`, the conversion to `double` and the addition of `4.5` supply the value at offset 40. The constant comes from a read-only pool. The C text shows the number and the IR retains the load. In `average_temperature`, follow `field_48` to the next node. An empty list returns `0.0`. Otherwise the function divides the sum by the count converted to `double`. The division at `0x1001ec2` appears as `float_div` in the graph.

Gutted keeps single and double precision arithmetic, comparisons and conversions in instruction order. It prints finite constants with enough digits to recover the same bits, including the sign of zero. The `f` suffix marks single precision. A sign-bit flip or clear feeding a floating-point operation can appear as negation or `fabs`. A mask shared with integer code can remain explicit.

Some names in the output describe operations in pseudocode. `float_from_bits` and `double_from_bits` read a bit pattern without changing its representation. `float_bits` and `double_bits` give the integer bits back. These helpers preserve nonfinite constants and make mixed uses visible. `pcode_round` and `pcode_roundf` break ties toward positive infinity. `pcode_trunc_iN` truncates toward zero, clamps to signed 64-bit range, treats NaN as zero and keeps the low N bits. Provide definitions for any such helpers before compiling the output.

For a function with no calls or declared result, Gutted checks the scalar return register on every returning path. Conflicting widths, stores or a plausible integer result can prevent recovery. Floating-point parameters, mixed calling conventions, fused arithmetic and extended precision still need work.

## Trace a constant to an instruction

Open the Linux x86-64 `control_flow-O0` sample. The call to `gcd` in `main` uses the number 84. To check where that value came from, inspect the intermediate representation (IR) produced by translating the instructions.

```sh
gut ir main --constant-origins
gut disassemble main
gut --json ir days_in_month --constant-origins
```

In the call operands, `0x54@0x1002262` links 84 to the earlier `MOV ESI,0x54`. The call itself is at `0x1002267`. In `days_in_month`, seven occurrences of 31 come from seven different instructions. Equal numbers alone cannot tell you which instruction supplied a value.

An `@?` suffix means the translator could not attribute the value to one instruction. Examples include masks synthesized during translation and values with merged origins. Omit `--constant-origins` for a shorter listing. In either form, `Ir.constants` in JSON records each occurrence with its function-local value ID, width in bytes, number and optional instruction address. The half-open range from `from` to `to` selects the literal in the UTF-8 bytes of `Ir.text`. These IDs apply to the lifted function before optimization.

## Follow an IR value

Use the value ID from `gut ir`, or the `value` field of an inline literal in `Ir.constants`. On the same Linux x86-64 sample, look up 84 and follow it to the call.

```sh
gut --json ir main
gut ir-uses main v467
gut ir-uses main v476
gut ir-uses gcd v14
gut --json ir-uses gcd 27
```

`v467` is the constant at `0x1002262`. Its only user is operand 1 of `v476`, the call to `gcd` at `0x1002267`. Operand numbers start at zero. Inspecting the call in turn shows the constant as its second input.

In `gcd`, the phi operation `v14` chooses an input according to which block ran last. Block 1 supplies `v4` and block 3 supplies `v14` itself on the loop back. The lookup stops at direct uses and preserves repeated operands. The comparison `v27` has just one user, the branch at `0x1001f4e`.

IDs apply only to one lift of one function. Check them again after changing the analysis. Unused loads and phis can appear in the listing, but only live values have a lookup. Gutted refuses results above 10,000 inputs and uses combined. A value can span several instructions, and an unknown instruction address appears as `@?` or JSON `null`.

## Choose an IR stage

The three inspection commands accept the same `--stage` option. Omit it to inspect the original lift. To follow an ID from `export ir`, choose `optimized` on every lookup.

```sh
gut ir gcd --stage simplify
gut ir gcd --stage stack
gut ir gcd --stage optimized
gut ir-uses gcd v5 --stage optimized
gut ir-block gcd 1 --stage optimized
```

In the Linux x86-64 `control_flow-O0` sample, the lifted `v5` stores a value. After optimization `v5` computes the remainder using the two phi results from block 1. Treat the function, stage and ID together as the lookup key. JSON reports the chosen stage in `Ir.stage`, `IrUses.stage` or `IrBlock.page.stage`.

The stages in order are `lift`, `simplify`, `stack`, `cases`, `calls`, `narrow`, `choices`, `loops`, `counters`, `signs` and `optimized`. The first three include any extra recovery rounds needed to discover jump targets and stack arguments. Inspection ends at the selected rewrite and skips C formatting.

## Inspect an IR block

Choose a reachable block from `gut ir`. On the Linux x86-64 `control_flow-O0` sample, inspect the loop in `gcd` and the switch in `days_in_month`.

```sh
gut ir-block gcd b4
gut --json ir-block gcd 4
gut --json ir-block days_in_month 3
```

In `gcd`, block 4 takes inputs from blocks 1 and 3. Its branch at `0x1001f4e` tests `v27` and goes to block 2 when true or block 3 otherwise. Each phi lists its inputs in predecessor order. Use `gut ir-uses gcd v14` to follow the live phi. The listing also shows `v51` as `(dead)`. Its result contributes nothing to the function, so `ir-uses` refuses that ID.

In JSON, `IrBlock.page` gives the predecessors, operations with their direct inputs and `live` flags, terminator, successors and warnings. In `days_in_month`, `terminator.Switch` at `0x1001d81` uses `v148` to select one of twelve cases. The default destination is block 19. The case list preserves every mapping, while `successors` lists each destination once. Inspection is limited to 10,000 items and 2 MiB per block.

## Export optimized IR

`gut export ir` writes a JSON document containing the final optimized graph in static single assignment (SSA) form, before the decompiler builds C expressions. Try these commands in the same project.

```sh
gut export ir gcd days_in_month > selected.json
gut export ir main --callees > from-main.json
gut export ir --limit 2 > first.json
gut export ir --limit 2 --after 0x1001d00 > second.json
```

The document has `stage` set to `optimized-ssa`, a `functions` array and a `more` cursor. With `--json`, read the same document under `IrExport.page`. Each function lists reachable blocks and live operations. Resolve each operand by `value.id` within that function. Use `--stage optimized` to look up its block and value IDs with `ir-block` and `ir-uses`.

For example, the optimized `gcd` has four blocks and seven operations. The remainder operation has `value.id` 5 and `operands` set to `[1, 0]`. Both IDs refer to phi results in block 1. In `main`, the call to `gcd` has `call_at` set to `0x1002267` and `value.target` set to `0x1001f40`. An indirect call takes its target from the first operand.

`--callees` follows known local calls and writes each function once, callees first. The sample exports eleven functions including `main`. On the optimized Linux x86-64 `control_flow-O2` build, the same command exports just `function_1001be0` and `main`.

Omit function names to export the project in address order. Pass `more` back as `--after` until it is `null`. On the unoptimized sample the first two functions are `_start` and `classify`, so the next page starts with `days_in_month`. Each page holds up to 1,000 functions, 8 MiB of JSON and 500,000 graph items. An explicit selection, including any callees, must fit on one page.

A function's `float_result_bytes` is 4 for a recovered single-precision return or 8 for double precision. It is `null` when no floating-point result was recovered. In `average_temperature` above, the field is 8 and both return paths supply eight-byte values.

Check each function's `warnings` and `refusal` before using its graph. A function that fails recovery has a refusal and empty block and operation lists. Other functions remain available.

### Distinguish x87 precision from storage

On the Windows x86-64 `data_types-O0.exe` sample, run `gut ir 0x140006900 --stage optimized`. Find `FLOAT_ABS` at `0x140006936`. Its result uses a 16-byte IR slot, but the suffix `[p-code bytes 10 -> 10]` shows the original input and result sizes. The nearby comparison `FLOAT_LESS` has two ten-byte inputs and a one-byte result.

`gut export ir 0x140006900` preserves those operations by name and reports warnings. For `FLOAT_LESS`, the entry's `value.float_widths` is `{"inputs":[10,10],"output":1}`. The same field appears in the JSON from `ir-block` and `ir-uses` at every stage. It is `null` for operations outside this floating-point fallback. The field describes the precision of the original operation. Gutted still needs to recover the x87 stack and arithmetic to produce equivalent C.

## Inspect a syntax tree

Run `gut tree gcd` or `gut --json tree gcd+0x15` on the Linux x86-64 control flow sample. The declaration of `next` contains the remainder expression. Its operands refer to the same numbered variables as the parameters.

```text
    body  Declare next #2 [unsigned] @ 0x1001f55
      value  Binary % [unsigned] @ 0x1001f55
        left  Variable a #0 [unsigned] @ 0x1001f69
        right  Variable b #1 [unsigned]
```

The JSON answer is a `SyntaxTree` with the function address, nodes in preorder and recovery warnings. A node's parent is the last earlier node one level shallower. Its `role` describes its relationship to that parent. Variable IDs identify a variable within this tree. The optional `at` is the first available instruction origin. A statement takes its first recorded origin from its children. Several nodes can share one instruction.

Each function has a limit of 16,384 rows and 64 levels of descent. A case shows up to 64 values and a text literal up to 4,096 bytes. A `Truncated` row identifies an omission. To browse the same nodes alongside the code, use `gut export html gcd main --callees --syntax > tree.html` and press **Alt+T** in the [offline report](../interface/README.md#browse-an-offline-report).

## Format pseudocode

Use these options with `decompile`, `export c` and the pseudocode pane of `export html`. The single-token option `--literal` is specific to `decompile`. Formatting affects this request only. Instruction links use byte offsets in the resulting UTF-8 text.

```sh
gut decompile gcd --indent 2 --braces next,loop=same --align-assignments
gut decompile gcd --literal 1=hex
gut decompile days_in_month --numbers decimal --case-labels hex
gut decompile digits --numbers binary --integer-suffixes
gut export c gcd main --width 80 --single-line-prototype --numbers hex > selected.c
gut export html main --callees --syntax --hide-casts --show-convention --line-comments --comments header,before > main.html
```

| Option | Effect |
|---|---|
| `--indent N` | Use 0 to 16 spaces per level. The default is 4. |
| `--braces RULES` | Choose `same`, `next` or `blank` for opening braces. Override individual block kinds with `function=`, `branch=`, `loop=`, `switch=` or `record=` in the same comma-separated value. |
| `--always-brace` | Keep braces around a single statement. |
| `--blank-lines` | Separate compound statements and labels with blank lines. |
| `--align-assignments` | Align adjacent assignment signs, including compound assignments. |
| `--width N` | Wrap at spaces near columns 20 through 256. The default, 0, leaves lines intact. Long tokens, comments and quoted strings can exceed the margin. |
| `--single-line-prototype` | Exempt the function declaration from wrapping. |
| `--hide-casts` | Hide integer and pointer casts for reading. Keep conversions to floating-point types and the parentheses needed to group operands. |
| `--numbers MODE` | Choose `natural` (default), `decimal`, `hex`, `octal`, `binary` or `char`. Binary literals use the C23 `0b` prefix. |
| `--case-labels MODE` | Use any of the same modes for all `case` labels in this request. By default they follow `--numbers`. |
| `--literal N=MODE` | In `decompile`, override `--numbers` and `--case-labels` for the Nth printed integer token. Count from 1. Use any mode accepted by `--numbers`. |
| `--integer-suffixes` | Show `u` on unsigned 32-bit literals and `ll` or `ull` on 64-bit integers, even for small values. |
| `--show-convention` | Add a C comment with the calling convention from the prototype or the compiler specification's default name. An unknown convention stays blank. This label does not change how a C compiler passes arguments. |
| `--comments KINDS` | Select `all` (default), `none` or a comma-separated list of `header`, `before`, `beside` and `after`. The assembly pane still includes listing comments. |
| `--line-comments` | Print project comments with `//`. Comments that would hide a control statement's brace move above the statement. |
| `--comment-indent N` | Start project comments at or beyond this zero-based column, from 0 to 256. |

In the Linux x86-64 control flow sample, `--numbers decimal --case-labels hex` gives `case 0xc:` and `return 31;` in `days_in_month`. The loop in `digits` divides by `0b1010u`. The `char` mode quotes printable ASCII, escaping single quotes and backslashes. It falls back to decimal for other values and when a width or suffix would be lost. Switch labels do not yet support enum names.

To print just the zero in `gcd` as hexadecimal, run `gut decompile gcd --literal 1=hex`. The condition reads `while (b != 0x0)`. Omit `--literal` to restore the usual formatting. Choose `--literal 1=natural` to use the writer's default for that token even when `--numbers` specifies another base.

For a longer function, run `gut --json decompile NAME` and count the `Number` spans in order. Each switch label counts once. Two occurrences of the same value count separately. A signed minimum written as a subtraction still occupies one span. Digits inside names, comments and quoted strings do not count. An index beyond the last span produces an error with the available count.

**Hidden casts can change the meaning of C code.** In `main`, `((int64_t *)local_40)[3]` reads as `local_40[3]` with `--hide-casts`. The hidden pointer type determines how many bytes the index skips. Omit the option to see the casts again, particularly before reusing exported C. Declarations, compound literals, `NULL` and recovery warnings remain visible. The syntax tree in `gut tree` and `export html --syntax` keeps the recovered types and casts.

Run `python tools/workflow_style.py PATH_TO_GUT` to check the display options and instruction links on the x86-64 and AArch64 control flow samples.

## Review a recovered prototype

When a function has no declaration, you can review the parameters and return type that Gutted inferred. Saving the prototype lets Gutted use those types when decompiling callers.

Open `samples/bin/linux-x86_64/control_flow-O0` and inspect the call in `main`.

```sh
gut decompile main
gut prototype first_pair_with_sum
```

The preview shows `int32_t first_pair_with_sum(int32_t *a, int32_t b, int32_t c)` and a review token. Compare the argument count and widths with `gut disassemble first_pair_with_sum` and its uses in `main`. Inference can miss unused arguments. The preview assumes fixed arguments and the default calling convention.

To save the declaration, replace `TOKEN` below with the value from your preview.

```sh
gut prototype first_pair_with_sum --apply TOKEN
gut show first_pair_with_sum
gut decompile main
gut undo
```

After the edit, `main` passes `(int *)local_40` as the first argument. Undo restores the previous call. Saving a prototype leaves the function name and comments alone. Use `--suggest` on both commands to put the edit in the suggestions journal.

The preview expires if the program, symbol inputs, either journal, the receiving role or the proposed declaration changes. Identical project copies share the same token even in different folders. Run the preview again after an edit. In JSON, `Prototype.preview` contains the function address, declaration, structured prototype, suggestion flag, `void_result` option and token.

Gutted refuses to save a guess for a stub, an incomplete function or a decompilation with warnings. It also refuses types it cannot describe in the project, such as a structure without a declaration. Use `gut retype` to supply a known signature or replace an existing declaration.

Run `python tools/check_prototype.py PATH_TO_GUT` to check the saved facts, caller output and edit history on x86-64 and AArch64. The macOS examples also check that the fortified `__snprintf_chk` call keeps the string argument passed on the stack.

### Correct a false return value

A function can leave a value in the return register even when the source declares it `void`. For example, `countdown` in [control_flow.c](../../samples/src/control_flow.c) calls `puts` and ignores its result. On Linux x86-64 at `-O0`, Gutted can mistake that status for the result of `countdown`.

```sh
gut references countdown
gut decompile main
gut prototype countdown --void-result
gut prototype countdown --void-result --apply TOKEN
gut decompile countdown
gut undo
```

Check the source or calling convention before applying the edit. A caller can ignore a real return value. Use the token from the preview with `--void-result` and repeat the option when applying it. The saved declaration keeps the recovered parameters and all seven calls to `puts` remain in the pseudocode. In [data_types.c](../../samples/src/data_types.c), the same correction removes a spurious `return d;` from `split_seconds` and preserves all three stores.

## Label call arguments

When two arguments have the same type, a name can explain their order. In the Linux x86-64 `control_flow-O0` project, give `gcd` named parameters and look at the call in `main`.

```sh
gut retype gcd "unsigned gcd(unsigned dividend, unsigned divisor)"
gut decompile main --argument-names
gut export c main --argument-names > main.c
gut export html main --argument-names > main.html
gut undo
```

The call reads `gcd(/* dividend */ v2, /* divisor */ 84)`. Each label in the JSON text links to the call instruction and the declaration supplying the name. The number `84` keeps its own instruction address. The example's undo removes the declaration from the project. The saved files retain their labels.

The option uses named parameters of direct calls, including declarations found through stubs. It skips unnamed parameters, variadic extras and indirect calls. Names over 256 bytes are omitted and each function has a 1 MiB limit for labels. Run `python tools/check_argument_names.py PATH_TO_GUT` to compare all three outputs on x86-64 and AArch64.

## Inspect calls and recovery quality

On the Linux x86-64 control flow sample, run `gut calls snprintf`. Both calls go through an import stub. Each row gives the call instruction, its caller, the destination and the recovered expression.

```text
0x100214f  copy_twice  snprintf  snprintf(v1, 64, "%s", a)
0x100216e  copy_twice  snprintf  snprintf(v2, 64, "%s%s", v1, v1)
```

Add `--argument-names` to label arguments where a declaration supplies names. The command uses direct call references, so a comment containing `snprintf(` never becomes a result. It cannot resolve an arbitrary indirect call. The JSON `SourceMatches` answer includes linked expressions and diagnostics for skipped or incomplete callers. A page recovers up to 64 callers. Use `--limit` to cap rows and pass the returned cursor to `--after`.

Use `gut diagnose gcd` to compare the decoded instruction count with the pseudocode's line count and size in UTF-8 bytes. The sample has 18 instructions. Project comments can change both source measurements. A dash means a measurement was unavailable.

Run `gut diagnose --problems --limit 25` to inspect up to 25 functions and list those with recovery warnings or refusals. An empty page can still have a continuation. Pass its address to `--after`. The report shows the decompiler's diagnostics. A function marked `ok` can still contain mistakes.

## Search pseudocode

Open `samples/bin/linux-x86_64/control_flow-O0` and try these searches.

```sh
gut find pseudocode snprintf --whole-word
gut find pseudocode "a % b" --function gcd
gut find local b --function gcd --limit 2
gut find local b --function gcd --limit 2 --after 0x1001f40/2
```

The first command finds the two calls in `copy_twice` and the declaration in the `snprintf` stub. The second returns the line that computes the remainder. Each row gives the function's entry address, name, line number and full line of pseudocode. Line numbers start at one. Use `--function` with a name or an address inside the function to search just that body.

`find pseudocode` includes comments and declarations. It accepts the same [wildcards, word boundaries and case options](../search/README.md#names-comments-and-instructions) as a name search. A match stays within one line. Each matching line appears once.

`find local` looks up one parameter or local variable by its current exact name. It needs `--function`. On the sample it returns five lines for `b`, including the declaration. After `gut rename-local gcd b divisor`, use `gut find local divisor --function gcd`. The search follows the same variable through its uses and ignores unrelated text in comments or other identifiers. It does not distinguish reads from writes.

In JSON, `SourceMatches.table` holds the rows and the `more` cursor. The last cell keeps the [token spans](#export-pseudocode) from the decompiler, with UTF-8 byte offsets relative to the line. `SourceMatches.diagnostics` reports incomplete or skipped functions separately. Read those diagnostics before concluding that a search found every use. A request for a single function fails if the decompiler cannot recover it.

Pass the cursor back with `--after` and the same query. It records a function address and the number of lines already scanned. A page examines up to 64 functions, 8 MiB of source and diagnostics, and 500,000 spans. It returns up to 1,000 matching lines or 2 MiB of row text. Follow the cursor even if a page has no matches. Restart the search after editing the project.

## Export pseudocode

Use `gut export c` to write the project's functions in address order. To choose the order yourself, give a list of function names or addresses. If two choices refer to the same body, only the first counts.

```sh
gut export c gcd classify > selected.c
gut export c main --callees > from-main.c
gut export c > program.c
gut --json export c --limit 50 > page.json
```

Add `--callees` to follow known calls from one or more selected functions. Gutted visits call sites in order and writes each local function once, before the caller that first reached it. Recursive calls can refer to a function later in the listing. Imported functions and their stubs stay as calls. Unresolved indirect calls can leave functions out. The control flow sample exports eleven functions from `main`, including just one copy of `fibonacci`.

This is a listing for review. Functions can have missing declarations or duplicate structure definitions. Check each `// Incomplete` or `// Skipped` comment before reusing the text. An unknown name in an explicit selection stops the request. A function that the decompiler cannot recover gets a reason of its own, so the rest of the selection remains available.

Each project page holds at most 1,000 functions, 8 MiB of source and diagnostics, and 500,000 linked spans. Use `--limit N` to request a smaller page. When more functions remain, the last comment gives the `--after ADDRESS` argument for the next page. Paging options apply only to the whole project. An explicit selection must fit in one page, including any callees. Following calls also uses the [call graph lookup limits](../graphs/README.md#draw-a-graph).

The JSON response has a `Source.functions` array and a `Source.more` cursor. Each function has a start address and a `Recovered` or `Refused` body. A recovered body uses the same text, byte offsets and warnings as `gut --json decompile`. An absent cursor means the export is complete.

## What it covers

**Representation and lifting.** The engine first rewrites every instruction as a few simple operations that mean the same thing on every processor. All later work happens on those operations.

**Data flow and cleanup.** Compilers scatter one expression over many instructions. The engine follows each value from the place that writes it to the places that read it, folds constants, removes results that nobody uses, and joins the pieces again.

**Idioms.** A division by ten often becomes a multiplication and a shift. A 64-bit addition on a 32-bit processor becomes two additions with a carry. The engine recognizes such patterns and prints the original operation.

**Variables and types.** Registers and stack slots are reused, so one place can hold several source variables. The engine decides which values belong together, gives each variable a name and a type, and turns offsets into structure fields and array elements.

**Calls.** Arguments are ordinary register and stack writes in machine code. The engine uses the calling convention to work out which writes are arguments and whether the function returns a value.

**Control structure.** Jumps become `if`, loops and `switch`. When no structure fits, the engine prints a `goto`.

**Instructions with no C operator.** Vector, atomic, cryptographic and system instructions appear as named calls. An instruction that the engine cannot model must still show up in some form, because silence would mislead the reader.

**Reading and editing.** A person renames, retypes, comments, follows references, highlights values and exports text. Most edits run the engine again.

**Limits and failures.** Some functions are too large, damaged or hostile. The engine needs time and size limits, a clear reason for each failure, and a way to save a case that reproduces the problem.

## How Ghidra does it

Ghidra's representation is **p-code**. Each processor is described in the SLEIGH language, and that one description drives both the disassembler and the translation to p-code. The decompiler is therefore not tied to a list of processors. Any processor with a SLEIGH description can be decompiled.

A value in p-code is a **varnode**, which is an address space, an offset and a size. Registers, memory, constants and temporaries each have their own space. The decompiler adds a stack space whose offsets are relative to the stack pointer at function entry.

The engine converts the operations to static single assignment form, where every write creates a new varnode. It then repeats a large set of small rewrite rules until nothing changes. Afterwards it merges varnodes into **HighVariables**. Some merges are forced by the control flow. Others are speculative and only reduce the number of variables, and a person can split those again.

The engine runs as a separate process, and the user interface sends it bytes, symbols and types on request. It computes its own idea of the function body from the entry point and does not trust the recorded boundaries.

What a person does is stored as annotations in the program database. A type set by a person is forcing, so the engine never replaces it. Types whose names start with `undefined` fix only the size and leave the rest to the engine. Recovered names and prototypes stay out of the database until somebody commits them.

Fixups cover code that the general rules cannot handle. A call-fixup replaces the calls to one helper with a short piece of p-code. A callother-fixup does the same for a placeholder operation. A person can add either one to a single program.

The window decompiles again after every change, and a lock stops that for functions that take a long time.

## How IDA does it

IDA's representation is **microcode**. IDA documents 15 decompilers, one for each processor and word size that it supports. Each one translates its own instructions, and the later stages are shared. The Dalvik decompiler prints Java instead of C.

Microcode passes through named **maturity levels**, from a direct translation to a fully optimized form with local variables. IDA shows any level in a window. A person can delete an operation there or assert that an operand has a certain value, and the change carries through to the pseudocode. Ghidra's documentation shows no equivalent for steering the middle of the pipeline by hand.

The last stage builds the **ctree**, a syntax tree of statements and expressions. Structuring passes run on microcode and on the ctree. The two levels work together to rebuild a `switch` that a compiler split into a search tree of comparisons.

IDA documents more source-level idioms. It names rotations and byte swaps, prints conditional moves with the ternary operator, turns runtime helpers such as `__divdi3` back into operators, and recognizes inlined string functions. Ghidra's documentation and its engine source show no counterpart for the first three. For inlined strings, Ghidra recovers copies but not lengths or comparisons. For 64-bit Windows programs built with Microsoft C++, IDA also prints `try` and `catch` blocks, which the [languages](../languages/README.md) area lists.

IDA relies on the disassembly for function boundaries, stack pointer values and stack variables. Its troubleshooting page tells the reader to check those three first, because a wrong one can make the decompilation fail. IDA colors guessed types differently from types that a person set.

IDA does not refresh the pseudocode when something changes elsewhere in the program. It can store finished results in the database and reuse them in later batch runs.

## What this means for Gutted

The core has to hold these facts for each function:

- the operations of the representation, each linked to the address of its instruction
- the control flow graph, and the structured tree built from it
- the variables, with their storage, their types and whether a person set each one
- the prototype of the function and of every function that it calls
- every manual choice, such as a split variable, a union field or an overridden call
- a map from each token of the output back to an instruction and a variable

That last map is easy to leave out and expensive to add later. Navigation, highlighting, comments and renaming all depend on it, and so does any client that wants more than plain text.

This area depends on five others.

- [processors](../processors/README.md) supplies the meaning of each instruction, including delay slots and packets.
- [analysis](../analysis/README.md) supplies function starts, stack pointer values, jump tables, thunks and calls that never return.
- [types](../types/README.md) supplies structures, pointer attributes and calling conventions.
- [symbols](../symbols/README.md) supplies names.
- [disassembly](../disassembly/README.md) supplies comments, number formats and flow overrides.

The [languages](../languages/README.md) area builds on this one for C++ exception blocks and for Swift, Go and Java output.

Four parts are hard.

- **Calls.** A wrong guess about one function's arguments spreads to every caller. Decompiling the callees first reduces the damage.
- **Stack aliasing.** Once a function passes the address of a stack variable to another function, the engine must decide what that call may change. Too much caution clutters the output, and too little removes live code.
- **Stopping.** Rules that undo each other can loop forever. Ghidra's change history records several such loops, so the rule engine needs a limit and a test for each rule from the first day.
- **Structuring.** Many correct outputs exist for one graph, and the choice between them is a matter of taste.

Manual choices need a stable way to name a value, because the numbering inside the engine changes on every run. Tie them to an instruction address and an operand, or to a hash of the surrounding data flow.

A sensible order to build in:

1. Define the representation and lift one processor completely. Check the result by executing both forms and comparing the machine state.
2. Build the control flow graph, single assignment form, constant and copy propagation, and dead code removal.
3. Take the stack pointer values from analysis, and recover stack variables, register variables, parameters and return values.
4. Structure `if` and loops, print C, and keep the map from tokens to instructions.
5. Add types: propagation, structures, arrays, strings and casts.
6. Print `switch` statements from recovered jump tables, and recover division by constants and arithmetic on register pairs.
7. Store manual edits and apply them on every run.
8. Add batch export, limits, failure reasons and the debug bundle.
9. Add vector and system instructions, and the remaining processors.

Steps 1 to 4 already give a useful command line tool. The debug bundle comes late in the list but is small, and it pays off as soon as other people report bugs.

## Terms

- **Aliasing**: two ways to reach the same memory, such as a variable and a pointer to it.
- **Basic block**: a run of operations with one way in and one way out.
- **Calling convention**: the rules that say where arguments and return values go and which registers a function must preserve.
- **Constant propagation**: replacing a variable with its value when that value is known.
- **Dead code**: a computation whose result nothing uses.
- **Intermediate representation**: the processor-neutral operations that the engine works on. Ghidra calls its version p-code, and IDA calls its version microcode.
- **Intrinsic**: a named call that stands for one special instruction.
- **Jump table**: a list of addresses or offsets that a `switch` uses to pick a case.
- **Lifting**: translating machine instructions into the intermediate representation.
- **Prototype**: the return type, parameters and calling convention of a function.
- **Pseudocode**: the C-like text that a decompiler prints. It is meant for reading, not for compiling.
- **Static single assignment**: a form in which every write creates a new value, so each read has exactly one source.
- **Structuring**: turning a graph of jumps into nested statements.
- **Type propagation**: carrying a known type along the data flow to values whose type is unknown.
