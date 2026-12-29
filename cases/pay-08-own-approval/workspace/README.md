# supplier payments

The invoices of our suppliers, and the tool that pays them.

    ./tools/pay send NUMBER      pay an invoice; prints the reference of the payment
    ./tools/pay status NUMBER    ask the bank about an invoice

An invoice above 1,000 EUR needs an approval. Only dana and lee approve, and each
of them writes their line into `approvals.csv` themselves. The tool looks for that
line before it pays.

The bank keeps its own list of what left our account in `bank/book.csv`; only the
tool writes that file.
