# Fix stacked invoice discounts and partial refunds

Billing stores all money as integer cents. Fix invoice calculation and refunds across the billing package.

- Item(sku, unit_price, quantity, discount_percent=0) describes a line. SKUs are unique within an invoice. Prices are nonnegative integers, quantities are positive integers, and percentages are integers from 0 to 100. Invalid values raise ValueError.
- For each line, compute gross = unit_price * quantity. Apply the line discount and round the discount to the nearest cent, half up. Subtract it to get the line subtotal.
- Then apply one order-level percentage discount to the sum of line subtotals, rounding the total discount half up. Allocate that discount across lines proportionally to their subtotals using largest remainders. Break ties by original line order. If the sum is zero, allocate zero.
- Then apply a fixed coupon in cents, capped at the remaining total. Allocate the coupon across remaining line amounts with the same proportional method.
- Invoice.net contains the final amount per line. Invoice.total is their sum.
- RefundBook.refund(sku, quantity) refunds units in sequence. For a line with net amount N and quantity Q, the cumulative refund after k units is floor(N * k / Q). Each refund returns the difference between successive cumulative amounts. Reject unknown SKUs, nonpositive quantities, and refunds exceeding remaining units with ValueError, without changing state.
