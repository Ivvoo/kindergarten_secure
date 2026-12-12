
from flask import Flask, redirect, url_for, render_template
from flask_login import current_user

from .extensions import db, login_manager, bcrypt, csrf, limiter


def create_app():
    app = Flask(__name__)

    app.config.from_object("config.Config")

    db.init_app(app)
    login_manager.init_app(app)
    bcrypt.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    login_manager.login_view = "auth.login"

    from . import models
    from .models import User, MenuItem
    from .auth.routes import auth
    from .admin.routes import admin
    from .parent.routes import parent
    from .staff.routes import staff

    @login_manager.user_loader
    def load_user(user_id):
        try:
            user = db.session.get(User, int(user_id))

            # Заблокированные пользователи не загружаются
            if user and user.is_active:
                return user

            return None

        except (ValueError, TypeError):
            return None

    app.register_blueprint(auth)
    app.register_blueprint(admin)
    app.register_blueprint(parent)
    app.register_blueprint(staff)

    with app.app_context():
        db.create_all()

    # Публичное меню для гостей
    @app.route("/menu")
    def public_menu():
        menu_items = MenuItem.query.filter_by(
            is_active=True
        ).order_by(
            MenuItem.menu_date,
            MenuItem.meal_type
        ).all()

        return render_template(
            "menu.html",
            menu_items=menu_items
        )

    @app.route("/")
    def index():
        if not current_user.is_authenticated:
            return redirect(url_for("public_menu"))

        if current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))

        if current_user.role == "parent":
            return redirect(url_for("parent.dashboard"))

        if current_user.role == "staff":
            return redirect(url_for("staff.dashboard"))

        return "Доступ запрещён", 403

    return app
