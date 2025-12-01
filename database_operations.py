from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from models import Base, Student, User, Session
import pandas as pd
from passlib.context import CryptContext
from datetime import datetime, timezone
import secrets
import redis
import pickle

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class StudentDB:
    def __init__(self, db_url='sqlite:///students.db'):
        self.engine = create_engine(db_url)
        Base.metadata.create_all(self.engine)
        SessionLocal = sessionmaker(bind=self.engine)
        self.session = SessionLocal()
        
        # Подключение к Redis (опционально)
        try:
            self.redis_client = redis.Redis(host='localhost', port=6379, decode_responses=False, socket_connect_timeout=2)
            self.redis_client.ping()
        except:
            self.redis_client = None
            print("Redis not available. Caching disabled.")

    def hash_password(self, password: str):
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str):
        return pwd_context.verify(plain_password, hashed_password)

    def create_user(self, username: str, password: str, is_admin: bool = False):
        if self.session.query(User).filter(User.username == username).first():
            raise ValueError("User already exists")
        hashed = self.hash_password(password)
        user = User(username=username, password_hash=hashed, is_admin=is_admin)
        self.session.add(user)
        self.session.commit()
        return user

    def authenticate_user(self, username: str, password: str):
        user = self.session.query(User).filter(User.username == username).first()
        if user and self.verify_password(password, user.password_hash):
            return user
        return None

    def create_session(self, user_id: int):
        token = secrets.token_urlsafe(32)
        session = Session(user_id=user_id, session_token=token)
        self.session.add(session)
        self.session.commit()
        return token

    def get_user_by_session_token(self, token: str):
        sess = self.session.query(Session).filter(Session.session_token == token).first()
        if sess:
            return self.session.query(User).filter(User.id == sess.user_id).first()
        return None

    def logout_user(self, token: str):
        sess = self.session.query(Session).filter(Session.session_token == token).delete()
        self.session.commit()
        return sess > 0

    # === Работа с CSV ===
    def insert_data_from_csv(self, csv_file_path):
        df = pd.read_csv(csv_file_path)
        for _, row in df.iterrows():
            student = Student(
                last_name=row['Фамилия'],
                first_name=row['Имя'],
                faculty=row['Факультет'],
                subject=row['Курс'],
                score=row['Оценка']
            )
            self.session.add(student)
        self.session.commit()
        # Очистка кеша после загрузки
        if self.redis_client:
            self.redis_client.delete("all_students")

    # === CRUD ===
    def create_student(self, last_name, first_name, faculty, subject, score):
        student = Student(
            last_name=last_name,
            first_name=first_name,
            faculty=faculty,
            subject=subject,
            score=score
        )
        self.session.add(student)
        self.session.commit()
        if self.redis_client:
            self.redis_client.delete("all_students")
        return student

    def get_student_by_id(self, student_id):
        return self.session.query(Student).filter(Student.id == student_id).first()

    def get_all_students(self):
        return self.session.query(Student).all()

    def get_all_students_cached(self):
        if self.redis_client:
            cached = self.redis_client.get("all_students")
            if cached:
                return pickle.loads(cached)
        students = self.get_all_students()
        if self.redis_client:
            self.redis_client.setex("all_students", 300, pickle.dumps(students))
        return students

    def update_student(self, student_id, last_name=None, first_name=None, faculty=None, subject=None, score=None):
        student = self.get_student_by_id(student_id)
        if student:
            if last_name is not None: student.last_name = last_name
            if first_name is not None: student.first_name = first_name
            if faculty is not None: student.faculty = faculty
            if subject is not None: student.subject = subject
            if score is not None: student.score = score
            self.session.commit()
            if self.redis_client:
                self.redis_client.delete("all_students")
        return student

    def delete_student(self, student_id):
        student = self.get_student_by_id(student_id)
        if student:
            self.session.delete(student)
            self.session.commit()
            if self.redis_client:
                self.redis_client.delete("all_students")
            return True
        return False

    # === Дополнительные методы (для задания 1) ===
    def get_students_by_faculty(self, faculty_name):
        return self.session.query(Student).filter(Student.faculty == faculty_name).all()

    def get_unique_subjects(self):
        return [subj[0] for subj in self.session.query(Student.subject).distinct().all()]

    def get_average_score_by_faculty(self, faculty_name):
        result = self.session.query(func.avg(Student.score)).filter(Student.faculty == faculty_name).scalar()
        return round(result, 2) if result else None

    def get_students_low_score_by_subject(self, subject_name):
        return self.session.query(Student).filter(
            Student.subject == subject_name,
            Student.score < 30
        ).all()