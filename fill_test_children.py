
from app import create_app
from app.extensions import db
from app.models import User, Child, Group
from datetime import date

TARGET_COUNT = 5000
BATCH_SIZE = 500

app = create_app()

with app.app_context():
    # Ищем действующего родителя
    parent = User.query.filter_by(
        role="parent",
        is_active=True
    ).first()

    if not parent:
        print("Ошибка: в базе нет активного родителя.")
        raise SystemExit(1)

    current_count = Child.query.count()

    print(f"Сейчас записей: {current_count}")

    if current_count >= TARGET_COUNT:
        print("В базе уже достаточно записей.")
        raise SystemExit(0)

    groups = Group.query.order_by(Group.id).all()
    missing = TARGET_COUNT - current_count
    print(f"Будет добавлено: {missing}")

    created = 0

    try:
        for number in range(current_count + 1, TARGET_COUNT + 1):
            year = date.today().year - 1 - number % 6
            month = 1 + number % 12
            day = 1 + number % 28

            child = Child(
                parent_id=parent.id,
                group_id=groups[number % len(groups)].id,
                group_name=groups[number % len(groups)].name,
                is_active=True
            )

            child.set_personal_data(
                first_name=("Анна", "Иван")[number % 2],
                last_name=("Тестова", "Тестов")[number % 2],
                birth_date=f"{year:04d}-{month:02d}-{day:02d}"
            )

            db.session.add(child)
            created += 1

            if created % BATCH_SIZE == 0:
                db.session.commit()
                print(f"Добавлено: {created}")

        db.session.commit()

        print("Заполнение завершено!")
        print(f"Всего добавлено: {created}")
        print(f"Теперь записей: {Child.query.count()}")

    except Exception as error:
        db.session.rollback()
        print(f"Ошибка при заполнении: {error}")
        raise
