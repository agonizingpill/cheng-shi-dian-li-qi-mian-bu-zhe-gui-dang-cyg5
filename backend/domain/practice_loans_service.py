from sqlalchemy import select

from core.records import get, insert, need, scan
from domain.crease_features import euclidean, standardize
from domain.crease_samples_model import crease_samples
from domain.flag_archive_model import flag_archive
from domain.fold_exemplars_model import fold_exemplars
from domain.matching import best_assignment
from domain.practice_loans_model import practice_loan_items, practice_loans


def load_loan(conn, code):
    row = conn.execute(select(practice_loans).where(practice_loans.c.code == code)) \
        .mappings().first()
    if row is None:
        return None
    loan = dict(row)
    loan['missing_clusters'] = [x for x in loan['missing_clusters'].split(',') if x]
    loan['items'] = [dict(item) for item in conn.execute(
        select(practice_loan_items)
        .where(practice_loan_items.c.loan == code)
        .order_by(practice_loan_items.c.cluster_exemplar)).mappings()]
    return loan


def _flag_distance(signed_by_flag, vectors):
    """一面旗到一个簇：取该旗已签认样条中离代表样最近的一条。"""
    def distance(flag, exemplar):
        target = vectors[exemplar]
        return min(euclidean(vectors[sample], target)
                   for sample in signed_by_flag[flag])
    return distance


def allocate_practice_loan(conn, user, data):
    # 领样重试不新增领用单：同编号直接回放原单（无论成功或缺旗）。
    existing = load_loan(conn, code=data.code)
    if existing is not None:
        return existing

    clusters = list(dict.fromkeys(data.clusters))
    need(len(clusters) == len(data.clusters) and clusters, '簇清单为空或存在重复折态簇')
    for exemplar in clusters:
        guide = conn.execute(
            select(fold_exemplars).where(fold_exemplars.c.example == exemplar)).mappings().first()
        need(guide is not None, f'代表样 {exemplar} 不在折态簇册中')
        need(conn.execute(select(crease_samples.c.code)
                          .where(crease_samples.c.code == exemplar)).scalar_one_or_none() is not None,
             f'代表样 {exemplar} 缺少签认样条')

    signed = [row for row in scan(conn, crease_samples) if row['signed']]
    vectors = standardize(signed)
    signed_by_flag = {}
    for row in signed:
        signed_by_flag.setdefault(row['flag'], []).append(row['code'])

    # 先按编号有序锁定全部旗面：两个并单在此串行，后到者能看到先到者翻成
    # displayed=True 的占用结果，从而只在原簇里用余下的旗重配，不会撞旗。
    all_flags = [dict(row) for row in conn.execute(
        select(flag_archive).order_by(flag_archive.c.code).with_for_update()).mappings()]
    # 礼藏原件、仪典借出（含已被其他领用单占用）的旗跳过；无签认样条的旗也无法配距离。
    available = {}
    for flag in all_flags:
        if flag['heritage'] or flag['displayed'] or flag['code'] not in signed_by_flag:
            continue
        available[flag['code']] = flag
    distance = _flag_distance(signed_by_flag, vectors)
    assignments, missing = best_assignment(clusters, list(available), distance)

    matched = len(assignments)
    total_distance = round(sum(item[2] for item in assignments), 6) or None
    loan = insert(conn, practice_loans,
                  code=data.code,
                  status='allocated' if not missing else 'shortage',
                  cluster_count=len(clusters),
                  matched_count=matched,
                  total_distance=total_distance,
                  missing_clusters=','.join(missing))
    if missing:
        # 凑不齐：整单不占旗，不写明细、不翻转任何旗面状态。
        loan['missing_clusters'] = missing
        loan['items'] = []
        return loan

    for cluster, flag_code, cost in assignments:
        insert(conn, practice_loan_items,
               loan=data.code, cluster_exemplar=cluster,
               flag=flag_code, distance=round(cost, 6))
        # 占用旗面：displayed=True 即“借出中”，后续撞旗的请求在过滤时自然跳过它。
        conn.execute(flag_archive.update()
                     .where(flag_archive.c.code == flag_code)
                     .values(displayed=True))
    loan['missing_clusters'] = []
    loan['items'] = [dict(row) for row in conn.execute(
        select(practice_loan_items).where(practice_loan_items.c.loan == data.code)
        .order_by(practice_loan_items.c.cluster_exemplar)).mappings()]
    return loan


def return_practice_flag(conn, user, data):
    item = conn.execute(
        select(practice_loan_items)
        .where(practice_loan_items.c.loan == data.loan)
        .where(practice_loan_items.c.flag == data.flag)).mappings().first()
    need(item is not None, '该旗面不在此练折领用单的配旗明细中')
    flag = get(conn, flag_archive, data.flag, lock=True)
    need(flag['displayed'], '旗面已归还，无需重复签收')
    conn.execute(flag_archive.update()
                 .where(flag_archive.c.code == data.flag).values(displayed=False))
    # 归还后删除占用明细：旗面回到可分池，原领用单保留台账但不再持有该旗。
    conn.execute(practice_loan_items.delete()
                 .where(practice_loan_items.c.loan == data.loan)
                 .where(practice_loan_items.c.flag == data.flag))
    return get(conn, flag_archive, data.flag)
