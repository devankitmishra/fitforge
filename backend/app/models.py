"""Import every model module so SQLAlchemy relationships resolve and Alembic sees all tables."""


def import_all_models() -> None:
    from app.domains.ai import models as _ai  # noqa: F401
    from app.domains.auth import models as _auth  # noqa: F401
    from app.domains.metrics import models as _metrics  # noqa: F401
    from app.domains.nutrition import models as _nutrition  # noqa: F401
    from app.domains.profile import models as _profile  # noqa: F401
    from app.domains.reminders import models as _reminders  # noqa: F401
    from app.domains.training import models as _training  # noqa: F401
