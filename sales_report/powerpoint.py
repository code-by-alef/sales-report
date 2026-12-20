from io import BytesIO

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

from .sales import Report, metrics, period_label, trend_label


INK = RGBColor.from_string("172842")
MUTED = RGBColor.from_string("48617B")
BLUE = RGBColor.from_string("145BC4")
TEAL = RGBColor.from_string("087768")
LINE = RGBColor.from_string("DAE4F0")
PAPER = RGBColor.from_string("F0F5FC")


def text(slide, value, x, y, w, h, *, size=16, color=INK, bold=False):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.word_wrap = False
    paragraph = frame.paragraphs[0]
    paragraph.text = value
    paragraph.font.name = "Aptos"
    paragraph.font.size = Pt(size)
    paragraph.font.bold = bold
    paragraph.font.color.rgb = color


def heading(deck, title, period):
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    text(slide, title, .65, .53, 12, .62, size=32, bold=True)
    text(slide, period, .67, 1.28, 12, .33, size=16, color=MUTED)
    return slide


def chart(slide, chart_type, labels, values, *, series_name, color, number_format):
    data = CategoryChartData()
    data.categories = labels
    data.add_series(series_name, values, number_format=number_format)
    native = slide.shapes.add_chart(
        chart_type, Inches(.68), Inches(1.97), Inches(11.95), Inches(4.9), data,
    ).chart
    native.chart_style = 10
    native.has_legend = False
    native.has_title = False
    native.category_axis.tick_labels.font.size = Pt(10)
    native.category_axis.tick_labels.font.color.rgb = MUTED
    native.value_axis.tick_labels.font.size = Pt(10)
    native.value_axis.tick_labels.font.color.rgb = MUTED
    native.value_axis.tick_labels.number_format = number_format
    native.value_axis.minimum_scale = 0
    native.value_axis.major_gridlines.format.line.color.rgb = LINE
    series = native.series[0]
    if chart_type == XL_CHART_TYPE.LINE_MARKERS:
        series.format.line.color.rgb = color
        series.format.line.width = Pt(2.5)
        series.marker.size = 5
        series.marker.format.fill.solid()
        series.marker.format.fill.fore_color.rgb = color
    else:
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = color
        series.format.line.fill.background()


def compact(value, width):
    return value if len(value) <= width else value[:width - 1] + "…"


def render_powerpoint(report: Report) -> bytes:
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    deck.core_properties.title = "Relatório de vendas"
    deck.core_properties.subject = "Resumo do período selecionado"
    period = f"{period_label(report.start)} a {period_label(report.end)}"
    slide = heading(deck, "Relatório de vendas", period)
    for index, (label, value) in enumerate(metrics(report)):
        x, y = .68 + (index % 2) * 6.06, 2.08 + (index // 2) * 1.77
        shape = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(5.91), Inches(1.50),
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = PAPER
        shape.line.color.rgb = LINE
        text(slide, label, x + .24, y + .24, 5.4, .37, color=MUTED)
        text(slide, value, x + .24, y + .67, 5.4, .55, size=29, bold=True)

    if report.orders:
        trend = heading(deck, "Evolução das vendas", f"{period} · Valor em R$ {report.granularity}")
        chart(trend, XL_CHART_TYPE.LINE_MARKERS, [trend_label(key) for key, _ in report.trend],
              [cents / 100 for _, cents in report.trend], series_name="Vendas", color=BLUE, number_format="#,##0.00")

        ranking = heading(deck, "Produtos mais vendidos", f"{period} · Unidades vendidas")
        products = list(reversed(list(enumerate(report.products, start=1))))
        labels = [f"{idx}. {compact(item.name, 36)} · {compact(item.sku, 15)}" for idx, item in products]
        chart(ranking, XL_CHART_TYPE.BAR_CLUSTERED, labels, [item.units for _, item in products],
              series_name="Unidades", color=TEAL, number_format="#,##0")
    else:
        text(slide, "Nenhuma venda no período selecionado.", .68, 6.05, 12, .38, size=18, color=MUTED)

    output = BytesIO()
    deck.save(output)
    return output.getvalue()
