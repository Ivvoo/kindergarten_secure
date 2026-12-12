
from app import create_app
from app.extensions import db
from app.models import User, Child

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

    missing = TARGET_COUNT - current_count
    print(f"Будет добавлено: {missing}")

    created = 0

    try:
        for number in range(current_count + 1, TARGET_COUNT + 1):
            year = 2018 + number % 8
            month = 1 + number % 12
            day = 1 + number % 28

            child = Child(
                parent_id=parent.id,
                group_name="Тестовая группа",
                is_active=True
            )

            child.set_personal_data(
                first_name=f"ТестовыйРебенок{number}",
                last_name=f"ТестоваяФамилия{number}",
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
