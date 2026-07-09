"""Infraestrutura central da aplicação.

Os objetos do container são carregados sob demanda para que importar módulos
como ``app.core.event_bus`` não inicialize toda a aplicação nem crie ciclos.
"""

__all__ = ["ServiceContainer", "container"]


def __getattr__(name):

    if name in __all__:
        from .service_container import ServiceContainer, container

        return {
            "ServiceContainer": ServiceContainer,
            "container": container,
        }[name]

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
