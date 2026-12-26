# Import signatures

The UTF-8 tables have three tab-separated fields. The first is a DLL stem or a
library family. The second is a case-sensitive symbol name. The last is one C
declaration. Rows with the family `type` define shared types before use. Lines
starting with `#` are ignored. The index lets the reader parse just the signatures
that a program imports.

Run `gutted.tools.types.main check` from the repository root to validate both
pointer widths. `make MODULE HEADER` writes an indexed table from a normalized
header with one declaration per line. `coverage LIST` reads one binary path per
line and reports matches and the most frequent omissions.

## Sources and licenses

The signatures were normalized from the following public headers in Zig's
`lib/libc/include`. These are selected interfaces. The tables replace platform
aliases with their underlying C types, use opaque pointers for some handles,
callbacks and records, and omit source-only qualifiers. The one-based format
and buffer-length annotations describe the API contract where known. They were
added during normalization. The `_Noreturn` annotations come from declarations.

* The `__snprintf_chk` row in `posix.tsv` describes the fortified libc call in
  the macOS control flow sample. It adds the check flag and object size before
  the format argument.
* The [LSB interface for `__stack_chk_fail`](https://refspecs.linuxfoundation.org/LSB_5.0.0/LSB-Core-generic/LSB-Core-generic/baselib---stack-chk-fail-1.html)
  takes no arguments and never returns. The Linux and macOS samples both use it.
* The other rows in `c.tsv` and `posix.tsv` use musl's `generic-musl` headers under the MIT license.
  The public header exception in musl's COPYRIGHT permits omission of the
  copyright and permission notices. The headers are `ctype.h`, `dlfcn.h`,
  `fcntl.h`, `math.h`, `pthread.h`, `stdio.h`, `stdlib.h`, `string.h`, `strings.h`,
  `sys/epoll.h`, `sys/mman.h`, `sys/socket.h`, `sys/stat.h`, `time.h`, `unistd.h`
  and `wchar.h`.
* `windows.tsv` uses mingw-w64's `any-windows-any` headers. The following
  explicitly place their contents in the public domain. They are `consoleapi.h`,
  `corecrt_startup.h`, `evntprov.h`, `excpt.h`, `locale.h`, `math.h`, `new.h`,
  `corecrt.h`, `process.h`, `stdio.h`, `stdlib.h`, `string.h`, `winreg.h` and
  `winsock2.h`. The declarations from `mingw/crt/crtexe.c` and
  `mingw/misc/{ucrt__getmainargs,ucrt__wgetmainargs,ucrt_amsg_exit}.c`
  have the same public-domain notice.
* The remaining mingw-w64 headers used in `windows.tsv` use the project's
  [Zope Public License 2.1](LICENSE.mingw). They are `combaseapi.h`,
  `debugapi.h`, `errhandlingapi.h`, `fileapi.h`, `handleapi.h`, `heapapi.h`,
  `interlockedapi.h`, `libloaderapi.h`, `memoryapi.h`, `processenv.h`,
  `processthreadsapi.h`, `profileapi.h`, `stringapiset.h`, `synchapi.h`,
  `sysinfoapi.h`, `threadpoolapiset.h`, `timezoneapi.h`, `winbase.h`, `winnt.h`,
  `securitybaseapi.h` and `winuser.h`.
