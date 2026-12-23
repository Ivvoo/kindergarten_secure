
from datetime import date
from ..validation import limits

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user
from sqlalchemy import or_, and_

from ..security.decorators import role_required
from ..extensions import db
from ..models import Child, Attendance, MenuItem, User, ChatMessage

staff = Blueprint("staff", __name__, url_prefix="/staff")


@staff.route("/")
@role_required("staff")
def dashboard():
    return render_template("staff_dashboard.html")


@staff.route("/attendance", methods=["GET", "POST"])
@role_required("staff")
def attendance():
    selected_date = request.values.get(
        "attendance_date",
        date.today().isoformat()
    )

    try:
        parsed_date = date.fromisoformat(selected_date)
        if not limits()["past"] <= parsed_date <= date.today():
            raise ValueError
    except ValueError:
        flash("Выберите дату за последний год, не позднее сегодняшней.", "danger")
        return redirect(url_for("staff.attendance"))

    children = Child.query.filter_by(
        is_active=True
    ).order_by(Child.id).all()

    if request.method == "POST":
        child_id = request.form.get("child_id", type=int)
        status = request.form.get("status", "").strip()

        child = db.session.get(Child, child_id) if child_id else None

        if not child or not child.is_active:
            flash("Выберите действующего ребёнка.", "danger")
        elif status not in ("present", "absent", "late"):
            flash("Выберите корректный статус посещения.", "danger")
        else:
            record = Attendance.query.filter_by(
                child_id=child.id,
                attendance_date=parsed_date
            ).first()

            if record:
                record.status = status
                record.staff_id = current_user.id
            else:
                record = Attendance(
                    child_id=child.id,
                    staff_id=current_user.id,
                    attendance_date=parsed_date,
                    status=status
                )
                db.session.add(record)

            db.session.commit()
            flash("Посещаемость успешно сохранена!", "success")

        return redirect(
            url_for("staff.attendance", attendance_date=selected_date)
        )

    records = Attendance.query.filter_by(
        attendance_date=parsed_date
    ).all()

    attendance_by_child = {
        record.child_id: record.status
        for record in records
    }

    return render_template(
        "attendance.html",
        children=children,
        selected_date=selected_date,
        attendance_by_child=attendance_by_child
    )


@staff.route("/menu")
@role_required("staff")
def menu():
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


# Список родителей, с которыми уже есть переписка
@staff.route("/chat")
@role_required("staff")
def chat_contacts():
    messages = ChatMessage.query.filter(
        or_(
            ChatMessage.sender_id == current_user.id,
            ChatMessage.recipient_id == current_user.id
        )
    ).order_by(ChatMessage.created_at.desc()).all()

    parent_ids = set()

    for message in messages:
        other_id = (
            message.recipient_id
            if message.sender_id == current_user.id
            else message.sender_id
        )

        parent = User.query.filter_by(
            id=other_id,
            role="parent",
            is_active=True
        ).first()

        if parent:
            parent_ids.add(parent.id)

    parents = User.query.filter(
        User.id.in_(parent_ids)
    ).order_by(User.username).all() if parent_ids else []

    return render_template(
        "staff_chat_contacts.html",
        parents=parents
    )


# Переписка сотрудника с выбранным родителем
@staff.route("/chat/<int:parent_id>", methods=["GET", "POST"])
@role_required("staff")
def chat(parent_id):
    parent_user = User.query.filter_by(
        id=parent_id,
        role="parent",
        is_active=True
    ).first_or_404()

    if request.method == "POST":
        message_text = request.form.get(
            "message", ""
        ).strip()

        if not message_text:
            flash("Введите текст сообщения.", "danger")
        elif len(message_text) > 5000:
            flash("Сообщение слишком длинное.", "danger")
        else:
            message = ChatMessage(
                sender_id=current_user.id,
                recipient_id=parent_user.id,
                message=message_text
            )

            db.session.add(message)
            db.session.commit()

            return redirect(
                url_for("staff.chat", parent_id=parent_user.id)
            )

    messages = ChatMessage.query.filter(
        or_(
            and_(
                ChatMessage.sender_id == current_user.id,
                ChatMessage.recipient_id == parent_user.id
            ),
            and_(
                ChatMessage.sender_id == parent_user.id,
                ChatMessage.recipient_id == current_user.id
            )
        )
    ).order_by(ChatMessage.created_at.asc()).all()

    # Отмечаем входящие сообщения как прочитанные
    unread_messages = ChatMessage.query.filter_by(
        sender_id=parent_user.id,
        recipient_id=current_user.id,
        is_read=False
    ).all()

    for message in unread_messages:
        message.is_read = True

    if unread_messages:
        db.session.commit()

    return render_template(
        "staff_chat.html",
        parent_user=parent_user,
        messages=messages
    )
