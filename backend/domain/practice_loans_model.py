from sqlalchemy import Boolean, CheckConstraint, Column, Float, ForeignKey, Integer, String, Table

from core.db import metadata


# 替班练折领用单：一次工作台提交一行；凑不齐也留单（整单不占旗，status=shortage）。
practice_loans = Table('practice_loans', metadata,
    Column('code', String(64), primary_key=True),
    Column('status', String(16), nullable=False),
    Column('cluster_count', Integer, nullable=False),
    Column('matched_count', Integer, nullable=False),
    Column('total_distance', Float, nullable=True),
    Column('missing_clusters', String(640), nullable=False, server_default=''),
    CheckConstraint("status IN ('allocated', 'shortage')"),
    CheckConstraint('cluster_count >= 0'),
    CheckConstraint('matched_count >= 0 AND matched_count <= cluster_count'),
)


# 分簇配旗明细：每簇一行，一面旗在同一单内只配一种折态（簇即折态）。
practice_loan_items = Table('practice_loan_items', metadata,
    Column('loan', String(64), ForeignKey('practice_loans.code'), primary_key=True),
    Column('cluster_exemplar', String(160), ForeignKey('crease_samples.code'), primary_key=True),
    Column('flag', String(160), ForeignKey('flag_archive.code'), nullable=False),
    Column('distance', Float, nullable=False),
    CheckConstraint('distance >= 0'),
)
