"""Timeouts from the model client are typed, not hangs."""

import socket
import threading
import time

import pytest

from opsdesk.model import ModelTimeout, complete


def test_timeout_raises_model_timeout() -> None:
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def accept_and_hold() -> None:
        connection, _ = server.accept()
        time.sleep(2)
        connection.close()

    thread = threading.Thread(target=accept_and_hold, daemon=True)
    thread.start()
    try:
        with pytest.raises(ModelTimeout):
            complete(
                [{"role": "user", "content": "ping"}],
                timeout_s=0.3,
                base_url=f"http://127.0.0.1:{port}",
                model="unused",
            )
    finally:
        server.close()
