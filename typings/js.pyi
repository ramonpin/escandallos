from typing import Any

window: Any
document: Any
console: Any
localStorage: Any
navigator: Any
Blob: Any
URL: Any
Object: Any
fetch: Any
requestAnimationFrame: Any
setTimeout: Any
clearTimeout: Any

def __getattr__(name: str) -> Any: ...
