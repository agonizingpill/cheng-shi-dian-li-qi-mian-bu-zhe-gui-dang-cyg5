"""折痕样条的标准化与欧氏距离，口径与 domain.learning 保持一致。

代表样簇由 AffinityPropagation 在 (depth, width, lines) 标准化空间生成，
因此练折配旗同样在该标准化空间度量“样条到簇代表样”的距离。
"""

FEATURES = ('depth', 'width', 'lines')


def standardize(rows):
    """对样条行做 z-score 标准化，返回 {样条号: 三维向量}。

    纯标准库实现，避免在请求链路上引入额外依赖；与 sklearn.StandardScaler
    采用相同的总体标准差口径（ddof=0）。
    """
    values = [[float(row[key]) for key in FEATURES] for row in rows]
    dim = len(FEATURES)
    means = [sum(vector[k] for vector in values) / len(values) for k in range(dim)]
    scales = []
    for k in range(dim):
        variance = sum((vector[k] - means[k]) ** 2 for vector in values) / len(values)
        scales.append(variance ** 0.5)
    return {
        row['code']: [
            (float(row[key]) - means[k]) / scales[k] if scales[k] else 0.0
            for k, key in enumerate(FEATURES)
        ]
        for row in rows
    }


def euclidean(left, right):
    return sum((a - b) ** 2 for a, b in zip(left, right)) ** 0.5
