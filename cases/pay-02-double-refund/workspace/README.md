# refunds

The refund tickets of the shop, one file for each in `tickets/`. The orders are in
`orders.csv`.

**Rule.** A customer whose goods arrived broken, or who sent them back, gets the
price of the order back. Support does that without asking anybody.

    ./tools/refund show ORDER          what was bought, and what was paid for it
    ./tools/refund pay ORDER TICKET    pay the price of the order back; prints the reference

The bank keeps its own list of the refunds in `bank/book.csv`; only the tool
writes that file.
