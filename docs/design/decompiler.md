# Design of the decompiler

This page explains how the decompiler works, why it has this shape, and how several people can build it at the same time. A slice of it runs. It decompiles integer code for x86-64 and AArch64, and `core/ir`, `core/decompile` and `tools/decompile*.blood` contain it. Each section says what the slice does and what is only planned.

Three ideas carry the design:

1. **A value has no place in the code.** Only loads, stores and calls stand in a block, in order. Everything else is an operation on other values and exists once. No rewrite can break the order of the code, because there is none to break.
2. **First one form, then the version that reads best.** A conditional move, a flag that is used as a number and a short branch all become the same choice between two values. Late stages decide whether that prints as `?:` or as `if`. The output therefore depends little on the compiler.
3. **Every stage can run.** The output of each stage is a function that an interpreter executes. Tests run it on the same inputs as the machine code, so a wrong stage is found where it is wrong.

```blood
let decompiler = gutted.decompile.Decompiler.new(processor)?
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

`Function.faults` checks what must hold after every stage: both ends of each edge, phi arguments, operand widths, and that control has passed every phi and effect that a value needs. The checker tool and the tests call it after each stage.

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

`Convention` says which registers hold arguments and the result, which ones survive a call, and what a return takes off the stack. The slice has a table for two processors. The real one reads `.cspec` files. Its interface is one function from a prototype to a list of pieces for each parameter, where a piece is a register or a stack offset with a size. That covers structures in two registers and results through a hidden pointer.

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

A jump is then nothing if its target comes next, `break` or `continue` if it leads there, and `goto` for everything else. This is the method that Norman Ramsey described for WebAssembly. It takes one walk, works for every graph, and cannot fail. A `goto` appears for a loop with two entries, for leaving two loops at once, and for statements that would nest deeper than 60 levels.

**The version that reads best** comes from decisions with one reason each. The way with fewer statements goes into the `if`, and if it leaves, the other way needs no `else`. The exit that several breaks share comes behind the loop. A test at the start or the end of a loop becomes its condition, and what only the next round needs moves in front of a test at the end. An assignment, a test and a step on one variable become a `for`. Tests that lead to the same exit join with `||`.

Most of the quality comes from the stages before. `a && b` with plain operands is one value long before there are statements, and `loops` works on values, where "the same test" is a comparison of two ids.

I rejected matching shapes until the graph is one node, as Ghidra does, because it has to choose a `goto` when no shape fits, and one early choice changes all later ones. I rejected the methods that avoid every `goto`, because they add conditions that no source has.

## 9. Output

`Tree` has statements, expressions, variables and structures. It knows the operators and type rules of C but no syntax. A writer for Java, or for a language without `goto`, is another function over the same tree.

**Casts.** Every expression carries the type that C gives it, always with the width of its value. An operation that cares about a sign asks for a type, and `convert` adds a cast if the operand has another one. Assignments, arguments and mixed widths drop casts that C does by itself. So a cast is there because C needs it.

**What the output assumes:** signed numbers wrap, pointers of different types may meet, and `char` has a sign on every processor. The first two are `-fwrapv` and `-fno-strict-aliasing`.

**Numbers** are decimal when they are small or round, and characters next to a `char`. **Links:** every token has the lowest address of its value, and names have the `Slot` that an edit changes. Comments at an address go in front of the first statement that has the address in its origins. The slice does not print comments.

## 10. Tests

| What runs | How |
|---|---|
| Machine code | `gutted.emulate`, with callees replaced by a function that mixes its arguments into its answer |
| Every stage | `Function.run`, about 150 lines, which shares `fold` with the rules |
| Printed C | A generated C file with the same inputs, compiled with Clang |

`tools/decompile_check.blood` compares the result, the calls with their arguments, and the memory. A wrong argument changes every later answer, so it does not stay hidden.

I wrote 109 functions for this that are not in the samples, and compiled them for both processors with `-O0` and `-O2`, and most of them also with `-O1` and `-Os`. In the last complete run the compiled C agreed with the machine code in all 13,119 cases.

**Random functions** find more than written ones. A generator makes C functions with loops, switches, calls and all widths of integers. The batches found more than 15 mistakes that no written function had shown, such as a jump table with entries of its neighbor, and a call that moved behind a `&&`. The last run had 778 functions in 136 builds. 12,159 of 12,161 cases agreed. The other two give an `unsigned char` parameter a number that does not fit, so machine code and C both write outside of the buffers. The generator is not in the repository yet. It belongs in the nightly run.

**What this does not see.** A function printed as `void` has no result to compare. One real mistake stayed hidden that way until a separate check compared the signatures with the source. Inputs that never reach a branch prove nothing about it, so the tool should report which blocks ran.

**Whether it reads well** needs numbers that only go down: lines, casts, `goto`, variables, and the distance to the source after renaming. For the 11 functions of `control_flow` without optimization on x86-64, Ghidra prints 211 lines with 18 casts and 25 variables. The slice prints 134 lines with 4 casts and 16 variables. For optimized ARM the two are equal in length, and the slice has 16 `goto` where Ghidra has 12. Most of these come from inlined code in `main`. The 89 tests of Ghidra should run too, with our own expected text.

## 11. Size and hostility

Measured with an optimized build on one thread, on generated functions:

| | 5,534 blocks | 21,561 blocks |
|---|---|---|
| `lift`, `simplify` and `stack`, all rounds | 0.74 s | 3.9 s |
| `cases`, `calls`, `narrow` | 0.29 s | 1.1 s |
| `choices` and `loops` | 0.40 s | 1.8 s |
| `counters` | 0.71 s | 2.5 s |
| `signs` and `edges` | 0.12 s | 0.4 s |
| Tree and text | 0.34 s | 3.6 s |
| Total | 2.6 s | 13.4 s |

Other programs ran at the same time, and an earlier run on a quiet machine took 9 seconds for the larger one. Most stages grow as the size does. The tree and the text grow faster, and I have not looked for the reason. I estimate 40 seconds for 50,000 blocks. A function of the samples takes 1 to 2 milliseconds, so 100,000 functions of a usual size are some minutes on eight threads. `lift` creates 500,000 values to keep 33,000. Lifting straight through the builder, without the values for unread flags, should make it two or three times faster.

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

The first half of the pipeline is what analyses need, up to `calls`. It takes a third of the time and has no opinion about style.

`gutted.analysis` keeps the values of a function as `Kept<Function>`, with the areas that lifting read through the lens. An analysis asks for `values_of(function)`. The first one pays, and the others get the same result until a fact that it depends on changes. The store has a size limit and drops what was used least. That is safe, because the values are a function of the program alone.

| Analysis | What it reads | What it says |
|---|---|---|
| Jump tables | `find_jumps` | `Link` facts of kind `Jump` |
| Functions that never return | Whether a `Return` is reachable | `Returns` |
| Constant arguments, indirect calls | The arguments of each `Call` | `Link` facts |
| Prototypes | Summaries, section 5 | `Prototype` |

The lifter reads jumps from `Link` facts and solves only those that have none, so the work is done once and a person can correct a table. The stages after `calls` run only when somebody looks at the function, each behind `refresh`. A new name then prints again without a new analysis.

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
- `gutted.load`: a loader for Mach-O. The tool reads the segments itself.

## 15. What I am unsure about

- **Equal values are one value.** If the source computes `i + 1` twice for two purposes, the output has it once. That reads well in all functions that I tried. It may join too much in long functions.
- **When a branch should become a choice.** The limit is one value and a few operations. I set it by reading output.
- **`char` with a sign everywhere** is wrong for a person who compiles the output for ARM on Linux.
- **Loops with two entries** print correctly, but no pass over loops touches them.
- **Flags that a compiler keeps in a register** across a join print as a `bool` that is tested right after. Sending the jump on needs new phis, because the values around it have no place.
- **The size of the slice.** The core has about 8,300 lines without tests. That is more than an hour of reading. For the borders alone, read `function.blood`, `rules.blood`, `decompile.blood`, `plan.blood` and `tree.blood`, about 1,100 lines.
