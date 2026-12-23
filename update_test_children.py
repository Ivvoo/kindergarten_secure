"""Однократная корректировка старых записей fill_test_children.py."""
from collections import Counter
from datetime import date, datetime
from pathlib import Path
import json
import os
import re
import psycopg2
from psycopg2.extras import execute_batch
from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv

GROUPS = ["Ясельная", "Младшая", "Средняя", "Старшая", "Подготовительная"]
BOYS = "Александр Алексей Андрей Антон Арсений Артём Богдан Борис Вадим Валерий Василий Виктор Владимир Владислав Георгий Глеб Григорий Даниил Денис Дмитрий Евгений Егор Иван Игорь Илья Кирилл Константин Лев Леонид Максим Марк Матвей Михаил Никита Николай Олег Павел Пётр Роман Руслан Семён Сергей Степан Тимофей Фёдор Ярослав Захар Савелий Мирон Макар".split()
GIRLS = "Анна Агата Алина Алиса Александра Алёна Анастасия Ангелина Арина Валерия Варвара Василиса Вера Вероника Виктория Галина Дарья Диана Ева Евгения Екатерина Елена Елизавета Злата Ирина Кира Ксения Лилия Любовь Маргарита Марина Мария Милана Мирослава Надежда Наталья Ольга Полина Светлана Софья Таисия Татьяна Ульяна Юлия Яна Ярослава Аделина Валентина Алла Амина".split()
SURNAMES = "Иванов Петров Сидоров Смирнов Волков Соколов Новиков Морозов Попов Кузнецов Михайлов Павлов Егоров Степанов Белов Фёдоров Лебедев Орлов Макаров Крылов Громов Савельев Зайцев Никитин Семёнов Захаров Тихонов Ковалёв Гусев Фролов Богданов Дмитриев Андреев Лазарев Алексеев Власов Голубев Маслов Романов Григорьев Денисов Воробьёв Логинов Котов Панов Гаврилов Жуков Антонов Борисов Осипов Карпов Комаров Зимин Ефимов Марков Миронов Киселёв Виноградов Фомин Назаров".split()


def names(n):
    female = n % 2
    i = (n // 2 * 791 + 37) % (50 * len(SURNAMES))
    return (GIRLS if female else BOYS)[i % 50], SURNAMES[i // 50] + ('а' if female else '')


def assign(born, today):
    age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    if not 0 <= age < 7:
        raise ValueError('Возраст вне диапазона')
    return GROUPS[max(0, age - 2)]


def main():
    load_dotenv(Path(__file__).resolve().with_name('.env'))
    cipher = Fernet(os.environ['ENCRYPTION_KEY'].encode())
    url = os.environ['DATABASE_URL'].replace('postgresql+psycopg2://', 'postgresql://', 1)
    today = date.today()
    planned, original = [], []
    before, after = Counter(), Counter()
    years = Counter()
    skipped = []
    with psycopg2.connect(url) as conn, conn.cursor() as cur:
        conn.set_session(isolation_level='SERIALIZABLE')
        cur.execute('SELECT current_database(), inet_server_addr(), inet_server_port()')
        db, host, port = cur.fetchone()
        print(f'База {db}, сервер {host}, порт {port}. Расчёт на {today}.')
        cur.execute('SELECT id,name FROM public.groups')
        groups = {}
        for gid, label in cur.fetchall():
            key = label.strip().casefold().removesuffix(' группа')
            if key in groups and key in [s.casefold() for s in GROUPS]:
                raise ValueError('Есть дублирующиеся названия групп. Проверьте справочник.')
            groups[key] = (gid, label)
        cur.execute('''SELECT id, first_name_encrypted, last_name_encrypted,
                       birth_date_encrypted, group_id, group_name
                       FROM public.children ORDER BY id''')
        rows = cur.fetchall()
        for row in rows:
            cid, first, last, birth, old_id, old_name = row
            match = re.fullmatch(r'ТестовыйРеб[её]нок([0-9]+)', cipher.decrypt(first.encode()).decode())
            if not match:
                continue
            number = match[1]
            if cipher.decrypt(last.encode()).decode() != 'ТестоваяФамилия' + number:
                skipped.append(cid)
                continue
            try:
                born = date.fromisoformat(cipher.decrypt(birth.encode()).decode())
                old_year = born.year
                if old_year in (2018, 2019):
                    born = born.replace(year=2020)
                group = assign(born, today)
            except ValueError:
                skipped.append(cid)
                continue
            if old_year != born.year:
                years[old_year] += 1
            before[old_name or 'Без группы'] += 1
            after[group] += 1
            original.append(row)
            planned.append((cid, *names(int(number)), born.isoformat(), group))

        print(f'Всего детей: {len(rows)}. Найдено для обновления: {len(planned)}.')
        print('Изменений года рождения:', dict(years))
        print('Только выбранные тестовые записи, включая неактивные:')
        for name in sorted(set(before) | set(after)):
            print(f'{name}: {before[name]} → {after[name]}')
        if skipped:
            print('Пропущены, проверьте вручную (ID, первые 20):', skipped[:20])
        if not planned:
            print('Нет подходящих записей. Изменений нет.')
            return
        missing = [g for g in GROUPS if after[g] and g.casefold() not in groups]
        if missing:
            print('Будут созданы группы:', ', '.join(missing))
        if input('Для сохранения введите ДА, для отмены нажмите Enter: ').strip().casefold() != 'да':
            print('Отменено. База не изменена.')
            return
        folder = Path.home() / 'kindergarten_backups'
        folder.mkdir(exist_ok=True)
        path = folder / datetime.now().strftime('children_%Y%m%d_%H%M%S_%f.json')
        with path.open('x', encoding='utf-8') as file:
            json.dump(dict(database=db, columns=['id','first_name_encrypted','last_name_encrypted',
                      'birth_date_encrypted','group_id','group_name'], rows=original), file, ensure_ascii=False)
        print('Снимок исходных полей:', path)
        for label in missing:
            cur.execute('INSERT INTO public.groups(name,name_key) VALUES (%s,%s) RETURNING id,name',
                        (label, label.lower()))
            groups[label.casefold()] = cur.fetchone()

        def changes():
            for cid, first, last, birth, group in planned:
                values = [cipher.encrypt(v.encode()).decode() for v in (first,last,birth)]
                yield (*values, *groups[group.casefold()], cid)

        execute_batch(cur, '''UPDATE public.children SET first_name_encrypted=%s,
            last_name_encrypted=%s, birth_date_encrypted=%s, group_id=%s, group_name=%s
            WHERE id=%s''', changes())
    print('Сохранено записей:', len(planned))


if __name__ == '__main__':
    try:
        main()
    except InvalidToken:
        raise SystemExit('Ошибка расшифровки. Проверьте ENCRYPTION_KEY. Изменения не сохранены.')
    except psycopg2.Error as exc:
        raise SystemExit(f'Ошибка PostgreSQL ({exc.pgcode}). Проверьте подключение и схему БД.')
