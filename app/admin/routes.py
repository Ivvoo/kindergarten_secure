
from flask import Blueprint, render_template, request, redirect, url_for, flash
from datetime import datetime
from decimal import Decimal, InvalidOperation
from flask_login import current_user

from ..security.decorators import role_required
from ..extensions import db
from ..models import Child, User, MenuItem, Payment, LoginLog, UserSession

admin = Blueprint("admin", __name__, url_prefix="/admin")


@admin.route("/")
@role_required("admin")
def dashboard():
    return render_template("admin_dashboard.html")


@admin.route("/children/add", methods=["GET", "POST"])
@role_required("admin")
def add_child():
    parents = User.query.filter_by(role="parent", is_active=True).all()

    if request.method == "POST":
        parent_id = request.form.get("parent_id", type=int)
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        birth_date = request.form.get("birth_date", "").strip()
        group_name = request.form.get("group_name", "").strip()

        parent = db.session.get(User, parent_id) if parent_id else None

        if not parent or parent.role != "parent" or not parent.is_active:
            flash("Выберите действующего родителя.", "danger")
        elif not first_name or not last_name or not birth_date:
            flash("Заполните все обязательные поля.", "danger")
        else:
            try:
                parsed_date = datetime.strptime(birth_date, "%Y-%m-%d").date()

                child = Child(
                    parent_id=parent.id,
                    group_name=group_name or None
                )

                child.set_personal_data(
                    first_name,
                    last_name,
                    parsed_date.isoformat()
                )

                db.session.add(child)
                db.session.commit()

                flash("Ребёнок успешно добавлен!", "success")
                return redirect(url_for("admin.dashboard"))

            except ValueError:
                flash("Некорректная дата рождения.", "danger")

    return render_template("add_child.html", parents=parents)


# ==========================================
# УПРАВЛЕНИЕ ВОСПИТАННИКАМИ
# ==========================================

@admin.route("/children")
@role_required("admin")
def children_list():
    children = Child.query.order_by(Child.id).all()
    children_data = []

    for child in children:
        parent = db.session.get(User, child.parent_id)

        children_data.append({
            "id": child.id,
            **child.get_personal_data(),
            "group_name": child.group_name,
            "is_active": child.is_active,
            "parent_username": parent.username if parent else "Не найден"
        })

    return render_template(
        "children_list.html",
        children=children_data
    )


