"""Socket.IO connection authentication tied to Flask-Login sessions."""

from __future__ import annotations

import logging

from flask_login import current_user

logger = logging.getLogger(__name__)


def register_socket_auth(socketio) -> None:
    """Reject unauthenticated Socket.IO clients during handshake."""

    @socketio.on("connect")
    def handle_connect():
        if not getattr(current_user, "is_authenticated", False):
            logger.info("rejected unauthenticated Socket.IO connection")
            return False
        return True
