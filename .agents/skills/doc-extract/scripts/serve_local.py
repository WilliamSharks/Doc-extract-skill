"""Run inside the product interpreter with the selected demo as working directory."""

from pathlib import Path
import socket
import sys


def serve(port_file):
    from uvicorn import Config, Server

    sys.path.insert(0, str(Path.cwd()))
    config = Config("main:app", host="127.0.0.1", port=0, access_log=False)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        pending = port_file.with_suffix(".pending")
        pending.write_text(str(listener.getsockname()[1]), encoding="ascii")
        pending.replace(port_file)
        Server(config).run(sockets=[listener])


if __name__ == "__main__":
    serve(Path(sys.argv[1]))
