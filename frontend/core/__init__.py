"""Core frontend-backend integration layer."""

from .backend_adapter import BackendAdapter
from .ui_state import UIState
from .application_controller import ApplicationController

__all__ = ["BackendAdapter", "UIState", "ApplicationController"]
