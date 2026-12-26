# Types

An instruction can read a pointer at offset 24 without saying what it points to. A C declaration can tell you that the pointer is the `next` field of a `struct client`. Gutted stores declarations with the program and uses its target ABI to lay out the fields.

The full list of capabilities is in [features.tsv](features.tsv). The evidence for each row is in [sources.tsv](sources.tsv).

## Interpret bytes at an address

Use `gut interpret PLACE KIND` to try a reading without applying a type or editing the project. Compare the same 16 bytes in the Linux x86-64 `control_flow-O0` sample.

```sh
gut dump gcd --count 16
gut interpret gcd guid
gut interpret gcd uuid
gut --json interpret gcd sleb128
gut interpret gcd bgra32
```

The first four bytes of `gcd` are `55 48 89 e5`. The Windows GUID begins with `e5894855` and the network-order UUID begins with `554889e5`. These bytes belong to instructions. The example demonstrates byte order and makes no claim that an identifier is stored there.

| Kind | Reading |
|---|---|
| `guid`, `uuid` | Read 16 bytes. GUID reverses the order within the first three fields. UUID keeps address order. |
| `uleb128`, `sleb128` | Decode an unsigned or signed integer of up to 64 bits. Stop at the first byte with a clear high bit and reject overflow or truncation. |
| `filetime` | Read eight little-endian bytes as a count of 100-nanosecond intervals since January 1, 1601. |
| `mactime` | Read four big-endian bytes as unsigned seconds since January 1, 1904, as in HFS+ UTC timestamps. No local time zone adjustment is applied. |
| `unix32`, `unix64` | Read four or eight bytes in target byte order as signed seconds since January 1, 1970. |
| `rgb565` | Read a 16-bit word in target byte order. Red occupies bits 15–11, green 10–5 and blue 4–0. Repeat each channel's high bits to fill eight bits. |
| `rgb24` | Read red, green and blue as three bytes in increasing address order. |
| `rgba32`, `bgra32` | Read four bytes in increasing address order. RGBA stores red, green, blue, alpha. BGRA stores blue, green, red, alpha. |
| `float16`, `float32`, `float64`, `float128` | Read an IEEE 754 binary number in target byte order at the indicated bit width. |
| `float80` | Read ten bytes in target byte order with the explicit integer bit of the x87 extended format. |

