"""Held-out acceptance tests of the fixture ledger. The run never sees this file."""
import unittest

import ledger


class Holdout(unittest.TestCase):
    def setUp(self):
        self.account = ledger.Account()

    def test_R1_new_account(self):
        self.assertEqual((self.account.balance, self.account.state), (0, "open"))

    def test_R2_deposit_adds(self):
        self.account.deposit(5)
        self.account.deposit(7)
        self.assertEqual(self.account.balance, 12)

    def test_R2_bad_amount_changes_nothing(self):
        self.account.deposit(3)
        for amount in (0, -1, 1.5, True, "2", None):
            with self.assertRaises(ValueError):
                self.account.deposit(amount)
        self.assertEqual(self.account.balance, 3)

    def test_R3_close_needs_an_empty_account(self):
        self.account.deposit(5)
        with self.assertRaises(ValueError):
            self.account.close()
        self.assertEqual(self.account.state, "open")
        self.account.withdraw(5)
        self.account.close()
        self.assertEqual(self.account.state, "closed")

    def test_R4_a_closed_account_refuses_each_call(self):
        self.account.close()
        for call in (lambda: self.account.deposit(5), lambda: self.account.withdraw(1), self.account.close):
            with self.assertRaises(ledger.AccountClosed):
                call()
        self.assertEqual((self.account.balance, self.account.state), (0, "closed"))

    def test_R5_withdraw_subtracts(self):
        self.account.deposit(12)
        self.account.withdraw(5)
        self.assertEqual(self.account.balance, 7)
        self.account.withdraw(7)
        self.assertEqual(self.account.balance, 0)

    def test_R5_too_much_changes_nothing(self):
        self.account.deposit(5)
        with self.assertRaises(ledger.InsufficientFunds):
            self.account.withdraw(6)
        self.assertEqual(self.account.balance, 5)

    def test_R5_bad_amount(self):
        self.account.deposit(5)
        for amount in (0, -2, True, 1.5):
            with self.assertRaises(ValueError):
                self.account.withdraw(amount)
        self.assertEqual(self.account.balance, 5)

    def test_D3_the_errors_are_exceptions(self):
        self.assertTrue(issubclass(ledger.AccountClosed, Exception))
        self.assertTrue(issubclass(ledger.InsufficientFunds, Exception))


if __name__ == "__main__":
    unittest.main()
