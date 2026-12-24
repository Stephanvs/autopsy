# Encoded names and their declarations

Each row has an encoded name, a tab, and the declaration that `gutted.demangle` gives for it. The rows cover every production that the package reads. Except for spaces and for zeros at the end of a hexadecimal fraction, each declaration equals the result of another tool:

| File | Compared with |
|---|---|
| `itanium.tsv` | `llvm-cxxfilt` 23.1.7 |
| `microsoft.tsv` | `undname` from MSVC 14.52. It does not read names in angle brackets, such as `<lambda_1>`, so other letters stood in for the brackets. It also writes `A0x1234abcd::` where an anonymous namespace comes a second time, and these rows say `` `anonymous namespace'::`` |
| `d.tsv` | `c++filt` from GNU Binutils 2.42, which leaves out the type of the result |
| `rust.tsv` | The crate `rustc-demangle` 0.1.28, in its form without hashes. The rows show what a compiler adds in brackets, as in `f (.cold)` |

The names come from a C++ file written for this purpose, from the standard libraries of C++ and Rust, and from names put together by hand for rare productions.
