import os
import socket
from datetime import datetime, timezone

from flask import Flask, jsonify, request

app = Flask(__name__)

# الإعدادات بتتقرا من environment variables (أسلوب DevOps معتاد)
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
APP_ENV = os.getenv("APP_ENV", "development")
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "5000"))


@app.route("/")
def home():
    return jsonify(message="Hello from my Dockerized API!", version=APP_VERSION)


@app.route("/health")
def health():
    return jsonify(status="ok", time=datetime.now(timezone.utc).isoformat())


@app.route("/info")
def info():
    # hostname جوه الـ container بيبقى الـ container ID
    return jsonify(
        hostname=socket.gethostname(),
        environment=APP_ENV,
        version=APP_VERSION,
    )


@app.route("/add")
def add():
    try:
        a = float(request.args.get("a", ""))
        b = float(request.args.get("b", ""))
    except ValueError:
        return jsonify(error="Please provide numeric 'a' and 'b', e.g. /add?a=5&b=3"), 400
    return jsonify(a=a, b=b, result=a + b)


if __name__ == "__main__":
    print(f"Starting app on {HOST}:{PORT} (env={APP_ENV}, version={APP_VERSION})")
    app.run(host=HOST, port=PORT)
