# Chapter 1: Dynamic Polymorphism, Method Overriding, and Virtual Dispatch

## 1.1 Core Definitions
**Polymorphism** in object-oriented programming (OOP) refers to the ability of different classes to respond to the same message (method call) in characteristic ways. 

In statically typed OOP languages (such as C++, Java, and C#), polymorphism is categorized into two primary mechanisms:
1. **Static (Compile-Time) Polymorphism:** Achieved via **Method Overloading** and Operator Overloading.
   - The compiler determines exactly which method signature to invoke at compile time based strictly on argument types and count.
   - Also known as **Early Binding** or static resolution.
2. **Dynamic (Runtime) Polymorphism:** Achieved via **Method Overriding** through inheritance and virtual functions.
   - The exact method implementation executed is determined at runtime based on the actual runtime type of the object instance on the heap, regardless of the static reference type.
   - Also known as **Late Binding** or dynamic dispatch.

## 1.2 The Virtual Method Table (vtable) Mechanism
When a class defines or overrides a virtual method:
- The compiler generates a **vtable** (virtual method table) for each class containing function pointers to the concrete implementations.
- Every object instance allocated in memory includes a hidden pointer (`vptr`) pointing to its class's vtable.
- At runtime, when `baseRef->speak()` is called:
  1. The program looks up the object's `vptr`.
  2. It accesses the appropriate vtable entry.
  3. It executes the derived class's method implementation.

## 1.3 Key Architectural Distinction
- **Overloading:** Multiple methods in the same class (or scope) with identical names but differing parameter signatures. Bound at compile time.
- **Overriding:** A subclass provides a specific implementation of a method already defined in its superclass with the exact same signature. Bound at runtime via dynamic dispatch.
- **Rubric Standard:** A student stating that "overloading is resolved at runtime" or equating overloading with dynamic dispatch is committing a fundamental cognitive error.
