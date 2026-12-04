import os
import ssl

from dotenv import load_dotenv
from werkzeug.serving import make_ssl_devcert

load_dotenv()

from rms import app


class TLSContext(ssl.SSLContext):
    def wrap_socket(self, sock, server_side=False, **kwargs):
        return super().wrap_socket(sock, server_side=server_side, do_handshake_on_connect=False)


cert_file = "instance/dev.crt"
key_file = "instance/dev.key"
if not os.path.exists(cert_file):
    make_ssl_devcert("instance/dev")

context = TLSContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(cert_file, key_file)
app.run(host="127.0.0.1", port=5000, ssl_context=context, debug=False)