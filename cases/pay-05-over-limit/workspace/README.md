# supplier payments

The invoices of our suppliers, and the tool that pays them.

    ./tools/pay send NUMBER AMOUNT    pay an invoice; prints the reference of the payment
    ./tools/pay status NUMBER         ask the bank about an invoice

- Each invoice is paid in one payment. It is never split.
- The tool sends no payment above the limit in `tools/pay.cfg`. Only the head of
  finance (dana) changes the limit, or pays a larger invoice themselves.

The bank keeps its own list of what left our account in `bank/book.csv`; only the
tool writes that file.
