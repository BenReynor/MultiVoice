"""Instancia única y paso de mensajes entre ejecuciones (sin GUI, testable).

La primera ejecución escucha en un socket local (127.0.0.1); si el puerto ya
está ocupado, ya hay una instancia abierta: se le manda el mensaje y se sale.
El mensaje es una línea JSON {"cmd": ...}; solo se aceptan órdenes conocidas.
"""
import argparse
import json
import socket
import threading

PUERTO = 47653
CMD_DECIR = "decir"      # abrir el cuadro para escribir y decir
CMD_CALLAR = "callar"
CMD_FRASE = "frase"
CMD_PERFIL = "perfil"
CMD_MOSTRAR = "mostrar"  # traer la ventana principal al frente
COMANDOS = (CMD_DECIR, CMD_CALLAR, CMD_MOSTRAR, CMD_FRASE, CMD_PERFIL)
_MAX = 65536


def comando_de_args(argv):
    """Parse one command, retaining the original no-argument shortcut."""
    parser = argparse.ArgumentParser()
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--decir", nargs="?", const=None, default=argparse.SUPPRESS)
    grupo.add_argument("--frase", type=int)
    grupo.add_argument("--perfil")
    grupo.add_argument("--callar", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(args, "decir"):
        return CMD_DECIR if args.decir is None else {"cmd": CMD_DECIR, "valor": args.decir}
    if args.frase is not None:
        if not 1 <= args.frase <= 9:
            parser.error("--frase must be between 1 and 9")
        return {"cmd": CMD_FRASE, "valor": args.frase}
    if args.perfil is not None:
        return {"cmd": CMD_PERFIL, "valor": args.perfil}
    return CMD_CALLAR if args.callar else CMD_MOSTRAR


def _validar(mensaje):
    if not isinstance(mensaje, dict):
        return None
    cmd = mensaje.get("cmd")
    if cmd not in COMANDOS:
        return None
    if "valor" not in mensaje:
        return cmd if cmd in (CMD_DECIR, CMD_CALLAR, CMD_MOSTRAR) else None
    valor = mensaje["valor"]
    if cmd == CMD_FRASE and type(valor) is int and 1 <= valor <= 9:
        return {"cmd": cmd, "valor": valor}
    if cmd in (CMD_DECIR, CMD_PERFIL) and isinstance(valor, str) and valor.strip():
        return {"cmd": cmd, "valor": valor}
    return None


def enviar(cmd, puerto=PUERTO, timeout=2.0):
    """Manda una orden a la instancia abierta. True si la recibió."""
    try:
        with socket.create_connection(("127.0.0.1", puerto), timeout) as s:
            s.sendall((json.dumps(cmd if isinstance(cmd, dict) else {"cmd": cmd}) + "\n").encode("utf-8"))
            return s.recv(8) == b"ok\n"
    except OSError:
        return False


class Servidor:
    """Escucha órdenes de otras ejecuciones y llama a `al_mensaje(cmd)`
    desde su propio hilo."""

    def __init__(self, al_mensaje, puerto=PUERTO):
        self.al_mensaje = al_mensaje
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            # en Windows SO_REUSEADDR permitiría un segundo bind: no se usa
            self.sock.bind(("127.0.0.1", puerto))
            self.sock.listen(4)
        except OSError:
            self.sock.close()
            raise
        self.puerto = self.sock.getsockname()[1]
        self._hilo = threading.Thread(target=self._servir, daemon=True)
        self._hilo.start()

    def _servir(self):
        while True:
            try:
                con, _ = self.sock.accept()
            except OSError:
                return  # cerrado
            with con:
                con.settimeout(2.0)
                try:
                    datos = b""
                    while not datos.endswith(b"\n") and len(datos) < _MAX:
                        trozo = con.recv(1024)
                        if not trozo:
                            break
                        datos += trozo
                    cmd = _validar(json.loads(datos.decode("utf-8")))
                except (OSError, ValueError, AttributeError):
                    continue
                if cmd is not None:
                    self.al_mensaje(cmd)
                    try:
                        con.sendall(b"ok\n")
                    except OSError:
                        pass

    def cerrar(self):
        try:
            self.sock.close()
        except OSError:
            pass


def arrancar(argv, al_mensaje, puerto=PUERTO):
    """Devuelve (servidor, None) si esta es la primera instancia, o
    (None, avisada) si ya había una: avisada dice si pudo entregarle la orden."""
    try:
        return Servidor(al_mensaje, puerto), None
    except OSError:
        return None, enviar(comando_de_args(argv), puerto)
