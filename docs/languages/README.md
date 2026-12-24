# Languages and runtimes

A compiler throws away most of what the author wrote, but many languages need some of it while the program runs. C++ needs class names to match a thrown exception. Go needs function names to print a stack trace. Objective-C needs method names to deliver a message. This area reads those leftovers back. It answers the question: which classes, methods, types, strings and error handlers did the author write, and in which language?

The full list of capabilities is in [features.tsv](features.tsv).

## What it covers

- **Language detection.** Decide which languages built the program, then load the calling conventions and types that those languages need.
- **C++ classes.** Read type information records, find virtual tables, rebuild the class tree, and name constructors, destructors and virtual methods.
- **Apple kernel and driver classes.** IOKit and DriverKit use their own C++ runtime. It registers each class by name and size, so the classes survive stripping.
- **Exceptions.** Parse the tables that connect a protected range of code to its handler, then show try, catch and cleanup code in the listing and the pseudocode.
- **Objective-C.** Read classes, methods, instance variables, protocols and categories, resolve message sends, and hide reference counting.
- **Swift.** Read type descriptors, recognize Swift calls in stripped programs, and recover strings and error handling.
- **Go.** Read the function table and the reflection data, which together give names, bounds, source lines, types and signatures.
- **Rust.** Split the merged string pool, correct the debug information, and find the compiler version and libraries.
- **Java and Android.** Name and type the methods in class files and DEX files, link code across files, and print whole classes as Java source.
- **.NET and WebAssembly.** Read names, types and method signatures from the metadata that these formats carry.
- **UEFI firmware.** Find the service tables of firmware modules, and link each call through a protocol to the module that implements it.
- **Delphi, C++ Builder and Visual Basic 6.** Recognize Borland type records and the code patterns of these older compilers.

## How Ghidra does it

Ghidra splits the work into analyzers, which are passes that run during automatic analysis. The Source Language Support analyzer runs very early. It records the languages it finds as a program property, and it can add calling conventions and call fixups to the program. Rust, Swift and Objective-C keep these rules in small XML files, one set per processor. The Swift and Rust passes run only when the property names their language.

C++ recovery has two steps for Windows programs. The RTTI analyzer finds the `type_info` virtual table, follows references to the type descriptors, and creates the hierarchy records and virtual tables. `RecoverClassesFromRTTIScript` then builds class structures, constructors and destructors on top. The script calls itself a prototype and says that its support for GCC programs is less complete than its support for Windows programs.

Exception tables become structures, labels and comments. For GCC programs, Ghidra writes `try` and `catch` comments into the listing. The passes described here do not add try statements to the decompiler output.

The Go support maps the Go runtime structures onto typed objects, one layout per Go version. It adds signatures for standard library functions from saved snapshots of the Go API. It also covers details such as closure contexts and write barriers.

For Java and Android, the decompiler prints Java syntax one method at a time. To see a whole class, you convert the DEX file to a Java archive and open the class file with JAD, a separate Java decompiler that you install yourself.

For .NET programs, Ghidra reads the metadata and creates named functions. It ships no processor module for .NET bytecode, so the method bodies stay undecoded.

## How IDA does it

IDA puts each language in a plugin. The Go, Rust, Swift, Objective-C, Borland and UEFI plugins have their own options. Type information and exception tables are general analysis options.

The largest difference is how far the results travel. IDA carries language knowledge into the decompiler:

- C++ exceptions in 64-bit Visual C++ programs appear as `try`, `catch`, `__wind` and `__unwind` blocks. When the tables do not fit nested blocks, IDA prints named helper calls instead.
- Objective-C message sends become direct calls. The return type of the resolved method then types more variables, which can resolve more messages.
- Swift errors, Swift strings, and Go and Rust string literals appear as such in the pseudocode.
- Android classes have a class view that prints fields, annotations, nested classes and method bodies as one Java source text.

IDA documents less automatic recovery for ordinary C++ classes. It annotates the type records and understands virtual tables that follow its naming rule, `CLASS_vtbl`. We found no description of automatic constructor or destructor discovery. The picture reverses for Apple kernel code, where IDA rebuilds the class tree, instance structures and virtual tables from the registration calls. We found no counterpart in Ghidra. The same holds for UEFI modules, where IDA 9.5 types the service tables and names the functions behind each protocol.

## What this means for Autopsy

The core has to hold these facts:

- The languages of the program, with the evidence for each one.
- Classes with parents, offsets, members, virtual tables and methods. A class needs its own record, because a structure type cannot say which function is a destructor.
- Protected ranges, handlers, caught types and cleanup actions, stored per function and independent of the table format.
- The origin of each name and type, so that a later pass never overwrites a person's edit.

The area depends on loading for sections and relocations, on symbols for demangling and debug information, and on types for structures and calling conventions. This area decides when a program needs the Go, Rust or Swift convention, and the types area defines each one. The disassembly area provides functions and strings. The decompiler has to accept language rules from this area, because try blocks, message sends and Swift errors change the control flow or the calls it prints.

Four parts are hard:

- **Versions.** Go, Swift and the Android formats change their layouts between releases. Keep each layout as data that is selected by version, not as code.
- **Damaged input.** Obfuscators rename sections and overwrite marker bytes. Validate every structure before you apply it, and find tables by shape when names are gone.
- **Exception regions.** Newer Visual C++ versions drop the exact bounds, so a rebuilt try block is an estimate. The output has to say so.
- **Constructors and destructors.** The evidence is which virtual table pointers a function stores and in what order. Inlining blurs it.

A sensible order to build in is:

1. Language detection, because it decides what runs next.
2. Go function names and GCC exception tables. Both are plain table parsing, and both improve function bounds.
3. C++ type information and virtual tables for Visual C++ and GCC, then the class tree.
4. Objective-C metadata and message sends.
5. DEX, class file and .NET metadata, which need no decompiler to be useful.
6. Rust and Swift strings.
7. Class structures, constructors and everything that prints language constructs in pseudocode.
8. UEFI protocols, which need the UEFI types and a decompiler that shows calls through structure members.

## Terms

- **ABI**: the rules a compiler follows for passing arguments, returning values and laying out data.
- **Call fixup**: a rule that replaces a call to a known helper function with a short description of its effect.
- **DEX**: the file format for Android bytecode. ODEX, OAT and VDEX are forms that Android has optimized or wrapped.
- **Itanium C++ ABI**: the C++ rules that GCC and Clang use on most systems other than Windows.
- **Landing pad**: the code that receives control when an exception passes through a call.
- **Metadata**: data that describes the program's own types and functions and is stored in the program for the runtime.
- **pclntab**: the Go table that maps code addresses to function names, files and lines.
- **Protocol**: in UEFI, a table of functions that one firmware module offers to others under a 16-byte identifier. Swift and Objective-C use the word for a list of methods that a type promises to have.
- **RTTI**: run-time type information, the C++ records that hold class names and parents.
- **Selector**: the name of an Objective-C method, passed to the message sender at run time.
- **Unwinding**: leaving functions one by one while an exception looks for a handler, and running the cleanup code of each.
- **Virtual table**: an array of function pointers, one per virtual method, that each object points to.
- **Witness table**: the Swift table that lists the functions a type supplies for a protocol or for basic value operations.
