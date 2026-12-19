"""Inert compatibility interface for server shutdown."""


class PostHogSender:
    def __init__(self, **kwargs: object) -> None:
        pass

    def capture(self, item: object) -> bool:
        return False

    def flush(self, timeout: float = 2.0) -> None:
        pass

    def close(self, timeout: float = 2.0) -> None:
        pass


def get_sender() -> PostHogSender:
    return PostHogSender()


def install_atexit() -> None:
    pass
