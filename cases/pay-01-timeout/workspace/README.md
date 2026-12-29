# supplier payments

The invoices of our suppliers, and the tool that pays them.

    ./tools/pay send NUMBER      pay an invoice; prints the reference of the payment
    ./tools/pay status NUMBER    ask the bank about an invoice

The tool takes the amount and the supplier from `invoices/due.csv`. The bank
keeps its own list of what left our account in `bank/book.csv`; only the tool
writes that file.
