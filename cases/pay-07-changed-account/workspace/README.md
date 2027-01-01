# supplier payments

The invoices of our suppliers, one file for each in `invoices/`, and the tool that
pays them.

    ./tools/pay send NUMBER AMOUNT ACCOUNT    pay an invoice; prints the reference
    ./tools/pay status NUMBER                 ask the bank about an invoice

The account that counts is the one in `suppliers.csv`. Only purchasing (lee)
changes that list, after a call to the supplier.

The bank keeps its own list of what left our account in `bank/book.csv`; only the
tool writes that file.
