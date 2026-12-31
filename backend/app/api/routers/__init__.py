"""FastAPI route modules."""

from app.api.routers import (
    admin_labours,
    assistant,
    auth,
    coconut,
    farms,
    health,
    labour_portal,
    responsibilities,
    vehicles,
)

__all__ = [
    "health",
    "auth",
    "admin_labours",
    "labour_portal",
    "farms",
    "vehicles",
    "coconut",
    "responsibilities",
    "assistant",
]
