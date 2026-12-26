# Emulation

`gut emulate` evaluates one function from the open program. Each call starts with a fresh copy of the loaded bytes, a simulated stack and the arguments you supply. Gutted interprets the instructions in memory. It never starts the program or calls host libraries on its behalf.

## Try a function

After [building Gutted](../../README.md), open the unoptimized Linux sample from the repository root and ask for the greatest common divisor of 48 and 18.

```sh
./gut open samples/bin/linux-x86_64/control_flow-O0
./gut emulate gcd 48 18
```

```text
function      gcd
entry         0x1001f40
instructions  42
register      RAX
status        returned
return        6
hex           0x6
```

In [the C source](../../samples/src/control_flow.c), `gcd` takes successive remainders of 12, 6 and 0. The last nonzero remainder is 6. The optimized Linux samples omit the name `gcd`. For the same call on Linux AArch64 `control_flow-O2`, use `./gut emulate 0x1010a64 48 18` after opening that file.

Check `status` before using the result. Try `./gut emulate gcd 48 18 --steps 1` on the first sample. The call stops at `0x1001f41` with `step limit reached`. A stopped call reports the reason and address and omits the return value.

## Limits

- The command uses Linux calling conventions for supported ELF files. It refuses PE and Mach-O files, even for the same processor.
- Pass up to 64 integers or addresses in decimal or `0x` notation. Put `--` before a negative argument, as in `./gut emulate classify -- -7`. A fixed prototype supplies the width and signedness of the result. Without one, the command prints the unsigned contents of the integer return register. In this example, `0xffffffff` represents the C `int` value `-1`.
- Each call has 64 MiB of guest memory and a default budget of 100,000 steps. Set `--steps` from 1 to 1,000,000. Repeated operations inside a single instruction can consume extra steps.
- An external call, an unsupported instruction or a read of an unset value can stop the run. For example, `./gut emulate countdown 2` on the first sample stops at `puts`. Some optimized functions read a scratch register while setting up their stack, which can stop a call before its first calculation.

Run `blood test core/requests/emulation_sample_tests.blood` to check the [sample builds](../../samples/README.md) against the source.

## What the feature index covers

The [feature index](features.tsv) tracks both implemented and planned capabilities.

- **The engine.** It executes instructions, holds registers and memory, and supports several processors.
- **State before a run.** A run needs a start address, a stack, a heap, and values for registers and memory.
- **Control.** You step, run, skip instructions, go back, save a state, and compare two states. The debugger windows can show the emulated program. Limits end a run that does not end by itself.
- **Breakpoints and stubs.** You can stop at an address or a memory access. You can also replace a call that the emulator cannot follow. Conditions on breakpoints and watch expressions are in [debugging](../debugging/README.md).
- **One function.** You give typed arguments, run one call, and read what it returns.
- **Symbolic execution.** Results are formulas over the inputs, together with the conditions that lead to a path.
- **Taint tracking.** Labels on input bytes show where the data goes, either during a run or by a query over the whole program.
- **Abstract interpretation.** An analysis works out signs, types, the order between variables, and other facts without a run. The value ranges and constants that shape pseudocode are in [decompiler](../decompiler/README.md).
- **Operating system and environment.** Whole programs need system calls, libraries, files, a registry, and a network, or models of them.

## How Ghidra does it

Ghidra describes each processor in a language named Sleigh. The description translates every instruction into p-code, a small set of simple operations. The decompiler reads p-code, and the emulator executes it. One emulator therefore works for every processor that has a description. A faster version translates p-code to Java bytecode while it runs.

The emulator is part of the debugger, and the **Control Emulator** mode points the debugger buttons at it. **Emulate Program** creates a trace, which is a database of machine states over time. An emulated state has a name called a schedule. The schedule `3:10` means "start at snapshot 3 and run 10 instructions". To go back one step, Ghidra repeats the schedule with one step less. Results are kept in a scratch area of the trace, so a repeated request is fast.

Operations that p-code can only name, such as a system call, are userops. A library supplies their behavior in Java or in Sleigh. Ghidra has small libraries for Linux system calls on x86. An injection attaches Sleigh code to an address and can replace a call. **Emulate Function** builds inputs from the function signature and runs one call.

