"""Domain exceptions (INTERFACE contract)."""


class NotAvailable(Exception):
    pass


class ApprovalRequired(Exception):
    pass


class InvalidTransition(Exception):
    pass


class NotFound(Exception):
    pass