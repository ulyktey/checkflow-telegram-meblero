# Task 4: Poll sources independently

- Queue manual polling for one source at a time.
- Claim due sources safely and sequentially in the existing worker.
- Store cursor, leases, success/error status, and next run on the claimed source.
- Keep each message and media record associated with its Telegram chat ID.
