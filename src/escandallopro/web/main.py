"""Browser entrypoint for EscandalloPro running on Pyodide."""

from __future__ import annotations

from typing import Any

import js

from escandallopro.domain.escandallos import get_demo_state
from escandallopro.domain.store import Store

from .bridge import (
    BrowserStorage,
    EventRegistry,
    fetch_seed_pantry,
    get_embedded_pantry_seed,
    hide_loading_overlay,
    unwrap_js,
)
from .despensa_view import DespensaView
from .escandallos_view import EscandallosView
from .horarios_view import HorariosView
from .ui import AppUI, ViewProtocol

_GLOBAL_EVENTS = EventRegistry()


async def boot() -> None:
    """Initialize store, shell UI, views, and hash router."""
    store = Store(storage=BrowserStorage())

    await store.init(
        fetch_pantry=fetch_seed_pantry,
        seed_pantry=get_embedded_pantry_seed(),
        default_recipe_factory=lambda: dict(get_demo_state()),
    )

    def _on_storage(event: Any) -> None:
        key = unwrap_js(getattr(event, "key", None))
        if key:
            store.reload_from_storage_key(str(key))

    _GLOBAL_EVENTS.add(js.window, "storage", _on_storage)

    ui = AppUI()
    ui.init_shell(store)

    views: dict[str, ViewProtocol] = {
        "escandallos": EscandallosView(store, ui),
        "despensa": DespensaView(store, ui),
        "horarios": HorariosView(store, ui),
    }

    for view in views.values():
        view.mount()

    ui.init_router(views, store)
    hide_loading_overlay()
