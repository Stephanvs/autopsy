# Processors

A program file is a sequence of bytes. A processor turns those bytes into instructions, and each family of processors does it differently. This area covers the knowledge that a tool needs about each family: how many bytes an instruction takes, what it is called, which operands it has, and what it does to registers and memory. For a person who studies a binary, the area answers the question "which instructions are these bytes, on this chip, in this mode?"

The full list of capabilities is in [features.tsv](features.tsv).

## Compile and test a definition

The [SLEIGH compiler](../../core/sleigh/compile.blood) reads the instruction rules and generates a table for the decoder. The [library](../../library/README.md) includes Ghidra definitions, documented corrections to them and Gutted's own SM83 definition.

Run the SM83 instruction tests and check the installed library from the repository root.

```sh
blood run gutted.tools.sleigh.main -- test library/Processors/SM83/data/languages/sm83.ldefs library/Processors/SM83/tests.txt
blood run gutted.tools.library.main -- --check
```

The instruction tests check the disassembly and the effects on registers and memory. The library check compares installed files with the manifest and recompiles local definitions. Reproducing the corrected Ghidra definitions also needs the matching Ghidra source tree. See the [correction guide](../../library/corrections/README.md).

## What it covers

**Choosing a processor.** The loader reads the machine type from the file header and proposes a processor. A person can override that choice, limit decoding to one architecture version, or replace the processor of an open program. Some files also record which extensions the compiler used, and the tool can turn on exactly those.

**Decoding state.** The same bytes can mean different instructions in different modes. The tool has to remember the mode for each address range, follow the instructions that switch it, and let a person correct it.

**Showing instructions.** Some options change only the printed form. Examples are simpler names for common forms, names for system registers, and braces around instructions that run together. For stack machines such as WebAssembly, the tool can print the pushed values as operands of the instruction that uses them.

**Encodings with a second meaning.** Some systems use unassigned opcodes or software interrupts for their own purposes. Classic Mac OS and Palm OS call system routines through unassigned 68000 opcodes. Old 16-bit x86 compilers replace floating point opcodes with interrupts. A few rows cover the decoding of these.

**Memory models.** Many small chips have several memories, banks, or pages. A short operand then needs extra state before it becomes a full address. Device definitions add the names and addresses of the peripherals of one chip.

**The definition language.** One group of rows describes a language for writing instruction sets as text. It covers fields, patterns, operands, mode bits, semantics, and delay slots.

**Processor and compiler specifications.** These describe facts that are not in the instruction encoding, such as fixed interrupt vectors, starting values of registers, volatile addresses, and the direction of stack growth.

**The assembler.** This is the reverse direction, from text to bytes. It includes instructions in which a register, a number or a whole operand is left open.

**Instruction sets.** The largest group has one row for each processor family. Families with large optional parts, such as x86, ARM, MIPS, PowerPC and RISC-V, also have a row for each major extension.

## How Ghidra does it

Ghidra describes processors in a language called SLEIGH. A `.slaspec` file defines address spaces, registers, instruction words, and bit fields. It then lists constructors. A constructor joins four things: the printed text, the bit pattern that selects it, optional calculations at decoding time, and a semantic section. Constructors form tables, and one table can be an operand of another. The root table is named `instruction`.

The semantic section produces p-code, a small set of operations on typeless pieces of storage called varnodes. All effects are explicit. An addition that sets a carry flag needs a separate operation for the flag. The decompiler and the constant analysis read p-code, so one definition serves decoding, analysis, decompilation, and emulation.

Mode bits live in context registers. An instruction can change them for itself, or for later code with `globalset`. A global change follows the flow of the code unless the bit is marked `noflow`. The program stores context values against address ranges.

Three XML files surround a definition. The `.ldefs` file names the variants. The `.pspec` file holds facts about the processor, such as default symbols, memory blocks, register groups, and volatile ranges. The `.cspec` file holds facts about a compiler, such as type sizes and prototype models. A language ID such as `x86:LE:32:default:windows` selects all of them.

The assembler has no separate instruction tables. It solves the disassembly rules backwards for a wanted text, so most processors get one without extra work. Ghidra tests this per processor and shows a rating from Platinum to Poor.

