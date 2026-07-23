"""Domain-specific exceptions with actionable user messages."""


class RolloutDoctorError(Exception):
    """Base class for expected command-line errors."""


class RecordingFormatError(RolloutDoctorError):
    """Raised when an input file is not a supported vla-eval recording."""


class EvaluationSelectionError(RolloutDoctorError):
    """Raised when the recording contains an ambiguous evaluation selection."""


class ComparisonError(RolloutDoctorError):
    """Raised when two runs cannot be compared responsibly."""
