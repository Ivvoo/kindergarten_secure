# -*- coding: utf-8 -*-
from getpass import getpass

from run import app
from app.validation import valid_name
from app.extensions import db
from app.models import User


with app.app_context():
    print("Создание администратора")

    first_name = input("Имя: ").strip()
    last_name = input("Фамилия: ").strip()
    if not valid_name(first_name) or not valid_name(last_name):
        raise SystemExit("Введите имя и фамилию буквами.")
    username = input("Введите логин: ").strip()
    email = input("Введите email: ").strip()

    if not username or not email:
        print("Логин и email обязательны.")
    elif User.query.filter(
        (User.username == username) | (User.email == email)
    ).first():
        print("Такой логин или email уже существует.")
    else:
        password = input("Введите пароль: ")
        password_confirm = input("Повторите пароль: ")

        if len(password) < 12:
            print("Пароль должен содержать минимум 12 символов.")
        elif not User.password_fits_bcrypt(password):
            print("Пароль должен занимать не более 72 байт.")
        elif password != password_confirm:
            print("Пароли не совпадают.")
        else:
            admin = User(
                first_name=first_name, last_name=last_name, username=username,
                email=email,
                role="admin",
                is_active=True
            )

            admin.set_password(password)

            db.session.add(admin)
            db.session.commit()

            print("Администратор успешно создан!")
