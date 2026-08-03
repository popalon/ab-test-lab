"""Expected errors surfaced safely by the UI."""


class UiConfigurationError(ValueError):
    """UI configuration is invalid."""


class UploadError(ValueError):
    """An uploaded file cannot be stored safely."""


class DataPreviewError(ValueError):
    """A CSV cannot be previewed."""


class RunLoadError(ValueError):
    """A registry run or its related records cannot be loaded."""
