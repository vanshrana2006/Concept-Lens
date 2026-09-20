# Chapter 5: Encapsulation, Information Hiding, and Class Invariants

## 5.1 Beyond Getters and Setters
Encapsulation is frequently reduced to the rote act of marking fields `private` and generating public getters and setters for all of them. This is a profound misunderstanding of the principle.

### The True Definition
**Encapsulation** is the bundling of data and the operations that manipulate that data into a cohesive unit while **strictly enforcing class invariants**.

### What is an Invariant?
An invariant is a condition or rule that must always remain true for an object to be considered in a valid state throughout its entire lifecycle.

**Example: A BankAccount Class**
- Invariant: `balance >= 0` and `overdraftLimit <= 500`.
- If we provide `setBalance(double newBal)`, any external caller can bypass business rules and set `setBalance(-999999)`.
- Correct Encapsulation provides domain methods like `withdraw(amount)` and `deposit(amount)` that check invariants, throw domain exceptions, and emit audit events.