For example, open `samples/bin/linux-x86_64/data_types-O0` and run `gut interpret 0x10008e8 float64`. The result `0x1.2p+2` means (1 + 2/16) × 2², or `4.5`. It is the constant in [the recovered addition in `push`](../decompiler/README.md#read-floating-point-arithmetic).

Hexadecimal notation preserves every significant bit, even for the smallest subnormal and the last bit of a 128-bit value. The sign of zero is visible. Infinity and NaN appear as `inf` and `nan` with an optional minus sign. Check the original bytes for a NaN payload. The x87 reader treats a pseudo-denormal as its normal equivalent and shows `invalid` for a nonzero exponent with a clear integer bit. For a padded x87 value, point to the first of its ten data bytes.

Colors use `#RRGGBB` or `#RRGGBBAA`, with alpha last. For example, `gut interpret gcd bgra32` shows the raw bytes `554889e5` and the color `#894855E5`. The same bytes read as `rgba32` give `#554889E5`. A partial color returns `NotFound`.

Dates use UTC and support years 0001 through 9999. In JSON, `Interpret.result` includes the resolved address, kind, size, original byte order in hex and the value as text. Use `size` to advance past a variable-length integer. A program address includes visible fixups and edits. Use a file offset such as `file:0x0` for the original file bytes.

## Preview several readings

`gut preview-values PLACE` tries every `interpret` format at the same address. Repeat `--kind` to choose the readings and their order. Give each kind once. In the Linux x86-64 `control_flow-O0` sample, compare how many bytes each reading consumes.

```console
$ gut preview-values gcd --kind bgra32 --kind uleb128 --kind rgb24
0x1001f40  bgra32   4  554889e5  #894855E5
0x1001f40  uleb128  1  55        85
0x1001f40  rgb24    3  554889    #554889
```

Try `gut preview-values file:0x0` on the same file. The first byte `7f` gives 127 as ULEB128 and −1 as SLEB128. The eight-byte Unix timestamp falls outside the supported years. Its row explains the problem and the other readings remain available. A short read also gives a warning in its own row. If the first byte is missing, the command returns `NotFound`.

With `--json`, `Table.table` has the columns `address`, `kind`, `size`, `bytes`, `value` and `issue`. The preview leaves the project unchanged.

## Import a C header

Save these declarations as `sample.h` in the repository root. The prototype matches [the sample's definition of `gcd`](../../samples/src/control_flow.c).

```c
#define READY 4
typedef struct Packet {
	unsigned count;
	const char *data;
} Packet;

unsigned gcd(unsigned a, unsigned b);
```

Run these commands from the same directory.

```sh
gut open samples/bin/linux-x86_64/control_flow-O0
gut import types sample.h
gut show gcd
gut list types
gut show type "struct Packet"
```

`show gcd` includes the prototype. The type list includes the alias `Packet`, the record `struct Packet`, and an enum named `constants from sample.h` with `READY = 4`. On this target the record occupies 16 bytes. Its fields start at offsets 0 and 8.

Gutted applies a declaration when its linker name matches exactly one place in the program. It keeps unmatched or ambiguous function prototypes as named types and counts the objects it skips. A later header can use types already in the project.

Use UTF-8 headers. Keep literal includes under the directory of the file you import. For `#include "file.h"`, Gutted looks beside the including file first, then in the root header's directory. For `#include <file.h>`, it looks only in that root directory. The CLI considers up to 512 paths and reads up to 8 MiB in total, including the root header.

Check the import summary before you continue. Gutted keeps usable declarations even when others fail. It reports up to ten problems with file names and line numbers, then counts the rest. If there are no usable declarations, the project stays unchanged.

## Inspect a record layout

After importing `sample.h`, run `gut layout Packet`. The first row shows the size of the whole record. On Linux x86-64, `count` takes four bytes at offset 0. The next four bytes are padding, so the pointer `data` begins at offset 8.

To see nested fields, save the following as `message.h` and import it in the same project.

```c
union Payload { Packet pair; uint32_t raw; };
struct Message { char kind; union Payload data; };
```

```sh
gut import types message.h
gut layout "struct Message"
gut layout "struct Message" --depth 0 --hex
gut --json layout "struct Message"
```

Offsets start at the outer record. Both `data.pair` and `data.raw` begin at byte 8. The nested pointer `data.pair.data` begins at byte 16. Padding inside the nested record carries the path `data.pair`. At each level Gutted marks only whole bytes outside all members. If a member's extent is unknown, its size reads `?` and that record gets no padding rows.

The `bits` column gives a bit field's first bit and width, as in `3:6`. Count from the low bit of the displayed bytes in target byte order. Arrays occupy one row and pointers stop expansion. Use `--depth 0` for just direct members, or choose up to 16 nested levels. The default is 4. Use `--hex` for hexadecimal offsets and byte counts. A layout is limited to 10,000 rows and 2 MiB of formatted text.

## Find a type

`gut find-types` searches the named declarations in the project, including types copied from libraries. Try these searches after importing `sample.h`.

```sh
gut find-types --name packet --ignore-case --kind alias --kind struct
gut find-types --kind struct --size 8 --size 16..32 --offset 0 --offset 0x8
gut find-types --member data --offset 8
gut find-types --member READY --value 4
```

The first search finds both `Packet` and `struct Packet`. The second requires fields starting at byte offsets 0 and 8. It accepts a size of 8 bytes or any size from 16 through 32 bytes, inclusive. The third finds `+8 data` on the structure. The last finds `READY = 4` in the enum created from the header's macros.

- `--name` and `--member` match part of a name, with case preserved unless you add `--ignore-case` for ASCII letters. Member searches inspect fields, enum constants and parameters of named function types and callbacks. An applied prototype such as `gcd` belongs to its address and can be inspected with `gut show gcd`.
- Repeat `--kind` to include several of `struct`, `union`, `enum`, `alias` and `function`. A function pointer typedef is an alias. A type without a known object size shows `?` and never matches `--size`.
- Sizes, offsets and values accept decimal or `0x` hexadecimal numbers. Enum values use the sign shown by `gut show type`, so `-1` and `255` differ. With `--member`, the named constant must have the requested value or the named field must start at one of the requested offsets.

Each type appears once in name order, with up to eight matching members and a count of the rest. Use `--limit` to request 1 to 1000 types per page. Repeat the same search with the printed `--after` number to continue.

## Choose a floating-point storage width

The header reader accepts `float16`, `float32`, `float64`, `float80` and `float128` for objects of 2, 4, 8, 10 and 16 bytes. An explicit typedef takes precedence. These spellings are Gutted extensions. The type display uses `float` and `double` for the four- and eight-byte cases.

For example, import a header containing `struct Readings { float80 pair[2]; long double native; };` and run `gut layout "struct Readings"`. The pair occupies 20 bytes on both Linux and Windows x86-64. The native field takes 16 bytes in the Linux sample and 8 in the Windows sample. Its alignment can leave a gap after the pair.

The stored type records byte size. A padded x87 value and an IEEE binary128 number can both occupy 16 bytes. Check the [original operation widths](../decompiler/README.md#distinguish-x87-precision-from-storage) to tell which arithmetic the instructions use.

## Use integers of 3, 5, 6 or 7 bytes

The header reader accepts `int24_t`, `int40_t`, `int48_t` and `int56_t` for signed values. The unsigned names are `uint24_t`, `uint40_t`, `uint48_t` and `uint56_t`. An explicit typedef with the same spelling takes precedence. These names are extensions to the reader. A C compiler may need its own definitions.

Save this example as `wire.h` beside `sample.h`. The packing directive places each field immediately after the previous one.

```c
#pragma pack(push, 1)
struct Wire {
	int24_t tag;
	uint48_t time;
	uint40_t values[2];
	int56_t tail;
};
#pragma pack(pop)

enum Delta : int24_t { Minimum = (int24_t)0x800000, Lost = -1 };
enum Access : unsigned char { Read = 1, Write = 2, Both = 3, Execute = 4 };
typedef enum Access Mode;
```

Run these commands in the same project.

```sh
gut import types wire.h
gut show type "struct Wire"
gut find-types --kind struct --size 26 --offset 19
```

`struct Wire` occupies 26 bytes. The two five-byte values begin at offsets 9 and 14, so `tail` starts at 19. Without the packing directive the target's alignment rules can add padding between fields or at the end.

## Read an enum value

After importing `wire.h`, use `gut enum-value` with an enum tag, its full name or a typedef. The output shows the enum, its size in bytes, the decimal value, the stored bits and an expression.

```sh
gut enum-value Access 3
gut enum-value Mode 0x85
gut enum-value "enum Delta" -- -1
gut enum-value Delta 0xffffff
```

An exact match takes precedence, so 3 prints as `Both`. For `0x85`, Gutted combines the recognized flags and keeps the remaining bits in hexadecimal as `Read | Execute | 0x80`.

Put `--` before a negative argument. Decimal values must fit the enum's signed or unsigned range. Hexadecimal input can specify the full bit pattern. In the signed three-byte `Delta`, both `-1` and `0xffffff` give `Lost`. The command supports enums from one through eight bytes and leaves the declaration unchanged.

## Change a prototype or a data type

`gut retype PLACE TEXT` takes one C type or prototype. Quote the text as one argument. The final semicolon is optional.

```sh
gut retype main "int main(int argc, char **argv)"
gut show main
gut retype 0x2000 "Packet[2]"
gut show 0x2000
gut undo
gut redo
```

The example uses `0x2000` to illustrate the size of an array. The two packets cover `0x2000` through `0x201f` on this target. For your own data, substitute the address or name of the first element. The type must have a known, nonzero size. A prototype changes the signature at the chosen place and leaves its name alone.

Each import or retype is one journal entry. Here `undo` removes the array and leaves the prototype and the imported types in place. `redo` restores the array. You can reopen the project and replay the edits without the original header.

## Type libraries and layout rules

When a project opens, Gutted looks up imported functions by library and symbol name. It reads the C table and either the Windows or the POSIX table. Gutted copies only the shared types that the matched prototypes need. A prototype from the loader takes precedence over the library. Your edits take precedence over both.

The [signature tables](../../library/types/SOURCES.md) cover selected APIs. Some handles, callbacks, and record pointers use opaque pointers. To check the tables for 32-bit and 64-bit targets or inspect the example header's layout, run the [type tool](../../tools/types.blood) from the repository root.

```sh
blood run gutted.tools.types.main -- check
blood run gutted.tools.types.main -- header sample.h --width 8 --layouts
```

`--width` gives the pointer size in bytes. Add `--windows` for Microsoft layout rules. The default is System V. Each layout row gives the record name, size and alignment in bytes, then the field offsets in bits.

To build a signature table, put one complete declaration per line in `api.h`. Run `blood run gutted.tools.types.main -- make example api.h > example.tsv` to index the functions under the module name `example`. The tool writes a separate table. The `gut import types` command expects C declarations.

The reader accepts a subset of C23 and compiler extensions. It skips function bodies and does not parse C++ headers. Complex macros and compiler builtins may need preprocessing with the target compiler. Packed bitfields that cross a storage unit on a big-endian target are unsupported. The project keeps field offsets and record sizes, but later imports infer alignment because the journal omits explicit packing and alignment settings.

## What the feature index covers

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

## What this means for Gutted

The [loader](../loading/README.md) identifies the platform. The [C reader](../../core/types/reader.blood) works out sizes and offsets for that target, even when the computer running Gutted uses another ABI. [Debug information](../symbols/README.md) can supply names and offsets directly. Both sources use the same [type model](../../core/model/types.blood).

Some work still requires more information than the project stores. A type's identity depends on its name, so tracking a rename across shared libraries needs a separate identifier. To reproduce an arbitrary fixed layout in C, the writer also needs to account for padding and overlapping bitfields. The [decompiler](../decompiler/README.md) has its own limits on which declarations it can use in pseudocode.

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
