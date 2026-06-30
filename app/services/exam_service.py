from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.courseDao import CourseDAO
from app.dao.enrollmentDao import CourseEnrollmentDAO
from app.dao.examDao import ExamDAO, ExamQuestionDAO, ExamSubmitDAO
from app.dao.questionDao import QuestionDAO
from app.dao.studentDao import StudentDAO
from app.dao.teacherDao import TeacherDAO
from app.dao.teachingClassDao import TeachingClassDAO

"""
考试模块服务，提供功能：
1. 创建考试
2. 获取考试信息
3. 更新考试信息
4. 删除考试
"""

class ExamService:
    def __init__(self, db: AsyncSession):
        self.db = db


    """
    静态内部方法：
    _dt：将 datetime 对象转换为 ISO 格式字符串，处理 None 值。
    _course_dict：将 Course 对象转换为字典。
    _teacher_dict：将 Teacher 对象转换为字典。
    _student_dict：将 Student 对象转换为字典。
    _class_dict：将 TeachingClass 对象转换为字典，包含课程和教师信息。
    _question_dict：将 ExamQuestion 和 Question 对象转换为字典，包含题目信息。
    _exam_dict：将 Exam 对象转换为字典，包含课程、教师和教学班信息。
    _submit_dict：将 ExamSubmit 对象转换为字典，包含考试和学生信息。
    _get_student_for_user：根据用户 ID 获取对应的 Student 对象。
    _get_teacher_for_user：根据用户 ID 获取对应的 Teacher 对象。
    """
    @staticmethod
    def _dt(value: Any) -> str | None:
        if value is None:
            return None
        try:
            return value.isoformat()
        except Exception:
            return str(value)

    @staticmethod
    def _course_dict(course: Any) -> dict | None:
        if not course:
            return None
        return {
            "course_id": getattr(course, "course_id", None),
            "course_code": getattr(course, "course_code", None),
            "course_name": getattr(course, "course_name", None),
            "credit": getattr(course, "credit", None),
            "description": getattr(course, "description", None),
            "status": getattr(course, "status", None),
        }

    @staticmethod
    def _teacher_dict(teacher: Any) -> dict | None:
        if not teacher:
            return None
        return {
            "teacher_id": getattr(teacher, "teacher_id", None),
            "user_id": getattr(teacher, "user_id", None),
            "teacher_no": getattr(teacher, "teacher_no", None),
            "teacher_name": getattr(teacher, "teacher_name", None),
            "department": getattr(teacher, "department", None),
            "title": getattr(teacher, "title", None),
        }

    @staticmethod
    def _student_dict(student: Any) -> dict | None:
        if not student:
            return None
        return {
            "student_id": getattr(student, "student_id", None),
            "user_id": getattr(student, "user_id", None),
            "student_no": getattr(student, "student_no", None),
            "student_name": getattr(student, "student_name", None),
            "major": getattr(student, "major", None),
            "grade": getattr(student, "grade", None),
            "class_name": getattr(student, "class_name", None),
        }

    @staticmethod
    def _class_dict(teaching_class: Any, course: Any = None, teacher: Any = None) -> dict | None:
        if not teaching_class:
            return None
        schedules = getattr(teaching_class, "schedules", None) or []
        return {
            "class_id": getattr(teaching_class, "class_id", None),
            "course_id": getattr(teaching_class, "course_id", None),
            "teacher_id": getattr(teaching_class, "teacher_id", None),
            "semester": getattr(teaching_class, "semester", None),
            "class_name": getattr(teaching_class, "class_name", None),
            "capacity": getattr(teaching_class, "capacity", None),
            "current_count": getattr(teaching_class, "current_count", None),
            "location": getattr(teaching_class, "location", None),
            "start_week": getattr(teaching_class, "start_week", None),
            "end_week": getattr(teaching_class, "end_week", None),
            "status": getattr(teaching_class, "status", None),
            "schedules": schedules,
            "course_name": getattr(course, "course_name", None) if course else None,
            "course_code": getattr(course, "course_code", None) if course else None,
            "teacher_name": getattr(teacher, "teacher_name", None) if teacher else None,
        }

    @staticmethod
    def _question_dict(eq: Any, question: Any, include_answer: bool = False) -> dict:
        data = {
            "exam_question_id": getattr(eq, "exam_question_id", None),
            "exam_id": getattr(eq, "exam_id", None),
            "question_id": getattr(eq, "question_id", None),
            "score": float(getattr(eq, "score", 0) or 0),
            "sort_order": getattr(eq, "sort_order", 0),
        }
        if question:
            data.update({
                "knowledge_id": getattr(question, "knowledge_id", None),
                "question_type": getattr(question, "question_type", None),
                "stem": getattr(question, "stem", None),
                "option_a": getattr(question, "option_a", None),
                "option_b": getattr(question, "option_b", None),
                "option_c": getattr(question, "option_c", None),
                "option_d": getattr(question, "option_d", None),
                "difficulty": getattr(question, "difficulty", None),
                "explanation": getattr(question, "explanation", None) if include_answer else None,
            })
            if include_answer:
                data["answer"] = getattr(question, "answer", None)
                data["correct_answer"] = getattr(question, "answer", None)
        return data

    async def _exam_dict(self, exam: Any, include_class: bool = True) -> dict:
        course = await CourseDAO.get_by_id(self.db, exam.course_id) if getattr(exam, "course_id", None) else None
        teacher = await TeacherDAO.get_by_id(self.db, exam.teacher_id) if getattr(exam, "teacher_id", None) else None
        teaching_class = None
        class_id = getattr(exam, "class_id", None)
        if include_class and class_id:
            teaching_class = await TeachingClassDAO.get_by_id(self.db, class_id)

        data = {
            "exam_id": getattr(exam, "exam_id", None),
            "title": getattr(exam, "title", None),
            "course_id": getattr(exam, "course_id", None),
            "class_id": class_id,
            "teacher_id": getattr(exam, "teacher_id", None),
            "duration_minutes": getattr(exam, "duration_minutes", None),
            "exam_type": getattr(exam, "exam_type", None),
            "start_time": self._dt(getattr(exam, "start_time", None)),
            "end_time": self._dt(getattr(exam, "end_time", None)),
            "status": getattr(exam, "status", None),
            "is_deleted": getattr(exam, "is_deleted", None),
            "created_at": self._dt(getattr(exam, "created_at", None)),
            "updated_at": self._dt(getattr(exam, "updated_at", None)),
            "course_name": getattr(course, "course_name", None) if course else None,
            "course_code": getattr(course, "course_code", None) if course else None,
            "teacher_name": getattr(teacher, "teacher_name", None) if teacher else None,
            "class_name": getattr(teaching_class, "class_name", None) if teaching_class else None,
            "semester": getattr(teaching_class, "semester", None) if teaching_class else None,
            "course": self._course_dict(course),
            "teacher": self._teacher_dict(teacher),
            "teaching_class": self._class_dict(teaching_class, course=course, teacher=teacher),
        }
        return data

    async def _submit_dict(self, submit: Any, include_detail: bool = False, include_answer: bool = False) -> dict:
        exam = await ExamDAO.get_by_id(self.db, submit.exam_id)
        student = await StudentDAO.get_by_id(self.db, submit.student_id)
        exam_data = await self._exam_dict(exam) if exam else None
        answers = getattr(submit, "answers_json", None) or []
        data = {
            "exam_submit_id": getattr(submit, "exam_submit_id", None),
            "exam_id": getattr(submit, "exam_id", None),
            "student_id": getattr(submit, "student_id", None),
            "student_no": getattr(student, "student_no", None) if student else None,
            "student_name": getattr(student, "student_name", None) if student else None,
            "submit_time": self._dt(getattr(submit, "submit_time", None)),
            "submitted_at": self._dt(getattr(submit, "submit_time", None)),
            "total_score": getattr(submit, "total_score", None),
            "teacher_comment": getattr(submit, "teacher_comment", None),
            "review_status": "已批改" if str(getattr(submit, "teacher_comment", "") or "").strip() else "待批改",
            "answers_json": answers,
            "exam": exam_data,
        }
        if exam_data:
            data.update({
                "title": exam_data.get("title"),
                "exam_title": exam_data.get("title"),
                "class_id": exam_data.get("class_id"),
                "class_name": exam_data.get("class_name"),
                "course_id": exam_data.get("course_id"),
                "course_name": exam_data.get("course_name"),
            })
        if include_detail and exam:
            answer_map = {}
            if isinstance(answers, dict):
                answer_map = {str(k): v for k, v in answers.items()}
            elif isinstance(answers, list):
                for item in answers:
                    if isinstance(item, dict) and item.get("question_id") is not None:
                        answer_map[str(item.get("question_id"))] = item
            question_rows = []
            for eq in await ExamQuestionDAO.get_by_exam(self.db, exam.exam_id):
                q = await QuestionDAO.get_by_id(self.db, eq.question_id)
                raw_answer = answer_map.get(str(eq.question_id), "")
                if isinstance(raw_answer, dict):
                    user_answer = raw_answer.get("answer", "")
                    is_correct = raw_answer.get("is_correct")
                    earned_score = raw_answer.get("score")
                else:
                    user_answer = raw_answer
                    correct = bool(q and str(user_answer).strip().upper() == str(getattr(q, "answer", "")).strip().upper())
                    is_correct = correct
                    earned_score = float(eq.score) if correct else 0.0
                qdata = self._question_dict(eq, q, include_answer=include_answer)
                qdata.update({
                    "user_answer": user_answer,
                    "is_correct": is_correct,
                    "earned_score": earned_score,
                })
                question_rows.append(qdata)
            data["answer_details"] = question_rows
        return data

    async def _get_student_for_user(self, user_id: int):
        student = await StudentDAO.get_by_user_id(self.db, user_id)
        if not student:
            raise ValueError("Student profile not found for current user")
        return student

    async def _get_teacher_for_user(self, user_id: int):
        teacher = await TeacherDAO.get_by_user_id(self.db, user_id)
        if not teacher:
            raise ValueError("Teacher profile not found for current user")
        return teacher

    async def list_exam_classes_for_user(self, user_id: int, role: str) -> list[dict]:
        """
        根据用户 ID 和角色获取考试相关的教学班列表。
        """
        if role == "student":
            student = await self._get_student_for_user(user_id)
            enrollments = await CourseEnrollmentDAO.get_by_student(self.db, student.student_id, status="enrolled")
            result = []
            for enrollment in enrollments:
                teaching_class = await TeachingClassDAO.get_by_id(self.db, enrollment.class_id)
                if teaching_class:
                    course = await CourseDAO.get_by_id(self.db, teaching_class.course_id)
                    teacher = await TeacherDAO.get_by_id(self.db, teaching_class.teacher_id)
                    result.append(self._class_dict(teaching_class, course=course, teacher=teacher))
            return result
        if role == "teacher":
            teacher = await self._get_teacher_for_user(user_id)
            classes = await TeachingClassDAO.get_by_teacher(self.db, teacher.teacher_id)
            result = []
            for teaching_class in classes:
                course = await CourseDAO.get_by_id(self.db, teaching_class.course_id)
                result.append(self._class_dict(teaching_class, course=course, teacher=teacher))
            return result
        classes = await TeachingClassDAO.get_all(self.db)
        result = []
        for teaching_class in classes:
            course = await CourseDAO.get_by_id(self.db, teaching_class.course_id)
            teacher = await TeacherDAO.get_by_id(self.db, teaching_class.teacher_id)
            result.append(self._class_dict(teaching_class, course=course, teacher=teacher))
        return result

    async def create_exam(
        self,
        title: str,
        class_id: int,
        teacher_id: int,
        course_id: int | None = None,
        duration_minutes: int = 60,
        exam_type: str = "quiz",
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        status: str = "draft",
    ) -> dict:
        """
        创建一个新的考试。
        """
        if not title.strip():
            raise ValueError("Exam title is required")
        if duration_minutes <= 0:
            raise ValueError("Duration minutes must be positive")
        if status not in {"draft", "published", "closed", "finished"}:
            raise ValueError("Invalid exam status")
        teaching_class = await TeachingClassDAO.get_by_id(self.db, class_id)
        if not teaching_class:
            raise ValueError("Teaching class not found")
        if teaching_class.teacher_id != teacher_id:
            raise ValueError("Current teacher does not own this teaching class")
        real_course_id = teaching_class.course_id
        if course_id is not None and int(course_id) != int(real_course_id):
            raise ValueError("course_id does not match selected teaching class")
        course = await CourseDAO.get_by_id(self.db, real_course_id)
        if not course:
            raise ValueError("Course not found")
        teacher = await TeacherDAO.get_by_id(self.db, teacher_id)
        if not teacher:
            raise ValueError("Teacher not found")
        exam = await ExamDAO.create_exam(
            self.db,
            title.strip(),
            real_course_id,
            teacher_id,
            class_id=class_id,
            duration_minutes=duration_minutes,
            exam_type=exam_type,
            start_time=start_time,
            end_time=end_time,
            status=status,
        )
        return await self._exam_dict(exam)

    async def create_exam_by_user(
        self,
        user_id: int,
        title: str,
        class_id: int,
        course_id: int | None = None,
        duration_minutes: int = 60,
        exam_type: str = "quiz",
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        status: str = "published",
    ) -> dict:
        """
        根据用户 ID 创建考试。
        """
        teacher = await self._get_teacher_for_user(user_id)
        return await self.create_exam(
            title,
            class_id,
            teacher.teacher_id,
            course_id=course_id,
            duration_minutes=duration_minutes,
            exam_type=exam_type,
            start_time=start_time,
            end_time=end_time,
            status=status,
        )

    async def list_exams_for_user(self, user_id: int, role: str, status: str | None = None) -> list[dict]:
        """
        根据用户 ID 和角色获取考试列表。
        """
        if role == "student":
            student = await self._get_student_for_user(user_id)
            enrollments = await CourseEnrollmentDAO.get_by_student(self.db, student.student_id, status="enrolled")
            class_ids = [item.class_id for item in enrollments]
            rows = await ExamDAO.get_by_class_ids(self.db, class_ids, status=status)
            if status is None:
                rows = [item for item in rows if item.status in {"published", "active", "ongoing"}]
        elif role == "teacher":
            teacher = await self._get_teacher_for_user(user_id)
            rows = await ExamDAO.get_by_teacher(self.db, teacher.teacher_id, status=status)
        else:
            rows = await ExamDAO.get_all(self.db, status=status)
        return [await self._exam_dict(exam) for exam in rows]

    async def list_exams(self, status: str | None = None) -> list[dict]:
        """
        获取所有考试列表，可按状态过滤。
        """
        rows = await ExamDAO.get_all(self.db, status=status)
        return [await self._exam_dict(exam) for exam in rows]

    async def get_exam(
        self,
        exam_id: int,
        include_questions: bool = False,
        include_answer: bool = False,
    ) -> dict:
        """
        根据考试 ID 获取考试信息。
        """
        exam = await ExamDAO.get_by_id(self.db, exam_id)
        if not exam:
            raise ValueError("Exam not found")
        data = await self._exam_dict(exam)
        if include_questions:
            data["questions"] = await self.list_exam_questions(exam_id, include_answer=include_answer)
        return data

    async def update_exam(self, exam_id: int, **kwargs) -> dict:
        """
        更新考试信息。
        """
        allowed = {"title", "course_id", "class_id", "teacher_id", "duration_minutes", "exam_type", "start_time", "end_time", "status"}
        data = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
        if data.get("duration_minutes") is not None and data["duration_minutes"] <= 0:
            raise ValueError("Duration minutes must be positive")
        if data.get("class_id") is not None:
            teaching_class = await TeachingClassDAO.get_by_id(self.db, data["class_id"])
            if not teaching_class:
                raise ValueError("Teaching class not found")
            data["course_id"] = teaching_class.course_id
        elif data.get("course_id") is not None and not await CourseDAO.get_by_id(self.db, data["course_id"]):
            raise ValueError("Course not found")
        if data.get("teacher_id") is not None and not await TeacherDAO.get_by_id(self.db, data["teacher_id"]):
            raise ValueError("Teacher not found")
        exam = await ExamDAO.update_exam(self.db, exam_id, **data)
        if not exam:
            raise ValueError("Exam not found")
        return await self.get_exam(exam.exam_id)

    async def delete_exam(self, exam_id: int) -> bool:
        """
        删除考试（软删除）。
        """
        ok = await ExamDAO.soft_delete(self.db, exam_id)
        if not ok:
            raise ValueError("Exam not found")
        return ok

    async def add_question(self, exam_id: int, question_id: int, score: float = 10, sort_order: int = 0) -> dict:
        """
        将题目添加到考试中。
        """
        if score <= 0:
            raise ValueError("Question score must be positive")
        if not await ExamDAO.get_by_id(self.db, exam_id):
            raise ValueError("Exam not found")
        if not await QuestionDAO.get_by_id(self.db, question_id):
            raise ValueError("Question not found")
        eq = await ExamQuestionDAO.add_question(self.db, exam_id, question_id, score, sort_order)
        question = await QuestionDAO.get_by_id(self.db, question_id)
        return self._question_dict(eq, question, include_answer=True)

    async def list_exam_questions(self, exam_id: int, include_answer: bool = False) -> list[dict]:
        """
        考试题目列表，可选择是否包含正确答案。
        """
        rows = await ExamQuestionDAO.get_by_exam(self.db, exam_id)
        result = []
        for eq in rows:
            q = await QuestionDAO.get_by_id(self.db, eq.question_id)
            result.append(self._question_dict(eq, q, include_answer=include_answer))
        return result

    async def remove_question(self, exam_id: int, question_id: int) -> bool:
        """
        从考试中移除题目。"""
        ok = await ExamQuestionDAO.remove_question(self.db, exam_id, question_id)
        if not ok:
            raise ValueError("Exam question not found")
        return ok

    async def _assert_student_can_take_exam(self, exam: Any, student: Any) -> None:
        """
        断言学生可以参加考试。
        """
        class_id = getattr(exam, "class_id", None)
        if not class_id:
            raise ValueError("Exam is not bound to a teaching class")
        ok = await CourseEnrollmentDAO.check_student_in_class(self.db, student.student_id, class_id)
        if not ok:
            raise ValueError("Current student is not enrolled in the teaching class for this exam")

    async def start_exam(self, exam_id: int, user_id: int | None = None) -> dict:
        """
        学生开始考试，返回考试信息和题目列表。
        """
        exam = await ExamDAO.get_by_id(self.db, exam_id)
        if not exam:
            raise ValueError("Exam not found")
        if exam.status not in {"published", "active", "ongoing"}:
            raise ValueError("Exam is not available")
        if user_id is not None:
            student = await self._get_student_for_user(user_id)
            await self._assert_student_can_take_exam(exam, student)
        return await self.get_exam(exam_id, include_questions=True, include_answer=False)

    @staticmethod
    def _normalize_answers(answers: dict[str, Any] | list[dict]) -> dict[str, str]:
        if isinstance(answers, dict):
            return {str(k): str(v).strip() for k, v in answers.items()}
        result = {}
        for item in answers or []:
            qid = item.get("question_id")
            answer = item.get("answer")
            if qid is not None:
                result[str(qid)] = "" if answer is None else str(answer).strip()
        return result

    async def submit_exam(self, exam_id: int, user_id: int, answers: dict[str, Any] | list[dict]) -> dict:
        """
        学生提交考试答案，计算得分并保存提交记录。
        """
        student = await self._get_student_for_user(user_id)
        exam = await ExamDAO.get_by_id(self.db, exam_id)
        if not exam:
            raise ValueError("Exam not found")
        await self._assert_student_can_take_exam(exam, student)
        normalized = self._normalize_answers(answers)
        exam_questions = await ExamQuestionDAO.get_by_exam(self.db, exam_id)
        total_score = 0.0
        answer_items = []
        for eq in exam_questions:
            q = await QuestionDAO.get_by_id(self.db, eq.question_id)
            user_answer = normalized.get(str(eq.question_id), "")
            correct_answer = str(getattr(q, "answer", "") or "").strip()
            correct = bool(q and user_answer.strip().upper() == correct_answer.upper())
            earned_score = float(eq.score) if correct else 0.0
            total_score += earned_score
            answer_items.append({
                "question_id": eq.question_id,
                "answer": user_answer,
                "is_correct": correct,
                "score": earned_score,
            })
        submit = await ExamSubmitDAO.create_submit(
            self.db,
            exam_id,
            student.student_id,
            total_score=total_score,
            answers_json=answer_items,
            submit_time=datetime.now(UTC),
        )
        return await self._submit_dict(submit, include_detail=True, include_answer=False)

    async def my_submissions(self, user_id: int) -> list[dict]:
        student = await self._get_student_for_user(user_id)
        rows = await ExamSubmitDAO.get_by_student(self.db, student.student_id)
        # 学生端“已提交试卷”需要看到自己的每题作答、得分和老师评语。
        # 不返回正确答案，避免和教师端权限混淆。
        return [await self._submit_dict(submit, include_detail=True, include_answer=False) for submit in rows]

    async def list_exam_submissions(self, exam_id: int, current_user_id: int, role: str) -> list[dict]:
        """
        列出考试的所有提交记录。
        """
        exam = await ExamDAO.get_by_id(self.db, exam_id)
        if not exam:
            raise ValueError("Exam not found")
        if role == "teacher":
            teacher = await self._get_teacher_for_user(current_user_id)
            if exam.teacher_id != teacher.teacher_id:
                raise ValueError("Current teacher does not own this exam")
        rows = await ExamSubmitDAO.get_by_exam(self.db, exam_id)
        return [await self._submit_dict(submit, include_detail=True, include_answer=True) for submit in rows]

    async def get_submission_detail(self, exam_submit_id: int, current_user_id: int, role: str) -> dict:
        """
        获取考试提交的详细信息。
        """
        submit = await ExamSubmitDAO.get_by_id(self.db, exam_submit_id)
        if not submit:
            raise ValueError("Exam submit not found")
        exam = await ExamDAO.get_by_id(self.db, submit.exam_id)
        if not exam:
            raise ValueError("Exam not found")
        if role == "teacher":
            teacher = await self._get_teacher_for_user(current_user_id)
            if exam.teacher_id != teacher.teacher_id:
                raise ValueError("Current teacher does not own this exam")
        elif role == "student":
            student = await self._get_student_for_user(current_user_id)
            if submit.student_id != student.student_id:
                raise ValueError("Cannot view another student's submission")
        return await self._submit_dict(submit, include_detail=True, include_answer=role in {"teacher", "admin"})

    async def grade_submit(
        self,
        exam_submit_id: int,
        total_score: float,
        teacher_comment: str | None = None,
        current_user_id: int | None = None,
        role: str = "teacher",
    ) -> dict:
        """
        老师分数和评语，批改学生提交的考试。
        """
        submit = await ExamSubmitDAO.get_by_id(self.db, exam_submit_id)
        if not submit:
            raise ValueError("Exam submit not found")
        exam = await ExamDAO.get_by_id(self.db, submit.exam_id)
        if not exam:
            raise ValueError("Exam not found")
        if role == "teacher" and current_user_id is not None:
            teacher = await self._get_teacher_for_user(current_user_id)
            if exam.teacher_id != teacher.teacher_id:
                raise ValueError("Current teacher does not own this exam")
        submit = await ExamSubmitDAO.grade_submit(self.db, exam_submit_id, total_score, teacher_comment)
        if not submit:
            raise ValueError("Exam submit not found")
        return await self._submit_dict(submit, include_detail=True, include_answer=True)
