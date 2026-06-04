"""errors.py — Custom exception types used across the server."""

class CommandError(Exception):
    """Raised for invalid commands or bad arguments. Message is sent back to the client."""
    pass
