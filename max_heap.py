"""Собственная max-куча для выбора k наименьших пар (расстояние, строка)."""


class MaxHeap:
    def __init__(self):
        self.data = []

    def __len__(self):
        return len(self.data)

    def push(self, value):
        data = self.data
        data.append(value)
        i = len(data) - 1
        while i > 0:
            parent = (i - 1) // 2
            if data[parent] >= value:
                break
            data[i] = data[parent]
            i = parent
        data[i] = value

    def replace_max(self, value):
        data = self.data
        n = len(data)
        i = 0
        while 2 * i + 1 < n:
            child = 2 * i + 1
            if child + 1 < n and data[child + 1] > data[child]:
                child += 1
            if value >= data[child]:
                break
            data[i] = data[child]
            i = child
        data[i] = value

    def top(self):
        return self.data[0]


def k_smallest_heap(candidates, k):
    heap = MaxHeap()
    for item in candidates:
        if len(heap) < k:
            heap.push(item)
        elif item < heap.top():
            heap.replace_max(item)
    return sorted(heap.data)
