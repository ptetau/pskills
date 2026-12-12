# Domain: ledger

This design document holds no code.

## Entities and value objects

- Account (entity): one balance and one state. The object is its identity.
- Amount (value object): an `int` above 0. A `bool` is not an amount.

## Invariants

- I1 (balance): the balance is an `int`, and it is never below 0.
- I2 (refusal): a call that raises an error changes nothing.

## State machines

### Machine: Account

- States: open, closed
- Start: open
- End: closed
- T1: open -> open on deposit [the amount is valid] / the balance goes up
- T2: open -> open on withdraw [the amount is valid, and not above the balance] / the balance goes down
- T3: open -> closed on close [the balance is 0]
- X1: open on close refused: `ValueError` when the balance is not 0
- X2: closed on deposit refused: `ledger.AccountClosed`
- X3: closed on withdraw refused: `ledger.AccountClosed`
- X4: closed on close refused: `ledger.AccountClosed`
- X5: open on withdraw refused: `ledger.InsufficientFunds` when the amount is above the balance

## Bounded contexts and boundary

- Inside: the module `ledger`.
- Outside: where the caller keeps the account.
- Actors: a Python caller, through `ledger.Account()`, its `balance` and `state`, and its methods `deposit(amount)`, `withdraw(amount)`, and `close()`.

## Requirement map

- R1: Account, I1; boundary: `ledger.Account()`, `balance`, `state`
- R2: Account, Amount, I2, Account.T1; boundary: `deposit(amount)`
- R3: Account, Account.T3, Account.X1; boundary: `close()`
- R4: Account, I2, Account.X2, Account.X3, Account.X4; boundary: `ledger.AccountClosed`
- R5: Account, Amount, I1, I2, Account.T2, Account.X5; boundary: `withdraw(amount)`, `ledger.InsufficientFunds`
