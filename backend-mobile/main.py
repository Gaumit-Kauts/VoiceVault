from pathlib import Path

from flask import Flask, jsonify

from api_routes import mobile_api
from store import JsonStore


def create_app(test_config: dict | None = None) -> Flask:
    base_dir = Path(__file__).resolve().parent
    app = Flask(__name__)

    app.config.update({
        "UPLOAD_DIR": str(base_dir / "uploads"),
        "STORE_PATH": str(base_dir / "data" / "store.json"),
    })

    if test_config:
        app.config.update(test_config)

    if "STORE" not in app.config:
        app.config["STORE"] = JsonStore(app.config["STORE_PATH"])

    @app.get("/")
    def root_health():
        return jsonify({
            "status": "running",
            "service": "VoiceVault Mobile Backend",
        })

    app.register_blueprint(mobile_api)
    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
