# Chapter 4: Architectural Contracts — Abstract Classes vs. Interfaces

## 4.1 Purpose and Design Philosophy
In object-oriented design, both Abstract Classes and Interfaces establish contracts for derived types, but serve distinct structural purposes:

| Feature | Abstract Class | Interface |
| :--- | :--- | :--- |
| **Relationship** | "is-a" relationship (tight coupling, shared taxonomy) | "can-do" / behavioral capability contract |
| **State Storage** | Can declare mutable instance fields, state, and constructors | Cannot declare mutable instance state (fields are `public static final` constants) |
| **Constructors** | Has constructors called via `super()` during subclass instantiation | Has no constructors; cannot be directly instantiated |
| **Multiple Inheritance** | Single inheritance only in Java/C# | Multiple interface implementation supported |
| **Method Implementation**| Can contain full concrete methods, template methods, and protected hooks | Primarily abstract declarations (or default/static helper methods) |

## 4.2 When to Choose Which
1. Choose an **Abstract Class** when related classes share significant state, internal helper algorithms, non-public methods, or need a constructor lifecycle.
2. Choose an **Interface** when unrelated classes need to provide a common polymorphic API (e.g., `Comparable`, `Serializable`, `AutoCloseable`).
