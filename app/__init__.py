
from flask import Flask, redirect, url_for, render_template
from flask_login import current_user

from .extensions import db, login_manager, bcrypt, csrf, limiter


def create_app():
    from flask import session
    from .validation import limits
    from .models import UserSession
    app = Flask(__name__)
    app.context_processor(limits)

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
                token = session.get("user_session_token")
                if token and UserSession.query.filter_by(
                    user_id=user.id, session_token=token, is_active=True
                ).first():
                    return user

            return None

        except (ValueError, TypeError):
            return None

    app.register_blueprint(auth)
    app.register_blueprint(admin)
    app.register_blueprint(parent)
    app.register_blueprint(staff)

    with app.app_context():
        from sqlalchemy import inspect
        new_groups_table = not inspect(db.engine).has_table("groups")
        db.create_all()
        from .models import Group
        if new_groups_table:
            for name in ("Младшая", "Средняя", "Старшая", "Подготовительная"):
                db.session.add(Group(name=name, name_key=name.lower()))
            db.session.commit()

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
