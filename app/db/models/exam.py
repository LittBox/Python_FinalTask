from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Exam(Base):
    """
    考试表。

    业务规则：考试发布到一个教学班 class_id。
    - teacher 创建考试时选择教学班。
    - student 只能看到自己已选教学班发布的考试。
    - teacher 只能管理自己教学班发布的考试。
    """

    __tablename__ = "exams"

    exam_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)

    # 课程 ID 保留，方便兼容旧数据和列表展示；创建时会由 class_id 对应教学班自动确定。
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.course_id"), nullable=False)

    # 新增：考试发布到的教学班。为了兼容旧库，数据库列由 DAO 运行时自动补齐。
    class_id: Mapped[int | None] = mapped_column(ForeignKey("teaching_classes.class_id"), nullable=True)

    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.teacher_id"), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    exam_type: Mapped[str] = mapped_column(String(30), nullable=False, default="quiz")
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    is_deleted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    course = relationship("Course", back_populates="exams")
    teacher = relationship("Teacher", back_populates="exams")
    exam_questions = relationship("ExamQuestion", back_populates="exam")
    exam_submits = relationship("ExamSubmit", back_populates="exam")

    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="ck_exam_duration_positive"),
        CheckConstraint("status IN ('draft', 'published', 'closed', 'finished')", name="ck_exam_status"),
    )


class ExamQuestion(Base):
    """考试题目关联表。"""

    __tablename__ = "exam_questions"

    exam_question_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.exam_id"), nullable=False)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.question_id"), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False, default=10)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    exam = relationship("Exam", back_populates="exam_questions")
    question = relationship("Question", back_populates="exam_questions")

    __table_args__ = (
        UniqueConstraint("exam_id", "question_id", name="uq_exam_question"),
    )


class ExamSubmit(Base):
    """考试提交表。"""

    __tablename__ = "exam_submits"

    exam_submit_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.exam_id"), nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.student_id"), nullable=False)
    submit_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    total_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    teacher_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    answers_json: Mapped[list | dict | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    exam = relationship("Exam", back_populates="exam_submits")
    student = relationship("Student", back_populates="exam_submits")

    __table_args__ = (
        UniqueConstraint("exam_id", "student_id", name="uq_exam_submit_student"),
    )
