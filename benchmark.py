import argparse
import csv
import math
import random
import statistics
import time
from pathlib import Path

from solution import choose

METHODS = ("sort", "heap", "select")
METHOD_RU = {"sort": "Полная сортировка", "heap": "Куча размера k", "select": "Быстрый выбор"}
SEED = 14668


def make_candidates(n, seed):
    """Пары (расстояние, номер строки), с повторяющимися расстояниями."""
    rng = random.Random(seed)
    candidates = [(rng.randrange(max(2, n // 8)), i + 3) for i in range(n)]
    rng.shuffle(candidates)
    return candidates


def growth(n, k, method):
    if method == "sort":
        return n * math.log2(max(2, n))
    if method == "heap":        
        return n * math.log2(max(2, k))
    return n + k * math.log2(max(2, k))


def measure(candidates, k, method, repeats, warmups):
    expected = sorted(candidates)[:k]
    for _ in range(warmups):
        result = choose(candidates, k, method)
        if result != expected:
            raise RuntimeError(f"Неверный результат: {method}, n={len(candidates)}, k={k}")
    samples = []
    for _ in range(repeats):
        t0 = time.perf_counter_ns()
        result = choose(candidates, k, method)
        t1 = time.perf_counter_ns()
        if result != expected:
            raise RuntimeError(f"Неверный результат: {method}, n={len(candidates)}, k={k}")
        samples.append((t1 - t0) / 1_000_000)
    return samples


def format_table(headers, rows):
    strings = [list(map(str, headers))] + [list(map(str, row)) for row in rows]
    widths = [max(len(row[i]) for row in strings) for i in range(len(headers))]
    def line(row):
        return " | ".join(str(col).ljust(widths[i]) for i, col in enumerate(row))
    return "\n".join([line(strings[0]), "-+-".join("-" * w for w in widths)] + [line(r) for r in strings[1:]])


def write_csv(path, headers, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(headers)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Замеры алгоритмов sort/heap/select для отчёта Р3")
    parser.add_argument("--sizes", nargs="+", type=int, default=[1000, 2000, 4000, 8000, 16000, 32000])
    parser.add_argument("--repeats", type=int, default=7)
    parser.add_argument("--warmups", type=int, default=1)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out", default="benchmark_results")
    parser.add_argument("--save", action="store_true", help="Также сохранить CSV/TXT")
    args = parser.parse_args()
    if any(n < 1 for n in args.sizes) or args.repeats < 1 or args.warmups < 0:
        parser.error("Размеры и число повторов должны быть положительными")
    output = Path(args.out)
    if args.save:
        output.mkdir(parents=True, exist_ok=True)
    report = ["БЕНЧМАРК Р3 — выбор k ближайших", "Часы: time.perf_counter_ns(); единицы: мс", "Отдельный замер каждого вызова choose(); создание кандидатов не включено", f"Seed: {args.seed}; повторов: {args.repeats}; прогревов: {args.warmups}", "Каждый метод проверяется по эталону sorted(candidates)[:k].", "", ""]
    raw_rows = []
    result_rows = []
    normalized_rows = []

    print("\n".join(report), flush=True)
    for scenario in ("k=10", "k=n/10"):
        report.append("=" * 76)
        report.append(f"СЦЕНАРИЙ: {scenario}")
        report.append("=" * 76)
        table_rows = []
        norm_table_rows = []
        for n in args.sizes:
            candidates = make_candidates(n, args.seed + n)
            k = min(n, 10) if scenario == "k=10" else max(1, n // 10)
            for method in METHODS:
                times = measure(candidates, k, method, args.repeats, args.warmups)
                median = statistics.median(times)
                minimum, maximum = min(times), max(times)
                factor = growth(n, k, method)
                norm = median / factor
                result_rows.append([scenario, n, k, method, f"{median:.6f}", f"{minimum:.6f}", f"{maximum:.6f}"])
                normalized_rows.append([scenario, n, k, method, f"{median:.6f}", f"{factor:.4f}", f"{norm:.10f}"])
                table_rows.append([n, k, METHOD_RU[method], f"{median:.4f}", f"{minimum:.4f}", f"{maximum:.4f}"])
                norm_table_rows.append([n, k, METHOD_RU[method], f"{median:.4f}", f"{factor:.2f}", f"{norm:.9f}"])
                for idx, elapsed in enumerate(times, 1):
                    raw_rows.append([scenario, n, k, method, idx, f"{elapsed:.6f}"])
            print(f"{scenario}: n={n} готово", flush=True)
        report.append("Таблица 4.2 — медиана, минимум и максимум времени выбора:")
        report.append(format_table(["n", "k", "Метод", "Медиана, мс", "Мин, мс", "Макс, мс"], table_rows))
        report.append("")
        report.append("Таблица 4.4 — проверка гипотезы роста (t/f):")
        report.append("f_sort=n*log2(n), f_heap=n*log2(max(2,k)), f_select=n+k*log2(max(2,k))")
        report.append(format_table(["n", "k", "Метод", "t(n), мс", "f(n)", "t(n)/f(n)"], norm_table_rows))
        report.append("\n")
        print("\n".join(report[-10:]), flush=True)

    report.append("=" * 76)
    report.append("Раздел 5.3 — сравнение обычного и обратного порядка кандидатов")
    report.append("Это проверка устойчивости алгоритмов выбора, а не всех этапов фильтра.")
    worst_rows = []
    for n in args.sizes:
        if n < 2:
            continue
        base = make_candidates(n, args.seed + n)
        reverse = sorted(base, reverse=True)
        k = min(n, 10)
        for method in METHODS:
            normal_ms = statistics.median(measure(base, k, method, args.repeats, args.warmups))
            reverse_ms = statistics.median(measure(reverse, k, method, args.repeats, args.warmups))
            ratio = reverse_ms / normal_ms if normal_ms else float('nan')
            worst_rows.append([n, k, method, f"{normal_ms:.6f}", f"{reverse_ms:.6f}", f"{ratio:.4f}"])
        print(f"Обратный порядок: n={n} готово", flush=True)
    report.append(format_table(["n", "k", "Метод", "Обычный, мс", "Обратный, мс", "Отношение"], worst_rows))
    report.append("\nПримечание: реальные значения относятся к компьютеру, на котором запущен benchmark.py.")
    report.append("Данные подходят для двух графиков раздела 4 (сценарии k=10 и k=n/10).")

    if args.save:
        write_csv(output / "summary.csv", ["scenario", "n", "k", "method", "median_ms", "min_ms", "max_ms"], result_rows)
        write_csv(output / "raw.csv", ["scenario", "n", "k", "method", "repeat", "time_ms"], raw_rows)
        write_csv(output / "normalized.csv", ["scenario", "n", "k", "method", "median_ms", "f_n", "t_over_f"], normalized_rows)
        write_csv(output / "reverse_sorted.csv", ["n", "k", "method", "normal_ms", "reverse_ms", "ratio"], worst_rows)
    text = "\n".join(report) + "\n"
    if args.save:
        (output / "tables_for_report.txt").write_text(text, encoding="utf-8-sig")
    print("\n".join(report[-5:]), flush=True)
    if args.save:
        print(f"\nТаблицы также сохранены в: {output.resolve()}")


if __name__ == "__main__":
    main()
