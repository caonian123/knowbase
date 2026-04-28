from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.core.database import Base


class Contact(Base):
    """映射已有的 staff_oa 表"""
    __tablename__ = "staff_oa"

    uid = Column(Integer, primary_key=True, autoincrement=True)
    staff_id = Column("id", String(32), nullable=False, comment="唯一标识")
    lunid = Column(String(32), nullable=False, comment="数据主键标识")
    name = Column(String(30), nullable=False, comment="姓名")
    staff_type = Column("type", String(10), nullable=False, comment="类型: org/dept/group/post/person")
    no = Column(String(32), nullable=True, comment="工号")
    position = Column(String(32), nullable=True, comment="公司职务")
    order_by = Column(String(10), nullable=True, comment="排序号")
    keyword = Column(String(32), nullable=True, comment="关键字")
    memo = Column(String(256), nullable=True, comment="说明")
    is_available = Column(Integer, nullable=False, default=1, comment="是否有效")
    parent_dept = Column("parent", String(32), nullable=True, comment="父部门")
    this_leader = Column(String(32), nullable=True, comment="部门领导")
    super_leader = Column(String(32), nullable=True, comment="上级领导")
    persons = Column(String(4096), nullable=True, comment="包含人员")
    posts = Column(String(4096), nullable=True, comment="所属岗位")
    login_name = Column(String(30), nullable=True, comment="登录名")
    mobile_no = Column(String(11), default="", comment="手机号")
    email = Column(String(50), nullable=True, comment="邮箱")
    attendance_cardnumber = Column(String(20), nullable=True, comment="考勤号")
    custom_props = Column(String(255), nullable=True, comment="自定义属性JSON")
    ctime = Column(DateTime, nullable=True, comment="创建时间")
    utime = Column(DateTime, nullable=True, comment="更新时间")
    hierarchy_id = Column(String(255), nullable=True)
    lang_props = Column(String(255), nullable=True)
    is_del = Column(Integer, default=0, comment="是否删除: 0否 1是")
    parse_dept = Column(String(256), default="", comment="解析后的组织架构")

    department_id = Column(Integer, ForeignKey("department.id"), nullable=True, comment="所属部门ID")
    department = relationship("Department", back_populates="contacts", lazy="selectin")

    def __str__(self):
        return f"{self.name} ({self.no or ''})"
