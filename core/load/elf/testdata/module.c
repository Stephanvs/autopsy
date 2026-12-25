/* What makes an object file a kernel module, and one of its two functions known to others. */
int offered(int x) { return x + 1; }
int internal(int x) { return x + 2; }
struct entry { int value, name; };
__attribute__((used, section("__ksymtab"))) const struct entry __ksymtab_offered = {1, 2};
__attribute__((used, section(".modinfo"))) static const char info[] = "license=GPL\0alias=pci:a\0alias=pci:b\0author=nobody";
__attribute__((used, section(".gnu.linkonce.this_module"))) int __this_module[4];