# Редактирование данных ребёнка
@admin.route("/children/<int:child_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_child(child_id):
    child = Child.query.filter_by(id=child_id).first_or_404()

    personal_data = child.get_personal_data()

    editing_child = {
        "id": child.id,
        "first_name": personal_data["first_name"],
        "last_name": personal_data["last_name"],
        "birth_date": personal_data["birth_date"],
        "group_name": child.group_name or ""
    }

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        birth_date = request.form.get("birth_date", "").strip()
        group_name = request.form.get("group_name", "").strip()

        editing_child.update({
            "first_name": first_name,
            "last_name": last_name,
            "birth_date": birth_date,
            "group_name": group_name
        })

        if not first_name or not last_name or not birth_date:
            flash("Заполните обязательные поля.", "danger")

        elif len(group_name) > 50:
            flash("Название группы слишком длинное.", "danger")

        else:
            try:
                parsed_date = datetime.strptime(
                    birth_date, "%Y-%m-%d"
                ).date()

                if parsed_date > datetime.today().date():
                    raise ValueError

                # Повторное шифрование персональных данных
                child.set_personal_data(
                    first_name,
                    last_name,
                    parsed_date.isoformat()
                )

                child.group_name = group_name or None

                db.session.commit()

                flash("Данные ребёнка успешно обновлены.", "success")

                return redirect(url_for("admin.children_list"))

            except ValueError:
                db.session.rollback()
                flash("Некорректная дата рождения.", "danger")

    return render_template(
        "children_list.html",
        editing_child=editing_child
    )


# Деактивация и восстановление ребёнка
@admin.route("/children/<int:child_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_child_status(child_id):
    child = Child.query.filter_by(id=child_id).first_or_404()

    status = request.form.get("status", "")

    if status not in ("active", "inactive"):
        flash("Некорректный статус ребёнка.", "danger")
        return redirect(url_for("admin.children_list"))

    child.is_active = status == "active"

    db.session.commit()

    flash(
        "Ребёнок восстановлен."
        if child.is_active
        else "Ребёнок деактивирован.",
        "success"
    )

    return redirect(url_for("admin.children_list"))


@admin.route("/menu/add", methods=["GET", "POST"])
@role_required("admin")
def add_menu_item():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        meal_type = request.form.get("meal_type", "").strip()
        menu_date = request.form.get("menu_date", "").strip()
        allergens = request.form.get("allergens", "").strip()

        if not name or not meal_type or not menu_date:
            flash("Заполните обязательные поля.", "danger")
        elif meal_type not in ("breakfast", "lunch", "snack", "dinner"):
            flash("Выберите корректный тип приёма пищи.", "danger")
        else:
            try:
                parsed_date = datetime.strptime(menu_date, "%Y-%m-%d").date()

                item = MenuItem(
                    name=name,
                    description=description or None,
                    meal_type=meal_type,
                    menu_date=parsed_date,
                    allergens=allergens or None
                )

                db.session.add(item)
                db.session.commit()

                flash("Блюдо успешно добавлено в меню!", "success")
                return redirect(url_for("admin.add_menu_item"))

            except ValueError:
                flash("Некорректная дата меню.", "danger")

    return render_template("add_menu_item.html")


# ==========================================
# УПРАВЛЕНИЕ МЕНЮ
# ==========================================

@admin.route("/menu")
@role_required("admin")
def menu_list():
    menu_items = MenuItem.query.order_by(
        MenuItem.menu_date.desc(),
        MenuItem.id.desc()
    ).all()

    return render_template("admin_menu.html", menu_items=menu_items)


@admin.route("/menu/<int:item_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_menu_item(item_id):
    item = db.session.get(MenuItem, item_id)

    if not item:
        flash("Блюдо не найдено.", "danger")
    else:
        item.is_active = not item.is_active
        db.session.commit()

        flash(
            "Блюдо восстановлено в меню."
            if item.is_active
            else "Блюдо убрано из меню.",
            "success"
        )

    return redirect(url_for("admin.menu_list"))


@admin.route("/payments/add", methods=["GET", "POST"])
@role_required("admin")
def add_payment():
    children = Child.query.filter_by(is_active=True).order_by(Child.id).all()

    if request.method == "POST":
        child_id = request.form.get("child_id", type=int)
        amount_text = request.form.get("amount", "").strip()
        payment_month = request.form.get("payment_month", "").strip()
        due_date = request.form.get("due_date", "").strip()

        child = db.session.get(Child, child_id) if child_id else None

        if not child or not child.is_active:
            flash("Выберите действующего ребёнка.", "danger")
        elif not amount_text or not payment_month or not due_date:
            flash("Заполните все обязательные поля.", "danger")
        elif len(payment_month) != 7 or payment_month[4] != "-":
            flash("Укажите месяц в формате ГГГГ-ММ.", "danger")
        else:
            try:
                amount = Decimal(amount_text.replace(",", "."))
                parsed_month = datetime.strptime(payment_month, "%Y-%m")
                parsed_due_date = datetime.strptime(due_date, "%Y-%m-%d").date()

                if not amount.is_finite() or amount <= 0 or amount > Decimal("99999999.99"):
                    raise ValueError

                if amount.as_tuple().exponent < -2:
                    raise ValueError

                payment = Payment(
                    child_id=child.id,
                    parent_id=child.parent_id,
                    amount=amount,
                    payment_month=parsed_month.strftime("%Y-%m"),
                    due_date=parsed_due_date,
                    status="pending"
                )

                db.session.add(payment)
                db.session.commit()

                flash("Счёт успешно выставлен родителю!", "success")
                return redirect(url_for("admin.add_payment"))

            except (ValueError, InvalidOperation):
                db.session.rollback()
                flash("Проверьте сумму, месяц и дату оплаты.", "danger")

    children_data = []

    for child in children:
        parent = db.session.get(User, child.parent_id)
        personal_data = child.get_personal_data()

        children_data.append({
            "id": child.id,
            "first_name": personal_data["first_name"],
            "last_name": personal_data["last_name"],
            "parent_username": parent.username if parent else "Не найден"
        })

    return render_template("add_payment.html", children=children_data)


@admin.route("/payments")
@role_required("admin")
def payments_list():
    payments = Payment.query.order_by(Payment.created_at.desc()).all()
    payments_data = []

    for payment in payments:
        child = db.session.get(Child, payment.child_id)
        parent = db.session.get(User, payment.parent_id)

        if child:
            personal_data = child.get_personal_data()
            child_name = personal_data["first_name"] + " " + personal_data["last_name"]
        else:
            child_name = "Ребёнок не найден"

        payments_data.append({
            "id": payment.id,
            "child_name": child_name,
            "parent_username": parent.username if parent else "Не найден",
            "amount": payment.amount,
            "payment_month": payment.payment_month,
            "due_date": payment.due_date,
            "status": payment.status,
            "paid_at": payment.paid_at
        })

    return render_template("admin_payments.html", payments=payments_data)


@admin.route("/payments/<int:payment_id>/confirm", methods=["POST"])
@role_required("admin")
def confirm_payment(payment_id):
    payment = db.session.get(Payment, payment_id)

    if not payment:
        flash("Платёж не найден.", "danger")
    elif payment.status == "paid":
        flash("Этот платёж уже оплачен.", "info")
    else:
        payment.status = "paid"
        payment.paid_at = datetime.utcnow()
        db.session.commit()
        flash("Оплата успешно подтверждена!", "success")

    return redirect(url_for("admin.payments_list"))


@admin.route("/security-logs")
@role_required("admin")
def security_logs():
    logs = LoginLog.query.order_by(LoginLog.created_at.desc()).limit(500).all()
    return render_template("security_logs.html", logs=logs)


@admin.route("/user-sessions")
@role_required("admin")
def user_sessions():
    sessions = UserSession.query.order_by(UserSession.started_at.desc()).limit(500).all()
    sessions_data = []

    for user_session in sessions:
        user = db.session.get(User, user_session.user_id)

        sessions_data.append({
            "id": user_session.id,
            "username": user.username if user else "Не найден",
            "ip_address": user_session.ip_address,
            "user_agent": user_session.user_agent,
            "started_at": user_session.started_at,
            "ended_at": user_session.ended_at,
            "is_active": user_session.is_active
        })

    return render_template("user_sessions.html", sessions=sessions_data)


# Управление пользователями
@admin.route("/users")
@role_required("admin")
def users_list():
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("users_list.html", users=users)


# Изменение роли пользователя
@admin.route("/users/<int:user_id>/role", methods=["POST"])
@role_required("admin")
def change_user_role(user_id):
    user = db.session.get(User, user_id)
    new_role = request.form.get("role", "").strip()
    allowed_roles = ("admin", "parent", "staff")

    if not user:
        flash("Пользователь не найден.", "danger")
    elif new_role not in allowed_roles:
        flash("Выбрана недопустимая роль.", "danger")
    elif user.id == current_user.id:
        flash("Нельзя изменять собственную роль.", "danger")
    elif user.role == "admin" and new_role != "admin" and user.is_active:
        active_admins = User.query.filter_by(role="admin", is_active=True).count()

        if active_admins <= 1:
            flash("Нельзя изменить роль последнего активного администратора.", "danger")
        else:
            user.role = new_role
            db.session.commit()
            flash("Роль пользователя успешно изменена.", "success")
    else:
        user.role = new_role
        db.session.commit()
        flash("Роль пользователя успешно изменена.", "success")

    return redirect(url_for("admin.users_list"))


# Блокировка и восстановление доступа
@admin.route("/users/<int:user_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_user_status(user_id):
    user = db.session.get(User, user_id)

    if not user:
        flash("Пользователь не найден.", "danger")
    elif user.id == current_user.id:
        flash("Нельзя заблокировать собственную учётную запись.", "danger")
    elif user.role == "admin" and user.is_active:
        active_admins = User.query.filter_by(role="admin", is_active=True).count()

        if active_admins <= 1:
            flash("Нельзя заблокировать последнего активного администратора.", "danger")
        else:
            user.is_active = False
            UserSession.query.filter_by(user_id=user.id, is_active=True).update({
                "is_active": False,
                "ended_at": datetime.utcnow()
            })
            db.session.commit()
            flash("Пользователь заблокирован.", "success")
    else:
        user.is_active = not user.is_active

        if not user.is_active:
            UserSession.query.filter_by(user_id=user.id, is_active=True).update({
                "is_active": False,
                "ended_at": datetime.utcnow()
            })

        db.session.commit()

        flash(
            "Доступ пользователя восстановлен."
            if user.is_active
            else "Пользователь заблокирован.",
            "success"
        )

    return redirect(url_for("admin.users_list"))

# ==========================================
# УПРАВЛЕНИЕ СОТРУДНИКАМИ
# ==========================================

# Список сотрудников
@admin.route("/staff")
@role_required("admin")
def staff_list():
    employees = User.query.filter_by(
        role="staff"
    ).order_by(User.created_at.desc()).all()

    return render_template(
        "staff_list.html",
        employees=employees
    )


# Добавление сотрудника
@admin.route("/staff/add", methods=["GET", "POST"])
@role_required("admin")
def add_staff():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("Заполните все поля.", "danger")

        elif len(password) < 8:
            flash("Пароль должен содержать минимум 8 символов.", "danger")

        elif not User.password_fits_bcrypt(password):
            flash("Пароль должен занимать не более 72 байт.", "danger")

        elif User.query.filter_by(username=username).first():
            flash("Пользователь с таким логином уже существует.", "danger")

        elif User.query.filter_by(email=email).first():
            flash("Пользователь с такой электронной почтой уже существует.", "danger")

        else:
            employee = User(
                username=username,
                email=email,
                role="staff",
                is_active=True
            )

            employee.set_password(password)

            db.session.add(employee)
            db.session.commit()

            flash("Сотрудник успешно добавлен!", "success")
            return redirect(url_for("admin.staff_list"))

    return render_template("add_staff.html")


# Редактирование сотрудника
@admin.route("/staff/<int:user_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_staff(user_id):
    employee = User.query.filter_by(
        id=user_id,
        role="staff"
    ).first_or_404()

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()

        if not username or not email:
            flash("Заполните все поля.", "danger")

        elif User.query.filter(
            User.username == username,
            User.id != employee.id
        ).first():
            flash("Этот логин уже занят.", "danger")

        elif User.query.filter(
            User.email == email,
            User.id != employee.id
        ).first():
            flash("Эта электронная почта уже используется.", "danger")

        else:
            employee.username = username
            employee.email = email

            db.session.commit()

            flash("Данные сотрудника обновлены.", "success")
            return redirect(url_for("admin.staff_list"))

    return render_template(
        "edit_staff.html",
        employee=employee
    )
# ==========================================
# УПРАВЛЕНИЕ РОДИТЕЛЯМИ
# ==========================================

@admin.route("/parents")
@role_required("admin")
def parents_list():
    parents = User.query.filter_by(
        role="parent"
    ).order_by(User.created_at.desc()).all()

    return render_template(
        "parents_list.html",
        parents=parents
    )
# ==========================================
# ДОБАВЛЕНИЕ РОДИТЕЛЯ
# ==========================================

@admin.route("/parents/add", methods=["GET", "POST"])
@role_required("admin")
def add_parent():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("Заполните все поля.", "danger")

        elif len(password) < 8:
            flash("Пароль должен содержать минимум 8 символов.", "danger")

        elif not User.password_fits_bcrypt(password):
            flash("Пароль должен занимать не более 72 байт.", "danger")

        elif User.query.filter_by(username=username).first():
            flash("Пользователь с таким логином уже существует.", "danger")

        elif User.query.filter_by(email=email).first():
            flash("Пользователь с такой электронной почтой уже существует.", "danger")

        else:
            parent = User(
                username=username,
                email=email,
                role="parent",
                is_active=True
            )

            parent.set_password(password)

            db.session.add(parent)
            db.session.commit()

            flash("Родитель успешно добавлен!", "success")
            return redirect(url_for("admin.parents_list"))

    return render_template("add_parent.html")


# ==========================================
# РЕДАКТИРОВАНИЕ РОДИТЕЛЯ
# ==========================================

@admin.route("/parents/<int:user_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_parent(user_id):
    parent = User.query.filter_by(
        id=user_id,
        role="parent"
    ).first_or_404()

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()

        if not username or not email:
            flash("Заполните все поля.", "danger")

        elif User.query.filter(
            User.username == username,
            User.id != parent.id
        ).first():
            flash("Этот логин уже занят.", "danger")

        elif User.query.filter(
            User.email == email,
            User.id != parent.id
        ).first():
            flash("Эта электронная почта уже используется.", "danger")

        else:
            parent.username = username
            parent.email = email

            db.session.commit()

            flash("Данные родителя обновлены.", "success")
            return redirect(url_for("admin.parents_list"))

    return render_template(
        "edit_parent.html",
        parent=parent
    )
