# Chapter 6: Memory Clones — Shallow Copy vs. Deep Copy

## 6.1 Definitions and Memory Mechanics

### Shallow Copy (Field-by-Field Reference Copy)
- A shallow copy creates a new object instance of the same class.
- For primitive fields (e.g. `int`, `double`), the raw value bits are copied.
- For reference fields (e.g., a reference to an inner `Address` or `List<Item>`), it copies only the memory address (pointer).
- **Consequence:** Both the original object and the shallow cloned object point to the **same** underlying child objects in heap memory. Mutating a nested child object via the clone alters the original object as well.

### Deep Copy (Complete Recursive Graph Duplication)
- A deep copy creates a new object instance AND recursively creates brand new copies of every referenced nested object in the entire object graph.
- **Consequence:** The original and cloned objects are completely isolated. Changes to nested sub-structures in one object have zero effect on the other.

## 6.2 Common Misconception
Students frequently assume that calling `.clone()` or using a copy constructor automatically yields complete nested independence, without realizing standard default cloning is shallow.
