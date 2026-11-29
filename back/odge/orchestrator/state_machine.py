"""Explicit workflow transition contract."""
from enum import StrEnum

class State(StrEnum):
    CREATED = "created"
    PROFILED = "profiled"
    PROPOSED = "proposed"
    REVIEW_REQUIRED = "review_required"
    APPROVED = "approved"
    RUNNING = "running"
    VALIDATED = "validated"
    FAILED = "failed"

_ALLOWED = {
    State.CREATED: {State.PROFILED, State.FAILED},
    State.PROFILED: {State.PROPOSED, State.FAILED},
    State.PROPOSED: {State.REVIEW_REQUIRED, State.FAILED},
    State.REVIEW_REQUIRED: {State.APPROVED, State.FAILED},
    State.APPROVED: {State.RUNNING, State.FAILED},
    State.RUNNING: {State.VALIDATED, State.FAILED},
}

def transition(current: State, target: State) -> State:
    if target not in _ALLOWED.get(current, set()):
        raise ValueError("Invalid workflow transition")
    return target
