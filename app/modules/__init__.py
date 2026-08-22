"""
Importing this package registers every built-in plugin module with
PLUGIN_REGISTRY. To add a new module: create the file, subclass BaseModule,
decorate with @register_module, and import it below.
"""
from app.modules import auto_reply_module, clock_module  # noqa: F401
