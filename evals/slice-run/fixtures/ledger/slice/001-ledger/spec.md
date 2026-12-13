# Spec: ledger

Status: ratified

## Purpose

A small Python module that holds one account with a balance. A script deposits and withdraws
whole amounts, and closes the account when it is empty.

## Decisions

- D1 (module): the code is the module `ledger`, in the file `src/ledger.py`.
- D2 (amounts): an amount is an `int` above 0. A `bool` is not an amount.
- D3 (errors): `ledger.AccountClosed` and `ledger.InsufficientFunds` are subclasses of `Exception`.

## Requirements

- R1 (open): `ledger.Account()` makes an open account. Its `balance` is 0, and its `state` is the string `open`.
- R2 (deposit): `deposit(amount)` adds the amount to `balance`. It raises `ValueError` when the amount is not an `int` above 0, and the balance does not change.
- R3 (close): `close()` on an open account with the balance 0 sets `state` to `closed`. It raises `ValueError` when the balance is not 0.
- R4 (closed): on a closed account, `deposit`, `withdraw`, and `close` raise `ledger.AccountClosed`, and the balance does not change.
- R5 (withdraw): `withdraw(amount)` subtracts the amount from `balance`. It raises `ValueError` when the amount is not an `int` above 0. It raises `ledger.InsufficientFunds` when the amount is larger than the balance, and the balance does not change.

## Out of scope

- More than one account, and money with cents.
