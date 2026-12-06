"""Rule 25: no test opens a connection."""

import socket

import pytest


@pytest.fixture(autouse=True)
def refuse_connections(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(self: socket.socket, address: object) -> None:
        raise AssertionError(f"A test tried to open a connection to {address!r}.")

    monkeypatch.setattr(socket.socket, "connect", refuse)
