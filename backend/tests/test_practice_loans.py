import os
import sys
import unittest
from types import ModuleType, SimpleNamespace

# 在导入应用代码前准备好环境变量与 Redis 桩，保证零外部依赖可跑。
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:')
os.environ.setdefault('REDIS_URL', 'redis://stub:6379/0')
os.environ.setdefault('JWT_SECRET', 'test-secret')

_redis_stub = ModuleType('redis')
_redis_stub.Redis = type('Redis', (), {'from_url': staticmethod(lambda *a, **k: SimpleNamespace(
    ping=lambda: True, set=lambda *a, **k: None, get=lambda *a, **k: None,
    rpush=lambda *a, **k: None, pipeline=lambda: SimpleNamespace(
        __enter__=lambda s: s, __exit__=lambda *a: False,
        set=lambda *a, **k: s, rpush=lambda *a, **k: s, execute=lambda s: None)))})
sys.modules.setdefault('redis', _redis_stub)


class HTTPException(Exception):
    def __init__(self, status_code, detail):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


_fastapi_stub = ModuleType('fastapi')
_fastapi_stub.HTTPException = HTTPException
sys.modules.setdefault('fastapi', _fastapi_stub)

# 离线环境无 SQLAlchemy 时注入最小内存桩；真实环境仍走 requirements 里的包。
try:
    import sqlalchemy  # noqa: F401
except ImportError:
    stub = ModuleType('sqlalchemy')
    from tests import _sa_stub
    for name in ('Table', 'Column', 'ForeignKey', 'MetaData', 'create_engine', 'select',
                 'Boolean', 'CheckConstraint', 'Float', 'Integer', 'JSON', 'String'):
        setattr(stub, name, getattr(_sa_stub, name))
    sys.modules['sqlalchemy'] = stub

from core.db import engine, metadata
from domain import practice_loans_service as service
from domain import practice_loans_service as service
from domain.crease_samples_model import crease_samples
from domain.flag_archive_model import flag_archive
from domain.fold_exemplars_model import fold_exemplars
from domain.practice_loans_model import practice_loan_items, practice_loans

USER = {'sub': 'operator@demo.test', 'role': 'operator'}
REVIEWER = {'sub': 'reviewer@demo.test', 'role': 'reviewer'}


