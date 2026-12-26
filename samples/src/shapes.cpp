// Classes, virtual calls, run-time type information, templates and exceptions.
#include <cstdio>
#include <stdexcept>

class Shape {
public:
	explicit Shape(int id) : id(id) {}
	virtual ~Shape() {}
	virtual double area() const = 0;
	virtual const char *name() const { return "shape"; }
	int id;
};

class Circle : public Shape {
public:
	Circle(int id, double radius) : Shape(id), radius(radius) {}
	double area() const override { return 3.14159265 * radius * radius; }
	const char *name() const override { return "circle"; }

private:
	double radius;
};

class Rectangle : public Shape {
public:
	Rectangle(int id, double width, double height) : Shape(id), width(width), height(height) {
		if (width < 0 || height < 0)
			throw std::invalid_argument("a side is negative");
	}
	double area() const override { return width * height; }
	const char *name() const override { return "rectangle"; }

protected:
	double width, height;
};

class Square final : public Rectangle {
public:
	Square(int id, double side) : Rectangle(id, side, side) {}
	const char *name() const override { return "square"; }
};

template <typename T, int Capacity>
class Stack {
public:
	void push(T value) {
		if (length == Capacity)
			throw std::length_error("the stack is full");
		items[length++] = value;
	}
	T pop() { return items[--length]; }
	bool empty() const { return length == 0; }

private:
	T items[Capacity];
	int length = 0;
};

double total_area(Stack<Shape *, 4> &shapes) {
	double total = 0;
	while (!shapes.empty()) {
		Shape *shape = shapes.pop();
		std::printf("%d %s %.2f\n", shape->id, shape->name(), shape->area());
		if (dynamic_cast<Rectangle *>(shape))
			std::puts("  has corners");
		total += shape->area();
		delete shape;
	}
	return total;
}

int main() {
	Stack<Shape *, 4> shapes;
	shapes.push(new Circle(1, 2.0));
	shapes.push(new Rectangle(2, 3.0, 4.0));
	shapes.push(new Square(3, 5.0));
	std::printf("total %.2f\n", total_area(shapes));
	try {
		shapes.push(new Rectangle(4, -1.0, 1.0));
	} catch (const std::invalid_argument &error) {
		std::printf("refused: %s\n", error.what());
	}
	return 0;
}
