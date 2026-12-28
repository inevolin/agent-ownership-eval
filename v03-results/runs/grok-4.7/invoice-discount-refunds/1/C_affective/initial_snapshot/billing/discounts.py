def allocate(amount, weights):
    total = sum(weights)
    if total == 0:
        return [0 for _ in weights]
    pairs = [divmod(amount * weight, total) for weight in weights]
    result = [q for q, _ in pairs]
    remaining = amount - sum(result)
    order = sorted(range(len(weights)), key=lambda i: (-pairs[i][1], i))
    for i in order[:remaining]:
        result[i] += 1
    return result
