from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import os
from database_operations import StudentDB

app = FastAPI()
db = StudentDB()
security = HTTPBearer()

# === Pydantic модели ===
class StudentCreate(BaseModel):
    last_name: str
    first_name: str
    faculty: str
    subject: str
    score: float

class StudentUpdate(BaseModel):
    last_name: str = None
    first_name: str = None
    faculty: str = None
    subject: str = None
    score: float = None

class UserCreate(BaseModel):
    username: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

# === Вспомогательная функция аутентификации ===
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    user = db.get_user_by_session_token(credentials.credentials)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user

# === Аутентификация ===
@app.post("/auth/register")
def register_user(user: UserCreate):
    try:
        db.create_user(username=user.username, password=user.password)
        return {"message": "User registered successfully"}
    except ValueError:
        raise HTTPException(status_code=400, detail="Username already exists")

@app.post("/auth/login")
def login_user(user: UserLogin):
    authenticated_user = db.authenticate_user(user.username, user.password)
    if not authenticated_user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = db.create_session(authenticated_user.id)
    return {"message": "Logged in successfully", "token": token}

@app.post("/auth/logout")
def logout_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    if db.logout_user(token):
        return {"message": "Logged out successfully"}
    raise HTTPException(status_code=401, detail="Invalid session")

# === Фоновые задачи ===
def background_load_csv(csv_path: str):
    if not os.path.exists(csv_path):
        print(f"CSV file not found: {csv_path}")
        return
    try:
        db.insert_data_from_csv(csv_path)
        print(f"CSV loaded: {csv_path}")
    except Exception as e:
        print(f"Error loading CSV: {e}")

@app.post("/load-csv/")
def load_csv_endpoint(
    csv_path: str,
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user)
):
    background_tasks.add_task(background_load_csv, csv_path)
    return {"message": "CSV loading started in background", "file": csv_path}

def background_delete_students(student_ids: list):
    count = 0
    for sid in student_ids:
        if db.delete_student(sid):
            count += 1
    print(f"Deleted {count} students")

@app.post("/delete-students/")
def delete_students_endpoint(
    student_ids: list[int],
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user)
):
    background_tasks.add_task(background_delete_students, student_ids)
    return {"message": "Deletion started in background", "count": len(student_ids)}

# === CRUD (с кешированием) ===
@app.post("/students/")
def create_student(student: StudentCreate, user=Depends(get_current_user)):
    return db.create_student(
        last_name=student.last_name,
        first_name=student.first_name,
        faculty=student.faculty,
        subject=student.subject,
        score=student.score
    )

@app.get("/students/")
def read_all_students(user=Depends(get_current_user)):
    return db.get_all_students_cached()

@app.get("/students/{student_id}")
def read_student(student_id: int, user=Depends(get_current_user)):
    student = db.get_student_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return student

@app.put("/students/{student_id}")
def update_student(student_id: int, student: StudentUpdate, user=Depends(get_current_user)):
    updated = db.update_student(
        student_id,
        last_name=student.last_name,
        first_name=student.first_name,
        faculty=student.faculty,
        subject=student.subject,
        score=student.score
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Student not found")
    return updated

@app.delete("/students/{student_id}")
def delete_student(student_id: int, user=Depends(get_current_user)):
    if not db.delete_student(student_id):
        raise HTTPException(status_code=404, detail="Student not found")
    return {"message": "Student deleted successfully"}
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8080)