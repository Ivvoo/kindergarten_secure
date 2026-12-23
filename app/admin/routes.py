
from flask import Blueprint, render_template, request, redirect, url_for, flash
from datetime import datetime
from email_validator import validate_email, EmailNotValidError
from sqlalchemy.exc import IntegrityError
from ..validation import valid_name, valid_birth, valid_bill, limits
from decimal import Decimal, InvalidOperation
from flask_login import current_user

from ..security.decorators import role_required
from ..extensions import db
from ..models import Group, Child, User, MenuItem, Payment, LoginLog, UserSession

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
        group = selected_group()

        parent = db.session.get(User, parent_id) if parent_id else None

        if not parent or parent.role != "parent" or not parent.is_active:
            flash("Выберите действующего родителя.", "danger")
        elif not valid_name(first_name) or not valid_name(last_name):
            flash("Введите имя и фамилию буквами, без цифр.", "danger")
        elif not valid_birth(birth_date):
            flash("Дата рождения не может быть в будущем. Ребёнку должно быть меньше 7 лет.", "danger")
        elif group is None:
            flash("Выберите существующую группу.", "danger")
        else:
            try:
                parsed_date = datetime.strptime(birth_date, "%Y-%m-%d").date()

                child = Child(
                    parent_id=parent.id,
                    group_id=group.id, group_name=group.name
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

    return render_template("add_child.html", parents=parents, groups=group_choices())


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
        "group_id": child.group_id
    }

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        birth_date = request.form.get("birth_date", "").strip()
        group = selected_group()

        editing_child.update({
            "first_name": first_name,
            "last_name": last_name,
            "birth_date": birth_date,
            "group_id": group.id if group else None
        })

        if not valid_name(first_name) or not valid_name(last_name):
            flash("Введите имя и фамилию буквами, без цифр.", "danger")
        elif not valid_birth(birth_date):
            flash("Дата рождения не может быть в будущем. Ребёнку должно быть меньше 7 лет.", "danger")
        elif group is None:
            flash("Выберите существующую группу.", "danger")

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

                child.group_id, child.group_name = group.id, group.name

                db.session.commit()

                flash("Данные ребёнка успешно обновлены.", "success")

                return redirect(url_for("admin.children_list"))

            except ValueError:
                db.session.rollback()
                flash("Некорректная дата рождения.", "danger")

    return render_template(
        "children_list.html",
        editing_child=editing_child, groups=group_choices(), current_group=child.group_name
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

                if not limits()["past"] <= parsed_date <= limits()["future"]:
                    raise ValueError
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
@admin.route("/payments/<int:payment_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def add_payment(payment_id=None):
    existing = Payment.query.filter_by(id=payment_id).first_or_404() if payment_id is not None else None
    if existing and existing.status != "pending":
        flash("Оплаченный счёт нельзя изменить.", "danger")
        return redirect(url_for("admin.payments_list"))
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

                if not valid_bill(amount_text, parsed_month.date(), parsed_due_date):
                    raise ValueError

                if existing:
                    if existing.child_id != child.id:
                        raise ValueError
                    payment = existing
                else:
                    payment = Payment(child_id=child.id, parent_id=child.parent_id, status="pending")
                    db.session.add(payment)
                payment.amount = amount
                payment.payment_month = payment_month
                payment.due_date = parsed_due_date
                db.session.commit()
                flash("Счёт сохранён.", "success")
                return redirect(url_for("admin.payments_list" if existing else "admin.add_payment"))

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

    return render_template("add_payment.html", children=children_data, bill=existing)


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


@admin.route("/staff/add", methods=["GET", "POST"])
@role_required("admin")
def add_staff():
    return account_form("staff")


@admin.route("/parents/add", methods=["GET", "POST"])
@role_required("admin")
def add_parent():
    return account_form("parent")


@admin.route("/staff/<int:user_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_staff(user_id):
    return account_form("staff", User.query.filter_by(id=user_id, role="staff").first_or_404())


@admin.route("/parents/<int:user_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_parent(user_id):
    return account_form("parent", User.query.filter_by(id=user_id, role="parent").first_or_404())


@admin.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_user(user_id):
    account = User.query.filter_by(id=user_id).first_or_404()
    return account_form(account.role, account, "admin.users_list")


def account_form(role, account=None, back=None):
    back = back or ("admin.staff_list" if role == "staff" else "admin.parents_list")
    if request.method == "POST":
        fields = {key: request.form.get(key, "").strip()
                  for key in ("first_name", "last_name", "username", "email")}
        password = request.form.get("password", "")
        try:
            if not all(valid_name(fields[key]) for key in ("first_name", "last_name")):
                raise ValueError("Укажите имя и фамилию буквами, без цифр.")
            if not 1 <= len(fields["username"]) <= 100:
                raise ValueError("Введите логин до 100 символов.")
            try:
                fields["email"] = validate_email(
                    fields["email"], check_deliverability=False
                ).normalized.lower()
            except EmailNotValidError:
                raise ValueError("Проверьте адрес электронной почты.") from None
            if len(fields["email"]) > 120:
                raise ValueError("Почта должна содержать не более 120 символов.")
            if account is None or password:
                if len(password) < 8 or not password.strip() or not User.password_fits_bcrypt(password):
                    raise ValueError("Пароль должен содержать минимум 8 символов и до 72 байт.")
                if password != request.form.get("confirm_password"):
                    raise ValueError("Пароли не совпадают.")
            if account and (password or fields["email"] != account.email):
                if not current_user.check_password(request.form.get("admin_password", "")):
                    raise ValueError("Подтвердите изменение своим паролем администратора.")
            target = account or User(role=role, is_active=True)
            for key, value in fields.items():
                setattr(target, key, value)
            if password:
                target.set_password(password)
                if account:
                    UserSession.query.filter_by(user_id=target.id, is_active=True).update(
                        {"is_active": False, "ended_at": datetime.utcnow()}
                    )
            db.session.add(target)
            db.session.commit()
            flash("Данные сохранены.", "success")
            if account and password and account.id == current_user.id:
                return redirect(url_for("auth.login"))
            return redirect(url_for(back))
        except IntegrityError:
            db.session.rollback()
            flash("Этот логин или адрес почты уже занят.", "danger")
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")
    return render_template("account_form.html", account=account, role=role, back=back)


def group_choices():
    return Group.query.order_by(Group.name).all()


def selected_group():
    raw = request.form.get("group_id", "")
    if not raw:
        return None
    if not raw.isascii() or not raw.isdigit() or len(raw) > 9:
        return None
    return db.session.get(Group, int(raw))


@admin.route("/groups", methods=["GET", "POST"])
@role_required("admin")
def groups():
    if request.method == "POST":
        name = " ".join(request.form.get("name", "").split())
        if not name or len(name) > 50 or not any(c.isalpha() for c in name):
            flash("Введите название с буквами, до 50 символов.", "danger")
        else:
            group = (Group.query.filter_by(id=request.form.get("group_id", type=int)).first_or_404()
                     if "group_id" in request.form else Group())
            group.name = name
            group.name_key = name.lower()
            try:
                db.session.add(group)
                db.session.flush()
                Child.query.filter_by(group_id=group.id).update({"group_name": name})
                db.session.commit()
                flash("Группа сохранена.", "success")
            except IntegrityError:
                db.session.rollback()
                flash("Такая группа уже существует.", "danger")
        return redirect(url_for("admin.groups"))

    counts = db.session.query(
        Child.group_id, db.func.count(Child.id),
        db.func.count(Child.id).filter(Child.is_active.is_(True))
    ).group_by(Child.group_id).all()
    return render_template("groups.html", groups=group_choices(),
                           totals={key: (total, active) for key, total, active in counts})


@admin.route("/children/<int:child_id>/group", methods=["POST"])
@role_required("admin")
def transfer_child(child_id):
    child = Child.query.filter_by(id=child_id).first_or_404()
    group = selected_group()
    if group is None:
        flash("Выберите существующую группу.", "danger")
    else:
        child.group_id, child.group_name = group.id, group.name
        db.session.commit()
        flash("Группа ребёнка изменена.", "success")
    return redirect(url_for("admin.edit_child", child_id=child.id))


@admin.route("/groups/<int:group_id>/delete", methods=["POST"])
@role_required("admin")
def delete_group(group_id):
    group = Group.query.filter_by(id=group_id).with_for_update().first()
    if not group:
        flash("Группа уже удалена.", "info")
    elif Child.query.filter_by(group_id=group_id).first():
        flash("Сначала переведите всех детей, включая неактивных, в другие группы.", "danger")
    else:
        try:
            db.session.delete(group)
            db.session.commit()
            flash("Группа удалена.", "success")
        except IntegrityError:
            db.session.rollback()
            flash("Группа используется. Обновите список и проверьте состав группы.", "danger")
    return redirect(url_for("admin.groups"))
