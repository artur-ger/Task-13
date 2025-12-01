from database_operations import StudentDB

if __name__ == "__main__":
    db = StudentDB()
    # Удали старый students.db перед первым запуском!
    db.insert_data_from_csv('students.csv')

    # Примеры:
    print("Студенты по факультету 'АВТФ':")
    students = db.get_students_by_faculty("АВТФ")
    for s in students:
        print(f"  {s.last_name} {s.first_name} — {s.subject}: {s.score}")

    print("\nУникальные предметы:")
    print(db.get_unique_subjects())

    print("\nСредний балл по факультету 'АВТФ':")
    print(db.get_average_score_by_faculty("АВТФ"))

    print("\nСтуденты с оценкой < 30 по предмету 'Мат. Анализ':")
    low_students = db.get_students_low_score_by_subject("Мат. Анализ")
    for s in low_students:
        print(f"  {s.last_name} {s.first_name} ({s.faculty}): {s.score}")