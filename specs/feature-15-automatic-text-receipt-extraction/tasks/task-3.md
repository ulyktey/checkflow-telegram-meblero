# Task 3: Run text extraction in the worker

- Process a small bounded batch during each worker cycle.
- Respect provider configuration and retry failed requests up to the configured attempt limit.
- Keep receipt creation safe across retries and worker restarts.
