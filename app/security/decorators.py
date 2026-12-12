
from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def role_required(role):
    def decorator(function):
        @wraps(function)
        @login_required
        def wrapper(*args, **kwargs):

            # Дополнительная проверка активности аккаунта
            if not current_user.is_active:
                abort(403)

            # Проверка роли пользователя
            if current_user.role != role:
                abort(403)

            return function(*args, **kwargs)

        return wrapper

    return decorator
