import csv
import io
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta


HEADER = ("date", "order_id", "sku", "product_name", "quantity", "unit_price")
MAX_BYTES = 1024 * 1024
MAX_ROWS = 5_000


@dataclass(frozen=True)
class Issue:
    line: int | None
    field: str
    message: str


@dataclass(frozen=True)
class Dataset:
    name: str
    rows: tuple[tuple[str, str, str, str, int, int], ...]
    start: str
    end: str


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    units: int


@dataclass(frozen=True)
class Report:
    start: str
    end: str
    total: int
    orders: int
    units: int
    ticket: int
    trend: tuple[tuple[str, int], ...]
    granularity: str
    products: tuple[Product, ...]


def parse_date(value: str) -> date:
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Expected YYYY-MM-DD")
    return parsed


def parse_csv(content: bytes, filename: str) -> tuple[Dataset | None, list[Issue]]:
    if len(content) > MAX_BYTES:
        return None, [Issue(None, "arquivo", "O CSV ultrapassa o limite de 1 MiB.")]
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, [Issue(None, "arquivo", "Salve o CSV com codificação UTF-8.")]

    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    rows = []
    issues = []
    line = 1
    count = 0
    try:
        if tuple(next(reader, ())) != HEADER:
            return None, [Issue(1, "cabeçalho", "Use as seis colunas do CSV de exemplo na mesma ordem.")]
        while True:
            line = reader.line_num + 1
            fields = next(reader, None)
            if fields is None:
                break
            if not fields:
                continue
            count += 1
            if count > MAX_ROWS:
                return None, [Issue(line, "arquivo", "O CSV ultrapassa o limite de 5.000 itens.")]
            if len(fields) != len(HEADER):
                issues.append(Issue(line, "colunas", "A linha deve ter seis campos separados por vírgulas."))
                continue
            day, order, sku, name, quantity, price = (field.strip() for field in fields)
            previous_issues = len(issues)
            try:
                parse_date(day)
            except ValueError:
                issues.append(Issue(line, "date", "Informe uma data válida no formato AAAA-MM-DD."))
            for field, value, limit in (("order_id", order, 80), ("sku", sku, 80), ("product_name", name, 120)):
                if not value or len(value) > limit or any(not char.isprintable() for char in value):
                    issues.append(Issue(line, field, f"Informe de 1 a {limit} caracteres de texto em uma linha."))
            if not re.fullmatch(r"[0-9]{1,4}", quantity) or int(quantity) == 0:
                issues.append(Issue(line, "quantity", "Informe uma quantidade inteira entre 1 e 9.999."))
            if not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,2})?", price):
                issues.append(Issue(line, "unit_price", "Use um preço de 0 a 99999.99, com ponto decimal e até duas casas."))
            if len(issues) == previous_issues:
                whole, _, fraction = price.partition(".")
                cents = int(whole) * 100 + int(fraction.ljust(2, "0"))
                rows.append((day, order, sku, name, int(quantity), cents))
    except csv.Error:
        return None, [Issue(line, "arquivo", "A estrutura do CSV está inválida. Confira aspas e separadores.")]

    if issues:
        return None, issues
    if not rows:
        return None, [Issue(None, "arquivo", "Inclua pelo menos um item de venda no CSV.")]
    return Dataset(filename, tuple(rows), min(row[0] for row in rows), max(row[0] for row in rows)), []


def analyze(dataset: Dataset, start: str, end: str) -> Report:
    first, last = parse_date(start), parse_date(end)
    if first > last:
        raise ValueError("Inverted period")
    days = (last - first).days + 1
    if days <= 31:
        width, granularity = 10, "por dia"
    elif days <= 731:
        width, granularity = 7, "por mês"
    else:
        width, granularity = 4, "por ano"

    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("""
            CREATE TABLE sales (
                day TEXT, order_id TEXT, sku TEXT, product_name TEXT, quantity INTEGER, price INTEGER
            )
        """)
        db.executemany("INSERT INTO sales VALUES (?, ?, ?, ?, ?, ?)", dataset.rows)
        total, orders, units = db.execute("""
            SELECT COALESCE(SUM(quantity * price), 0), COUNT(DISTINCT order_id), COALESCE(SUM(quantity), 0)
            FROM sales WHERE day BETWEEN ? AND ?
        """, (start, end)).fetchone()
        trend = db.execute("""
            SELECT substr(day, 1, ?) AS bucket, SUM(quantity * price)
            FROM sales WHERE day BETWEEN ? AND ? GROUP BY bucket ORDER BY bucket
        """, (width, start, end)).fetchall()
        products = db.execute("""
            WITH ranked AS (
                SELECT sku, product_name,
                    SUM(quantity) OVER (PARTITION BY sku) AS units,
                    ROW_NUMBER() OVER (PARTITION BY sku ORDER BY day DESC, rowid DESC) AS latest
                FROM sales WHERE day BETWEEN ? AND ?
            )
            SELECT sku, product_name, units FROM ranked WHERE latest = 1
            ORDER BY units DESC, sku LIMIT 5
        """, (start, end)).fetchall()
    if orders:
        values = dict(trend)
        if width == 10:
            buckets = [(first + timedelta(days=index)).isoformat() for index in range(days)]
        elif width == 7:
            start_month = first.year * 12 + first.month - 1
            end_month = last.year * 12 + last.month - 1
            buckets = [f"{month // 12:04d}-{month % 12 + 1:02d}" for month in range(start_month, end_month + 1)]
        elif last.year - first.year < 30:
            buckets = [str(year).zfill(4) for year in range(first.year, last.year + 1)]
        else:
            buckets = list(values)
        trend = [(bucket, values.get(bucket, 0)) for bucket in buckets]
    ticket = (total * 2 + orders) // (orders * 2) if orders else 0
    return Report(start, end, total, orders, units, ticket, tuple(trend), granularity,
                  tuple(Product(*row) for row in products))


def integer(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def currency(cents: int) -> str:
    return f"R$ {integer(cents // 100)},{cents % 100:02d}"


def period_label(value: str) -> str:
    return "/".join(reversed(value.split("-")))


def trend_label(value: str) -> str:
    return period_label(value)[0:5] if len(value) == 10 else period_label(value)


def metrics(report: Report) -> tuple[tuple[str, str], ...]:
    return (
        ("Total vendido", currency(report.total)),
        ("Pedidos", integer(report.orders)),
        ("Unidades vendidas", integer(report.units)),
        ("Ticket médio", currency(report.ticket) if report.orders else "—"),
    )
