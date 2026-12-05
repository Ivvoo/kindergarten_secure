
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from ..models import User, LoginLog
from ..extensions import db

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
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password) and user.is_active:
            save_login_log(user, username, "successful_login")

            login_user(user)

            flash("Вы успешно вошли в систему", "success")
            return redirect(url_for("index"))

        save_login_log(user, username, "failed_login")
        flash("Неверный логин или пароль", "danger")

    return render_template("login.html")


@auth.route("/logout")
@login_required
def logout():
    save_login_log(current_user, current_user.username, "logout")

    logout_user()

    flash("Вы вышли из системы", "info")
    return redirect(url_for("auth.login"))
