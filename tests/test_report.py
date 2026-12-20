import io
import zipfile
import unittest
from xml.etree import ElementTree

import httpx
from pptx import Presentation
from pptx.enum.chart import XL_CHART_TYPE

from sales_report.app import PPTX_TYPE, create_app
from sales_report.sales import MAX_BYTES, analyze, parse_csv


HEADER = "date,order_id,sku,product_name,quantity,unit_price\n"
SALES = HEADER + (
    "2026-06-01,A,001,Caneta,2,5.00\n"
    "2026-06-01,A,002,Caderno,1,20.00\n"
    "2026-06-03,B,002,Caderno,1,20.00\n"
    "2026-06-04,C,003,Estojo,1,40.00\n"
)


class SalesTests(unittest.TestCase):
    def test_filters_inclusive_boundaries_and_distinct_orders(self):
        dataset, issues = parse_csv(SALES.encode(), "sales.csv")
        self.assertFalse(issues)
        report = analyze(dataset, "2026-06-01", "2026-06-03")
        self.assertEqual((report.total, report.orders, report.units, report.ticket), (5000, 2, 4, 2500))
        self.assertEqual(report.trend, (("2026-06-01", 3000), ("2026-06-02", 0), ("2026-06-03", 2000)))
        self.assertEqual([(row.sku, row.units) for row in report.products], [("001", 2), ("002", 2)])

    def test_keeps_exact_cents_and_rounds_ticket_half_up(self):
        dataset, issues = parse_csv(
            (HEADER + "2026-06-01,A,1,Caneta,1,0.01\n2026-06-01,B,2,Lápis,1,0.02\n").encode(), "sales.csv",
        )
        self.assertFalse(issues)
        report = analyze(dataset, "2026-06-01", "2026-06-01")
        self.assertEqual((report.total, report.ticket), (3, 2))

    def test_aggregates_months_for_longer_period_with_gap(self):
        dataset, issues = parse_csv((SALES + "2026-08-01,D,003,Estojo,1,1.00\n").encode(), "sales.csv")
        self.assertFalse(issues)
        report = analyze(dataset, "2026-06-01", "2026-08-31")
        self.assertEqual(report.trend, (("2026-06", 9000), ("2026-07", 0), ("2026-08", 100)))

    def test_validation_reports_fields_and_rejects_partial_dataset(self):
        body = "\ufeff" + SALES + '2026-02-30,Z,009,"Estojo, azul",0,-1.20\n'
        dataset, issues = parse_csv(body.encode(), "sales.csv")
        self.assertIsNone(dataset)
        self.assertEqual([(issue.line, issue.field) for issue in issues], [(6, "date"), (6, "quantity"), (6, "unit_price")])
        self.assertEqual(parse_csv(b"0" * (MAX_BYTES + 1), "sales.csv")[1][0].field, "arquivo")
        self.assertEqual(parse_csv(b"date,order_id\n", "sales.csv")[1][0].field, "cabeçalho")


class WebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://127.0.0.1")
        self.addAsyncCleanup(self.client.aclose)

    async def report_location(self, content=SALES):
        upload = await self.client.post("/carregar", files={"file": ("loja.csv", content.encode())}, follow_redirects=False)
        self.assertEqual(upload.status_code, 303)
        return upload.headers["location"]

    async def test_starts_with_example_and_downloads_model(self):
        page = await self.client.get("/")
        example = await self.client.get("/exemplo.csv")
        self.assertEqual((page.status_code, example.status_code), (200, 200))
        self.assertIn("Vendas de exemplo", page.text)
        self.assertIn("Exportar PowerPoint", page.text)
        dataset, issues = parse_csv(example.content, "vendas-exemplo.csv")
        self.assertFalse(issues)
        self.assertIsNotNone(dataset)

    async def test_filters_on_page_and_exports_same_period_as_native_charts(self):
        location = await self.report_location()
        period = "&start=2026-06-01&end=2026-06-03"
        page = await self.client.get(location + period)
        self.assertEqual(page.status_code, 200)
        for text in ("loja.csv", "R$ 50,00", "R$ 25,00", "01/06/2026 a 03/06/2026"):
            self.assertIn(text, page.text)
        self.assertNotIn("Estojo", page.text)
        export = await self.client.get(location.replace("/?dataset=", "/exportar?dataset=") + period)
        self.assertEqual(export.status_code, 200)
        self.assertEqual(export.headers["content-type"], PPTX_TYPE)
        self.assertIn("2026-06-03.pptx", export.headers["content-disposition"])

        deck = Presentation(io.BytesIO(export.content))
        self.assertEqual(len(deck.slides), 3)
        metrics_text = " ".join(shape.text for shape in deck.slides[0].shapes if shape.has_text_frame)
        self.assertIn("R$ 50,00", metrics_text)
        self.assertIn("R$ 25,00", metrics_text)
        trend, ranking = [shape.chart for slide in deck.slides for shape in slide.shapes if shape.has_chart]
        self.assertEqual(trend.chart_type, XL_CHART_TYPE.LINE_MARKERS)
        self.assertEqual(ranking.chart_type, XL_CHART_TYPE.BAR_CLUSTERED)
        self.assertEqual(trend.series[0].values, (30.0, 0.0, 20.0))
        self.assertEqual(ranking.series[0].values, (2.0, 2.0))
        self.assertNotIn("Estojo", " ".join(item.label for item in ranking.plots[0].categories))
        with zipfile.ZipFile(io.BytesIO(export.content)) as package:
            workbooks = [name for name in package.namelist() if name.startswith("ppt/embeddings/") and name.endswith(".xlsx")]
            self.assertEqual(len(workbooks), 2)
            for name in workbooks:
                with zipfile.ZipFile(io.BytesIO(package.read(name))) as workbook:
                    root = ElementTree.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
                    self.assertTrue(root.findall(".//{*}c"))

    async def test_empty_period_can_export_and_invalid_period_is_rejected(self):
        period = "start=2025-01-01&end=2025-01-30"
        self.assertIn("Nenhuma venda no período", (await self.client.get("/?" + period)).text)
        empty = await self.client.get("/exportar?" + period)
        self.assertEqual(len(Presentation(io.BytesIO(empty.content)).slides), 1)
        self.assertEqual((await self.client.get("/exportar?start=2026-06-18&end=2026-06-01")).status_code, 400)
        self.assertEqual((await self.client.get("/?dataset=expired")).status_code, 404)

    async def test_rejected_upload_leaves_previous_report_available(self):
        location = await self.report_location()
        key = location.split("?", 1)[1]
        invalid = await self.client.post(
            "/carregar?" + key, files={"file": ("bad.csv", HEADER + "2026-06-01,A,1,A,-2,1.0\n")},
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("Linha 2", invalid.text)
        self.assertIn("quantity", invalid.text)
        self.assertIn("loja.csv", invalid.text)
