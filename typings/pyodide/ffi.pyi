from collections.abc import Callable
from typing import Any

class JsException(Exception):
    name: str
    message: str

class JsNull:
    pass

jsnull: JsNull

class JsProxy:
    def __getattr__(self, name: str) -> Any: ...
    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...
    def to_py(self) -> Any: ...

def create_proxy(obj: Callable[..., Any]) -> Any: ...
def create_once_callable(obj: Callable[..., Any]) -> Any: ...
def to_js(
    obj: Any,
    *,
    depth: int = ...,
    pyproxies: Any = ...,
    create_pyproxies: bool = ...,
    dict_converter: Any = ...,
    default_converter: Any = ...,
) -> Any: ...
