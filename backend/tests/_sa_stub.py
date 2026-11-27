"""最小 SQLAlchemy 内存桩：仅用于离线环境跑服务层 unittest。

生产环境使用 requirements.txt 中的真实 SQLAlchemy；本桩只在第三方库缺失时
由测试模块注入 sys.modules，实现服务实际用到的极小接口：
Table / Column / 类型 / MetaData.create_all / select / insert / update / delete，
映射到进程内的字典表，支持主键、外键校验（仅存在性）与 with_for_update 空操作。
"""

from types import SimpleNamespace


class _Column:
    def __init__(self, name, fk=None, **kwargs):
        self.name = name
        self.fk = fk
        self.kwargs = kwargs


def Column(*args, **kwargs):  # noqa: N802 - 对齐 SQLAlchemy 命名
    name = kwargs.pop('name', args[0] if args and isinstance(args[0], str) else None)
    fk = next((arg.target for arg in args if isinstance(arg, ForeignKey)), None)
    return _Column(name, fk=fk, **kwargs)


class ForeignKey:
    def __init__(self, target):
        self.target = target


class _Table:
    def __init__(self, name, metadata, *columns, **_):
        self.name = name
        self.columns = [col for col in columns if isinstance(col, _Column)]
        self.c = SimpleNamespace(**{col.name: _Col(self, col.name) for col in self.columns})
        self.pk = next(col.name for col in columns if col.kwargs.get('primary_key'))
        metadata.tables[name] = self

    def select(self):
        return Select(self)

    def insert(self):
        return Insert(self)

    def update(self):
        return Update(self)

    def delete(self):
        return Delete(self)


def Table(name, metadata, *columns, **kwargs):  # noqa: N802
    return _Table(name, metadata, *columns, **kwargs)


class _Col:
    def __init__(self, table, name):
        self.table = table
        self.name = name

    def __eq__(self, value):
        return ('eq', self.table.name, self.name, value)


class _Store:
    data = {}


class MetaData:
    def __init__(self):
        self.tables = {}

    def clear(self):
        _Store.data.clear()

    def create_all(self, engine):  # noqa: ARG002
        for name in self.tables:
            _Store.data.setdefault(name, [])


class _Clause:
    def __init__(self, table):
        self.table = table
        self.filters = []
        self.order = None
        self.lock = False

    def where(self, *conds):
        self.filters.extend(conds)
        return self

    def order_by(self, col):
        self.order = col.name
        return self

    def with_for_update(self):
        self.lock = True
        return self

    def _rows(self):
        rows = [dict(r) for r in _Store.data.get(self.table.name, [])]
        for _, _, col, value in self.filters:
            rows = [r for r in rows if r[col] == value]
        if self.order:
            rows.sort(key=lambda r: r[self.order])
        return rows


class Select(_Clause):
    pass


def select(*targets):
    table = targets[0].table if isinstance(targets[0], _Col) else targets[0]
    return Select(table)


class Insert:
    def __init__(self, table):
        self.table = table
        self.values_ = None

    def values(self, **data):
        self.values_ = data
        return self


class Update(_Clause):
    def values(self, **data):
        self._values = data
        return self


class Delete(_Clause):
    pass


class _Mappings:
    def __init__(self, rows):
        self._rows = rows

    def __iter__(self):
        return iter(dict(r) for r in self._rows)

    def all(self):
        return [dict(r) for r in self._rows]

    def first(self):
        return dict(self._rows[0]) if self._rows else None


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return _Mappings(self._rows)

    def scalar_one_or_none(self):
        return self._rows[0][next(iter(self._rows[0]))] if self._rows else None

    def scalar(self):
        return self.scalar_one_or_none()


class _Engine:
    def begin(self):
        conn = _Connection()
        return _Ctx(conn)


class _Ctx:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, *exc):
        return False


class _Connection:
    def execute(self, stmt):
        if isinstance(stmt, Select):
            return _Result(stmt._rows())
        if isinstance(stmt, Insert):
            table = stmt.table
            for col in table.columns:
                if col.fk:
                    ref_table, ref_col = col.fk.split('.')
                    target = next((r for r in _Store.data[ref_table]
                                   if r[ref_col] == stmt.values_[col.name]), None)
                    if target is None:
                        raise RuntimeError(f'外键校验失败: {col.name}={stmt.values_[col.name]}')
            _Store.data[table.name].append(dict(stmt.values_))
            return _Result([])
        if isinstance(stmt, Update):
            for row in stmt._rows():
                _Store.data[stmt.table.name][_Store.data[stmt.table.name].index(row)] \
                    .update(stmt._values)
            return _Result([])
        if isinstance(stmt, Delete):
            keep = [r for r in _Store.data[stmt.table.name] if r not in stmt._rows()]
            _Store.data[stmt.table.name] = keep
            return _Result([])
        raise RuntimeError(f'未支持的语句 {type(stmt)}')


def create_engine(url, **_kwargs):  # noqa: ARG001
    return _Engine()


# 类型与约束在桩中均为空标记。
class _Marker:
    def __call__(self, *args, **kwargs):
        return self


for _name in ('Boolean', 'CheckConstraint', 'Float', 'Integer', 'JSON', 'String'):
    globals()[_name] = _Marker()
