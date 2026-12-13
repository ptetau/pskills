# Slices

## S1: Open, deposit, and close an account

- Story: As a script author, I open an account, deposit amounts, and close it, so that I can hold a balance.
- Requirements: R1 (open), R2 (deposit), R3 (close), R4 (closed)
- Acceptance:
  - Given a new account, then its `balance` is 0 and its `state` is `open`. (R1)
  - Given an open account, when the caller deposits 5 and then 7, then its `balance` is 12. (R2)
  - Given an open account, when the caller deposits 0, -1, 1.5, or `True`, then the call raises `ValueError` and the balance does not change. (R2)
  - Given an open account with the balance 0, when the caller closes it, then its `state` is `closed`. (R3)
  - Given an open account with the balance 5, when the caller closes it, then the call raises `ValueError` and its `state` is `open`. (R3)
  - Given a closed account, when the caller deposits 5 or closes it again, then the call raises `ledger.AccountClosed`. (R4)
- Layers: module
- Tier: hard
- Status: planned
- Test rounds: 0
- Review rounds: 0

## S2: Withdraw an amount

- Story: As a script author, I withdraw an amount, so that the balance goes down.
- Requirements: R5 (withdraw), R4 (closed)
- Acceptance:
  - Given an open account with the balance 12, when the caller withdraws 5, then its `balance` is 7. (R5)
  - Given an open account with the balance 5, when the caller withdraws 6, then the call raises `ledger.InsufficientFunds` and its `balance` is 5. (R5)
  - Given an open account, when the caller withdraws 0 or `True`, then the call raises `ValueError`. (R5)
  - Given a closed account, when the caller withdraws 1, then the call raises `ledger.AccountClosed`. (R4)
- Layers: module
- Tier: standard
- Status: planned
- Test rounds: 0
- Review rounds: 0
