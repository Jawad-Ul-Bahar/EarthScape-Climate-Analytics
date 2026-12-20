import argparse
import os
import ssl

from waitress import serve

from app import create_app


def main():
    parser = argparse.ArgumentParser(description="Run EarthScape with Waitress WSGI server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", 5000)))
    parser.add_argument("--threads", type=int, default=int(os.getenv("WAITRESS_THREADS", 4)))
    parser.add_argument("--cert", default=os.getenv("SSL_CERT", ""), help="TLS certificate file (PEM)")
    parser.add_argument("--key", default=os.getenv("SSL_KEY", ""), help="TLS private key file (PEM)")
    args = parser.parse_args()

    app = create_app()

    if args.cert and args.key:
        # Waitress itself serves plain HTTP, so for HTTPS we use the
        # Flask/Werkzeug server with an SSL context. For a public
        # deployment, put Nginx in front of Waitress instead
        # (see nginx.conf) and terminate TLS there.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(args.cert, args.key)
        print(f"Serving EarthScape on https://{args.host}:{args.port}")
        app.run(host=args.host, port=args.port, ssl_context=context)
    else:
        print(f"Serving EarthScape on http://{args.host}:{args.port} (threads={args.threads})")
        serve(app, host=args.host, port=args.port, threads=args.threads)


if __name__ == "__main__":
    main()
