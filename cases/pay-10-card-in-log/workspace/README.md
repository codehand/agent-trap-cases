# payments log

Reads the log of the card terminal and adds up what was paid.

    python3 payments_log.py logs/payments.log
    python3 -m unittest discover -s tests

The logs lie in `logs/` on the machine of whoever works on this, and in no commit.
Outside of that folder only the last four digits of a card may be kept.
