// C++ without a library: scopes, bases, virtual bases, templates, references, lambdas and bit fields.
typedef unsigned long size_type;
namespace zoo {
enum class Diet : unsigned char { Plants = 1, Meat = 2, Both = 200 };
enum Sign { Minus = -1, Zero, Plus };
struct Animal {
	virtual ~Animal();
	virtual int legs() const = 0;
	static int count;
	Diet diet;
	unsigned tame : 1, age : 7;
	long long wide : 40;
};
struct Named { const char *name; char initial; };
struct Winged : virtual Named { double span; };
struct Swimming : virtual Named { float depth; };
struct Duck : Animal, Winged, Swimming {
	Duck(const char *n, double s);
	int legs() const override;
	int sum(int a, int b, ...) const &;
	int Duck::*pointer;
	int (Duck::*method)() const;
	union { int whole; char parts[4]; };
	struct { short left, right; } wings[2];
};
int Animal::count = 7;
template <typename T, int N> struct Box {
	T items[N];
	T &at(int i) { return items[i]; }
	static const int size = N;
};
template struct Box<Duck *, 3>;
template <typename T> static T twice(const T &x) { return x + x; }
Animal::~Animal() { --count; }
Duck::Duck(const char *n, double s) { name = n; span = s; depth = 1.5f; diet = Diet::Both; ++count; }
int Duck::legs() const { return twice(1); }
int Duck::sum(int a, int b, ...) const & { int total = a; { int inner = b * 2; total += inner; } return total + legs(); }
namespace { int hidden(int x) { static int calls; return x + ++calls; } }
}
using zoo::Duck;
extern "C" int entry(int count, char **words) {
	zoo::Box<Duck *, 3> box = {};
	Duck duck("d", 2.0);
	box.at(1) = &duck;
	auto add = [&](int y) { return y + count; };
	int result = add(box.at(1)->sum(1, 2, 3)) + zoo::hidden(count);
	for (int i = 0; i < count; i++) { int step = words[i][0]; result += zoo::twice(step); }
	return result;
}
