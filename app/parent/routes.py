
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user
from sqlalchemy import or_, and_

from ..security.decorators import role_required
from ..extensions import db
from ..models import Child, Attendance, MenuItem, User, ChatMessage, Payment

parent = Blueprint("parent", __name__, url_prefix="/parent")


@parent.route("/")
@role_required("parent")
def dashboard():
    children = Child.query.filter_by(
        parent_id=current_user.id,
        is_active=True
    ).order_by(Child.id).all()

    children_data = []

    for child in children:
        children_data.append({
            "id": child.id,
            **child.get_personal_data(),
            "group_name": child.group_name
        })

    return render_template(
        "parent_dashboard.html",
        children=children_data
    )


@parent.route("/attendance/<int:child_id>")
@role_required("parent")
def child_attendance(child_id):
    child = Child.query.filter_by(
        id=child_id,
        parent_id=current_user.id,
        is_active=True
    ).first_or_404()

    records = Attendance.query.filter_by(
        child_id=child.id
    ).order_by(Attendance.attendance_date.desc()).all()

    return render_template(
        "parent_attendance.html",
        child={
            "id": child.id,
            **child.get_personal_data()
        },
        records=records
    )


@parent.route("/menu")
@role_required("parent")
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


# Просмотр счетов родителя
@parent.route("/payments")
@role_required("parent")
def payments():
    payments_list = Payment.query.filter_by(
        parent_id=current_user.id
    ).order_by(
        Payment.created_at.desc()
    ).all()

    payments_data = []

    for payment in payments_list:
        child = db.session.get(Child, payment.child_id)

        if child:
            personal_data = child.get_personal_data()
            child_name = (
                personal_data["first_name"] + " "
                + personal_data["last_name"]
            )
        else:
            child_name = "Ребёнок не найден"

        payments_data.append({
            "id": payment.id,
            "child_name": child_name,
            "amount": payment.amount,
            "payment_month": payment.payment_month,
            "due_date": payment.due_date,
            "status": payment.status,
            "paid_at": payment.paid_at
        })

    return render_template(
        "parent_payments.html",
        payments=payments_data
    )


# Список сотрудников для общения
@parent.route("/chat")
@role_required("parent")
def chat_contacts():
    staff_members = User.query.filter_by(
        role="staff",
        is_active=True
    ).order_by(User.username).all()

    return render_template(
        "chat_contacts.html",
        staff_members=staff_members
    )


# Переписка родителя с выбранным сотрудником
@parent.route("/chat/<int:staff_id>", methods=["GET", "POST"])
@role_required("parent")
def chat(staff_id):
    staff_member = User.query.filter_by(
        id=staff_id,
        role="staff",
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
                recipient_id=staff_member.id,
                message=message_text
            )

            db.session.add(message)
            db.session.commit()

            return redirect(
                url_for("parent.chat", staff_id=staff_member.id)
            )

    messages = ChatMessage.query.filter(
        or_(
            and_(
                ChatMessage.sender_id == current_user.id,
                ChatMessage.recipient_id == staff_member.id
            ),
            and_(
                ChatMessage.sender_id == staff_member.id,
                ChatMessage.recipient_id == current_user.id
            )
        )
    ).order_by(ChatMessage.created_at.asc()).all()

    # Отмечаем входящие сообщения как прочитанные
    unread_messages = ChatMessage.query.filter_by(
        sender_id=staff_member.id,
        recipient_id=current_user.id,
        is_read=False
    ).all()

    for message in unread_messages:
        message.is_read = True

    if unread_messages:
        db.session.commit()

    return render_template(
        "chat.html",
        staff_member=staff_member,
        messages=messages
    )
