"""Хеш-таблица на цепочках из ДЗ1, адаптированная для лабораторной Р3."""
from typing import Callable, Optional

MASK64 = (1 << 64) - 1


def poly_hash_64(key: bytes) -> int:
    """Полиномиальная хеш-функция варианта 1: основание 31, mod 2**64."""
    h = 0
    for b in key:
        h = (h * 31 + b) & MASK64
    return h


class _ChainNode:
    __slots__ = ('key', 'value', 'next')

    def __init__(self, key: bytes, value: int, next_node=None):
        self.key = key
        self.value = value
        self.next = next_node


class ChainingHashTable:
    """Схема цепочек, порог заполнения 0.75, удвоение ёмкости."""
    def __init__(self, hash_func: Callable[[bytes], int] = poly_hash_64,
                 initial_capacity: int = 16, max_load_factor: float = 0.75):
        self._hash_func = hash_func
        self._capacity = max(1, initial_capacity)
        self._max_load = max_load_factor
        self._buckets = [None] * self._capacity
        self._size = 0
        self.resize_count = 0

    def _bucket_index(self, key: bytes) -> int:
        return self._hash_func(key) % self._capacity

    def _resize(self) -> None:
        old_buckets = self._buckets
        self._capacity *= 2
        self.resize_count += 1
        self._buckets = [None] * self._capacity
        for head in old_buckets:
            curr = head
            while curr is not None:
                nxt = curr.next
                idx = self._bucket_index(curr.key)
                curr.next = self._buckets[idx]
                self._buckets[idx] = curr
                curr = nxt

    def insert(self, key: bytes, value: int) -> bool:
        idx = self._bucket_index(key)
        curr = self._buckets[idx]
        while curr is not None:
            if curr.key == key:
                curr.value = value
                return False
            curr = curr.next
        if self._size >= self._capacity * self._max_load:
            self._resize()
            idx = self._bucket_index(key)
        self._buckets[idx] = _ChainNode(key, value, self._buckets[idx])
        self._size += 1
        return True

    def find(self, key: bytes) -> Optional[int]:
        curr = self._buckets[self._bucket_index(key)]
        while curr is not None:
            if curr.key == key:
                return curr.value
            curr = curr.next
        return None

    def erase(self, key: bytes) -> bool:
        idx = self._bucket_index(key)
        curr = self._buckets[idx]
        prev = None
        while curr is not None:
            if curr.key == key:
                if prev is None:
                    self._buckets[idx] = curr.next
                else:
                    prev.next = curr.next
                self._size -= 1
                return True
            prev = curr
            curr = curr.next
        return False

    def size(self) -> int:
        return self._size
