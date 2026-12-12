
import csv
from pathlib import Path

from sqlalchemy import func, case

from app import create_app
from app.extensions import db
from app.models import Child


app = create_app()

with app.app_context():
    statistics = (
        db.session.query(
            Child.group_name,
            func.count(Child.id),
            func.sum(
                case((Child.is_active.is_(True), 1), else_=0)
            ),
            func.sum(
                case((Child.is_active.is_(False), 1), else_=0)
            )
        )
        .group_by(Child.group_name)
        .order_by(Child.group_name)
        .all()
    )

    output_file = Path(__file__).parent / "children_statistics.csv"

    with output_file.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:
        writer = csv.writer(file)

        writer.writerow([
            "group_name",
            "children_count",
            "active_children",
            "inactive_children"
        ])

        total = 0

        for group_name, count, active, inactive in statistics:
            writer.writerow([
                group_name or "Группа не указана",
                count,
                active or 0,
                inactive or 0
            ])

            total += count

            print(
                f"{group_name}: всего {count}, "
                f"активных {active or 0}, "
                f"неактивных {inactive or 0}"
            )

    print()
    print(f"Всего детей в базе: {total}")
    print(f"Файл создан: {output_file}")
