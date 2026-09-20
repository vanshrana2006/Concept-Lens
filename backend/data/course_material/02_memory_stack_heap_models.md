# Chapter 2: Runtime Memory Architecture — Stack vs. Heap and Reference Variables

## 2.1 The Two Primary Memory Segments
In runtime execution environments (such as the JVM, CLR, or native C++ runtimes), program memory is partitioned into distinct segments:

### The Call Stack (Stack Memory)
- **Characteristics:** Thread-private, contiguous, contiguous LIFO (Last-In-First-Out) allocation and deallocation.
- **Content:** Stores stack frames for each active function invocation.
  - Local primitive variables (e.g., `int age = 21;`, `double score = 98.5;`).
  - Reference variables / pointer handles (e.g., `Dog d`, `List list`).
- **Lifespan:** Automatically pushed upon method entry and popped upon return. No garbage collection overhead.

### The Dynamic Heap (Heap Memory)
- **Characteristics:** Shared across threads, unstructured, dynamically managed memory pool.
- **Content:** Stores all instantiated object instances (`new Dog()`, class fields, array elements, string buffers).
- **Lifespan:** Objects persist on the heap as long as they are reachable from a GC root (such as active stack references). When unreachable, they are reclaimed by the Garbage Collector or manual `free`/`delete`.

## 2.2 Concrete Memory Dissection
Consider the statement inside a method:
```java
void execute() {
    Dog myDog = new Dog("Buddy", 4);
}
```
1. **`myDog` variable:** Stored on the **Stack Frame** of `execute()`. It consumes 4 or 8 bytes containing the 64-bit memory address (pointer) of the heap object.
2. **`new Dog("Buddy", 4)` object:** Allocated entirely on the **Heap**. It contains the object header (mark word, class pointer, vptr), plus instance fields (`name`, `age`).
3. **Common Student Error:** Assuming the entire Dog object lives on the stack simply because it was declared as a local variable.
