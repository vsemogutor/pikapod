from enum import Enum

class LogLevel(Enum):
    """Centralized log level management"""
    PRODUCTION = "warning"
    DEBUG = "info"
    VERBOSE = "debug"
    TRACE = "trace" 