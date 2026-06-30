from sqlalchemy import Column, Integer, Float, ForeignKey, UniqueConstraint

from app.db.database import Base


class ExamQuestion(Base):
    """
    考试题目关联表模型类，表示考试和题目之间的多对多关系。
    每条记录表示一个考试包含的题目及其相关信息。
    """
    __tablename__ = "exam_questions"

    exam_question_id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.exam_id"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.question_id"), nullable=False, index=True)
    score = Column(Float, nullable=False, default=10)
    sort_order = Column(Integer, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("exam_id", "question_id", name="uq_exam_question"),
    )