The same engine can carry a second value beside each concrete value. The taint emulator adds labels, and the SymbolicSummaryZ3 extension adds formulas. Two features work without a run. Decompiler Taint exports p-code to an external engine and shows the answers in the pseudocode. The LiSA extension performs abstract interpretation with a choice of domains.

## How IDA does it

IDA has several separate emulators, and each one has its own purpose.

- **Bochs** is an external emulator of a complete x86 computer. IDA controls it as a debugger. It can boot a disk image, run a piece of the database, or run a Windows program with a minimal set of system structures. Scripts implement the Windows functions that the program calls.
- **Speakeasy** is part of the Malware Analysis add-on. It answers Windows API calls from Python models and needs no Windows files. The add-on connects the IDA debugger to it, so you step through a sample as in a debug session.
- **Sogen** is the second choice in the same add-on. It runs the real Windows system libraries and emulates the kernel below them.
- **RAX** is part of the Assist add-on. It emulates x86, x86-64, ARM32, and ARM64 code from the database, and it can load whole Windows, Linux, and macOS programs. It has taint tracking and a symbolic mode. An AI agent controls it through tools.
- **QEMU** is an external program that IDA can start and control through the GDB remote protocol.

The approaches differ in three ways. Ghidra has one engine for all processors, and IDA has engines for selected ones. RAX refuses a processor that it does not support. Ghidra gives you the parts to model an operating system, and IDA includes ready models. Ghidra names a state by the steps that lead to it, and RAX saves and restores explicit checkpoints.

## What this means for Gutted

The core has to hold these facts:

- The machine state for each thread and address space, with a mark for every byte that nothing has set.
- The steps, edits, and stubs that led to a state, so that a run can be repeated.
- A table of handlers for operations and calls that the instruction semantics do not describe.
- For each analysis, the facts before and after each operation.

This area depends on processors for instruction semantics, on loading for the memory map and the imports, and on types for calling conventions and argument layouts. It shares breakpoints, watches, and recorded states with debugging. The malware area uses it for unpacking and string recovery.

A sensible order to build in:

1. Write an interpreter for the intermediate code with concrete values, and test it against known results for each processor.
2. Add memory from the open program, a stack, stepping, limits, and execution breakpoints.
3. Add function calls with typed arguments, call stubs, and models of common C functions.
4. Add saved states, forks, and comparison. A state that shares unchanged memory pages with its parent keeps these cheap.
5. Add a second value beside the concrete one. Taint is the simplest case, and formulas come after it.
6. Add system call models for Linux, then process loading, then Windows.
7. Build abstract interpretation as a separate analysis over the same intermediate code.

The hard parts are not the arithmetic instructions. Instruction semantics that were written for a decompiler often leave out details that a run needs. Most real functions soon call something that is not in the file, so stubs and models decide how far a run gets. Self-modifying code makes every cache of decoded instructions wrong until it is cleared. Models of Windows never end, so each missing model must stop the run with a clear name.

## Terms

- **Abstract interpretation.** Running code over sets of values, such as "0 to 10", to find facts that hold for every run.
- **Concrete value.** An ordinary number, as opposed to a formula or a set.
- **Domain.** The kind of fact that an abstract interpretation computes, such as ranges or signs.
- **Guest and host.** The guest is the emulated program or computer. The host is the computer that runs the emulator.
- **Injection.** Code that you attach to an address, which runs before or in place of the instruction there.
- **Intermediate code.** A simple instruction set that stands between machine code and analysis. Ghidra names its version p-code, and the IDA decompiler names its version microcode.
- **Schedule.** A start state and a list of steps that together identify a later state.
- **Sink and source.** A source is where interesting data enters a program. A sink is a place that the data should not reach unchecked.
- **Stub.** A small replacement for a function that is not available.
- **Symbolic execution.** Running code with unknown inputs, so that results are formulas.
- **Taint.** A label on data that is copied to everything computed from that data.
- **Userop.** A named p-code operation whose behavior is defined outside the instruction description.
- **Widening.** Replacing a range that keeps growing in a loop with a larger one, so that the analysis ends.