## How IDA does it

IDA uses processor modules, which are programs. A module handles an instruction in three steps: analysis fills in an instruction record, emulation creates cross-references and tracks flow, and the last step converts the record to text. Modules are written in C++ with the SDK, or in Python or IDC. A plugin can hook the same events to add instructions to an existing module.

IDA keeps mode bits in segment registers, including virtual ones. For ARM, a register named `T` selects Thumb code. IDA stores change points with a value and a tag that says whether the analysis or a person set them.

The module does not describe what an instruction computes for data-flow purposes. The decompiler has its own translation to microcode, and only some processors have a decompiler.

IDA has more options that affect the listing. A person can pick a target assembler, turn instruction simplification and macros on or off, and switch single extensions. Devices come from editable configuration files that hold memory layouts, port names, and interrupt vectors. The built-in assembler covers only x86, although plugins can extend or replace it.

**The main difference.** Ghidra has one declarative definition with many users. IDA has code that can do anything, but every user of the instruction needs its own code. IDA lists more processor families, especially older microcontrollers and signal processors. Ghidra alone lists LoongArch, eBPF, AVR32, the 8048 and a few others.

## What this means for Gutted

The core has to hold these facts:

- A processor definition with address spaces, registers that overlap, decoding rules, and semantics.
- Mode and register values for each address range, with a note of who set them.
- For each decoded instruction, its length, printed parts, operands, flow, delay slots, and the bits behind each operand.
- A processor specification and a compiler specification that are separate from the decoding rules.
- A version number for each definition, because saved programs depend on register addresses.

The declarative approach fits a small team better. One definition then feeds the disassembler, the assembler, the analyses, the decompiler, and the emulator. A hand-written decoder is quicker to start, but it repeats the work for each of those users. The price is a compiler for the definition language, which has to turn thousands of patterns into a fast decision table and report conflicts clearly.

The loading area reads the machine type from the file and supplies the memory map. The disassembly area decides which addresses to decode. The analysis, decompiler, and emulation areas consume the semantics. The types area owns calling conventions and the sizes of basic types, which Ghidra keeps in the compiler specification.

These parts are hard:

- **Mode tracking.** A wrong Thumb bit produces plausible but false code. The state depends on flow, and two paths can disagree about one address.
- **Semantics.** Printed text is easy to compare with another disassembler. Wrong semantics stay hidden until the decompiler shows wrong code, so each family needs tests that run instructions.
- **Packets.** Processors such as Hexagon read all inputs of a packet before any instruction writes its result. A model of one instruction after another does not describe that.
- **Prefixes and variable length.** x86 decides the length of an instruction while it reads it, and prefixes change the meaning of later bytes.

A sensible order is:

1. Address spaces, registers, fields, patterns, and operand tables, tested on one fixed-length processor.
2. Variable-length instructions, then x86 in 32-bit and 64-bit mode.
3. Mode bits and their flow, then ARM with Thumb, and AArch64.
4. Semantics, delay slots, and custom operations, then MIPS, PowerPC, and RISC-V.
5. Processor and compiler specifications, with device definitions.
6. The assembler, built from the same definitions.
7. Vector extensions, packets, and the remaining families, in the order that users ask for them.

## Terms

- **Instruction set**: all instructions that a processor understands, with their encodings.
- **Extension**: an optional set of instructions that only some processors of a family have.
- **Operand**: a value that an instruction works on, such as a register, a constant, or a memory location.
- **Mnemonic**: the short name of an instruction, such as `mov`.
- **Mode**: a processor state that changes how bytes decode, such as ARM or Thumb.
- **Context register**: an artificial register that stores mode bits during decoding.
- **Semantics**: a description of what an instruction does to registers and memory.
- **P-code and microcode**: the intermediate languages in which Ghidra and IDA express semantics.
- **Delay slot**: the instruction after a branch, which runs before the branch takes effect.
- **Packet**: a group of instructions that a VLIW (very long instruction word) processor runs at the same time.
- **Bank and page**: a part of memory that a separate register selects, because the operand is too short to reach all of it.
- **Calling convention**: the rules for passing parameters and results between functions.
- **Endianness**: the order in which the bytes of a number are stored.
