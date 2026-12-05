
from flask import Flask, redirect, url_for
from flask_login import current_user

from .extensions import db, login_manager, bcrypt, csrf


def create_app():
    app = Flask(__name__)

    app.config.from_object("config.Config")

    db.init_app(app)
    login_manager.init_app(app)
    bcrypt.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"

    from . import models
    from .models import User
    from .auth.routes import auth
    from .admin.routes import admin
    from .parent.routes import parent
    from .staff.routes import staff

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    app.register_blueprint(auth)
    app.register_blueprint(admin)
    app.register_blueprint(parent)
    app.register_blueprint(staff)

    @app.route("/")
    def index():
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))

        if current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))

        if current_user.role == "parent":
            return redirect(url_for("parent.dashboard"))

        if current_user.role == "staff":
            return redirect(url_for("staff.dashboard"))

        return "Доступ запрещён", 403

    return app
