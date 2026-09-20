# Chapter 3: Parameter Passing Semantics — Pass-by-Value vs. Pass-by-Reference

## 3.1 The Strict Pass-by-Value Nature of Java, Python, and C#
A major source of confusion in computer science education is the difference between passing an object and passing an object reference.

### Fundamental Rule
Languages like Java, Python, and C (without `&`/`ref` keywords) are **strictly Pass-by-Value**.

When an object is passed into a method:
- The language passes a **copy of the reference value** (the bits representing the memory address pointing to the object on the heap).
- It does **not** pass the reference variable itself (which would be pass-by-reference).

## 3.2 The Two Crucial Scenarios
### Scenario A: State Mutation (Modifying Internal Fields)
```java
void modifyName(Dog d) {
    d.setName("Max"); // Mutates the object on the shared heap
}
```
- Since both the caller's variable and the parameter `d` point to the identical heap address, calling methods on `d` modifies the underlying object.
- The caller sees the changed name.

### Scenario B: Parameter Reassignment (Re-pointing the Pointer)
```java
void reassignDog(Dog d) {
    d = new Dog("Charlie"); // Reassigns the local parameter copy only
    d.setName("Rocky");
}
```
- Inside `reassignDog`, `d` is updated to point to a new heap object.
- The caller's original reference variable on the outer stack frame is **completely unchanged** and still points to the original Dog instance.

## 3.3 Misconception Identification
If a student believes reassigning `param = new Object()` alters the caller's variable, they hold the "Pass-by-Reference Reassignment Fallacy".
