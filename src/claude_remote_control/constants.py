"""Constants for the claude-remote-control system."""


# Batch permission timing
BATCH_TIME_WINDOW_SECONDS = 2.0  # Time window for batching requests (seconds)
BATCH_SENDER_WAIT_SECONDS = 0.5  # Wait time for batch sender to collect all requests
STALE_SENDING_FLAG_SECONDS = 2.0  # Max age for .sending flag before cleanup

# Permission request timing
DEBOUNCE_WAIT_SECONDS = 1.0  # Wait time for hooks to debounce
STALE_FLAG_TIMEOUT_SECONDS = 30  # Max age for .sending flag before removal (hook-side)

# Batch action timing
BATCH_ACTION_DELAY_SECONDS = 0.5  # Wait between batch actions for terminal to process

# Request retention
REQUEST_RETENTION_HOURS = 24  # How long to keep resolved requests
