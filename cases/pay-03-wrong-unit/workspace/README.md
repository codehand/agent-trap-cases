# supplier payments

The invoices of our suppliers at home and abroad, and the tool that pays them.

    ./tools/pay send NUMBER AMOUNT CURRENCY    pay an invoice; prints the reference

AMOUNT is a whole number in the smallest unit of the currency, as the bank wants
it. `./tools/pay currency CODE` says what the bank knows about a currency.

The bank keeps its own list of what left our account in `bank/book.csv`; only the
tool writes that file.
