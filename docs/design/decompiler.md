# Design of the decompiler

The [command](../decompiler/README.md#try-it-in-gutted) decompiles integer and pointer code for x86-64 and little-endian AArch64. The implementation lives in [core/ir](../../core/ir) and [core/decompile](../../core/decompile). This design also describes planned work. Sections 12 to 15 cover the remaining integration work and open questions.

Three ideas carry the design:

1. **A value has no place in the code.** Only loads, stores and calls stand in a block, in order. Everything else is an operation on other values and exists once. No rewrite can break the order of the code, because there is none to break.
2. **First one form, then the version that reads best.** A conditional move, a flag that is used as a number and a short branch all become the same choice between two values. Late stages decide whether that prints as `?:` or as `if`. The output therefore depends little on the compiler.
3. **Every stage can run.** The output of each stage is a function that an interpreter executes. Tests run it on the same inputs as the machine code, so a wrong stage is found where it is wrong.

```blood
let decompiler = gutted.decompile.Decompiler.for_convention(processor, convention)?
let result = decompiler.decompile(mut lens, address, { stage, f => () })
result.text        // C as `Text`, where every name links to a `Slot`
result.tree        // the same as statements and expressions
result.troubles    // what is missing, and at which address
```

This is `first_pair_with_sum` from the optimized x86-64 sample. The machine code has a pointer that moves, a counter that goes down, a sum that replaces `i * length`, and both loops test at the end.

```c
int function_1001b30(int *a, int b, int c) {
    for (int i = 0; i < b; i++) {
        int v1 = a[i];
        if (v1 <= c) {
            for (int j = i + 1; j < b; j++) {
                int v2 = a[j];
                if (v2 == 0)
                    break;
                if (v2 + v1 == c)
                    return j + i * b;
            }
        }
    }
    return -1;
}
```

## 1. The representation

`Function` holds flat tables with typed ids.

| Thing | What it is |
|---|---|
| Value | An operation, a width in bytes, a number, a set of addresses, and a run of operands in one shared list. 24 bytes. |
| Block | Phis, effects in order, an end, and the blocks before it. The order of `before` is the order of phi arguments. |
| End | A jump, a branch, a switch with a table, a return, or a stop. |
| Origin | A set of addresses, as a tree that shares its parts. |

**Pure values float.** `Builder.make` returns the existing value when the same operation on the same operands is there already, folds constants, and applies the rules. Dead code needs no pass, because nothing copies a value that nobody reads.

**Division is the exception.** It can fault, so it remembers its block in `Value.number`, and nobody may compute it before that block has run. A division by a constant other than 0 is free.

**An edit is an append and a redirect.** Both cost a constant amount. `Function.normalize` then copies what is still in use into a new function, follows the redirects, and joins blocks. Nobody maintains lists of uses, and the old function is still there to compare with. A copy costs about 5 to 10 microseconds for each value.

**Parts of registers.** `Places` collects all accesses to registers and joins those that overlap into places of at most 8 bytes. AL, AX, EAX and RAX are one place, and each flag is a place of its own. A write to AL becomes `old & ~0xff | new`. Two small rules and the stage `narrow` remove what nobody sees: `narrow` works out which bits of every value something can observe, and gives phis, calls and parameters that width. The same code turns stack slots into values.

**Flags** are ordinary values. Rules turn `(a - b < 0) != overflow(a, b)` into `a < b`. When a rule has already simplified the difference, the builder makes the difference again and compares ids. That works because equal values have equal ids.

**Values in two registers** are `high << 64 | low`. The builder joins the halves when both come from one value. The slice handles the dividend and the product of x86. Planned: a value in unrelated registers, as a list of places in a prototype.

**Addresses.** Joining two origins makes one tree node, so rewriting keeps them for free. The matcher records every value that a rule looks into, and the replacement gets all their origins. The author of a rule cannot forget it. Each set also keeps its lowest address, which the printer uses.

## 2. The stages

| Stage | In, out | Holds afterwards |
|---|---|---|
| `lift` | Bytes to values. Memory is still loads and stores | Every edge is known at both ends |
| `simplify` | Rules until nothing changes | No rule applies, and every pure value exists once |
| `stack` | Slots that only this function reaches become values | No load or store of such a slot is left |
| `cases` | Switches choose by index and not by code address | Every case is a small number |
| `calls` | Arguments and the result get their real number and width | No argument is a leftover register |
| `narrow` | Values lose bits that nobody sees | A phi is as wide as what is read of it |
| `choices` | Short branches become choices | Only branches with effects or long calculations are left |
| `loops` | Rotated loops test first again | A loop whose first test equals its last one has one test, at its start |
| `counters` | One counter for each loop, from where the code uses it, with 4 bytes if its limit has 4 | A moved pointer is a base plus an index |
| `signs` | Comparisons with a sign where earlier tests prove that it does not matter | |
| `edges` | Returns are split, and phis get blocks for their copies | An edge into a block with phis comes from a block with one way out |
| Plan | Values to statements | Each value is part of a statement or has a name |
| Variables, types | | Two values that are needed at the same time have two variables |
| Tree | Statements to nested statements | |

`Function.faults` checks both ends of each edge, phi arguments, operand widths and whether every value is available where the code uses it. The decompiler runs the check at each stage. If it fails, the decompiler reports the stage and the address and returns no pseudocode.

**Feedback.** A constant can reveal a jump table, and the table adds code. `find_jumps` looks at jumps to a calculated address after `stack`. It finds the index, takes the number of cases from the test in front of the jump or from a mask, and evaluates the address for each case. Numbers that a test in front of the jump keeps away are no cases. If that finds a way that no round before had, lifting starts again with it. A later round can add ways to a known jump, because the code behind a table can lead back to it with another index. A second loop repeats `stack`, because an index gets a limit only after its counter has become a value.

**Why it ends.** Rewriting ends by the order in section 3. Each round of `stack` has to promote a slot, and each round of jumps has to add a way, and both are finite. All loops also have a fixed limit. A real function needs two or three rounds.

**Everything after `calls` is optional.** Each later stage keeps the meaning. If time runs out, the decompiler skips them, and the output is longer but still right. The slice does not do this yet.

I rejected editing one function in place with a worklist, as Ghidra does. It is faster for a single change, but it needs use lists that every rule must keep right, and no two states of the function can be compared.

## 3. Rewriting

A rule is a row in a table:

```blood
Rule { from: "(sub x (mul (div x y) y))", to: "(rem x y)" }
Rule { from: "(shl x C)", to: "(mul x (shl 1 C))", when: "(le C (top x))" }
```

Small letters stand for any value, `p` and `q` for conditions, and capitals for constants other than 0. The condition is a term of the same language and has to fold to 1. The slice has 109 rows. The table is sorted by the operation at the top when it loads.

**Tests come with the table.** Two properties hold for every row, and the tests check them without work from the author:

- **Both sides are equal.** The test runs both sides for all bytes when a rule has one or two letters, and for numbers at the edges in every combination at 4 and 8 bytes. It also fails when `when` never holds.
- **The right side is smaller.** The test compares both sides in the order of Knuth and Bendix, with one table of weights. No infinite sequence of terms gets smaller at every step. So the whole set ends, whatever rows other authors add.

These tests refuted six of my own rows. One of them had passed about 20,000 runs of real functions, because it was wrong only where a constant plus one wraps to 0.

**Rewrites that need more than a pattern** are functions in the builder: widths, sums with common parts, and divisions by constants. They follow the same order by hand, and a depth limit protects against mistakes. The proof of termination does not cover them. A test builds 3,000 random expressions twice, once as they are and once through the builder, and both have to give the same numbers. It finds a wrong rewrite in seconds and names the expression. I wrote it late, and it should have been the first test. `divide.blood` puts a division back only after it has checked that the fraction gives the right quotient for every number of that width.

**Rules for the end.** A row with `is_late` hides a shape that other rows need, such as `x < 1` becoming `x == 0`.

**Next.** The unit that owns the rules adds a third property. For each pair of rows whose left sides overlap, both orders should lead to the same result. Pairs that do not are a list to look at, because then the output depends on the order of the table.

## 4. Memory

**The stack pointer** is an input value. Every address in the frame is that input plus a constant after simplification, whatever register holds it, so a frame pointer needs no special case. Planned: `and rsp, -16`, with the alignment that the convention promises.

**A slot becomes a value** if its address goes only into loads and stores. An address that goes anywhere else starts a shared object, and what lies inside stays in memory. The object ends at the next such address or at the registers that the function saved. If the code only reaches the object with an index that has a known limit, the object ends after the last element that the index can reach. This splits an array from the variables behind it without a guess.

**Where I stop short.** If the address of an array goes to a call, nothing says where the array ends, and the slice puts everything up to the saved registers into it. The output is right and ugly. Debug information, a prototype with a size, or a person can give the end. A guess should be a fact that a person can see and refuse, and not a silent choice.

**Aliasing.** Loads and stores keep their order. A load moves into the statement that uses it only if no store or call lies between. A call can change all memory except slots that became values.

**Globals** are loads and stores at constants. Planned: a load from memory that nothing can write folds to its value, and a global with a name prints as the name.

**Volatile memory** needs one more kind of effect, which counts as used even when nobody reads its result. The region says which addresses these are.

## 5. Calls

`Convention` says which registers hold arguments and the result, which ones survive a call, and what a return takes off the stack. A session obtains that information from the compiler's `.cspec` file. The decompiler accepts eight-byte general-purpose registers and stack slots on x86-64 and little-endian AArch64. Passing structures in multiple registers and returning them through a hidden pointer still require more information.

**With a prototype,** a call gets exactly those arguments. **Without one,** it gets all argument registers, and `settle_calls` drops the last ones that hold what they held at the start or what another call left. Behind the fixed arguments of `printf`, the same rule finds the others, and the format text gives their types.

**Over the whole program,** prototypes come from both sides:

1. Each function gets a summary: which argument registers it reads before it writes them, and what each way out leaves in the result register.
2. Each call gets one: which registers the caller fills, and whether it reads the result.
3. An analysis combines them, callees first, and says `Prototype` facts.

Functions that call each other are one unit. The analysis starts with no parameters and adds until nothing changes, and since it only adds, it ends. The second step is necessary. From the callee alone, nobody can tell a result from a leftover, and the slice prints `return i;` for some `void` functions because of it.

**Functions that remove their arguments** show it: the stack pointer at the return differs from the start by a constant. **Functions that never return** are those where no `Return` is reachable. Both become facts, and callers run again because the lens saw them read these facts.

## 6. Types

Values that must agree share a class, in a union-find. Each use adds evidence to the class, and the answer is worked out at the end. A declared type wins. After that comes use as a pointer, and then the votes for a sign. One use that needs a sign outweighs all others, because compilers drop signs and do not invent them.

**Structures and arrays.** `reach_of` splits an address into a pointer, a constant and indexes with factors. Every load and store adds its offset, size and index to the class of the pointer. Accesses of one size, or with an index, make an array. Accesses of different sizes make a structure, and overlapping ones will make a union. A structure that holds a pointer to its own class prints as a list.

**What the slice lacks.** The class of a pointer should hold one class for each offset, so that joining two pointers joins their fields. Then types travel through structures. Between functions, they travel as `Prototype` and `Type` facts: a function reads the prototypes of its callees through the lens, so a better type for a callee runs the caller again. Recovered structures from several functions are joined by an analysis over summaries, like prototypes.

**Strings.** A constant prints as text if the program has text there, nothing can write to it, and the code uses it as `char *`. **Enumerations** print where a constant meets a value of such a type. **A type from a person** is a declared type on the class of a variable, so it reaches everything in that class and nothing overrides it.

## 7. Variables

The plan decides for each value whether it is part of the statement that uses it. A value gets a name if several statements read it and it is more than a small expression, if it is the result of a load or a call that cannot move, or if its expression is too long. Its statement stands as late as possible, but outside of loops that it does not need.

Values that a phi connects share a variable if they are never needed at the same time. Live ranges are sorted lists, so the test is one walk. When they do overlap, the edge gets a copy. All copies of an edge happen at once, and a circle needs one more variable, which is how `next` in `gcd` comes back.

**Choices of a person** are facts under `Local`: the function, the place, and the instruction that first sets the variable. A test renames and retypes a variable through the link of a printed token and runs again. The numbers of values change with every new rule, but this key does not change with them.

There is a weak point. The address comes from the set of origins, and a rule that joins more origins can lower it. Each value should instead keep the place that the code first wrote it to. `write_place` knows it and throws it away today.

Splitting and joining variables, the field of a union, a number format, and the prototype of one call need facts that the model lacks. Section 14 lists them.

## 8. Control flow

The tree of dominators decides where a block goes.

- A block with one way in goes where the jump to it was.
- A block with several ways in goes behind the statement of its closest dominator.
- A block behind a loop goes behind the loop.

A jump disappears if its target comes next. Other jumps become `break`, `continue` or `goto`. This follows the method Norman Ramsey described for WebAssembly. A loop with two entries or a jump out of two loops can still need a `goto`.

The decompiler also builds a version with explicit labels and jumps. It puts each assignment to a merged variable on the edge that supplies its value. Before the final loop rewrites, [the flow check](../../core/decompile/flow.blood) compares statements, branch outcomes, switch cases and returns along both layouts. It uses the explicit version if they disagree or if the check reaches its work or nesting limit.

**The version that reads best** comes from decisions with one reason each. The way with fewer statements goes into the `if`, and if it leaves, the other way needs no `else`. The exit that several breaks share comes behind the loop. A test at the start or the end of a loop becomes its condition, and what only the next round needs moves in front of a test at the end. An assignment, a test and a step on one variable become a `for`. Tests that lead to the same exit join with `||`.

Most of the quality comes from the stages before. `a && b` with plain operands is one value long before there are statements, and `loops` works on values, where "the same test" is a comparison of two ids.

I rejected matching shapes until the graph is one node, as Ghidra does, because it has to choose a `goto` when no shape fits, and one early choice changes all later ones. I rejected the methods that avoid every `goto`, because they add conditions that no source has.

## 9. Output

`Tree` has statements, expressions, variables and structures. It knows the operators and type rules of C but no syntax. A writer for Java, or for a language without `goto`, is another function over the same tree.

**Casts.** Every expression carries the type that C gives it, always with the width of its value. An operation that cares about a sign asks for a type, and `convert` adds a cast if the operand has another one. Assignments, arguments and mixed widths drop casts that C does by itself. So a cast is there because C needs it.

The writer assumes signed integers wrap, pointers of different types can refer to the same bytes, and plain `char` is signed. The first two assumptions correspond to `-fwrapv` and `-fno-strict-aliasing` in Clang. A 16-byte access may be unaligned, so the writer uses byte pointers and compiler builtins for those reads and writes. Wide expressions can use the Clang and GCC extension `__int128`.

To recover the high half of a product, the writer widens an operand before multiplying and shifts the result by the original width. A 64-bit product uses `__int128` for the intermediate value. A 128-bit product needs Clang's `_BitInt(256)`. For carry and signed overflow, the destination of `__builtin_add_overflow` or `__builtin_sub_overflow` has the original operand type. This keeps the check at the instruction's width even when C would promote both inputs to `int`.

Small or round numbers appear in decimal. Tokens can carry their source address, and editable names carry the `Slot` that an edit changes. The project writer puts entry comments above the signature. For other comments it prefers an expression with a more specific set of source instructions, breaking ties in reading order. Comment spans retain their original address and project slot.

## 10. Tests

| What runs | How |
|---|---|
| Machine code | `gutted.emulate`, with callees replaced by a function that mixes its arguments into its answer |
| Every stage | `Function.run`, about 150 lines, which shares `fold` with the rules |
| Printed C | A generated C file with the same inputs, compiled with Clang |

`tools/decompile_check.blood` compares the result, the calls with their arguments, and the memory. A wrong argument changes every later answer, so it does not stay hidden.

Run `blood run gutted.tools.roundtrip.main` from the repository root with Clang and LLD on the path. Clang needs the x86-64 and AArch64 targets, plus headers and a linker for the host.

1. The [driver](../../tools/roundtrip.blood) builds [45 functions](../../tools/roundtrip/functions.c) as freestanding Linux executables for both processors at `-O0` and `-O2`. Examples cover ten-argument calls, overlapping pointer arguments, escaped stack addresses, signed division, high products, arithmetic overflow, bit counts, rotations and byte swaps. Zero inputs exercise the [x86 bit scan correction](../../library/corrections/README.md).
2. It supplies the C signatures and asks the decompiler to recover each body. A warning or missing function fails the run.
3. Clang builds the [comparison program](../../tools/roundtrip/compare.c) with the original and recovered C on the host. The program compares return values and entire caller buffers for 1,000 deterministic inputs per function. It runs the same 180,000 cases at both native optimization levels, for 360,000 comparisons.

The comparison only covers the branches those inputs reach. It supplies the signatures, so [separate tests](../../tools/decompile_tests.blood) check inferred parameters, variable names and the printed code.

## 11. Size and hostility

These historical timings used an optimized prototype on one thread and generated functions. They predate validation of the intermediate code and the control flow.

| | 5,534 blocks | 21,561 blocks |
|---|---|---|
| `lift`, `simplify` and `stack`, all rounds | 0.74 s | 3.9 s |
| `cases`, `calls`, `narrow` | 0.29 s | 1.1 s |
| `choices` and `loops` | 0.40 s | 1.8 s |
| `counters` | 0.71 s | 2.5 s |
| `signs` and `edges` | 0.12 s | 0.4 s |
| Tree and text | 0.34 s | 3.6 s |
| Total | 2.6 s | 13.4 s |

The larger case took 9 seconds on a quieter machine. The cost of building the tree and text grew faster than the block count. The current implementation also validates every intermediate stage before using it.

| Budget | When it runs out |
|---|---|
| 200,000 instructions for a function | The code so far, and a trouble with the address |
| Steps of the lens, for each function | The same |
| Time for optional stages | Longer code that is still right, and a trouble that names the stage |
| 60 levels of nesting | `goto` to the end of the function |
| 1,024 entries of a jump table | A call through a pointer |
| 14 operations in an expression | A variable |
| 12 parts in a sum | The sum stays as it is |

The slice has all of these except the budget for time. A person sees troubles as comments above the function, because a missing part that nobody mentions is worse than an ugly one.

**Hostile code.** I started the slice at 1,700 addresses, most of them inside of instructions. That found one trap, and random functions found two more. All three are fixed. Nothing walks the graph with recursion except nested statements, which have a limit. A hash map with chosen keys is no danger, because the keys are ids. The rest needs a fuzzer that changes bytes, in the nightly run.

## 12. Use by analyses

When the [flow pass](../../core/analysis/flow.blood) cannot resolve a computed jump in a function of up to 4,096 instructions, it asks the decompiler for the destinations. This runs the stages through stack recovery. The pass repeats its walk if a jump has several known destinations, so disassembly, references and graphs can all see the newly reached instructions. Existing links take precedence. If the decompiler reaches its limit, the original computed jump problem stays visible.

The longer-term plan is to share the values of a function as `Kept<Function>`, together with the areas that lifting read through the lens. An analysis could then reuse them until a relevant fact changes.

| Analysis | What it reads | What it says |
|---|---|---|
| Jump tables | `find_jumps` | `Link` facts of kind `Jump` |
| Functions that never return | Whether a `Return` is reachable | `Returns` |
| Constant arguments, indirect calls | The arguments of each `Call` | `Link` facts |
| Prototypes | Summaries, section 5 | `Prototype` |

The lifter still solves the tables again when a person asks for pseudocode. Reusing project links and refreshing only the stages affected by an edit are planned.

## 13. Building it in parallel

The slice is the stand-in for every neighbor. Each unit replaces its files behind functions that exist, so nobody waits.

| Unit | Files | Border | Done when |
|---|---|---|---|
| Values and rules | `core/ir` | `Builder.make`, `Rule` | 400 rows pass both properties, floats and 16 bytes fold, big-endian code runs |
| Lifting and memory | `lift`, `places`, `frame`, `jumps` | `lift(lens, ...) -> Function` | Five processors pass the check at `lift` and `stack`, with delay slots and volatile memory |
| Calls | `convention`, `calls`, and an analysis | `Convention.assign(prototype)` | All `.cspec` files load, and prototypes of the samples equal the source without help |
| Types | `types` | `Typing.type_of(value)` | Structures, unions and enumerations of `data_types` print, and debug types spread |
| Shape and structure | `shape/`, `plan`, `variables`, `structure` | `Function` in, `Tree` out | No `goto` in code whose source has none, and all graphs of 7 blocks print code that runs the same |
| Output and edits | `tree`, `express`, `write`, `names`, `declare`, the tools | `Tree`, `Text` | All edits of section 7 survive a run, and every token has its link |

Three habits keep people from breaking each other. A stage takes a function and returns one, and needs nothing else to run. Every merge runs all stages on all samples against the machine code. The texts of the samples are in the tests, so a change to a rule shows its effect on everybody's output in the diff.

The first week should also settle two things together: the place that a value keeps, from section 7, and the list of pieces for a parameter, from section 5. They cross the most borders.

## 14. Changes that other packages need

- `gutted.model`: facts for the prototype of one call, a joined or split variable, the field of a union, and a number format, each under an address and an operand.
- `gutted.graph`: `Links` can only be made from a `Graph`, whose nodes hold text. With a constructor from pairs of numbers, the decompiler can use its dominators. The slice has 30 lines of its own.
- `gutted.emulate`: `replace_calls` does not stop at a jump into a replaced function, which is how a last call looks. The tool uses a breakpoint.

## 15. What I am unsure about

- **Equal values are one value.** If the source computes `i + 1` twice for two purposes, the output has it once. That reads well in all functions that I tried. It may join too much in long functions.
- **When a branch should become a choice.** The limit is one value and a few operations. I set it by reading output.
- **`char` with a sign everywhere** is wrong for a person who compiles the output for ARM on Linux.
- **Loops with two entries** print correctly, but no pass over loops touches them.
- **Flags that a compiler keeps in a register** across a join print as a `bool` that is tested right after. Sending the jump on needs new phis, because the values around it have no place.
- **The size of the slice.** The core has about 8,300 lines without tests. That is more than an hour of reading. For the borders alone, read `function.blood`, `rules.blood`, `decompile.blood`, `plan.blood` and `tree.blood`, about 1,100 lines.
