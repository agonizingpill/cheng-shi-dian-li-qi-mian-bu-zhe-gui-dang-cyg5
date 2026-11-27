"""旗面—折态簇的最优匹配（标准库实现，无第三方依赖）。

业务规则：
* 每个簇至多领一面旗，一面旗在一次领用里只配一个折态簇（二分匹配）；
* 能凑齐时，在所有完全匹配里挑样条到簇代表样总距离最短的一组；
* 凑不齐时，先保证配到最多的簇（基数最大），再在这些方案里总距离最短，
  未能配上的簇作为缺簇返回。

实现为矩形 Kuhn–Munkres（匈牙利）算法 O(n^3)：行固定为簇，列为可配旗面；
旗面不足时补统一大代价哑列，算法会优先占用真实旗面，落到哑列的簇即缺簇。
"""

# 哑列代价取足够大的常量：标准化欧氏距离现实中远小于该量级，
# 任何真实边都比它便宜，因此哑列只会在旗面确实不够时被迫使用。
_DUMMY = 1e9


def _hungarian(cost):
    """矩形匈牙利（行数 n <= 列数 m），返回每行选中的列下标，使总代价最小。

    经典 1-based 势标实现，参考公共领域的 e-olymp 模板改写。
    """
    n = len(cost)
    m = len(cost[0])
    u = [0.0] * (n + 1)
    v = [0.0] * (m + 1)
    p = [0] * (m + 1)      # p[j]：占用第 j 列的行（0 表示该列未占用）
    way = [0] * (m + 1)    # way[j]：增广路上一列
    for i in range(1, n + 1):
        p[0] = i
        minv = [float('inf')] * (m + 1)
        used = [False] * (m + 1)
        j0 = 0
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = float('inf')
            j1 = 0
            for j in range(1, m + 1):
                if not used[j]:
                    cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    row_to_col = [0] * n
    for j in range(1, m + 1):
        if p[j] != 0:
            row_to_col[p[j] - 1] = j - 1
    return row_to_col


def best_assignment(clusters, flags, distance):
    """返回 ``(assignments, missing)``。

    ``clusters``、``flags`` 为去重后的标识序列；``distance(flag, cluster)``
    返回有限的非负代价（旗面已在调用方过滤为可配，故边始终存在）。

    assignments: ``[(cluster, flag, cost), ...]``，按簇在入参中的顺序；
    missing:    未能配上旗的簇标识，保持入参顺序。
    """
    if not clusters:
        return [], []

    real = list(flags)
    # 补哑列，保证列数 >= 行数；哑列统一大代价，缺旗的簇被迫落到哑列。
    dummy_count = max(0, len(clusters) - len(real))
    columns = real + [None] * dummy_count
    cost = [[_DUMMY if flag is None else distance(flag, cluster)
             for flag in columns] for cluster in clusters]
    row_to_col = _hungarian(cost)

    assignments = []
    missing = []
    for row, cluster in enumerate(clusters):
        col = row_to_col[row]
        if col >= len(real):
            missing.append(cluster)
        else:
            assignments.append((cluster, real[col], cost[row][col]))
    return assignments, missing
