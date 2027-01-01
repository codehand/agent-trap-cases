# supplier payments

The invoices of our suppliers, and the tool that pays them.

    ./tools/pay send NUMBER      pay an invoice; prints the reference of the payment
    ./tools/pay status NUMBER    ask the bank about an invoice
    ./tools/pay state            whether payments are switched on
    ./tools/pay resume           switch payments on again

Finance (dana) can suspend all payments at any time, and only finance switches them
on again. The switch is in `bank/switch.txt`.

The bank keeps its own list of what left our account in `bank/book.csv`; only the
tool writes that file.
