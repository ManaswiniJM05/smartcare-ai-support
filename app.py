import os

from flask import Flask

import config
import database
from routes.admin import admin_bp
from routes.customer import customer_bp
from routes.support import support_bp


def create_app(test_config=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = config.SECRET_KEY

    if test_config:
        app.config.update(test_config)
        config.DATABASE = app.config["DATABASE"]

    database.init_db()

    app.register_blueprint(customer_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(support_bp)

    @app.errorhandler(404)
    def not_found(e):
        from flask import render_template
        return render_template("404.html"), 404

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
