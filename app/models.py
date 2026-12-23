
from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash as check_legacy_password_hash

from .extensions import db, bcrypt


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100))
    last_name = db.Column(db.String(100))
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    role = db.Column(db.String(20), nullable=False, default="parent")

    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    BCRYPT_MAX_PASSWORD_BYTES = 72

    @staticmethod
    def password_fits_bcrypt(password):
        return len(password.encode("utf-8")) <= User.BCRYPT_MAX_PASSWORD_BYTES

    def uses_bcrypt(self):
        return self.password_hash.startswith(("$2a$", "$2b$", "$2y$"))

    def set_password(self, password):
        if not self.password_fits_bcrypt(password):
            raise ValueError("Пароль должен занимать не более 72 байт.")
        self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    def check_password(self, password):
        if self.uses_bcrypt():
            if not self.password_fits_bcrypt(password):
                return False
            try:
                return bcrypt.check_password_hash(self.password_hash, password)
            except ValueError:
                return False

        # Поддержка ранее созданных учётных записей Werkzeug.
        return check_legacy_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"
class LoginLog(db.Model):
    __tablename__ = "login_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )
    username = db.Column(db.String(100), nullable=False)
    action = db.Column(db.String(50), nullable=False)
    ip_address = db.Column(db.String(45))
    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

class Group(db.Model):
    __tablename__ = "groups"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    name_key = db.Column(db.String(50), nullable=False, unique=True)


class Child(db.Model):
    __tablename__ = "children"

    id = db.Column(db.Integer, primary_key=True)

    # Связь с аккаунтом родителя
    parent_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    # Персональные данные хранятся в зашифрованном виде
    first_name_encrypted = db.Column(db.Text, nullable=False)
    last_name_encrypted = db.Column(db.Text, nullable=False)
    birth_date_encrypted = db.Column(db.Text, nullable=False)

    # Дополнительная информация
    group_id = db.Column(db.Integer, db.ForeignKey("groups.id"), index=True)
    group_name = db.Column(db.String(50))
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    def set_personal_data(self, first_name, last_name, birth_date):
        from .security.encryption import encrypt_data

        self.first_name_encrypted = encrypt_data(first_name)
        self.last_name_encrypted = encrypt_data(last_name)
        self.birth_date_encrypted = encrypt_data(birth_date)

    def get_personal_data(self):
        from .security.encryption import decrypt_data

        return {
            "first_name": decrypt_data(self.first_name_encrypted),
            "last_name": decrypt_data(self.last_name_encrypted),
            "birth_date": decrypt_data(self.birth_date_encrypted)
        }

class Attendance(db.Model):
    __tablename__ = "attendance"

    id = db.Column(db.Integer, primary_key=True)

    # Какой ребёнок
    child_id = db.Column(
        db.Integer,
        db.ForeignKey("children.id"),
        nullable=False
    )

    # Кто отметил посещаемость
    staff_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    # Дата посещения
    attendance_date = db.Column(db.Date, nullable=False)

    # Статус: present, absent или late
    status = db.Column(db.String(20), nullable=False)

    

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            "child_id",
            "attendance_date",
            name="unique_child_attendance_date"
        ),
    )

class MenuItem(db.Model):
    __tablename__ = "menu_items"

    id = db.Column(db.Integer, primary_key=True)

    # Название блюда
    name = db.Column(db.String(150), nullable=False)

    # Описание блюда и его состав
    description = db.Column(db.Text)

    # Приём пищи: breakfast, lunch, dinner, snack
    meal_type = db.Column(db.String(30), nullable=False)

    # Дата, на которую рассчитано меню
    menu_date = db.Column(db.Date, nullable=False)

    # Информация об аллергенах
    allergens = db.Column(db.Text)

    # Активность блюда
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

class ChatMessage(db.Model):
    __tablename__ = "chat_messages"

    id = db.Column(db.Integer, primary_key=True)

    # Кто отправил сообщение
    sender_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    # Кому адресовано сообщение
    recipient_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    # Текст сообщения
    message = db.Column(db.Text, nullable=False)

    # Прочитано ли сообщение
    is_read = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    # Дата и время отправки
    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)

    # Ребёнок, за которого выставлена оплата
    child_id = db.Column(
        db.Integer,
        db.ForeignKey("children.id"),
        nullable=False
    )

    # Родитель, которому выставлен счёт
    parent_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    # Сумма оплаты
    amount = db.Column(
        db.Numeric(10, 2),
        nullable=False
    )

    # За какой месяц выставлен счёт
    payment_month = db.Column(db.String(7), nullable=False)

    # Срок оплаты
    due_date = db.Column(db.Date, nullable=False)

    # Статус: pending или paid
    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending"
    )

    # Дата фактической оплаты
    paid_at = db.Column(db.DateTime)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

class UserSession(db.Model):
    __tablename__ = "user_sessions"

    id = db.Column(db.Integer, primary_key=True)

    # Пользователь, которому принадлежит сессия
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    # Уникальный идентификатор для отслеживания сессии
    session_token = db.Column(
        db.String(64),
        unique=True,
        nullable=False
    )

    # IP-адрес и браузер пользователя
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(500))

    # Время начала и завершения сессии
    started_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    ended_at = db.Column(db.DateTime)

    # Активна ли сессия
    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )
