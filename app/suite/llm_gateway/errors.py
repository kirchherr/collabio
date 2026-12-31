class ModelServiceError(ValueError):
    """The configured service failed or returned an unusable response."""


class ModelCapacityError(ModelServiceError):
    """The tenant already has its configured number of calls in flight."""
