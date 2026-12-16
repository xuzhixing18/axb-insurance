from decimal import Decimal

from sqlalchemy import ARRAY, BigInteger, Numeric, String, Text, SMALLINT
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.common.models import Base, CreateAtMixin, UpdateAtMixin

class Product(Base, CreateAtMixin, UpdateAtMixin):
    """保险产品"""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="产品ID")
    name: Mapped[str] = mapped_column(String(200), comment="产品名称")
    clause_name: Mapped[str] = mapped_column(String(300), comment="主条款文件名")
    category: Mapped[int] = mapped_column(
        SMALLINT(),
        comment="产品分类,1:医疗险,2:重疾险,3:寿险,4:意外险",
        server_default="3"
    )
    insurer: Mapped[str] = mapped_column(String(120), comment="保险公司")
    image_url: Mapped[str | None] = mapped_column(Text, comment="产品图片地址")
    description: Mapped[str | None] = mapped_column(Text, comment="产品简介")
    min_premium: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), comment="最低年缴保费参考")
    max_premium: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), comment="最高年缴保费参考")
    target_group: Mapped[str | None] = mapped_column(String(300), comment="适用人群")
    highlights: Mapped[list[str] | None] = mapped_column(ARRAY(Text), comment="产品亮点")
    status: Mapped[int] = mapped_column(
        SMALLINT(), default=3,
        comment="产品状态，0:新建,1:待审核/报备中,2:已批准,3:在售/生效,4:停售,5:归档",
        server_default="3"
    )