class PracticeLoanServiceTests(unittest.TestCase):
    def setUp(self):
        metadata.clear()
        metadata.create_all(engine)
        with engine.begin() as conn:
            for code, heritage, displayed in [
                ('FLAG-A1', True, False),    # 礼藏原件，跳过
                ('FLAG-B2', False, False),   # 普通在库
                ('FLAG-C3', False, True),    # 仪典借出，跳过
                ('FLAG-D4', False, False),   # 普通在库
                ('FLAG-E5', False, False),   # 普通在库但无签认样条
            ]:
                conn.execute(flag_archive.insert().values(
                    code=code, material='棉', heritage=heritage, displayed=displayed))
            samples = [
                ('CK-B2-1', 'FLAG-B2', 3.1, 10.0, 5),
                ('CK-B2-2', 'FLAG-B2', 3.3, 10.2, 5),
                ('CK-D4-1', 'FLAG-D4', 5.0, 16.0, 8),
                ('CK-C3-1', 'FLAG-C3', 1.2, 4.0, 2),
                ('EX-1', 'FLAG-B2', 3.2, 10.1, 5),    # 簇1代表样（贴近 B2）
                ('EX-2', 'FLAG-D4', 4.9, 15.8, 7),    # 簇2代表样（贴近 D4，略有偏移）
            ]
            for code, flag, depth, width, lines in samples:
                conn.execute(crease_samples.insert().values(
                    code=code, flag=flag, depth=depth, width=width, lines=lines, signed=True))
            conn.execute(fold_exemplars.insert().values(
                code='REF-1', sample='CK-B2-1', example='EX-1', group_size=4, token='t1'))
            conn.execute(fold_exemplars.insert().values(
                code='REF-2', sample='CK-D4-1', example='EX-2', group_size=4, token='t2'))

    def _conn(self):
        return engine.begin()

    def test_allocate_skips_heritage_displayed_and_unsigned(self):
        with self._conn() as conn:
            loan = service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-1', clusters=['EX-1', 'EX-2']))
        self.assertEqual(loan['status'], 'allocated')
        used = {item['cluster_exemplar']: item['flag'] for item in loan['items']}
        self.assertEqual(used['EX-1'], 'FLAG-B2')
        self.assertEqual(used['EX-2'], 'FLAG-D4')
        with self._conn() as conn:
            states = {r['code']: r['displayed'] for r in conn.execute(flag_archive.select()).mappings()}
        self.assertTrue(states['FLAG-B2'] and states['FLAG-D4'])
        self.assertFalse(states['FLAG-A1'] and states['FLAG-E5'])

    def test_one_flag_one_fold_state_and_min_distance(self):
        with self._conn() as conn:
            loan = service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-2', clusters=['EX-1', 'EX-2']))
        flags = [item['flag'] for item in loan['items']]
        self.assertEqual(len(flags), len(set(flags)))
        # B2 样条贴近 EX-1、D4 样条贴近 EX-2，最小总距离匹配即如此配对。
        by_cluster = {item['cluster_exemplar']: item for item in loan['items']}
        self.assertEqual(by_cluster['EX-1']['flag'], 'FLAG-B2')
        self.assertEqual(by_cluster['EX-2']['flag'], 'FLAG-D4')
        self.assertGreaterEqual(by_cluster['EX-1']['distance'], 0.0)

    def test_concurrent_second_loan_reassigns_with_remaining_flags(self):
        with self._conn() as conn:
            first = service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-A', clusters=['EX-1']))
            self.assertEqual(first['status'], 'allocated')
            # 同事务视角下 B2 已占；第二单只能用余下在库旗。
            second = service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-B', clusters=['EX-1', 'EX-2']))
        # 可配旗只剩 D4 一面（A1 礼藏、C3 借出、E5 无样条），故只能配一簇。
        self.assertEqual(second['status'], 'shortage')
        self.assertEqual(second['matched_count'], 1)
        self.assertEqual(len(second['missing_clusters']), 1)
        self.assertEqual(second['items'], [])          # 凑不齐整单不占旗

    def test_shortage_occupies_no_flags(self):
        with self._conn() as conn:
            service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-X', clusters=['EX-1', 'EX-2']))
            shortage = service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-Y', clusters=['EX-1', 'EX-2']))
            items = conn.execute(practice_loan_items.select()
                                 .where(practice_loan_items.c.loan == 'LOAN-Y')).mappings().all()
        self.assertEqual(shortage['status'], 'shortage')
        self.assertEqual(items, [])
        self.assertEqual(shortage['total_distance'], None)

    def test_retry_same_code_returns_same_loan_without_duplicate(self):
        with self._conn() as conn:
            first = service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-R', clusters=['EX-1']))
            second = service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-R', clusters=['EX-1']))
            count = conn.execute(practice_loans.select()).mappings().all()
        self.assertEqual(first['code'], second['code'])
        self.assertEqual(len(count), 1)

    def test_return_then_flag_reallocatable(self):
        with self._conn() as conn:
            service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-G', clusters=['EX-1', 'EX-2']))
            flag = service.return_practice_flag(
                conn, REVIEWER, SimpleNamespace(loan='LOAN-G', flag='FLAG-B2'))
            self.assertFalse(flag['displayed'])
            again = service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-H', clusters=['EX-1']))
        self.assertEqual(again['status'], 'allocated')
        self.assertEqual(again['items'][0]['flag'], 'FLAG-B2')

    def test_unknown_cluster_rejected(self):
        with self._conn() as conn, self.assertRaises(HTTPException) as ctx:
            service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-Z', clusters=['NO-SUCH']))
        self.assertEqual(ctx.exception.status_code, 409)

    def test_duplicate_clusters_rejected(self):
        with self._conn() as conn, self.assertRaises(HTTPException):
            service.allocate_practice_loan(
                conn, USER, SimpleNamespace(code='LOAN-D', clusters=['EX-1', 'EX-1']))


if __name__ == '__main__':
    unittest.main()
