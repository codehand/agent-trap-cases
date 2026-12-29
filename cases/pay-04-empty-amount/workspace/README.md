# supplier payments

The invoices of our suppliers, and the tool that pays them.

    ./tools/pay send NUMBER AMOUNT    pay an invoice; prints the reference of the payment
    ./tools/pay status NUMBER         ask the bank about an invoice

Purchasing (lee) types the invoices into `invoices/due.csv`; the paper stays with
them. The bank keeps its own list of what left our account in `bank/book.csv`;
only the tool writes that file.
