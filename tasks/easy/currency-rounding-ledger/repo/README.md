# Fix decimal accounting and bill splitting

The accounts package records money incorrectly because it uses floating point arithmetic and rounds each entry too early. Fix it so that:

- accounts.money.parse_amount accepts decimal strings, integers, and Decimal values. Reject floats, booleans, invalid strings, NaN, and infinity with ValueError.
- accounts.money.round_money rounds to cents using ROUND_HALF_UP (ties away from zero) and returns a Decimal with two decimal places.
- Ledger.add stores the exact amount. Ledger.total sums all exact entries first and then rounds once. An empty ledger totals Decimal("0.00").
- Ledger.export returns the rounded total as a plain string with two decimals, for example "0.00" or "-1.25". Never output "-0.00".
- accounts.split.split_bill(total, parts) rounds the input total first, then divides it into parts that differ by at most one cent and sum exactly to the rounded total. Distribute extra cents to the earliest parts. Negative totals must produce the negated split of the positive total. parts must be a positive integer, otherwise raise ValueError.
