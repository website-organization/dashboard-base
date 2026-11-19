import socket

from app.source_errors import SourceUnavailable


def pinned_connection(addresses):
    def connect(destination, timeout, source_address=None):
        for family, kind, protocol, _, address in addresses:
            stream = socket.socket(family, kind, protocol)
            stream.settimeout(timeout)
            try:
                if source_address:
                    stream.bind(source_address)
                stream.connect(address)
                return stream
            except OSError:
                stream.close()
        raise SourceUnavailable("Website-Verbindung nicht verfügbar")

    return connect
