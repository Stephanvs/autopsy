# Encoded names and their declarations

Each row has an encoded name, a tab, and the declaration that `gutted.demangle` gives for it. The rows cover what the package reads. Except for spaces and for zeros at the end of a hexadecimal fraction, each declaration equals the result of another tool.

| File | Tool | Where the tool writes something else |
|---|---|---|
| `ada.tsv` | The GNU demangler 2.24 that comes with Ghidra 12.2, with `-s gnat` | |
| `d.tsv` | `c++filt` 2.42 from GNU Binutils, with `-s dlang` | It leaves out the type of the result |
| `gnu_v2.tsv` | The GNU demangler 2.24 that comes with Ghidra 12.2, with `-s gnu` | It writes `A virtual table` for `vtable for A`, and type information in the same way |
| `itanium.tsv` | `llvm-cxxfilt` 23.1.7 | |
| `microsoft.tsv` | `undname` from MSVC 14.52 | It cannot read names in angle brackets, such as `<lambda_1>`, so letters stood in for the brackets. Where an anonymous namespace comes a second time, it writes `A0x1234abcd`. Its `const` and `volatile` of a pointer itself can be wrong: `?x@@3PEBHEB` is `const int* x`, not a constant pointer |
| `rust.tsv` | The crate `rustc-demangle` 0.1.28, without hashes | It writes what a compiler adds without brackets, as in `f.cold` |

The names come from a C++ file that uses many features, from the standard libraries of C++ and Rust, and from rare productions put together by hand.
