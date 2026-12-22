
import secrets

from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session as flask_session
)

from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user
)

from ..models import User, LoginLog, UserSession
from ..extensions import db, limiter


auth = Blueprint("auth", __name__)


def save_login_log(user, username, action):
    log = LoginLog(
        user_id=user.id if user else None,
        username=username,
        action=action,
        ip_address=request.remote_addr
    )

    db.session.add(log)
    db.session.commit()


@auth.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password) and user.is_active:

            # Переводим старый хеш на bcrypt после успешной проверки пароля.
            # Слишком длинные старые пароли остаются совместимыми с Werkzeug.
            if not user.uses_bcrypt() and user.password_fits_bcrypt(password):
                user.set_password(password)

            # Создаём новую авторизованную сессию
            login_user(user)

            # Генерируем уникальный идентификатор сессии
            token = secrets.token_urlsafe(32)
            flask_session["user_session_token"] = token

            # Сохраняем информацию о сессии в PostgreSQL
            user_session = UserSession(
                user_id=user.id,
                session_token=token,
                ip_address=request.remote_addr,
                user_agent=request.user_agent.string[:500],
                started_at=datetime.utcnow(),
                is_active=True
            )

            db.session.add(user_session)

            # Записываем успешный вход
            log = LoginLog(
                user_id=user.id,
                username=username,
                action="successful_login",
                ip_address=request.remote_addr
            )

            db.session.add(log)
            db.session.commit()

            flash("Вы успешно вошли в систему", "success")
            return redirect(url_for("index"))

        # Записываем неудачную попытку входа
        save_login_log(user, username, "failed_login")

        flash("Неверный логин или пароль", "danger")

    return render_template("login.html")


@auth.route("/logout", methods=["POST"])
@login_required
def logout():

    username = current_user.username
    user_id = current_user.id

    # Получаем идентификатор текущей сессии
    token = flask_session.get("user_session_token")

    if token:
        user_session = UserSession.query.filter_by(
            session_token=token,
            user_id=user_id,
            is_active=True
        ).first()

        if user_session:
            user_session.is_active = False
            user_session.ended_at = datetime.utcnow()

    # Записываем выход в журнал безопасности
    log = LoginLog(
        user_id=user_id,
        username=username,
        action="logout",
        ip_address=request.remote_addr
    )

    db.session.add(log)
    db.session.commit()

    # Завершаем авторизацию
    logout_user()

    # Удаляем токен из Flask-сессии
    flask_session.pop("user_session_token", None)

    flash("Вы вышли из системы", "info")

    return redirect(url_for("auth.login"))
