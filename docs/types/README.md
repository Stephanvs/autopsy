# Types

A compiled program has lost most of its declarations. What remains is a load of four bytes from an address plus 24, and nothing says that offset 24 is the `next` pointer of a `client` structure. This area holds the descriptions that give such numbers a meaning: structures, enums, pointers, function prototypes, and the libraries that supply them. It answers one question for a person who is studying a binary: what is this value, and what are the parts of it called?

The full list of capabilities is in [features.tsv](features.tsv). The evidence for each row is in [sources.tsv](sources.tsv).

## What it covers

- **Basic types.** Integers, floating-point values, characters, strings, and values of which only the size is known.
- **Pointers.** Plain pointers, and pointers that are relative to something: an image base, their own address, a file offset, or the middle of a structure.
- **User-defined types.** Structures, unions, enums, typedefs, function types, and bitfields, with the layout rules that decide where each member goes.
- **Editing and applying.** Changing a type, giving it to an address or an operand, and seeing every use of it follow the change.
- **Finding and organizing.** Searching by name, member, size, offset, or value, and sorting types into folders.
- **Type libraries.** Files of ready-made types for Windows, macOS, Linux, UEFI, and other platforms, and the tools that build them from C headers.
- **Prototypes and calling conventions.** The parameters of each function and the registers or stack slots that hold them.
- **Stack frames.** The variables of one function, with the offset, the type, and the name of each.

## How Ghidra does it

Ghidra sorts types into three kinds. Built-in types are Java classes. User-defined types are structures, unions, enums, and typedefs. Derived types are pointers and arrays, and they take their names from the type under them. A person edits structures in a table, where each row is a member.

Every program has its own store of types, and so does every data type archive. An archive is either a `.gdt` file or an item in a Ghidra project, where it can be versioned and shared. Applying a type from an archive copies the type, and everything it refers to, into the program. Ghidra calls that step resolving. If the name is already taken, a conflict mode decides which type wins.

The copy remembers where it came from. Each type has a universal ID, a source archive, and change times, so Ghidra can tell which side changed. A person can then update the program, commit a change to the archive, revert it, or cut the link.

Sizes come from the data organization, a set of rules in the compiler specification. The same structure can have a different layout in an archive and in a program when their data organizations differ. A structure with packing turned on computes its offsets from those rules. A structure with packing turned off keeps the offsets that a person gave it, and fills the gaps with undefined bytes.

Special pointers are typedefs with settings. A pointer cannot carry an offset or an address space by itself, so a person first creates a typedef of the pointer and then sets the attribute on that typedef.

Calling conventions are data too. The compiler specification is an XML file that lists prototype models, and each model says which locations hold parameters, which registers survive a call, and how a large return value travels. A user can add a model to one program without changing the installation. Each prototype also has a signature source, which records whether it is a default, a result of analysis, an import, or the work of a person.

The C-Parser reads C headers in two phases, a preprocessor and a parser. It does not support C++ headers.

## How IDA does it

IDA uses C declarations as its main form for types. A person can edit a type in a dialog or as text, and paste several declarations at once. Extra keywords carry the facts that C cannot express. `__shifted(mystruct,20)` marks a pointer into the middle of a structure, `__fixed` and `__at` pin the size and the offsets, and `__usercall` with `@<ebx>` names the register for an argument or a result.

Each database contains a type library of its own, shown in the Local Types window. Other type libraries are `.til` files. When a database refers to a type from a loaded library, IDA copies that type into Local Types. The documentation describes no link back to the library and no later update.

IDA separates C level types from assembler level types. It computes the member offsets of a C level type and moves members when a size changes. The offsets of an assembler level type are fixed.

A clang-based parser reads all declarations, whether they come from a header, from the type editor, or from TILIB, the command line tool that builds type libraries. It accepts C, C++, and Objective-C. TILIB can also turn numeric macros into enums. The compiler setup dialog holds the compiler, the memory model, the default calling convention, and the ABI options. IDA also knows the prototypes of some entry points, such as `DllEntryPoint` and `DriverEntry`.

The two tools differ most in three places:

- Ghidra keeps types and their libraries in step over time. IDA copies a type once.
- IDA puts layout, display format, and argument locations into the declaration text. Ghidra stores them as settings and table columns.
- IDA parses C++ headers. Ghidra suggests compiling a small program with debug information and importing that.

## What this means for Autopsy

The core has to hold these facts for every type: its kind, its name and folder, a stable ID, its size and alignment, its members, the comments on both, and the library it came from. For each function it has to hold the prototype, the convention, the storage of each value, and how certain all of that is. A guess must never replace something that a person entered.

Two decisions affect everything else. The first is to keep layout rules apart from types, so that one definition gives correct offsets for a 32-bit Windows program and a 64-bit Linux program. The second is to support both computed offsets and fixed offsets from the start. A person who is reverse engineering a structure knows offset 24 long before the members in front of it, while a header gives the members and no offsets.

The text form of IDA and the library links of Ghidra are the better models to follow. Text is easy to compare, to paste into a report, and to pass through a command line tool or an MCP server. Links make a shared library useful after the first week, when somebody corrects a mistake in it.

The hard parts are these:

- **Bitfields.** Their placement depends on the compiler, and their order can differ from the byte order of the program.
- **Structures passed by value.** An ABI can split one structure over integer registers, float registers, and the stack.
- **Real headers.** Platform headers depend on compiler extensions, include order, and predefined macros. C++ headers need a full compiler front end.
- **Cycles.** Types refer to each other through pointers, so copying, comparing, and deleting must all handle loops.

A sensible order to build in:

1. Basic types, pointers, arrays, structures, unions, enums, and typedefs, with layout rules per compiler.
2. Reading and writing a C text form, including fixed offsets and argument locations.
3. Applying types to addresses and searching for their uses.
4. Prototypes and the common calling conventions for x86, x86-64, and ARM64.
5. Type libraries, a C header parser, and a command that builds a library from headers.
6. Library links, conflict handling, and merging.
7. The type editor for the graphical interface, with name completion and live checks of the text.

This area depends on [loading](../loading/README.md) for the platform and the compiler, and on [processors](../processors/README.md) for register names. Debug information arrives through [symbols](../symbols/README.md). The [decompiler](../decompiler/README.md) is the main consumer: field names, enum constants, and argument lists in its output all come from here. It also builds new structures from the way that code uses a pointer, and stores them here. Classes and virtual function tables belong to [languages](../languages/README.md).

## Terms

- **ABI.** The rules that let separately compiled code work together: type sizes, structure layout, and how calls pass values.
- **Alignment.** The rule that an address must be a multiple of some number. A 4-byte integer usually starts at a multiple of 4.
- **Bitfield.** A structure member that takes a number of bits and not a number of bytes.
- **Calling convention.** The rules that say where a function finds its arguments, where it leaves its result, and which registers it must preserve.
- **Flexible array member.** A last member with no fixed length, such as the text at the end of a message.
- **Forward declaration.** A type that has a name but no members yet.
- **Padding.** Unused bytes that a compiler adds between members to keep them aligned.
- **Prototype.** The name, parameters, return type, and calling convention of a function.
- **Shifted pointer.** A pointer to a fixed distance from the start of an object. Ghidra calls it an offset pointer.
- **Type library.** A file of types and prototypes that many programs can use. Ghidra calls it a data type archive.
- **Union.** A type whose members all start at the same address, so only one of them is meaningful at a time.
